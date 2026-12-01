from django.contrib import admin
from .models import BOMItem, ProductBase


class BOMItemInline(admin.TabularInline):
    model = BOMItem
    extra = 2
    autocomplete_fields = ('ingredient',)


@admin.register(ProductBase)
class ProductBaseAdmin(admin.ModelAdmin):
    list_display = ('name', 'base_portions', 'base_price', 'bom_cost_display', 'estimated_prep_hours', 'is_active')
    list_filter = ('is_active',)
    search_fields = ('name', 'description')
    inlines = [BOMItemInline]

    @admin.display(description='Costo insumos (BOM)')
    def bom_cost_display(self, obj):
        return f'${obj.calculate_bom_cost():,.0f}'