from django.contrib import admin
from django.utils.html import format_html
from .models import Ingredient, StockMovement


@admin.register(Ingredient)
class IngredientAdmin(admin.ModelAdmin):
    list_display = ('name', 'current_stock', 'min_stock', 'unit', 'unit_cost', 'expiration_date', 'stock_badge', 'is_active')
    list_filter = ('unit', 'is_active', 'expiration_date')
    search_fields = ('name',)
    list_editable = ('min_stock', 'unit_cost', 'is_active')

    @admin.display(description='Estado')
    def stock_badge(self, obj):
        if obj.is_expired:
            return format_html('<span style="background:#b91c1c;color:#fff;padding:3px 8px;border-radius:12px;font-weight:600;">Vencido</span>')
        if obj.is_low_stock:
            return format_html('<span style="background:#d97706;color:#fff;padding:3px 8px;border-radius:12px;font-weight:600;">Stock Bajo</span>')
        return format_html('<span style="background:#15803d;color:#fff;padding:3px 8px;border-radius:12px;font-weight:600;">Óptimo</span>')


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = ('created_at', 'movement_type', 'ingredient', 'quantity', 'reference_code', 'created_by')
    list_filter = ('movement_type', 'created_at')
    search_fields = ('ingredient__name', 'reference_code', 'notes')
    readonly_fields = ('created_at',)