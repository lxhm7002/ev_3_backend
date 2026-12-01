from decimal import Decimal
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from apps.inventory.models import Ingredient, StockMovement
from apps.orders.models import CustomOrder, OrderStatusLog

PRODUCTION_STATES = {
    CustomOrder.Status.EN_PREPARACION,
    CustomOrder.Status.HORNEADO_DECORADO,
    CustomOrder.Status.CONTROL_CALIDAD,
    CustomOrder.Status.LISTO,
    CustomOrder.Status.ENTREGADO,
}


def get_portion_scale(order: CustomOrder) -> Decimal:
    base_portions = order.product_base.base_portions or 15
    return Decimal(order.portions) / Decimal(base_portions)


def get_required_ingredients(order: CustomOrder) -> dict:
    """Retorna {ingredient_id: Decimal(cantidad_total_requerida)} sumando BOM escalado + extras."""
    required = {}
    scale = get_portion_scale(order)

    for bom_item in order.product_base.bom_items.select_related('ingredient').all():
        qty = (bom_item.quantity_required * scale).quantize(Decimal('0.01'))
        required[bom_item.ingredient_id] = required.get(bom_item.ingredient_id, Decimal('0.00')) + qty

    for extra in order.extra_ingredients.select_related('ingredient').all():
        qty = extra.quantity_required.quantize(Decimal('0.01'))
        required[extra.ingredient_id] = required.get(extra.ingredient_id, Decimal('0.00')) + qty

    return required


def calculate_order_quote(order: CustomOrder) -> Decimal:
    """Calcula el precio total del pedido (mano de obra escalada + insumos BOM + extras + diseño)."""
    scale = get_portion_scale(order)
    labor_cost = (order.product_base.base_price * scale).quantize(Decimal('0.01'))

    required = get_required_ingredients(order)
    ingredients_map = Ingredient.objects.in_bulk(required.keys())

    ingredients_cost = Decimal('0.00')
    for ing_id, qty in required.items():
        ing = ingredients_map.get(ing_id)
        if ing:
            ingredients_cost += qty * ing.unit_cost

    total = labor_cost + ingredients_cost + (order.extra_design_fee or Decimal('0.00'))
    return total.quantize(Decimal('0.01'))


def check_stock_availability(order: CustomOrder) -> list:
    """Devuelve la lista de insumos faltantes; si está vacía, hay stock suficiente."""
    required = get_required_ingredients(order)
    if not required:
        return []

    ingredients_map = Ingredient.objects.in_bulk(required.keys())
    missing = []
    for ing_id, qty in required.items():
        ing = ingredients_map.get(ing_id)
        if not ing:
            continue
        if ing.current_stock < qty:
            missing.append({
                'ingredient': ing.name,
                'required': qty,
                'available': ing.current_stock,
                'unit': ing.unit,
            })
    return missing


@transaction.atomic
def deduct_bom_for_order(order: CustomOrder, user=None) -> list:
    """Descuenta atómicamente los insumos BOM + extras en PostgreSQL con bloqueo de fila."""
    if order.bom_deducted:
        return []

    required = get_required_ingredients(order)
    if not required:
        order.bom_deducted = True
        order.save(update_fields=['bom_deducted', 'updated_at'])
        return []

    locked_ingredients = Ingredient.objects.select_for_update().filter(id__in=required.keys())
    ing_map = {ing.id: ing for ing in locked_ingredients}

    shortages = []
    for ing_id, qty in required.items():
        ing = ing_map.get(ing_id)
        if not ing or ing.current_stock < qty:
            avail = ing.current_stock if ing else Decimal('0.00')
            unit = ing.unit if ing else ''
            name = ing.name if ing else f'ID {ing_id}'
            shortages.append(f'{name}: requiere {qty} {unit}, disponible {avail} {unit}')

    if shortages:
        raise ValidationError('Stock insuficiente en bodega -> ' + ' | '.join(shortages))

    low_stock_alerts = []
    for ing_id, qty in required.items():
        ing = ing_map[ing_id]
        ing.current_stock = (ing.current_stock - qty).quantize(Decimal('0.01'))
        ing.save(update_fields=['current_stock', 'updated_at'])

        StockMovement.objects.create(
            ingredient=ing,
            movement_type=StockMovement.MovementType.SALIDA_BOM,
            quantity=-qty,
            reference_code=order.order_code,
            notes=f'Descuento automático BOM para pedido {order.order_code} ({order.portions} porciones)',
            created_by=user,
        )
        if ing.is_low_stock:
            low_stock_alerts.append(f'{ing.name} ({ing.current_stock} {ing.unit})')

    order.bom_deducted = True
    order.save(update_fields=['bom_deducted', 'updated_at'])
    return low_stock_alerts


