from django.contrib import admin
from django.utils import timezone
from django.utils.html import format_html
from .models import CartItem, Customer, CustomOrder, OrderExtraIngredient, OrderStatusLog


class OrderExtraIngredientInline(admin.TabularInline):
    model = OrderExtraIngredient
    extra = 1
    autocomplete_fields = ('ingredient',)


class OrderStatusLogInline(admin.TabularInline):
    model = OrderStatusLog
    extra = 0
    readonly_fields = ('previous_status', 'new_status', 'changed_by', 'notes', 'changed_at')
    can_delete = False


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ('full_name', 'phone', 'email', 'user', 'created_at')
    search_fields = ('full_name', 'phone', 'email', 'user__username')


@admin.register(CustomOrder)
class CustomOrderAdmin(admin.ModelAdmin):
    list_display = (
        'order_code',
        'customer',
        'product_base',
        'portions',
        'delivery_datetime',
        'status_badge',
        'payment_badge',
        'payment_method',
        'total_price',
        'amount_paid',
        'paid_at',
        'bom_deducted',
    )
    list_filter = ('payment_status', 'payment_method', 'status', 'bom_deducted', 'delivery_datetime')
    search_fields = ('order_code', 'customer__full_name', 'design_notes')
    readonly_fields = ('order_code', 'created_at', 'updated_at')
    inlines = [OrderExtraIngredientInline, OrderStatusLogInline]
    actions = ['mark_selected_as_paid']

    @admin.display(description='Estado Kanban')
    def status_badge(self, obj):
        colors = {
            'RECIBIDO': '#6b7280',
            'EN_PREPARACION': '#2563eb',
            'HORNEADO_DECORADO': '#d97706',
            'CONTROL_CALIDAD': '#7c3aed',
            'LISTO': '#15803d',
            'ENTREGADO': '#0f766e',
            'CANCELADO': '#b91c1c',
        }
        color = colors.get(obj.status, '#374151')
        return format_html(
            '<span style="background:{};color:#fff;padding:3px 9px;border-radius:12px;font-weight:600;">{}</span>',
            color,
            obj.get_status_display(),
        )

    @admin.display(description='Pago')
    def payment_badge(self, obj):
        colors = {
            'PENDIENTE': '#b91c1c',
            'ABONADO': '#d97706',
            'PAGADO': '#15803d',
            'REEMBOLSADO': '#6b7280',
        }
        color = colors.get(obj.payment_status, '#374151')
        return format_html(
            '<span style="background:{};color:#fff;padding:3px 9px;border-radius:12px;font-weight:600;">{}</span>',
            color,
            obj.get_payment_status_display(),
        )

    @admin.action(description='Marcar pedidos seleccionados como PAGADOS (100%)')
    def mark_selected_as_paid(self, request, queryset):
        updated = 0
        for order in queryset.exclude(status=CustomOrder.Status.CANCELADO):
            order.payment_status = CustomOrder.PaymentStatus.PAGADO
            order.amount_paid = order.total_price
            order.paid_at = timezone.now()
            order.save(update_fields=['payment_status', 'amount_paid', 'paid_at', 'updated_at'])
            OrderStatusLog.objects.create(
                order=order,
                previous_status=order.status,
                new_status=order.status,
                changed_by=request.user,
                notes='Pago total confirmado desde Django Admin.',
            )
            updated += 1
        self.message_user(request, f'{updated} pedido(s) marcados como PAGADOS.')


@admin.register(OrderStatusLog)
class OrderStatusLogAdmin(admin.ModelAdmin):
    list_display = ('changed_at', 'order', 'previous_status', 'new_status', 'changed_by', 'notes')
    list_filter = ('new_status', 'changed_at')
    search_fields = ('order__order_code', 'notes')
    readonly_fields = ('changed_at',)


@admin.register(CartItem)
class CartItemAdmin(admin.ModelAdmin):
    list_display = ('user', 'product_base', 'portions', 'quantity', 'created_at')
    search_fields = ('user__username', 'product_base__name')