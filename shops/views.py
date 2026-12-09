from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from .forms import ShopForm


def open_shop(request):
    if not request.user.is_authenticated:
        return redirect('signup')
    if hasattr(request.user, 'shop'):
        return redirect('dashboard')
    return redirect('create_shop')


@login_required
def dashboard(request):
    shop = getattr(request.user, 'shop', None)
    product_count = shop.products.count() if shop else 0
    return render(request, 'shops/dashboard.html', {
        'shop': shop,
        'product_count': product_count,
    })


@login_required
def create_shop(request):
    shop = getattr(request.user, 'shop', None)
    form = ShopForm(request.POST or None, instance=shop)

    if request.method == 'POST' and form.is_valid():
        new_shop = form.save(commit=False)
        new_shop.owner = request.user
        new_shop.save()
        if shop:
            messages.success(request, 'Your shop has been updated.')
        else:
            messages.success(request, 'Your shop was created and is waiting for approval.')
        return redirect('dashboard')

    return render(request, 'shops/create_shop.html', {'form': form, 'shop': shop})


@login_required
def product_list(request):
    return render(request, 'shops/product_list.html')


@login_required
def add_product(request):
    return render(request, 'shops/add_product.html')