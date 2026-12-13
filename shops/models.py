from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils.text import slugify


class Category(models.Model):
    name = models.CharField(max_length=60, unique=True)
    slug = models.SlugField(max_length=70, unique=True, blank=True)

    class Meta:
        verbose_name_plural = 'categories'
        ordering = ['name']

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Shop(models.Model):
    owner = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='shop',
    )
    category = models.ForeignKey(
        Category,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='shops',
    )
    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140, unique=True, blank=True)
    description = models.TextField(blank=True)
    logo = models.ImageField(upload_to='shops/', blank=True)

    # Location (area and landmark instead of a formal address)
    area = models.CharField(max_length=100)
    landmark = models.CharField(max_length=150, blank=True)
    map_link = models.URLField(blank=True)

    phone = models.CharField(max_length=15)

    # How customers get their items
    offers_pickup = models.BooleanField(default=True)
    offers_delivery = models.BooleanField(default=False)

    # Admin approval before the shop goes live
    is_approved = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.name) or 'shop'
            slug = base
            n = 2
            while Shop.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f'{base}-{n}'
                n += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse('shop_detail', args=[self.slug])

    @property
    def whatsapp_number(self):
        digits = ''.join(ch for ch in self.phone if ch.isdigit())
        if digits.startswith('0'):
            digits = '254' + digits[1:]
        return digits

    def __str__(self):
        return self.name


class ProductCategory(models.Model):
    shop = models.ForeignKey(
        Shop,
        on_delete=models.CASCADE,
        related_name='product_categories',
    )
    name = models.CharField(max_length=60)
    slug = models.SlugField(max_length=70, blank=True)

    class Meta:
        verbose_name_plural = 'product categories'
        ordering = ['name']
        constraints = [
            models.UniqueConstraint(fields=['shop', 'slug'], name='unique_product_category_per_shop'),
        ]

    def save(self, *args, **kwargs):
        self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.name} ({self.shop.name})'


class Product(models.Model):
    shop = models.ForeignKey(
        Shop,
        on_delete=models.CASCADE,
        related_name='products',
    )
    category = models.ForeignKey(
        ProductCategory,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='products',
    )
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    stock = models.PositiveIntegerField(default=0)
    image = models.ImageField(upload_to='products/', blank=True)
    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    @property
    def in_stock(self):
        return self.stock > 0

    def __str__(self):
        return f'{self.name} ({self.shop.name})'


class Payment(models.Model):
    """One M-Pesa STK Push. A checkout covering several shops shares one payment."""
    PENDING = 'pending'
    PAID = 'paid'
    FAILED = 'failed'
    STATUS_CHOICES = [(PENDING, 'Pending'), (PAID, 'Paid'), (FAILED, 'Failed')]

    buyer = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='payments',
    )
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=PENDING)
    phone = models.CharField('M-Pesa phone', max_length=15)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    amount_paid = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    callback_token = models.CharField(max_length=64, unique=True, editable=False)
    merchant_request_id = models.CharField(max_length=100, blank=True)
    checkout_request_id = models.CharField(max_length=100, blank=True)
    receipt_number = models.CharField(max_length=30, blank=True)
    result_code = models.IntegerField(null=True, blank=True)
    result_desc = models.CharField(max_length=300, blank=True)
    transaction_date = models.DateTimeField(null=True, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'Payment #{self.pk} ({self.get_status_display()})'


class Order(models.Model):
    PENDING = 'pending'
    CONFIRMED = 'confirmed'
    COMPLETED = 'completed'
    CANCELLED = 'cancelled'
    STATUS_CHOICES = [
        (PENDING, 'Pending'),
        (CONFIRMED, 'Confirmed'),
        (COMPLETED, 'Completed'),
        (CANCELLED, 'Cancelled'),
    ]

    PICKUP = 'pickup'
    DELIVERY = 'delivery'
    FULFILMENT_CHOICES = [
        (PICKUP, 'Pickup'),
        (DELIVERY, 'Delivery'),
    ]

    MANUAL = 'manual'
    MPESA = 'mpesa'
    PAYMENT_METHOD_CHOICES = [(MANUAL, 'Pay seller directly'), (MPESA, 'M-Pesa')]

    # Which statuses an order may move to next
    NEXT_STATUSES = {
        PENDING: [CONFIRMED, CANCELLED],
        CONFIRMED: [COMPLETED, CANCELLED],
    }

    shop = models.ForeignKey(Shop, on_delete=models.CASCADE, related_name='orders')
    buyer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='orders',
    )
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default=PENDING)
    is_paid = models.BooleanField(default=False)
    payment_method = models.CharField(max_length=10, choices=PAYMENT_METHOD_CHOICES, default=MANUAL)
    payment = models.ForeignKey(
        Payment, on_delete=models.SET_NULL, null=True, blank=True, related_name='orders',
    )
    fulfilment = models.CharField(max_length=10, choices=FULFILMENT_CHOICES, default=PICKUP)

    buyer_name = models.CharField(max_length=150)
    buyer_phone = models.CharField(max_length=15)
    delivery_address = models.TextField(blank=True)
    note = models.CharField(max_length=300, blank=True)

    total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    @property
    def next_statuses(self):
        labels = dict(self.STATUS_CHOICES)
        return [(s, labels[s]) for s in self.NEXT_STATUSES.get(self.status, [])]

    @property
    def buyer_can_cancel(self):
        return self.status == self.PENDING and not self.is_paid

    def __str__(self):
        return f'Order #{self.pk} - {self.shop.name}'


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.SET_NULL, null=True, blank=True)
    product_name = models.CharField(max_length=150)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField()

    @property
    def subtotal(self):
        return self.unit_price * self.quantity

    def __str__(self):
        return f'{self.quantity} x {self.product_name}'
class PendingShop(Shop):
    class Meta:
        proxy = True
        verbose_name = 'pending shop'
        verbose_name_plural = 'pending shops'