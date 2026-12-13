
import hashlib

from django.shortcuts import render
from django.utils import timezone

from shops.models import Category, Product, Shop


def _select_daily_hero_products(products, rotation_date):
    """Pick a stable daily set, preferring different shops before repeats."""
    candidates = [product for product in products if product.stock > 0 and product.image]
    candidates.sort(
        key=lambda product: hashlib.sha256(str(product.pk).encode('utf-8')).digest()
    )

    products_by_shop = []
    repeated_shop_products = []
    seen_shop_ids = set()
    for product in candidates:
        if product.shop_id in seen_shop_ids:
            repeated_shop_products.append(product)
        else:
            seen_shop_ids.add(product.shop_id)
            products_by_shop.append(product)

    def rotate(items):
        if not items:
            return []
        start = rotation_date.toordinal() % len(items)
        return items[start:] + items[:start]

    if len(products_by_shop) >= 4:
        return rotate(products_by_shop)[:4]

    selected = list(products_by_shop)
    selected.extend(rotate(repeated_shop_products)[:4 - len(selected)])
    return selected


def home(request):
    # Random in-stock products keep the homepage focused on items customers can buy.
    products = list(
        Product.objects.filter(
            is_active=True,
            shop__is_approved=True,
            stock__gt=0,
        )
        .select_related('shop', 'category')
        .order_by('?')[:12]
    )

    # Approved shops for the existing Discover Local Shops section
    shops = (
        Shop.objects.filter(is_approved=True)
        .select_related('category')
        .order_by('-created_at')[:6]
    )

    # Main shop categories for the category filter buttons
    categories = Category.objects.order_by('name')

    # All active products from approved shops for the new filter section
    marketplace_products = list(
        Product.objects.filter(
            is_active=True,
            shop__is_approved=True,
        )
        .select_related('shop', 'shop__category', 'category')
        .order_by('-id')
    )
    hero_products = _select_daily_hero_products(
        marketplace_products,
        timezone.localdate(),
    )

    return render(request, 'app/home.html', {
        'products': products,
        'hero_products': hero_products,
        'shops': shops,
        'categories': categories,
        'marketplace_products': marketplace_products,
    })


def how_it_works(request):
    return render(request, 'app/how_it_works.html')
