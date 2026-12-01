from datetime import timedelta
from decimal import Decimal
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.views.decorators.http import require_POST
from apps.orders.models import CartItem, Customer, CustomOrder, OrderStatusLog
from apps.orders.services import calculate_order_quote, cancel_order, register_order_payment, change_order_status
from apps.recipes.models import ProductBase


def _get_or_create_customer(user):
    customer, _ = Customer.objects.get_or_create(
        user=user,
        defaults={
            'full_name': user.get_full_name() or user.username,
            'phone': user.phone or 'Sin teléfono',
            'email': user.email,
            'default_address': user.address,
        },
    )
    return customer


def _require_client_portal(request):
    return request.user.is_authenticated and request.session.get('active_portal') == 'client'


def _require_admin_portal(request):
    return (
        request.user.is_authenticated
        and request.user.is_staff_team
        and request.session.get('active_portal') == 'admin'
    )


@login_required
def customize_product_view(request, product_id):
    if not _require_client_portal(request):
        messages.info(request, 'Inicia sesión como cliente para agregar productos al carrito.')
        return redirect('login')

    product = get_object_or_404(ProductBase, pk=product_id, is_active=True)

    if request.method == 'POST':
        try:
            portions = max(1, int(request.POST.get('portions', product.base_portions)))
            quantity = max(1, int(request.POST.get('quantity', 1)))
        except ValueError:
            messages.error(request, 'Ingresa porciones y cantidad válidas.')
            return redirect('customize_product', product_id=product.id)

        design_notes = request.POST.get('design_notes', '').strip()
        reference_image = request.FILES.get('reference_image')

        CartItem.objects.create(
            user=request.user,
            product_base=product,
            portions=portions,
            quantity=quantity,
            design_notes=design_notes or 'Diseño estándar artesanal Dulce Arte',
            reference_image=reference_image,
        )

        messages.success(request, f'"{product.name}" agregado a tu carrito.')
        if request.POST.get('go_to_cart') == '1':
            return redirect('cart')
        return redirect('catalog')

    return render(
        request,
        'orders/customize_product.html',
        {
            'product': product,
            'base_total_js': f'{product.estimated_base_total():.2f}',
        },
    )


