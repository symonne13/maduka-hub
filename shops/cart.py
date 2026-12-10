from decimal import Decimal

from .models import Product

CART_SESSION_KEY = 'cart'


class Cart:
    """A shopping cart kept in the visitor's session: {product_id: quantity}."""

    def __init__(self, request):
        self.session = request.session
        self.data = self.session.get(CART_SESSION_KEY, {})

    def _save(self):
        self.session[CART_SESSION_KEY] = self.data
        self.session.modified = True

    def add(self, product, quantity=1):
        key = str(product.pk)
        new_qty = min(self.data.get(key, 0) + quantity, product.stock)
        if new_qty > 0:
            self.data[key] = new_qty
            self._save()
        return new_qty

    def set(self, product, quantity):
        key = str(product.pk)
        quantity = min(quantity, product.stock)
        if quantity <= 0:
            self.data.pop(key, None)
        else:
            self.data[key] = quantity
        self._save()

    def remove(self, product):
        self.data.pop(str(product.pk), None)
        self._save()

    def clear(self):
        self.data = {}
        self._save()

    def groups(self):
        """Cart items grouped by shop, with subtotals."""
        products = (
            Product.objects
            .filter(pk__in=list(self.data.keys()), is_active=True, shop__is_approved=True)
            .select_related('shop')
        )

        by_shop = {}
        found = set()

        for product in products:
            found.add(str(product.pk))
            quantity = min(self.data.get(str(product.pk), 0), product.stock)
            subtotal = product.price * quantity

            group = by_shop.setdefault(product.shop_id, {
                'shop': product.shop,
                'items': [],
                'total': Decimal('0'),
            })
            group['items'].append({
                'product': product,
                'quantity': quantity,
                'subtotal': subtotal,
                'available': quantity > 0,
            })
            group['total'] += subtotal

        # Forget products that were deleted or hidden since they were added
        stale = [key for key in self.data if key not in found]
        if stale:
            for key in stale:
                del self.data[key]
            self._save()

        return list(by_shop.values())

    def total(self):
        return sum((g['total'] for g in self.groups()), Decimal('0'))