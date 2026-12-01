from django.db.models import Sum
from apps.orders.models import CartItem


def cart_badge_context(request):
    if (
        request.user.is_authenticated
        and request.session.get('active_portal') == 'client'
    ):
        total_qty = CartItem.objects.filter(user=request.user).aggregate(total=Sum('quantity'))['total'] or 0
        return {'cart_count': total_qty}
    return {'cart_count': 0} 