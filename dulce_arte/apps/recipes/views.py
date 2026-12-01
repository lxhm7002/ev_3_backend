from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError
from django.db.models import ProtectedError
from django.shortcuts import get_object_or_404, redirect, render
from apps.inventory.models import Ingredient
from apps.recipes.forms import BOMItemForm, ProductBaseForm
from apps.recipes.models import BOMItem, ProductBase


@login_required
def catalog_view(request):
    portal = request.session.get('active_portal')
    if portal not in ('client', 'admin'):
        return redirect('login')

    is_admin_portal = portal == 'admin' and request.user.is_staff_team

    if is_admin_portal:
        products = ProductBase.objects.prefetch_related('bom_items__ingredient').all()
    else:
        products = ProductBase.objects.filter(is_active=True).prefetch_related('bom_items__ingredient')

    return render(
        request,
        'catalog.html',
        {
            'products': products,
            'is_admin_portal': is_admin_portal,
        },
    )


@login_required
def admin_products_view(request):
    if not (request.user.is_staff_team and request.session.get('active_portal') == 'admin'):
        messages.error(request, 'Ingresa por el Acceso Administrativo para gestionar productos.')
        return redirect('admin_login')

    product_form = ProductBaseForm()
    bom_form = BOMItemForm()

    if request.method == 'POST':
        action = request.POST.get('action')

        if action == 'create_product':
            product_form = ProductBaseForm(request.POST, request.FILES)
            if product_form.is_valid():
                product = product_form.save()
                messages.success(request, f'Producto "{product.name}" agregado al catálogo.')
                return redirect('admin_products')
            messages.error(request, 'Revisa los datos del producto antes de guardar.')

        elif action == 'add_bom':
            product = get_object_or_404(ProductBase, pk=request.POST.get('product_id'))
            bom_form = BOMItemForm(request.POST)
            if bom_form.is_valid():
                item = bom_form.save(commit=False)
                item.product = product
                try:
                    item.save()
                    messages.success(request, f'Insumo agregado a la receta de {product.name}.')
                except IntegrityError:
                    messages.warning(request, 'Ese insumo ya existe en la receta de este producto.')
                return redirect('admin_products')

        elif action == 'delete_bom':
            bom_item = get_object_or_404(BOMItem, pk=request.POST.get('bom_id'))
            ing_name = bom_item.ingredient.name
            bom_item.delete()
            messages.info(request, f'Insumo "{ing_name}" quitado de la receta.')
            return redirect('admin_products')

        elif action == 'toggle_active':
            product = get_object_or_404(ProductBase, pk=request.POST.get('product_id'))
            product.is_active = not product.is_active
            product.save(update_fields=['is_active'])
            estado = 'visible' if product.is_active else 'oculto'
            messages.info(request, f'"{product.name}" ahora está {estado} en el catálogo.')
            return redirect('admin_products')

        elif action == 'delete_product':
            product = get_object_or_404(ProductBase, pk=request.POST.get('product_id'))
            try:
                name = product.name
                product.delete()
                messages.success(request, f'Producto "{name}" eliminado.')
            except ProtectedError:
                product.is_active = False
                product.save(update_fields=['is_active'])
                messages.warning(
                    request,
                    f'"{product.name}" tiene pedidos asociados; se ocultó del catálogo en vez de borrarse.',
                )
            return redirect('admin_products')

    products = ProductBase.objects.prefetch_related('bom_items__ingredient').all()
    ingredients_count = Ingredient.objects.count()
    return render(
        request,
        'admin_products.html',
        {
            'products': products,
            'product_form': product_form,
            'bom_form': bom_form,
            'ingredients_count': ingredients_count,
            'is_admin_portal': True,
        },
    )


@login_required
def admin_edit_product_view(request, product_id):
    if not (request.user.is_staff_team and request.session.get('active_portal') == 'admin'):
        messages.error(request, 'Acceso exclusivo para administradores.')
        return redirect('admin_login')

    product = get_object_or_404(ProductBase, pk=product_id)

    if request.method == 'POST':
        form = ProductBaseForm(request.POST, request.FILES, instance=product)
        if form.is_valid():
            form.save()
            messages.success(request, f'Cambios guardados en "{product.name}".')
            return redirect('admin_products')
        messages.error(request, 'Revisa los campos antes de guardar los cambios.')
    else:
        form = ProductBaseForm(instance=product)

    return render(
        request,
        'admin_product_edit.html',
        {
            'product': product,
            'form': form,
            'is_admin_portal': True,
        },
    )