@login_required
def cart_view(request):
    if not _require_client_portal(request):
        return redirect('login')

    customer = _get_or_create_customer(request.user)
    items = list(
        CartItem.objects.filter(user=request.user)
        .select_related('product_base')
        .prefetch_related('product_base__bom_items__ingredient')
    )

    if request.method == 'POST':
        action = request.POST.get('action')

        if action == 'update_qty':
            item = get_object_or_404(CartItem, pk=request.POST.get('item_id'), user=request.user)
            delta = request.POST.get('delta')
            if delta == 'inc':
                item.quantity += 1
                item.save(update_fields=['quantity'])
            elif delta == 'dec':
                if item.quantity > 1:
                    item.quantity -= 1
                    item.save(update_fields=['quantity'])
                else:
                    item.delete()
            return redirect('cart')

        elif action == 'remove_item':
            CartItem.objects.filter(pk=request.POST.get('item_id'), user=request.user).delete()
            messages.info(request, 'Producto quitado del carrito.')
            return redirect('cart')

        elif action == 'clear_cart':
            CartItem.objects.filter(user=request.user).delete()
            messages.info(request, 'Carrito vaciado.')
            return redirect('cart')

        elif action == 'checkout':
            if not items:
                messages.warning(request, 'Tu carrito está vacío.')
                return redirect('catalog')

            raw_dt = request.POST.get('delivery_datetime', '').strip()
            delivery_address = request.POST.get('delivery_address', '').strip() or customer.default_address
            payment_method = request.POST.get('payment_method', CustomOrder.PaymentMethod.TRANSFERENCIA)
            payment_receipt = request.FILES.get('payment_receipt')

            valid_methods = {c[0] for c in CustomOrder.PaymentMethod.choices}
            if payment_method not in valid_methods:
                payment_method = CustomOrder.PaymentMethod.TRANSFERENCIA

            if not delivery_address:
                messages.error(request, 'Debes indicar una dirección de entrega.')
                return redirect('cart')

            dt = parse_datetime(raw_dt)
            if dt is None:
                messages.error(request, 'Selecciona una fecha y hora de entrega válida.')
                return redirect('cart')

            if timezone.is_naive(dt):
                dt = timezone.make_aware(dt, timezone.get_current_timezone())

            if dt <= timezone.now():
                messages.error(request, 'La fecha de entrega debe ser posterior a la hora actual.')
                return redirect('cart')

            created_codes = []
            paid_online = payment_method == CustomOrder.PaymentMethod.WEBPAY

            with transaction.atomic():
                for item in items:
                    for unit_idx in range(item.quantity):
                        suffix = f' (Unidad {unit_idx + 1} de {item.quantity})' if item.quantity > 1 else ''
                        order = CustomOrder.objects.create(
                            customer=customer,
                            product_base=item.product_base,
                            portions=item.portions,
                            design_notes=f'{item.design_notes}{suffix}',
                            reference_image=item.reference_image,
                            delivery_address=delivery_address,
                            delivery_datetime=dt,
                            status=CustomOrder.Status.RECIBIDO,
                            payment_method=payment_method,
                            payment_receipt=payment_receipt,
                            created_by=request.user,
                        )
                        order.total_price = calculate_order_quote(order)
                        if paid_online:
                            order.payment_status = CustomOrder.PaymentStatus.PAGADO
                            order.amount_paid = order.total_price
                            order.paid_at = timezone.now()
                            log_note = 'Pedido confirmado y pagado online desde el carrito.'
                        else:
                            order.payment_status = CustomOrder.PaymentStatus.PENDIENTE
                            order.amount_paid = Decimal('0.00')
                            log_note = f'Pedido confirmado ({order.get_payment_method_display()}). Pago pendiente de validación.'

                        order.save(
                            update_fields=['total_price', 'payment_status', 'amount_paid', 'paid_at']
                        )

                        OrderStatusLog.objects.create(
                            order=order,
                            previous_status='',
                            new_status=CustomOrder.Status.RECIBIDO,
                            changed_by=request.user,
                            notes=log_note,
                        )
                        created_codes.append(order.order_code)

                CartItem.objects.filter(user=request.user).delete()

            estado_msg = 'y PAGADO online' if paid_online else '(pago pendiente de confirmación)'
            messages.success(
                request,
                f'¡Pedido confirmado {estado_msg}! Códigos: {", ".join(created_codes)}.',
            )
            return redirect('my_orders')

    cart_total = sum((item.subtotal for item in items), Decimal('0.00'))
    min_delivery = timezone.localtime(timezone.now() + timedelta(hours=6)).strftime('%Y-%m-%dT%H:%M')

    return render(
        request,
        'orders/cart.html',
        {
            'items': items,
            'cart_total': cart_total,
            'default_address': customer.default_address,
            'min_delivery': min_delivery,
        },
    )


@login_required
def my_orders_view(request):
    if not _require_client_portal(request):
        return redirect('login')

    customer = _get_or_create_customer(request.user)
    orders = (
        CustomOrder.objects.filter(customer=customer)
        .select_related('product_base')
        .prefetch_related('status_logs')
        .order_by('-created_at')
    )

    progress_map = {
        'RECIBIDO': 15,
        'EN_PREPARACION': 35,
        'HORNEADO_DECORADO': 60,
        'CONTROL_CALIDAD': 80,
        'LISTO': 92,
        'ENTREGADO': 100,
        'CANCELADO': 0,
    }
    for o in orders:
        o.progress_percent = progress_map.get(o.status, 15)

    return render(request, 'orders/my_orders.html', {'orders': orders})


