from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.text import slugify
from django.views.decorators.http import require_POST

from .forms import ProductCategoryForm
from .models import ProductCategory
from .views import get_user_shop

# Suggested product categories, by the shop's main category
SUGGESTED = {
    'jewellery': ['Rings', 'Necklaces', 'Earrings', 'Bracelets', 'Anklets', 'Nose rings', 'Sets'],
    'food & groceries': ['Fruits', 'Vegetables', 'Cereals & grains', 'Dairy & eggs', 'Meat & fish', 'Drinks', 'Snacks'],
    'phones & electronics': ['Phones', 'Chargers & cables', 'Earphones', 'Phone cases', 'Accessories'],
    'clothes & shoes': ['Women', 'Men', 'Kids', 'Shoes', 'Bags'],
    'beauty & hair': ['Hair', 'Skin care', 'Makeup', 'Perfume', 'Nails'],
    'home & furniture': ['Furniture', 'Kitchen', 'Bedding', 'Decor'],
    'books & stationery': ['Books', 'Notebooks', 'Pens & pencils', 'School supplies'],
}


def _shop_or_redirect(request):
    shop = get_user_shop(request)
    if not shop:
        messages.info(request, "You haven't created a shop yet. Let's create one now.")
    return shop


@login_required
def category_list(request):
    shop = _shop_or_redirect(request)
    if not shop:
        return redirect('create_shop')

    form = ProductCategoryForm(request.POST or None, shop=shop)

    if request.method == 'POST' and form.is_valid():
        category = form.save(commit=False)
        category.shop = shop
        category.save()
        messages.success(request, f'"{category.name}" was added.')
        return redirect('category_list')

    categories = shop.product_categories.annotate(product_count=Count('products'))

    suggested = []
    if shop.category:
        existing = {c.slug for c in categories}
        suggested = [
            name for name in SUGGESTED.get(shop.category.name.lower(), [])
            if slugify(name) not in existing
        ]

    return render(request, 'shops/category_list.html', {
        'shop': shop,
        'form': form,
        'categories': categories,
        'suggested': suggested,
    })


@login_required
def edit_category(request, pk):
    shop = _shop_or_redirect(request)
    if not shop:
        return redirect('create_shop')

    category = get_object_or_404(shop.product_categories, pk=pk)
    form = ProductCategoryForm(request.POST or None, instance=category, shop=shop)

    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'The category was renamed.')
        return redirect('category_list')

    return render(request, 'shops/category_edit.html', {'form': form, 'category': category})


@login_required
@require_POST
def delete_category(request, pk):
    shop = _shop_or_redirect(request)
    if not shop:
        return redirect('create_shop')

    category = get_object_or_404(shop.product_categories, pk=pk)
    name = category.name
    category.delete()
    messages.success(request, f'"{name}" was deleted. Its products are still in your shop.')
    return redirect('category_list')


@login_required
@require_POST
def add_suggested_categories(request):
    shop = _shop_or_redirect(request)
    if not shop:
        return redirect('create_shop')

    names = SUGGESTED.get(shop.category.name.lower(), []) if shop.category else []
    existing = set(shop.product_categories.values_list('slug', flat=True))

    added = 0
    for name in names:
        if slugify(name) not in existing:
            ProductCategory.objects.create(shop=shop, name=name)
            added += 1

    if added:
        messages.success(request, f'{added} categories were added.')
    else:
        messages.info(request, 'There was nothing new to add.')
    return redirect('category_list')