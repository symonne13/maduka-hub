from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Product, Shop


def _navbar_markup(response, nav_id):
    content = response.content.decode()
    start = content.index(f'<nav id="{nav_id}"')
    return content[start:content.index('</nav>', start)]


class CheckoutPageTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        seller = user_model.objects.create_user(
            email='seller@example.com',
            password='test-password',
            full_name='Local Seller',
        )
        buyer = user_model.objects.create_user(
            email='buyer@example.com',
            password='test-password',
            full_name='Local Buyer',
            phone='0711111111',
        )
        shop = Shop.objects.create(
            owner=seller,
            name='Fresh Market',
            area='Kericho',
            phone='0722222222',
            offers_delivery=True,
            is_approved=True,
        )
        product = Product.objects.create(
            shop=shop,
            name='Fresh mangoes',
            price=Decimal('100.00'),
            stock=5,
        )

        self.client.force_login(buyer)
        session = self.client.session
        session['cart'] = {str(product.pk): 1}
        session.save()

    def test_checkout_shows_delivery_details_and_payment_frontend(self):
        response = self.client.get(reverse('checkout'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'data-initial-step="1"')
        self.assertContains(response, 'role="dialog"')
        self.assertContains(response, 'How would you like to receive your order?')
        self.assertContains(response, 'Home delivery')
        self.assertContains(response, 'Shop pickup')
        self.assertContains(response, 'Your details')
        self.assertContains(response, 'Contact phone number')
        self.assertContains(response, 'Delivery location')
        self.assertContains(response, 'Estate, street or area')
        self.assertContains(response, 'Landmark or specific directions')
        self.assertContains(response, 'Payment phone number')
        self.assertContains(response, 'This number receives the M-Pesa STK Push.')
        self.assertContains(response, 'Live M-Pesa payments are not available yet.')
        self.assertContains(response, 'Cash at pickup')
        self.assertContains(response, 'Submit &amp; Pay with M-Pesa')
        self.assertNotContains(response, 'Place order &amp; pay seller manually')
        self.assertContains(response, 'Live checkout is not available yet.')
        self.assertContains(response, 'Call seller')
        self.assertContains(response, 'WhatsApp seller')
        self.assertContains(response, 'tel:+254722222222')
        self.assertContains(response, 'https://wa.me/254722222222')
        self.assertContains(response, 'value="Local Buyer" readonly')
        self.assertContains(response, 'value="buyer@example.com" readonly')


class DashboardNavbarTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            email='dashboard-nav@example.com',
            password='test-password',
            full_name='Dashboard User',
        )
        self.client.force_login(self.user)

    def assert_nav_actions(self, response, expected, unexpected=()):
        for nav_id in ('public-desktop-nav', 'public-mobile-nav'):
            nav = _navbar_markup(response, nav_id)
            for label in expected:
                self.assertIn(label, nav)
            for label in unexpected:
                self.assertNotIn(label, nav)

    def test_non_owner_gets_logout_and_create_shop_on_dashboard_header(self):
        response = self.client.get(reverse('create_shop'))

        self.assert_nav_actions(response, ('Logout', 'Create a Shop'), ('My Shop', 'Login'))

    def test_shop_owner_gets_logout_and_my_shop_on_dashboard_header(self):
        Shop.objects.create(
            owner=self.user,
            name='Owner Market',
            area='Kericho',
            phone='0712345678',
        )
        response = self.client.get(reverse('my_shop'))

        self.assert_nav_actions(response, ('Logout', 'My Shop'), ('Create a Shop', 'Login'))
