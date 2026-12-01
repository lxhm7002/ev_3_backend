import uuid
from decimal import Decimal
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from apps.inventory.models import Ingredient
from apps.recipes.models import ProductBase


def generate_order_code():
    return f'DA-{uuid.uuid4().hex[:6].upper()}'


class Customer(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='customer_profile',
        verbose_name='Cuenta de usuario vinculada',
    )
    full_name = models.CharField(max_length=150, verbose_name='Nombre completo')
    phone = models.CharField(max_length=25, verbose_name='Teléfono / WhatsApp')
    email = models.EmailField(blank=True, verbose_name='Correo electrónico')
    default_address = models.CharField(max_length=255, blank=True, verbose_name='Dirección de entrega')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['full_name']
        verbose_name = 'Cliente'
        verbose_name_plural = 'Clientes'

    def __str__(self):
        return f'{self.full_name} ({self.phone})'


class CustomOrder(models.Model):
    class Status(models.TextChoices):
        RECIBIDO = 'RECIBIDO', 'Recibido'
        EN_PREPARACION = 'EN_PREPARACION', 'En Preparación'
        HORNEADO_DECORADO = 'HORNEADO_DECORADO', 'Horneado/Decorado'
        CONTROL_CALIDAD = 'CONTROL_CALIDAD', 'Control de Calidad'
        LISTO = 'LISTO', 'Listo'
        ENTREGADO = 'ENTREGADO', 'Entregado'
        CANCELADO = 'CANCELADO', 'Cancelado'

    class PaymentStatus(models.TextChoices):
        PENDIENTE = 'PENDIENTE', 'Pendiente de pago'
        ABONADO = 'ABONADO', 'Abonado (50%)'
        PAGADO = 'PAGADO', 'Pagado'
        REEMBOLSADO = 'REEMBOLSADO', 'Reembolsado'

    class PaymentMethod(models.TextChoices):
        WEBPAY = 'WEBPAY', 'Pago Online / Tarjeta'
        TRANSFERENCIA = 'TRANSFERENCIA', 'Transferencia bancaria'
        EFECTIVO = 'EFECTIVO', 'Efectivo contra entrega'

    order_code = models.CharField(
        max_length=20,
        unique=True,
        default=generate_order_code,
        editable=False,
        verbose_name='Código de pedido',
    )
    customer = models.ForeignKey(
        Customer,
        on_delete=models.PROTECT,
        related_name='orders',
        verbose_name='Cliente',
    )
    product_base = models.ForeignKey(
        ProductBase,
        on_delete=models.PROTECT,
        related_name='orders',
        verbose_name='Producto base',
    )
    portions = models.PositiveIntegerField(
        default=15,
        validators=[MinValueValidator(1)],
        verbose_name='Porciones solicitadas',
    )
    design_notes = models.TextField(verbose_name='Detalles de diseño / dedicatoria')
    reference_image = models.ImageField(
        upload_to='orders/references/',
        null=True,
        blank=True,
        verbose_name='Imagen de referencia',
    )
    delivery_address = models.CharField(
        max_length=255,
        blank=True,
        verbose_name='Dirección de despacho',
    )
    delivery_datetime = models.DateTimeField(verbose_name='Fecha y hora de entrega')
    status = models.CharField(
        max_length=25,
        choices=Status.choices,
        default=Status.RECIBIDO,
        verbose_name='Estado actual',
    )
    extra_design_fee = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('0.00'),
        validators=[MinValueValidator(0)],
        verbose_name='Recargo por diseño ($)',
    )
    total_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('0.00'),
        verbose_name='Total cotizado ($)',
    )
    payment_status = models.CharField(
        max_length=20,
        choices=PaymentStatus.choices,
        default=PaymentStatus.PENDIENTE,
        verbose_name='Estado de pago',
    )
    payment_method = models.CharField(
        max_length=20,
        choices=PaymentMethod.choices,
        default=PaymentMethod.TRANSFERENCIA,
        verbose_name='Medio de pago',
    )
    amount_paid = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('0.00'),
        validators=[MinValueValidator(0)],
        verbose_name='Monto pagado ($)',
    )
    paid_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='Fecha de pago',
    )
    payment_receipt = models.ImageField(
        upload_to='orders/payments/',
        null=True,
        blank=True,
        verbose_name='Comprobante de pago',
    )
    bom_deducted = models.BooleanField(default=False, verbose_name='Insumos descontados (BOM)')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_orders',
        verbose_name='Registrado por',
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Fecha de creación')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Última actualización')

    class Meta:
        ordering = ['delivery_datetime']
        verbose_name = 'Pedido personalizado'
        verbose_name_plural = 'Pedidos personalizados'

    @property
    def is_paid(self):
        return self.payment_status == self.PaymentStatus.PAGADO

    @property
    def balance_due(self):
        due = self.total_price - self.amount_paid
        return max(Decimal('0.00'), due).quantize(Decimal('0.01'))

    def __str__(self):
        return f'{self.order_code} - {self.customer.full_name} ({self.get_payment_status_display()})'