@transaction.atomic
def change_order_status(order: CustomOrder, new_status: str, user=None, notes: str = '') -> dict:
    """Cambia estado Kanban, dispara descuento BOM si entra a producción y registra trazabilidad."""
    valid_statuses = {choice[0] for choice in CustomOrder.Status.choices}
    if new_status not in valid_statuses:
        raise ValidationError(f'Estado inválido: {new_status}')

    previous_status = order.status
    if previous_status == new_status:
        return {'order': order, 'low_stock_alerts': []}

    low_stock_alerts = []
    if new_status in PRODUCTION_STATES and not order.bom_deducted:
        low_stock_alerts = deduct_bom_for_order(order, user=user)

    order.status = new_status
    order.save(update_fields=['status', 'updated_at'])

    OrderStatusLog.objects.create(
        order=order,
        previous_status=previous_status,
        new_status=new_status,
        changed_by=user,
        notes=notes or f'Cambio de estado a {order.get_status_display()}',
    )

    return {'order': order, 'low_stock_alerts': low_stock_alerts}


@transaction.atomic
def register_order_payment(
    order: CustomOrder,
    payment_status: str,
    amount_paid: Decimal,
    payment_method: str | None = None,
    receipt_file=None,
    user=None,
    notes: str = '',
) -> CustomOrder:
    """Actualiza el pago del pedido en PostgreSQL y deja registro en trazabilidad."""
    if order.status == CustomOrder.Status.CANCELADO:
        raise ValidationError('No se puede registrar un pago sobre un pedido cancelado.')

    valid_payment_statuses = {choice[0] for choice in CustomOrder.PaymentStatus.choices}
    if payment_status not in valid_payment_statuses:
        raise ValidationError('Estado de pago inválido.')

    order.payment_status = payment_status
    order.amount_paid = max(Decimal('0.00'), amount_paid).quantize(Decimal('0.01'))

    if payment_method:
        order.payment_method = payment_method

    if receipt_file is not None:
        order.payment_receipt = receipt_file

    if payment_status in (CustomOrder.PaymentStatus.PAGADO, CustomOrder.PaymentStatus.ABONADO):
        order.paid_at = timezone.now()
    elif payment_status == CustomOrder.PaymentStatus.PENDIENTE:
        order.paid_at = None

    order.save(
        update_fields=[
            'payment_status',
            'payment_method',
            'amount_paid',
            'paid_at',
            'payment_receipt',
            'updated_at',
        ]
    )

    OrderStatusLog.objects.create(
        order=order,
        previous_status=order.status,
        new_status=order.status,
        changed_by=user,
        notes=notes or f'Pago actualizado a {order.get_payment_status_display()} (${order.amount_paid:,.0f})',
    )
    return order


@transaction.atomic
def cancel_order(order: CustomOrder, user=None, reason: str = '') -> CustomOrder:
    """Permite cancelar un pedido si aún no entra a preparación en cocina (o si es admin y no se entregó)."""
    if order.status == CustomOrder.Status.CANCELADO:
        raise ValidationError('Este pedido ya se encuentra cancelado.')
    if order.status == CustomOrder.Status.ENTREGADO:
        raise ValidationError('No se puede cancelar un pedido que ya fue entregado.')

    is_admin = bool(user and getattr(user, 'is_staff_team', False))
    if not is_admin and order.status != CustomOrder.Status.RECIBIDO:
        raise ValidationError(
            'El pedido ya ingresó a cocina y sus insumos fueron asignados; solo administración puede cancelarlo.'
        )

    previous = order.status
    order.status = CustomOrder.Status.CANCELADO

    update_fields = ['status', 'updated_at']
    if order.payment_status in (CustomOrder.PaymentStatus.PAGADO, CustomOrder.PaymentStatus.ABONADO):
        order.payment_status = CustomOrder.PaymentStatus.REEMBOLSADO
        update_fields.append('payment_status')

    order.save(update_fields=update_fields)

    OrderStatusLog.objects.create(
        order=order,
        previous_status=previous,
        new_status=CustomOrder.Status.CANCELADO,
        changed_by=user,
        notes=reason.strip() or 'Pedido cancelado por el usuario.',
    )
    return order