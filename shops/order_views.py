import json
import secrets
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import F
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from . import mpesa
from .cart import Cart
from .forms import CheckoutForm
from .models import Order, OrderItem, Payment, Product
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

                if (
                    not product.is_active
                    or not product.shop.is_approved
                    or product.shop_id != group['shop'].pk
                    or product.stock < quantity
                ):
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
    is_ajax = request.headers.get('x-requested-with') == 'XMLHttpRequest'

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
                if form.cleaned_data['payment_method'] == 'mpesa' and not mpesa.is_configured():
                    message = 'M-Pesa payments are not available right now. Please pay the seller directly.'
                    if is_ajax:
                        return JsonResponse({'ok': False, 'message': message}, status=503)
                    form.add_error('payment_method', message)
                    return render(request, 'shops/checkout.html', {
                        'groups': checkout_groups, 'form': form,
                        'grand_total': sum((g['total'] for g in checkout_groups), Decimal('0')),
                        'mpesa_available': False,
                    })
                try:
                    orders = place_orders(request.user, checkout_groups, form.cleaned_data)
                except StockError as error:
                    if is_ajax:
                        return JsonResponse({'ok': False, 'message': str(error)}, status=409)
                    messages.error(request, str(error))
                    return redirect('cart_detail')

                if form.cleaned_data['payment_method'] == 'mpesa':
                    return start_mpesa_payment(request, cart, orders, form.cleaned_data, is_ajax)

                cart.clear()
                if len(orders) == 1:
                    messages.success(request, 'Your order was placed. Pay the seller to complete it.')
                    return redirect('my_order_detail', pk=orders[0].pk)
                messages.success(request, f'{len(orders)} orders were placed, one for each shop.')
                return redirect('my_orders')

        if is_ajax:
            errors = ' '.join(e for errs in form.errors.values() for e in errs)
            return JsonResponse({'ok': False, 'message': errors or 'Please check your details.'}, status=400)

    grand_total = sum((g['total'] for g in checkout_groups), Decimal('0'))
    return render(request, 'shops/checkout.html', {
        'groups': checkout_groups,
        'form': form,
        'grand_total': grand_total,
        'mpesa_available': mpesa.is_configured(),
    })


def start_mpesa_payment(request, cart, orders, data, is_ajax):
    """Create the payment record, send the STK Push and answer the checkout request."""
    payment = Payment.objects.create(
        buyer=request.user,
        phone=data['payment_phone'],
        amount=sum((o.total for o in orders), Decimal('0')),
        callback_token=secrets.token_urlsafe(32),
    )
    Order.objects.filter(pk__in=[o.pk for o in orders]).update(
        payment=payment, payment_method=Order.MPESA,
    )
    callback_url = request.build_absolute_uri(reverse('mpesa_callback', args=[payment.callback_token]))

    try:
        merchant_id, checkout_id = mpesa.stk_push(payment.phone, payment.amount, callback_url)
    except mpesa.MpesaError as error:
        fail_payment(payment, str(error))
        if is_ajax:
            return JsonResponse({'ok': False, 'message': str(error)}, status=502)
        messages.error(request, str(error))
        return redirect('checkout')

    payment.merchant_request_id = merchant_id
    payment.checkout_request_id = checkout_id
    payment.save(update_fields=['merchant_request_id', 'checkout_request_id', 'updated_at'])
    cart.clear()

    if is_ajax:
        return JsonResponse({
            'ok': True,
            'message': 'STK Push sent. Check your phone and enter your M-Pesa PIN.',
            'status_url': reverse('payment_status', args=[payment.pk]),
        })
    messages.info(request, 'STK Push sent. Approve it on your phone; your orders will update once paid.')
    return redirect('my_orders')


