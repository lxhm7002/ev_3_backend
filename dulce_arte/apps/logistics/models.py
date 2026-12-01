from django.conf import settings
from django.db import models
from apps.orders.models import CustomOrder


class DeliveryRoute(models.Model):
    class RouteStatus(models.TextChoices):
        PLANIFICADA = 'PLANIFICADA', 'Planificada'
        EN_RUTA = 'EN_RUTA', 'En Ruta'
        COMPLETADA = 'COMPLETADA', 'Completada'

    name = models.CharField(max_length=120, verbose_name='Nombre / Sector de ruta')
    delivery_date = models.DateField(verbose_name='Fecha de despacho')
    driver = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='assigned_routes',
        limit_choices_to={'role__in': ['DESPACHO', 'ADMIN']},
        verbose_name='Repartidor asignado',
    )
    status = models.CharField(
        max_length=20,
        choices=RouteStatus.choices,
        default=RouteStatus.PLANIFICADA,
        verbose_name='Estado de ruta',
    )
    notes = models.TextField(blank=True, verbose_name='Indicaciones generales')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-delivery_date', 'name']
        verbose_name = 'Ruta de despacho'
        verbose_name_plural = 'Rutas de despacho'

    def __str__(self):
        return f'{self.name} ({self.delivery_date}) - {self.driver.username}'


class DeliveryStop(models.Model):
    route = models.ForeignKey(
        DeliveryRoute,
        on_delete=models.CASCADE,
        related_name='stops',
        verbose_name='Ruta',
    )
    order = models.OneToOneField(
        CustomOrder,
        on_delete=models.PROTECT,
        related_name='delivery_stop',
        verbose_name='Pedido',
    )
    stop_order = models.PositiveIntegerField(default=1, verbose_name='Orden de parada')
    delivery_address = models.CharField(max_length=255, verbose_name='Dirección de entrega')
    receiver_name = models.CharField(max_length=150, blank=True, verbose_name='Nombre de quien recibe')
    signature_image = models.ImageField(
        upload_to='deliveries/signatures/',
        null=True,
        blank=True,
        verbose_name='Firma digital',
    )
    photo_proof = models.ImageField(
        upload_to='deliveries/photos/',
        null=True,
        blank=True,
        verbose_name='Comprobante fotográfico',
    )
    delivered_at = models.DateTimeField(null=True, blank=True, verbose_name='Fecha y hora de entrega')
    is_delivered = models.BooleanField(default=False, verbose_name='Entregado')

    class Meta:
        ordering = ['stop_order']
        verbose_name = 'Parada de despacho'
        verbose_name_plural = 'Paradas de despacho'

    def __str__(self):
        return f'Parada #{self.stop_order} - {self.order.order_code}'
    
class DeliveryConfirmation(models.Model):
    order = models.OneToOneField(
        CustomOrder,
        on_delete=models.CASCADE,
        related_name='delivery_confirmation',
        verbose_name='Pedido',
    )
    recipient_name = models.CharField(max_length=150, verbose_name='Nombre de quien recibe')
    signature_image = models.ImageField(
        upload_to='logistics/signatures/',
        verbose_name='Firma digital',
    )
    delivery_notes = models.CharField(max_length=255, blank=True, verbose_name='Observaciones de entrega')
    delivered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name='Repartidor / Responsable',
    )
    delivered_at = models.DateTimeField(auto_now_add=True, verbose_name='Fecha de entrega')

    class Meta:
        ordering = ['-delivered_at']
        verbose_name = 'Confirmación de entrega'
        verbose_name_plural = 'Confirmaciones de entrega'

    def __str__(self):
        return f'Entrega {self.order.order_code} - Recibe: {self.recipient_name}'