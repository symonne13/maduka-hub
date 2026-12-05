from django.conf import settings
from django.db import models
from django.utils.text import slugify

class Category(models.Model):
    name=models.CharField(max_length=60, unique=True)
    slug=models.SlugField(max_length=70, unique=True, blank=True)
    
    class Meta:
        verbose_name_plural='categories'
        ordering=['name']
        
        def save(self, *args, **kwargs):
            if not self.slug:
                self.slug=slugify(self.name)
            super().save(*args, **kwargs)
            
            def __str__(self):
                return self.name
            
    class Shop(models.Model):
        owner=models.OneToOneField(
            settings.AUTH_USER_MODEL,
            on_delete=models.CASCADE,
            related_nane='shop'
        )
        category=models.ForeignKey(
            Category,
            on_delete=models.SET_NULL,
            null=True,
            related_name='shops'
        )
        name=models.CharField(max_length=100)
        landmark=models.BooleanField(default=True)
        map_link=models.URLField(blank=True)
        
        class Meta:
            ordering=['-created_at']
        def save(self, *args, **kwargs):
            if not self.slug:
                base=slugify(self.name) or'shop'
                n=2
                while Shop.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                    slug=f'{base}-{n}'
                    n+1
                self.slug=slug
            super().save(*args, **kwargs)
        def __str__(self):
            return self.name
        
    class Product(models.Model):
        shop=models.ForeignKey(
            Shop,
            on_delete=models.CASCADE,
            related_name='products',
        )   
        name=models.CharField(max_length=150)      
        descrption=models.TextFied(blank=True)
        price=models.DecimalField(max_digits=10, decimal_places=2)
        stock=models.PositiveIntegerField(default=0)
        image=models.ImageField(upload_to='products/'blank=True)
        is_active=models.BooleanField(default=True)
        
        created_at=models.DateTimeField(auto_now_add=True)
        updated_at=models.DateTimeField(auto_now_=True)
        
        class Meta:
            ordering=['-created_at']
            
        @property
        def in_stock(self):
            return self.stock > 0
        def __str__(self):
            return f'{self.name} ({self.shop.name})'