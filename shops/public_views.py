
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404, render

from .models import Category, Shop


def shop_list(request):
    shops = Shop.objects.filter(
        is_approved=True
    ).select_related('category')

    categories = Category.objects.all()

    q = request.GET.get('q', '').strip()
    selected = request.GET.get('category', '').strip()

    if q:
        shops = shops.filter(
            Q(name__icontains=q)
            | Q(description__icontains=q)
            | Q(area__icontains=q)
        )

    if selected:
        shops = shops.filter(category__slug=selected)

    return render(request, 'shops/shop_list.html', {
        'shops': shops,
        'categories': categories,
        'q': q,
        'selected': selected,
    })


def shop_detail(request, slug):
    shop = get_object_or_404(
        Shop.objects.select_related('category'),
        slug=slug
    )

    is_owner = (
        request.user.is_authenticated
        and shop.owner_id == request.user.id
    )

    if not shop.is_approved and not is_owner:
        raise Http404

    products = shop.products.filter(
        is_active=True
    ).select_related('category')

    product_categories = shop.product_categories.filter(
        products__is_active=True
    ).distinct()

    selected = request.GET.get('category', '').strip()

    if selected:
        products = products.filter(category__slug=selected)

    return render(request, 'shops/shop_detail.html', {
        'shop': shop,
        'products': products,
        'product_categories': product_categories,
        'selected': selected,
        'is_owner': is_owner,
    })