def fail_payment(payment, description, result_code=None, extra=None):
    """Mark a payment failed and release the stock held by its unpaid orders."""
    with transaction.atomic():
        payment = Payment.objects.select_for_update().get(pk=payment.pk)
        if payment.status != Payment.PENDING:
            return
        payment.status = Payment.FAILED
        payment.result_desc = description[:300]
        payment.result_code = result_code
        for field, value in (extra or {}).items():
            setattr(payment, field, value)
        payment.save()
        for order in Order.objects.select_for_update().filter(payment=payment):
            if order.status == Order.PENDING and not order.is_paid:
                restore_stock(order)
                order.status = Order.CANCELLED
                order.save(update_fields=['status', 'updated_at'])


@csrf_exempt
@require_POST
def mpesa_callback(request, token):
    """Called by KCB. The unguessable token in the URL identifies the payment."""
    payment = Payment.objects.filter(callback_token=token).first()
    if not payment:
        return JsonResponse({'status': 404, 'message': 'Unknown payment'}, status=404)
    try:
        details = mpesa.parse_callback(json.loads(request.body))
    except (ValueError, AttributeError):
        return JsonResponse({'status': 400, 'message': 'Invalid payload'}, status=400)

    if details['result_code'] is None:
        return JsonResponse({'status': 400, 'message': 'Invalid payload'}, status=400)

    try:
        code = int(details['result_code'])
    except (TypeError, ValueError):
        return JsonResponse({'status': 400, 'message': 'Invalid payload'}, status=400)

    ids = {
        'merchant_request_id': details['merchant_request_id'] or payment.merchant_request_id,
        'checkout_request_id': details['checkout_request_id'] or payment.checkout_request_id,
    }

    if code != 0:
        fail_payment(payment, details['result_desc'] or 'Payment was not completed.', code, ids)
        return JsonResponse({'status': 200, 'message': 'Received'})

    with transaction.atomic():
        payment = Payment.objects.select_for_update().get(pk=payment.pk)
        if payment.status == Payment.PAID:
            return JsonResponse({'status': 200, 'message': 'Already processed'})
        payment.status = Payment.PAID
        payment.result_code = code
        payment.result_desc = (details['result_desc'] or '')[:300]
        payment.receipt_number = details['receipt_number']
        payment.transaction_date = details['transaction_date']
        payment.amount_paid = details['amount']
        payment.paid_at = timezone.now()
        for field, value in ids.items():
            setattr(payment, field, value)
        payment.save()
        payment.orders.update(is_paid=True)
    return JsonResponse({'status': 200, 'message': 'Payment recorded'})


@login_required
def payment_status(request, pk):
    payment = get_object_or_404(Payment, pk=pk, buyer=request.user)
    orders = list(payment.orders.all())
    redirect_url = (
        reverse('my_order_detail', args=[orders[0].pk]) if len(orders) == 1 else reverse('my_orders')
    )
    messages_by_status = {
        Payment.PENDING: 'Waiting for you to approve the payment on your phone...',
        Payment.PAID: 'Payment received. Thank you!',
        Payment.FAILED: payment.result_desc or 'The payment was not completed.',
    }
    return JsonResponse({
        'status': payment.status,
        'message': messages_by_status[payment.status],
        'receipt': payment.receipt_number,
        'redirect_url': redirect_url,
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
    with transaction.atomic():
        order = get_object_or_404(
            Order.objects.select_for_update(),
            pk=pk,
            buyer=request.user,
        )
        if not order.buyer_can_cancel:
            messages.error(request, 'This order can no longer be cancelled here. Please contact the seller.')
            return redirect('my_order_detail', pk=order.pk)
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

    if request.method == 'POST':
        with transaction.atomic():
            order = get_object_or_404(shop.orders.select_for_update(), pk=pk)
            action = request.POST.get('action')

            if action == 'status':
                new_status = request.POST.get('status')
                allowed = [s for s, _ in order.next_statuses]
                if new_status in allowed:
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

    order = get_object_or_404(shop.orders, pk=pk)
    return render(request, 'shops/seller_order_detail.html', {'order': order})