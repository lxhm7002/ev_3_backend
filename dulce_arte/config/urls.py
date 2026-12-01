from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.shortcuts import redirect
from django.urls import include, path, re_path
from rest_framework.routers import DefaultRouter
from apps.accounts.views import admin_login_view, client_login_view, logout_view, register_view
from apps.inventory.views import inventory_view
from apps.logistics.views import dispatch_view
from apps.orders.api import IngredientAPIViewSet, OrderAPIViewSet, ProductAPIViewSet
from apps.orders.views import (
    admin_orders_view,
    cancel_order_view,
    cart_view,
    customize_product_view,
    kanban_view,
    my_orders_view,
    pay_order_view,
)
from apps.recipes.views import admin_edit_product_view, admin_products_view, catalog_view

api_router = DefaultRouter()
api_router.register(r'productos', ProductAPIViewSet, basename='api-productos')
api_router.register(r'inventario', IngredientAPIViewSet, basename='api-inventario')
api_router.register(r'pedidos', OrderAPIViewSet, basename='api-pedidos')


def redirect_not_found(request, *args, **kwargs):
    portal = request.session.get('active_portal')
    if request.user.is_authenticated:
        if portal == 'admin' and request.user.is_staff_team:
            return redirect('kanban_board')
        if portal == 'client' and request.user.is_client_role:
            return redirect('catalog')
    return redirect('login')


urlpatterns = [
    path('', redirect_not_found, name='home'),
    # Autenticación separada
    path('login/', client_login_view, name='login'),
    path('registro/', register_view, name='register'),
    path('acceso-admin/', admin_login_view, name='admin_login'),
    path('logout/', logout_view, name='logout'),
    # Catálogo y Gestión Interna
    path('catalogo/', catalog_view, name='catalog'),
    path('gestion/productos/', admin_products_view, name='admin_products'),
    path('gestion/productos/<int:product_id>/editar/', admin_edit_product_view, name='admin_edit_product'),
    path('gestion/pedidos/', admin_orders_view, name='admin_orders'),
    path('gestion/kanban/', kanban_view, name='kanban_board'),
    path('gestion/bodega/', inventory_view, name='inventory_bodega'),
    path('gestion/despacho/', dispatch_view, name='dispatch_board'),
    # Carrito y Pedidos del Cliente
    path('pedidos/personalizar/<int:product_id>/', customize_product_view, name='customize_product'),
    path('pedidos/carrito/', cart_view, name='cart'),
    path('pedidos/mis-pedidos/', my_orders_view, name='my_orders'),
    path('pedidos/<int:order_id>/pagar/', pay_order_view, name='pay_order'),
    path('pedidos/<int:order_id>/cancelar/', cancel_order_view, name='cancel_order'),
    # API REST (DRF)
    path('api/', include(api_router.urls)),
    # Panel Django Admin
    path('admin/', admin.site.urls),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

urlpatterns += [
    re_path(r'^(?!media/|static/).*$', redirect_not_found),
]