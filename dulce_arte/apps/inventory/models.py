from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


class Ingredient(models.Model):
    class Unit(models.TextChoices):
        GRAMO = 'g', 'Gramos (g)'
        MILILITRO = 'ml', 'Mililitros (ml)'
        UNIDAD = 'unidad', 'Unidades'

    name = models.CharField(max_length=120, unique=True, verbose_name='Insumo')
    unit = models.CharField(max_length=15, choices=Unit.choices, default=Unit.GRAMO, verbose_name='Unidad')
    current_stock = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
        verbose_name='Stock actual',
    )
    min_stock = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
        verbose_name='Stock mínimo (alerta)',
    )
    unit_cost = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
        verbose_name='Costo por unidad ($)',
    )
    expiration_date = models.DateField(null=True, blank=True, verbose_name='Fecha de vencimiento')
    is_active = models.BooleanField(default=True, verbose_name='Activo')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Última actualización')

    class Meta:
        ordering = ['name']
        verbose_name = 'Insumo'
        verbose_name_plural = 'Insumos'

    def __str__(self):
        return f'{self.name} ({self.current_stock} {self.unit})'

    @property
    def is_low_stock(self):
        return self.current_stock <= self.min_stock

    @property
    def is_expired(self):
        return bool(self.expiration_date and self.expiration_date < timezone.localdate())


class StockMovement(models.Model):
    class MovementType(models.TextChoices):
        ENTRADA = 'ENTRADA', 'Entrada / Compra'
        SALIDA_BOM = 'SALIDA_BOM', 'Descuento automático BOM'
        MERMA = 'MERMA', 'Merma / Vencimiento'
        AJUSTE = 'AJUSTE', 'Ajuste manual'

    ingredient = models.ForeignKey(
        Ingredient,
        on_delete=models.PROTECT,
        related_name='movements',
        verbose_name='Insumo',
    )
    movement_type = models.CharField(max_length=20, choices=MovementType.choices, verbose_name='Tipo de movimiento')
    quantity = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='Cantidad (+/-)')
    reference_code = models.CharField(max_length=50, blank=True, verbose_name='Referencia (Pedido / Factura)')
    notes = models.TextField(blank=True, verbose_name='Observaciones')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name='Registrado por',
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Fecha y hora')

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Movimiento de stock'
        verbose_name_plural = 'Movimientos de stock'

    def __str__(self):
        return f'{self.get_movement_type_display()} | {self.ingredient.name} ({self.quantity})'