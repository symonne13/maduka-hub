from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from django.contrib.auth.decorators import login_required

from .cart import Cart
from .models import Product


def _back(request, fallback):
    """Go back to the page the visitor came from, but only if it is on our site."""
    next_url = request.POST.get('next', '')
    if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
        return redirect(next_url)
    return redirect(fallback)


def _quantity(request, default=1):
    try:
        return int(request.POST.get('quantity', default))
    except (TypeError, ValueError):
        return default



def cart_detail(request):
    cart = Cart(request)
    return render(request, 'shops/cart.html', {
        'groups': cart.groups(),
        'grand_total': cart.total(),
    })

@require_POST
def cart_add(request, product_id):
    product = get_object_or_404(Product, pk=product_id, is_active=True, shop__is_approved=True)
    fallback = product.shop.get_absolute_url()

    if request.user.is_authenticated and product.shop.owner_id == request.user.id:
        messages.error(request, "You can't buy from your own shop.")
        return _back(request, fallback)

    if product.stock <= 0:
        messages.error(request, f'"{product.name}" is out of stock.')
        return _back(request, fallback)

    quantity = max(1, _quantity(request))
    cart = Cart(request)
    new_qty = cart.add(product, quantity)
    if new_qty < quantity:
        messages.warning(
            request,
            f'Only {new_qty} of "{product.name}" could be added because of available stock.',
        )
    else:
        messages.success(request, f'"{product.name}" is in your cart ({new_qty}).')
    return _back(request, fallback)


@require_POST
def cart_update(request, product_id):
    product = get_object_or_404(Product, pk=product_id)
    quantity = max(0, _quantity(request))
    if quantity > product.stock:
        quantity = product.stock
        messages.warning(request, f'Only {product.stock} of "{product.name}" are available.')
    Cart(request).set(product, quantity)
    return redirect('cart_detail')


@require_POST
def cart_remove(request, product_id):
    product = get_object_or_404(Product, pk=product_id)
    Cart(request).remove(product)
    messages.success(request, f'"{product.name}" was removed.')
    return redirect('cart_detail')