@login_required
@require_POST
def pay_order_view(request, order_id):
    if not _require_client_portal(request):
        return redirect('login')

    customer = _get_or_create_customer(request.user)
    order = get_object_or_404(CustomOrder, pk=order_id, customer=customer)

    if order.status == CustomOrder.Status.CANCELADO:
        messages.error(request, 'No puedes pagar un pedido cancelado.')
        return redirect('my_orders')

    pay_action = request.POST.get('pay_action')
    try:
        if pay_action == 'pay_online':
            register_order_payment(
                order=order,
                payment_status=CustomOrder.PaymentStatus.PAGADO,
                amount_paid=order.total_price,
                payment_method=CustomOrder.PaymentMethod.WEBPAY,
                user=request.user,
                notes='Pago online completado por el cliente.',
            )
            messages.success(request, f'¡Pago confirmado para el pedido {order.order_code}!')
        elif pay_action == 'upload_receipt':
            receipt = request.FILES.get('payment_receipt')
            if not receipt:
                messages.error(request, 'Selecciona una imagen de comprobante antes de subir.')
                return redirect('my_orders')
            register_order_payment(
                order=order,
                payment_status=order.payment_status,
                amount_paid=order.amount_paid,
                payment_method=CustomOrder.PaymentMethod.TRANSFERENCIA,
                receipt_file=receipt,
                user=request.user,
                notes='Comprobante de transferencia subido por el cliente (pendiente de revisión).',
            )
            messages.success(request, f'Comprobante enviado para {order.order_code}. Administración validará tu pago.')
    except ValidationError as exc:
        messages.error(request, exc.messages[0])

    return redirect('my_orders')


@login_required
@require_POST
def cancel_order_view(request, order_id):
    if not _require_client_portal(request):
        return redirect('login')

    customer = _get_or_create_customer(request.user)
    order = get_object_or_404(CustomOrder, pk=order_id, customer=customer)
    reason = request.POST.get('cancel_reason', '').strip()

    try:
        cancel_order(order, user=request.user, reason=reason)
        messages.success(request, f'El pedido {order.order_code} fue cancelado correctamente.')
    except ValidationError as exc:
        messages.error(request, exc.messages[0])

    return redirect('my_orders')


@login_required
def admin_orders_view(request):
    if not _require_admin_portal(request):
        messages.error(request, 'Acceso exclusivo para administradores.')
        return redirect('admin_login')

    if request.method == 'POST':
        order = get_object_or_404(CustomOrder, pk=request.POST.get('order_id'))
        action = request.POST.get('action')

        try:
            if action == 'mark_paid':
                register_order_payment(
                    order=order,
                    payment_status=CustomOrder.PaymentStatus.PAGADO,
                    amount_paid=order.total_price,
                    user=request.user,
                    notes='Pago total (100%) validado por administración.',
                )
                messages.success(request, f'Pedido {order.order_code} marcado como PAGADO.')
            elif action == 'mark_deposit':
                half = (order.total_price / Decimal('2')).quantize(Decimal('0.01'))
                register_order_payment(
                    order=order,
                    payment_status=CustomOrder.PaymentStatus.ABONADO,
                    amount_paid=half,
                    user=request.user,
                    notes=f'Abono del 50% (${half:,.0f}) validado por administración.',
                )
                messages.info(request, f'Abono del 50% registrado en {order.order_code}.')
            elif action == 'mark_pending':
                register_order_payment(
                    order=order,
                    payment_status=CustomOrder.PaymentStatus.PENDIENTE,
                    amount_paid=Decimal('0.00'),
                    user=request.user,
                    notes='Pago devuelto a estado PENDIENTE por administración.',
                )
                messages.warning(request, f'Pedido {order.order_code} marcado como PENDIENTE de pago.')
        except ValidationError as exc:
            messages.error(request, exc.messages[0])

        return redirect('admin_orders')

    payment_filter = request.GET.get('pago', 'ALL').upper()
    orders_qs = CustomOrder.objects.select_related('customer', 'product_base').order_by('-created_at')

    if payment_filter in {'PENDIENTE', 'ABONADO', 'PAGADO', 'REEMBOLSADO'}:
        orders = orders_qs.filter(payment_status=payment_filter)
    else:
        payment_filter = 'ALL'
        orders = orders_qs

    active_orders = CustomOrder.objects.exclude(status=CustomOrder.Status.CANCELADO)
    total_recaudado = active_orders.aggregate(total=Sum('amount_paid'))['total'] or Decimal('0.00')
    total_facturado = active_orders.aggregate(total=Sum('total_price'))['total'] or Decimal('0.00')
    total_por_cobrar = max(Decimal('0.00'), total_facturado - total_recaudado)

    stats = {
        'total_recaudado': total_recaudado,
        'total_por_cobrar': total_por_cobrar,
        'count_paid': active_orders.filter(payment_status=CustomOrder.PaymentStatus.PAGADO).count(),
        'count_deposit': active_orders.filter(payment_status=CustomOrder.PaymentStatus.ABONADO).count(),
        'count_pending': active_orders.filter(payment_status=CustomOrder.PaymentStatus.PENDIENTE).count(),
    }

    return render(
        request,
        'orders/admin_orders.html',
        {
            'orders': orders,
            'payment_filter': payment_filter,
            'stats': stats,
            'is_admin_portal': True,
        },
    )

