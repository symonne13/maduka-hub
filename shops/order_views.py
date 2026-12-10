from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import F
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .cart import Cart
from .forms import CheckoutForm
from .models import Order, OrderItem, Product
from .views import get_user_shop


class StockError(Exception):
    pass


def restore_stock(order):
    """Put the items of a cancelled order back into stock."""
    for item in order.items.all():
        if item.product_id:
            Product.objects.filter(pk=item.product_id).update(stock=F('stock') + item.quantity)


def place_orders(user, checkout_groups, data):
    """Create one order per shop and reduce stock. All or nothing."""
    created = []
    with transaction.atomic():
        for group in checkout_groups:
            is_delivery = group['chosen'] == Order.DELIVERY
            order = Order.objects.create(
                shop=group['shop'],
                buyer=user,
                fulfilment=group['chosen'],
                buyer_name=user.full_name,
                buyer_phone=data['phone'],
                delivery_address=data['address'].strip() if is_delivery else '',
                note=data['note'],
            )

            total = Decimal('0')
            for item in group['items']:
                product = Product.objects.select_for_update().get(pk=item['product'].pk)
                quantity = item['quantity']

                if not product.is_active or product.stock < quantity:
                    raise StockError(f'Sorry, "{product.name}" no longer has enough stock.')

                product.stock -= quantity
                product.save(update_fields=['stock', 'updated_at'])

                OrderItem.objects.create(
                    order=order,
                    product=product,
                    product_name=product.name,
                    unit_price=product.price,
                    quantity=quantity,
                )
                total += product.price * quantity

            order.total = total
            order.save(update_fields=['total', 'updated_at'])
            created.append(order)
    return created


# ---------- Buyer ----------

@login_required
def checkout(request):
    cart = Cart(request)
    checkout_groups = []

    for group in cart.groups():
        shop = group['shop']
        if shop.owner_id == request.user.id:
            continue

        items = [i for i in group['items'] if i['available']]
        if not items:
            continue

        options = []
        if shop.offers_pickup or not shop.offers_delivery:
            options.append((Order.PICKUP, 'Pickup from the shop'))
        if shop.offers_delivery:
            options.append((Order.DELIVERY, 'Delivery'))

        checkout_groups.append({
            'shop': shop,
            'items': items,
            'total': sum((i['subtotal'] for i in items), Decimal('0')),
            'options': options,
            'chosen': options[0][0],
        })

    if not checkout_groups:
        messages.info(request, 'Your cart has nothing to check out.')
        return redirect('cart_detail')

    form = CheckoutForm(request.POST or None, initial={'phone': request.user.phone})

    if request.method == 'POST':
        for group in checkout_groups:
            choice = request.POST.get(f'fulfilment_{group["shop"].pk}')
            if choice in [o[0] for o in group['options']]:
                group['chosen'] = choice

        if form.is_valid():
            wants_delivery = any(g['chosen'] == Order.DELIVERY for g in checkout_groups)

            if wants_delivery and not form.cleaned_data['address'].strip():
                form.add_error('address', 'Please enter a delivery address or landmark.')
            else:
                try:
                    orders = place_orders(request.user, checkout_groups, form.cleaned_data)
                except StockError as error:
                    messages.error(request, str(error))
                    return redirect('cart_detail')

                cart.clear()
                if len(orders) == 1:
                    messages.success(request, 'Your order was placed. Pay the seller to complete it.')
                    return redirect('my_order_detail', pk=orders[0].pk)
                messages.success(request, f'{len(orders)} orders were placed, one for each shop.')
                return redirect('my_orders')

    grand_total = sum((g['total'] for g in checkout_groups), Decimal('0'))
    return render(request, 'shops/checkout.html', {
        'groups': checkout_groups,
        'form': form,
        'grand_total': grand_total,
    })


@login_required
def my_orders(request):
    orders = (
        Order.objects.filter(buyer=request.user)
        .select_related('shop')
        .prefetch_related('items')
    )
    return render(request, 'shops/my_orders.html', {'orders': orders})


@login_required
def my_order_detail(request, pk):
    order = get_object_or_404(Order.objects.select_related('shop'), pk=pk, buyer=request.user)
    return render(request, 'shops/my_order_detail.html', {'order': order})


@login_required
@require_POST
def cancel_order(request, pk):
    order = get_object_or_404(Order, pk=pk, buyer=request.user)

    if not order.buyer_can_cancel:
        messages.error(request, 'This order can no longer be cancelled here. Please contact the seller.')
        return redirect('my_order_detail', pk=order.pk)

    with transaction.atomic():
        restore_stock(order)
        order.status = Order.CANCELLED
        order.save(update_fields=['status', 'updated_at'])

    messages.success(request, 'Your order was cancelled.')
    return redirect('my_order_detail', pk=order.pk)


# ---------- Seller ----------

@login_required
def seller_orders(request):
    shop = get_user_shop(request)
    if not shop:
        messages.info(request, 'Create your shop first.')
        return redirect('create_shop')

    orders = shop.orders.select_related('buyer').prefetch_related('items')
    status = request.GET.get('status', '')
    if status in dict(Order.STATUS_CHOICES):
        orders = orders.filter(status=status)

    return render(request, 'shops/seller_orders.html', {
        'orders': orders,
        'status': status,
        'status_choices': Order.STATUS_CHOICES,
    })


@login_required
def seller_order_detail(request, pk):
    shop = get_user_shop(request)
    if not shop:
        return redirect('create_shop')

    order = get_object_or_404(shop.orders, pk=pk)

    if request.method == 'POST':
        action = request.POST.get('action')

        if action == 'status':
            new_status = request.POST.get('status')
            allowed = [s for s, _ in order.next_statuses]
            if new_status in allowed:
                with transaction.atomic():
                    if new_status == Order.CANCELLED:
                        restore_stock(order)
                    order.status = new_status
                    order.save(update_fields=['status', 'updated_at'])
                messages.success(request, f'Order #{order.pk} is now {order.get_status_display().lower()}.')
            else:
                messages.error(request, 'That status change is not allowed.')

        elif action == 'toggle_paid':
            order.is_paid = not order.is_paid
            order.save(update_fields=['is_paid', 'updated_at'])
            messages.success(request, 'Payment marked as ' + ('paid.' if order.is_paid else 'unpaid.'))

        return redirect('seller_order_detail', pk=order.pk)

    return render(request, 'shops/seller_order_detail.html', {'order': order})