from rest_framework import permissions, serializers, viewsets
from apps.inventory.models import Ingredient
from apps.orders.models import CustomOrder
from apps.recipes.models import ProductBase


class ProductBaseSerializer(serializers.ModelSerializer):
    estimated_total = serializers.SerializerMethodField()

    class Meta:
        model = ProductBase
        fields = [
            'id',
            'name',
            'description',
            'base_portions',
            'base_price',
            'estimated_prep_hours',
            'estimated_total',
            'is_active',
        ]

    def get_estimated_total(self, obj):
        return obj.estimated_base_total()


class IngredientSerializer(serializers.ModelSerializer):
    is_low_stock = serializers.BooleanField(read_only=True)

    class Meta:
        model = Ingredient
        fields = [
            'id',
            'name',
            'unit',
            'current_stock',
            'min_stock',
            'unit_cost',
            'expiration_date',
            'is_low_stock',
        ]


class CustomOrderSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source='customer.full_name', read_only=True)
    product_name = serializers.CharField(source='product_base.name', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    payment_status_display = serializers.CharField(source='get_payment_status_display', read_only=True)

    class Meta:
        model = CustomOrder
        fields = [
            'id',
            'order_code',
            'customer_name',
            'product_name',
            'portions',
            'delivery_datetime',
            'delivery_address',
            'status',
            'status_display',
            'payment_status',
            'payment_status_display',
            'payment_method',
            'total_price',
            'amount_paid',
            'bom_deducted',
            'created_at',
        ]


class IsStaffTeam(permissions.BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_staff_team)


class ProductAPIViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = ProductBase.objects.filter(is_active=True).order_by('name')
    serializer_class = ProductBaseSerializer
    permission_classes = [permissions.AllowAny]


class IngredientAPIViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Ingredient.objects.all().order_by('name')
    serializer_class = IngredientSerializer
    permission_classes = [IsStaffTeam]


class OrderAPIViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = CustomOrder.objects.select_related('customer', 'product_base').order_by('-created_at')
    serializer_class = CustomOrderSerializer
    permission_classes = [IsStaffTeam]