from django.contrib import admin
from django.utils.html import format_html
from .models import DeliveryRoute, DeliveryStop


class DeliveryStopInline(admin.TabularInline):
    model = DeliveryStop
    extra = 1


@admin.register(DeliveryRoute)
class DeliveryRouteAdmin(admin.ModelAdmin):
    list_display = ('name', 'delivery_date', 'driver', 'status', 'stops_count')
    list_filter = ('status', 'delivery_date', 'driver')
    search_fields = ('name', 'driver__username')
    inlines = [DeliveryStopInline]

    @admin.display(description='Paradas')
    def stops_count(self, obj):
        return obj.stops.count()


@admin.register(DeliveryStop)
class DeliveryStopAdmin(admin.ModelAdmin):
    list_display = ('route', 'stop_order', 'order', 'delivery_address', 'receiver_name', 'proof_status', 'is_delivered')
    list_filter = ('is_delivered', 'route__delivery_date')
    search_fields = ('order__order_code', 'delivery_address', 'receiver_name')

    @admin.display(description='Comprobante')
    def proof_status(self, obj):
        has_sig = bool(obj.signature_image)
        has_photo = bool(obj.photo_proof)
        if has_sig and has_photo:
            return format_html('<span style="color:#15803d;font-weight:600;">Firma + Foto</span>')
        if has_sig:
            return format_html('<span style="color:#2563eb;font-weight:600;">Solo Firma</span>')
        if has_photo:
            return format_html('<span style="color:#d97706;font-weight:600;">Solo Foto</span>')
        return format_html('<span style="color:#9ca3af;">Pendiente</span>')