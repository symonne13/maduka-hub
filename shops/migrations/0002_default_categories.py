from django.db import migrations
from django.utils.text import slugify

CATEGORIES = [
    'Jewellery',
    'Phones & Electronics',
    'Clothes & Shoes',
    'Food & Groceries',
    'Beauty & Hair',
    'Home & Furniture',
    'Books & Stationery',
    'Services',
    'Other',
]


def add_categories(apps, schema_editor):
    Category = apps.get_model('shops', 'Category')
    for name in CATEGORIES:
        Category.objects.get_or_create(name=name, defaults={'slug': slugify(name)})


class Migration(migrations.Migration):

    dependencies = [
        ('shops', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(add_categories, migrations.RunPython.noop),
    ]