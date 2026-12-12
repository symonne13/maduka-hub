from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from .forms import ProductForm, ShopForm
from .models import ProductCategory

def get_user_shop(request):
    """Return the logged-in user's shop, or None."""
    return getattr(request.user, 'shop', None)


def open_shop(request):
    if not request.user.is_authenticated:
        messages.info(request, 'Please log in to open your shop.')
        return redirect(f"{reverse('login')}?next={reverse('open_shop')}")

    if get_user_shop(request):
        return redirect('my_shop')

    messages.info(request, "You haven't created a shop yet. Let's create one now.")
    return redirect('create_shop')


@login_required
def dashboard(request):
    shop = get_user_shop(request)
    product_count = shop.products.count() if shop else 0
    order_count = shop.orders.count() if shop else 0
    pending_orders = shop.orders.filter(status='pending').count() if shop else 0
    return render(request, 'shops/dashboard.html', {
        'shop': shop,
        'product_count': product_count,
        'order_count': order_count,
        'pending_orders': pending_orders,
    })


@login_required
def my_shop(request):
    shop = get_user_shop(request)
    if not shop:
        messages.info(request, "You haven't created a shop yet. Let's create one now.")
        return redirect('create_shop')
    return render(request, 'shops/my_shop.html', {'shop': shop})


@login_required
def create_shop(request):
    if get_user_shop(request):
        return redirect('my_shop')

    form = ShopForm(request.POST or None, request.FILES or None)

    if request.method == 'POST' and form.is_valid():
        new_shop = form.save(commit=False)
        new_shop.owner = request.user
        new_shop.save()
        messages.success(request, 'Your shop was created and is waiting for approval.')
        return redirect('my_shop')

    return render(request, 'shops/create_shop.html', {'form': form, 'shop': None})


@login_required
def edit_shop(request):
    shop = get_user_shop(request)
    if not shop:
        messages.info(request, "You haven't created a shop yet. Let's create one now.")
        return redirect('create_shop')

    form = ShopForm(request.POST or None, request.FILES or None, instance=shop)

    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Your shop has been updated.')
        return redirect('my_shop')

    return render(request, 'shops/create_shop.html', {'form': form, 'shop': shop})



@login_required
def product_list(request):
    shop = get_user_shop(request)

    if not shop:
        messages.info(request, 'Create your shop first, then you can add products.')
        return redirect('create_shop')

    products = shop.products.select_related('category')

    categories = ProductCategory.objects.filter(
        shop=shop
    ).order_by('name')

    uncategorized_count = products.filter(
        category__isnull=True
    ).count()

    return render(request, 'shops/product_list.html', {
        'shop': shop,
        'products': products,
        'categories': categories,
        'uncategorized_count': uncategorized_count,
    })


@login_required
def add_product(request):
    shop = get_user_shop(request)
    if not shop:
        messages.info(request, 'Create your shop first, then you can add products.')
        return redirect('create_shop')

    form = ProductForm(request.POST or None, request.FILES or None, shop=shop)

    if request.method == 'POST' and form.is_valid():
        product = form.save(commit=False)
        product.shop = shop
        product.save()
        messages.success(request, f'"{product.name}" was added.')
        return redirect('product_list')

    return render(request, 'shops/add_product.html', {'form': form, 'product': None})


@login_required
def edit_product(request, pk):
    shop = get_user_shop(request)
    if not shop:
        return redirect('create_shop')

    product = get_object_or_404(shop.products, pk=pk)
    form = ProductForm(request.POST or None, request.FILES or None, instance=product, shop=shop)

    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, f'"{product.name}" was updated.')
        return redirect('product_list')

    return render(request, 'shops/add_product.html', {'form': form, 'product': product})


@login_required
@require_POST
def delete_product(request, pk):
    shop = get_user_shop(request)
    if not shop:
        return redirect('create_shop')

    product = get_object_or_404(shop.products, pk=pk)
    name = product.name
    product.delete()
    messages.success(request, f'"{name}" was deleted.')
    return redirect('product_list')