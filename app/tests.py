from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from shops.models import Product, Shop
from .views import _select_daily_hero_products


def _navbar_markup(response, nav_id):
    content = response.content.decode()
    start = content.index(f'<nav id="{nav_id}"')
    return content[start:content.index('</nav>', start)]


class DailyHeroSelectionTests(SimpleTestCase):
    def setUp(self):
        self.products = [
            SimpleNamespace(
                pk=index,
                shop_id=index,
                stock=3,
                image=f'products/item-{index}.jpg',
            )
            for index in range(1, 7)
        ]

    def test_featured_items_are_stable_within_a_day_and_rotate_daily(self):
        today = date(2026, 12, 13)

        first_selection = _select_daily_hero_products(self.products, today)
        same_day_selection = _select_daily_hero_products(self.products, today)
        next_day_selection = _select_daily_hero_products(
            self.products,
            today + timedelta(days=1),
        )

        self.assertEqual(
            [product.pk for product in first_selection],
            [product.pk for product in same_day_selection],
        )
        self.assertNotEqual(
            {product.pk for product in first_selection},
            {product.pk for product in next_day_selection},
        )
        self.assertEqual(len({product.shop_id for product in first_selection}), 4)

    def test_out_of_stock_featured_item_is_replaced(self):
        today = date(2026, 12, 13)
        first_selection = _select_daily_hero_products(self.products, today)
        unavailable = first_selection[0]
        unavailable.stock = 0

        replacement_selection = _select_daily_hero_products(self.products, today)

        self.assertEqual(len(replacement_selection), 4)
        self.assertNotIn(unavailable, replacement_selection)
        self.assertTrue(all(product.stock > 0 for product in replacement_selection))
        self.assertTrue(
            {product.pk for product in replacement_selection}
            - {product.pk for product in first_selection}
        )


class HomePageTests(TestCase):
    def test_featured_hero_uses_up_to_four_in_stock_product_images(self):
        owner = get_user_model().objects.create_user(
            email='seller@example.com',
            password='test-password',
            full_name='Local Seller',
        )
        shop = Shop.objects.create(
            owner=owner,
            name='Fresh Market',
            area='Kericho',
            phone='0712345678',
            is_approved=True,
        )

        for index in range(5):
            Product.objects.create(
                shop=shop,
                name=f'Fruit {index}',
                price=Decimal('100.00'),
                stock=2,
                image=f'products/fruit-{index}.jpg',
            )

        Product.objects.create(
            shop=shop,
            name='No photo',
            price=Decimal('100.00'),
            stock=2,
        )
        Product.objects.create(
            shop=shop,
            name='Out of stock',
            price=Decimal('100.00'),
            stock=0,
            image='products/out-of-stock.jpg',
        )

        response = self.client.get('/')

        self.assertEqual(response.status_code, 200)
        hero_products = response.context['hero_products']
        self.assertEqual(len(hero_products), 4)
        self.assertTrue(all(product.image and product.stock > 0 for product in hero_products))
        self.assertContains(response, 'More to discover')


class PublicNavbarTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            email='nav-user@example.com',
            password='test-password',
            full_name='Navbar User',
        )

    def assert_nav_actions(self, response, expected, unexpected=()):
        for nav_id in ('public-desktop-nav', 'public-mobile-nav'):
            nav = _navbar_markup(response, nav_id)
            for label in expected:
                self.assertIn(label, nav)
            for label in unexpected:
                self.assertNotIn(label, nav)

    def home_shop_action_markup(self, response):
        content = response.content.decode()
        start = content.index('<a id="home-shop-action"')
        return content[start:content.index('</a>', start)]

    def test_visitor_sees_create_shop_and_login(self):
        response = self.client.get(reverse('home'))

        self.assert_nav_actions(response, ('Create a Shop', 'Login'), ('Logout', 'My Shop'))
        self.assertIn(f'href="{reverse("open_shop")}"', self.home_shop_action_markup(response))
        self.assertIn('Create a Shop', self.home_shop_action_markup(response))

    def test_signed_in_user_without_shop_sees_logout_and_create_shop(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse('home'))

        self.assert_nav_actions(response, ('Logout', 'Create a Shop'), ('My Shop', 'Login'))
        self.assertIn(f'href="{reverse("open_shop")}"', self.home_shop_action_markup(response))
        self.assertIn('Create a Shop', self.home_shop_action_markup(response))

    def test_shop_owner_sees_logout_and_my_shop(self):
        Shop.objects.create(
            owner=self.user,
            name='Local Market',
            area='Kericho',
            phone='0712345678',
        )
        self.client.force_login(self.user)
        response = self.client.get(reverse('home'))

        self.assert_nav_actions(response, ('Logout', 'My Shop'), ('Create a Shop', 'Login'))
        self.assertIn(f'href="{reverse("my_shop")}"', self.home_shop_action_markup(response))
        self.assertIn('My Shop', self.home_shop_action_markup(response))

    def test_cart_shows_create_shop_for_signed_in_user_without_shop(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse('cart_detail'))

        self.assert_nav_actions(response, ('Logout', 'Create a Shop'), ('My Shop', 'Login'))

    def test_cart_shows_my_shop_for_shop_owner(self):
        Shop.objects.create(
            owner=self.user,
            name='Cart Market',
            area='Kericho',
            phone='0712345678',
        )
        self.client.force_login(self.user)
        response = self.client.get(reverse('cart_detail'))

        self.assert_nav_actions(response, ('Logout', 'My Shop'), ('Create a Shop', 'Login'))