class OrderExtraIngredient(models.Model):
    order = models.ForeignKey(
        CustomOrder,
        on_delete=models.CASCADE,
        related_name='extra_ingredients',
        verbose_name='Pedido',
    )
    ingredient = models.ForeignKey(
        Ingredient,
        on_delete=models.PROTECT,
        verbose_name='Insumo adicional',
    )
    quantity_required = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
        verbose_name='Cantidad extra',
    )

    class Meta:
        verbose_name = 'Insumo extra del pedido'
        verbose_name_plural = 'Insumos extra del pedido'
        constraints = [
            models.UniqueConstraint(fields=['order', 'ingredient'], name='unique_order_extra_ingredient')
        ]

    def __str__(self):
        return f'{self.order.order_code} + {self.ingredient.name} ({self.quantity_required})'


class OrderStatusLog(models.Model):
    order = models.ForeignKey(
        CustomOrder,
        on_delete=models.CASCADE,
        related_name='status_logs',
        verbose_name='Pedido',
    )
    previous_status = models.CharField(max_length=25, choices=CustomOrder.Status.choices, blank=True)
    new_status = models.CharField(max_length=25, choices=CustomOrder.Status.choices)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name='Responsable',
    )
    notes = models.CharField(max_length=255, blank=True, verbose_name='Nota')
    changed_at = models.DateTimeField(auto_now_add=True, verbose_name='Fecha de cambio')

    class Meta:
        ordering = ['-changed_at']
        verbose_name = 'Historial de trazabilidad'
        verbose_name_plural = 'Historial de trazabilidad'

    def __str__(self):
        return f'{self.order.order_code}: {self.previous_status} -> {self.new_status}'


class CartItem(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='cart_items',
        verbose_name='Usuario',
    )
    product_base = models.ForeignKey(
        ProductBase,
        on_delete=models.CASCADE,
        related_name='cart_items',
        verbose_name='Producto',
    )
    portions = models.PositiveIntegerField(
        default=15,
        validators=[MinValueValidator(1)],
        verbose_name='Porciones',
    )
    quantity = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(1)],
        verbose_name='Cantidad',
    )
    design_notes = models.TextField(blank=True, verbose_name='Detalles de diseño / dedicatoria')
    reference_image = models.ImageField(
        upload_to='orders/references/',
        null=True,
        blank=True,
        verbose_name='Imagen de referencia',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Ítem de carrito'
        verbose_name_plural = 'Ítems de carrito'

    @property
    def estimated_unit_price(self):
        base_portions = self.product_base.base_portions or 15
        scale = Decimal(self.portions) / Decimal(base_portions)
        total = (self.product_base.base_price + self.product_base.calculate_bom_cost()) * scale
        return total.quantize(Decimal('0.01'))

    @property
    def subtotal(self):
        return (self.estimated_unit_price * self.quantity).quantize(Decimal('0.01'))

    def __str__(self):
        return f'{self.user.username} -> {self.product_base.name} x{self.quantity} ({self.portions} porc.)'