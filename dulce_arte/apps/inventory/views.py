from decimal import Decimal, InvalidOperation
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from apps.inventory.models import Ingredient, StockMovement


def _require_admin_portal(request):
    return (
        request.user.is_authenticated
        and request.user.is_staff_team
        and request.session.get('active_portal') == 'admin'
    )


@login_required
def inventory_view(request):
    if not _require_admin_portal(request):
        messages.error(request, 'Acceso exclusivo para administradores y equipo.')
        return redirect('admin_login')

    if request.method == 'POST':
        action = request.POST.get('action')

        if action == 'restock':
            ingredient = get_object_or_404(Ingredient, pk=request.POST.get('ingredient_id'))
            raw_qty = request.POST.get('quantity', '0').replace(',', '.').strip()
            notes = request.POST.get('notes', '').strip()

            try:
                qty = Decimal(raw_qty)
                if qty <= 0:
                    raise InvalidOperation
            except InvalidOperation:
                messages.error(request, 'Ingresa una cantidad mayor a 0 para reponer stock.')
                return redirect('inventory_bodega')

            entry_type = getattr(StockMovement.MovementType, 'ENTRADA', 'ENTRADA')
            with transaction.atomic():
                ingredient.current_stock = (ingredient.current_stock + qty).quantize(Decimal('0.01'))
                ingredient.save(update_fields=['current_stock', 'updated_at'])

                StockMovement.objects.create(
                    ingredient=ingredient,
                    movement_type=entry_type,
                    quantity=qty,
                    reference_code='REPOSICION',
                    notes=notes or f'Reposición manual de {qty} {ingredient.unit}',
                    created_by=request.user,
                )

            messages.success(request, f'Se agregaron {qty} {ingredient.unit} a {ingredient.name}.')
            return redirect('inventory_bodega')

    ingredients = list(Ingredient.objects.all().order_by('name'))
    low_stock_items = [ing for ing in ingredients if ing.is_low_stock]
    recent_movements = StockMovement.objects.select_related('ingredient', 'created_by').order_by('-created_at')[:15]

    return render(
        request,
        'inventory/bodega.html',
        {
            'ingredients': ingredients,
            'low_stock_count': len(low_stock_items),
            'recent_movements': recent_movements,
            'is_admin_portal': True,
        },
    )