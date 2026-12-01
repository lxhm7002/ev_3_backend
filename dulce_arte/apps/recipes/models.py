from decimal import Decimal
from django.core.validators import MinValueValidator
from django.db import models
from apps.inventory.models import Ingredient


class ProductBase(models.Model):
    name = models.CharField(max_length=150, unique=True, verbose_name='Producto base')
    description = models.TextField(blank=True, verbose_name='Descripción')
    image = models.ImageField(
        upload_to='products/',
        null=True,
        blank=True,
        verbose_name='Fotografía referencial',
    )
    base_portions = models.PositiveIntegerField(
        default=15,
        validators=[MinValueValidator(1)],
        verbose_name='Porciones base de la receta',
    )
    base_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(0)],
        verbose_name='Precio base mano de obra ($)',
    )
    estimated_prep_hours = models.DecimalField(
        max_digits=5,
        decimal_places=1,
        default=4.0,
        verbose_name='Horas estimadas de elaboración',
    )
    is_active = models.BooleanField(default=True, verbose_name='Disponible en catálogo')

    class Meta:
        ordering = ['name']
        verbose_name = 'Producto base'
        verbose_name_plural = 'Productos base'

    def __str__(self):
        return f'{self.name} ({self.base_portions} porc.)'

    def calculate_bom_cost(self):
        total = Decimal('0.00')
        for item in self.bom_items.select_related('ingredient').all():
            total += item.quantity_required * item.ingredient.unit_cost
        return total.quantize(Decimal('0.01'))

    def estimated_base_total(self):
        return (self.base_price + self.calculate_bom_cost()).quantize(Decimal('0.01'))


class BOMItem(models.Model):
    product = models.ForeignKey(
        ProductBase,
        on_delete=models.CASCADE,
        related_name='bom_items',
        verbose_name='Producto base',
    )
    ingredient = models.ForeignKey(
        Ingredient,
        on_delete=models.PROTECT,
        related_name='used_in_recipes',
        verbose_name='Insumo requerido',
    )
    quantity_required = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
        verbose_name='Cantidad para receta base',
    )

    class Meta:
        verbose_name = 'Ítem de receta (BOM)'
        verbose_name_plural = 'Lista de Materiales (BOM)'
        constraints = [
            models.UniqueConstraint(fields=['product', 'ingredient'], name='unique_bom_product_ingredient')
        ]

    def __str__(self):
        return f'{self.product.name} -> {self.ingredient.name} ({self.quantity_required} {self.ingredient.unit})'