@login_required
def kanban_view(request):
    if not _require_admin_portal(request):
        messages.error(request, 'Acceso exclusivo para administradores y cocina.')
        return redirect('admin_login')

    if request.method == 'POST':
        order = get_object_or_404(CustomOrder, pk=request.POST.get('order_id'))
        new_status = request.POST.get('new_status', '').strip()
        try:
            result = change_order_status(
                order=order,
                new_status=new_status,
                user=request.user,
                notes=f'Movido en Tablero Kanban a {new_status}',
            )
            messages.success(
                request,
                f'Pedido {order.order_code} pasó a {order.get_status_display()}.',
            )
            if result['low_stock_alerts']:
                messages.warning(
                    request,
                    'Alerta de stock crítico tras descuento BOM: ' + ', '.join(result['low_stock_alerts']),
                )
        except ValidationError as exc:
            messages.error(request, exc.messages[0])
        return redirect('kanban_board')

    columns_spec = [
        (CustomOrder.Status.RECIBIDO, 'Recibido', CustomOrder.Status.EN_PREPARACION, 'Iniciar Preparación (Descuenta BOM)'),
        (CustomOrder.Status.EN_PREPARACION, 'En Preparación', CustomOrder.Status.HORNEADO_DECORADO, 'Pasar a Horneado'),
        (CustomOrder.Status.HORNEADO_DECORADO, 'Horneado / Decorado', CustomOrder.Status.CONTROL_CALIDAD, 'Enviar a Calidad'),
        (CustomOrder.Status.CONTROL_CALIDAD, 'Control de Calidad', CustomOrder.Status.LISTO, 'Marcar Listo'),
        (CustomOrder.Status.LISTO, 'Listo para Despacho', None, None),
    ]

    active_orders = (
        CustomOrder.objects.exclude(status__in=[CustomOrder.Status.ENTREGADO, CustomOrder.Status.CANCELADO])
        .select_related('customer', 'product_base')
        .order_by('delivery_datetime')
    )

    columns = []
    for status_code, title, next_status, next_label in columns_spec:
        col_orders = [o for o in active_orders if o.status == status_code]
        columns.append({
            'code': status_code,
            'title': title,
            'next_status': next_status,
            'next_label': next_label,
            'orders': col_orders,
        })

    return render(
        request,
        'orders/kanban.html',
        {
            'columns': columns,
            'is_admin_portal': True,
        },
    )