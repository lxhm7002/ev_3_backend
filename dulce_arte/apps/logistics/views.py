import base64
import uuid
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from apps.logistics.models import DeliveryConfirmation
from apps.orders.models import CustomOrder
from apps.orders.services import change_order_status


def _require_admin_portal(request):
    return (
        request.user.is_authenticated
        and request.user.is_staff_team
        and request.session.get('active_portal') == 'admin'
    )


@login_required
def dispatch_view(request):
    if not _require_admin_portal(request):
        messages.error(request, 'Acceso exclusivo para administradores y despacho.')
        return redirect('admin_login')

    if request.method == 'POST':
        order = get_object_or_404(CustomOrder, pk=request.POST.get('order_id'))
        recipient_name = request.POST.get('recipient_name', '').strip()
        delivery_notes = request.POST.get('delivery_notes', '').strip()
        signature_data = request.POST.get('signature_data', '').strip()

        if not recipient_name:
            messages.error(request, 'Debes indicar el nombre de la persona que recibe el pedido.')
            return redirect('dispatch_board')

        if not signature_data.startswith('data:image/png;base64,'):
            messages.error(request, 'Falta la firma digital en el recuadro antes de confirmar la entrega.')
            return redirect('dispatch_board')

        try:
            _, b64_str = signature_data.split(';base64,')
            image_bytes = base64.b64decode(b64_str)
            file_name = f'firma_{order.order_code}_{uuid.uuid4().hex[:6]}.png'

            with transaction.atomic():
                DeliveryConfirmation.objects.update_or_create(
                    order=order,
                    defaults={
                        'recipient_name': recipient_name,
                        'signature_image': ContentFile(image_bytes, name=file_name),
                        'delivery_notes': delivery_notes,
                        'delivered_by': request.user,
                    },
                )
                change_order_status(
                    order=order,
                    new_status=CustomOrder.Status.ENTREGADO,
                    user=request.user,
                    notes=f'Entregado con firma digital. Recibió: {recipient_name}.',
                )

            messages.success(request, f'¡Entrega confirmada con firma digital para {order.order_code}!')
        except (ValueError, ValidationError) as exc:
            msg = exc.messages[0] if isinstance(exc, ValidationError) else str(exc)
            messages.error(request, f'No se pudo confirmar la entrega: {msg}')

        return redirect('dispatch_board')

    ready_orders = (
        CustomOrder.objects.filter(status=CustomOrder.Status.LISTO)
        .select_related('customer', 'product_base')
        .order_by('delivery_datetime')
    )
    delivered_orders = (
        CustomOrder.objects.filter(status=CustomOrder.Status.ENTREGADO)
        .select_related('customer', 'product_base', 'delivery_confirmation')
        .order_by('-updated_at')[:12]
    )

    return render(
        request,
        'logistics/dispatch.html',
        {
            'ready_orders': ready_orders,
            'delivered_orders': delivered_orders,
            'is_admin_portal': True,
        },
    )