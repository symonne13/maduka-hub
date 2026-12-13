from django.contrib import admin
from django.db.models import Count
from django.utils.html import format_html

from .models import (
    Category, Order, OrderItem, Payment, PendingShop, Product, ProductCategory, Shop,
)

admin.site.site_header = 'Maduka Hub Admin'
admin.site.site_title = 'Maduka Hub'
admin.site.index_title = 'Manage Maduka Hub'


def round_thumb(image, size=40):
    if not image:
        return '-'
    return format_html(
        '<img src="{}" alt="" style="height:{}px;width:{}px;object-fit:cover;border-radius:50%;">',
        image.url, size, size,
    )


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'shop_count')
    search_fields = ('name',)
    prepopulated_fields = {'slug': ('name',)}

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(_shop_count=Count('shops'))

    @admin.display(description='Shops', ordering='_shop_count')
    def shop_count(self, obj):
        return obj._shop_count


class ShopBaseAdmin(admin.ModelAdmin):
    list_display = (
        'logo_thumb', 'name', 'owner_email', 'category', 'area', 'phone',
        'product_count', 'is_approved', 'created_at',
    )
    list_display_links = ('logo_thumb', 'name')
    search_fields = ('name', 'area', 'phone', 'owner__email', 'owner__full_name')
    list_select_related = ('owner', 'category')
    date_hierarchy = 'created_at'
    autocomplete_fields = ('owner',)
    readonly_fields = ('slug', 'created_at', 'logo_preview')
    actions = ['approve_shops', 'suspend_shops']

    fieldsets = (
        ('Shop', {'fields': ('name', 'slug', 'category', 'description', 'logo', 'logo_preview')}),
        ('Owner', {'fields': ('owner',)}),
        ('Location and contact', {'fields': ('area', 'landmark', 'map_link', 'phone')}),
        ('Delivery', {'fields': ('offers_pickup', 'offers_delivery')}),
        ('Approval', {'fields': ('is_approved', 'created_at')}),
    )

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(
            _product_count=Count('products', distinct=True)
        )

    @admin.display(description='Logo')
    def logo_thumb(self, obj):
        return round_thumb(obj.logo)

    @admin.display(description='Logo preview')
    def logo_preview(self, obj):
        return round_thumb(obj.logo, 90)

    @admin.display(description='Owner', ordering='owner__email')
    def owner_email(self, obj):
        return obj.owner.email

    @admin.display(description='Products', ordering='_product_count')
    def product_count(self, obj):
        return obj._product_count

    @admin.action(description='Approve selected shops')
    def approve_shops(self, request, queryset):
        ids = list(queryset.values_list('pk', flat=True))
        updated = Shop.objects.filter(pk__in=ids).update(is_approved=True)
        self.message_user(request, f'{updated} shop(s) approved.')

    @admin.action(description='Suspend selected shops')
    def suspend_shops(self, request, queryset):
        ids = list(queryset.values_list('pk', flat=True))
        updated = Shop.objects.filter(pk__in=ids).update(is_approved=False)
        self.message_user(request, f'{updated} shop(s) suspended.')


@admin.register(Shop)
class ShopAdmin(ShopBaseAdmin):
    list_filter = ('is_approved', 'category', 'offers_delivery')
    list_editable = ('is_approved',)


@admin.register(PendingShop)
class PendingShopAdmin(ShopBaseAdmin):
    list_filter = ('category',)
    ordering = ('created_at',)
    actions = ['approve_shops']

    def get_queryset(self, request):
        return super().get_queryset(request).filter(is_approved=False)

    def has_add_permission(self, request):
        return False


@admin.register(ProductCategory)
class ProductCategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'shop')
    search_fields = ('name', 'shop__name')
    list_select_related = ('shop',)


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('thumb', 'name', 'shop', 'category', 'price', 'stock', 'is_active', 'created_at')
    list_display_links = ('thumb', 'name')
    list_editable = ('is_active',)
    list_filter = ('is_active', 'created_at')
    search_fields = ('name', 'shop__name')
    list_select_related = ('shop', 'category')
    readonly_fields = ('created_at', 'updated_at')

    @admin.display(description='Photo')
    def thumb(self, obj):
        return round_thumb(obj.image)


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    can_delete = False
    readonly_fields = ('product', 'product_name', 'unit_price', 'quantity')

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ('id', 'buyer', 'phone', 'amount', 'status', 'receipt_number', 'paid_at', 'created_at')
    list_filter = ('status', 'created_at')
    search_fields = ('receipt_number', 'phone', 'buyer__email', 'checkout_request_id')
    list_select_related = ('buyer',)
    date_hierarchy = 'created_at'

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('id', 'shop', 'buyer', 'status', 'is_paid', 'payment_method', 'fulfilment', 'total', 'created_at')
    list_filter = ('status', 'is_paid', 'payment_method', 'fulfilment', 'created_at')
    search_fields = ('id', 'shop__name', 'buyer__email', 'buyer_phone', 'payment__receipt_number')
    list_select_related = ('shop', 'buyer')
    date_hierarchy = 'created_at'
    inlines = [OrderItemInline]

    # View only: sellers manage orders in their dashboard, which also keeps stock correct
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False