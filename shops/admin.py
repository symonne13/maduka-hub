from django.contrib import admin

from .models import Category, Shop, Product

from .models import Category, Order, OrderItem, Product, Shop

from .models import Category, Order, OrderItem, Product, ProductCategory, Shop

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug')
    prepopulated_fields = {'slug': ('name',)}


@admin.register(Shop)
class ShopAdmin(admin.ModelAdmin):
    list_display = ('name', 'owner', 'category', 'area', 'is_approved', 'created_at')
    list_filter = ('is_approved', 'category')
    search_fields = ('name', 'area', 'owner__email')
    actions = ['approve_shops', 'suspend_shops']

    @admin.action(description='Approve selected shops')
    def approve_shops(self, request, queryset):
        queryset.update(is_approved=True)

    @admin.action(description='Suspend selected shops')
    def suspend_shops(self, request, queryset):
        queryset.update(is_approved=False)


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('name', 'shop', 'price', 'stock', 'is_active')
    list_filter = ('is_active', 'shop')
    search_fields = ('name', 'shop__name')
    
class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ('product', 'product_name', 'unit_price', 'quantity')
    can_delete = False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('id', 'shop', 'buyer', 'status', 'is_paid', 'fulfilment', 'total', 'created_at')
    list_filter = ('status', 'is_paid', 'fulfilment')
    search_fields = ('id', 'shop__name', 'buyer__email', 'buyer_phone')
    inlines = [OrderItemInline]
    
@admin.register(ProductCategory)
class ProductCategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'shop', 'slug')
    list_filter = ('shop',)
    search_fields = ('name', 'shop__name')    