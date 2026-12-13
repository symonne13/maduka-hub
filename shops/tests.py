import json
import os
from decimal import Decimal
from unittest import mock
from urllib.parse import parse_qs, urlsplit

import requests
from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from . import mpesa
from .models import Order, Payment, Product, Shop


def _navbar_markup(response, nav_id):
    content = response.content.decode()
    start = content.index(f'<nav id="{nav_id}"')
    return content[start:content.index('</nav>', start)]


class CheckoutBase(TestCase):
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
        self.buyer = buyer
        self.shop = shop
        self.product = product
        session = self.client.session
        session['cart'] = {str(product.pk): 1}
        session.save()


class CheckoutPageTests(CheckoutBase):
    @mock.patch.dict(os.environ, {'KCB_BASE_URL': ''})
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
        self.assertContains(response, 'M-Pesa payments are not available right now.')
        self.assertContains(response, 'Cash at pickup')
        content = response.content.decode()
        self.assertRegex(
            content,
            r'name="payment_method" value="mpesa" id="pay-mpesa"\s+checked\s+class=',
        )
        self.assertNotRegex(
            content,
            r'name="payment_method" value="manual" id="pay-manual"\s+checked',
        )
        self.assertContains(response, 'Choose Pay the seller directly to place your order.')
        self.assertContains(response, 'Call seller')
        self.assertContains(response, 'WhatsApp seller')
        self.assertContains(response, 'tel:+254722222222')
        self.assertContains(response, 'https://wa.me/254722222222')
        self.assertContains(response, 'value="Local Buyer" readonly')
        self.assertContains(response, 'value="buyer@example.com" readonly')

    def test_manual_checkout_creates_order_and_reduces_stock(self):
        response = self.client.post(reverse('checkout'), {
            f'fulfilment_{self.shop.pk}': Order.PICKUP,
            'phone': '0711111111',
            'delivery_location': '',
            'delivery_area': '',
            'delivery_landmark': '',
            'note': 'Please pack carefully',
        }, follow=True)

        self.assertEqual(response.status_code, 200)
        order = Order.objects.get(buyer=self.buyer, shop=self.shop)
        self.assertEqual(order.fulfilment, Order.PICKUP)
        self.assertEqual(order.note, 'Please pack carefully')
        self.assertEqual(order.total, Decimal('100.00'))
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 4)

    def test_mpesa_validation_error_keeps_checkout_on_payment_step(self):
        response = self.client.post(reverse('checkout'), {
            f'fulfilment_{self.shop.pk}': Order.PICKUP,
            'phone': '0711111111',
            'payment_method': 'mpesa',
            'payment_phone': 'invalid',
        })

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'data-initial-step="3"')
        self.assertContains(response, 'Enter a valid M-Pesa number')

    def test_delivery_checkout_requires_and_saves_address(self):
        response = self.client.post(reverse('checkout'), {
            f'fulfilment_{self.shop.pk}': Order.DELIVERY,
            'phone': '0711111111',
            'delivery_location': 'Kericho',
            'delivery_area': 'Town',
            'delivery_landmark': 'Near the market',
        })

        self.assertRedirects(
            response,
            reverse('my_order_detail', args=[Order.objects.get().pk]),
        )
        order = Order.objects.get()
        self.assertEqual(order.fulfilment, Order.DELIVERY)
        self.assertEqual(order.delivery_address, 'Kericho, Town, Near the market')

    def test_cancelling_an_order_twice_does_not_restore_stock_twice(self):
        self.client.post(reverse('checkout'), {
            f'fulfilment_{self.shop.pk}': Order.PICKUP,
            'phone': '0711111111',
        })
        order = Order.objects.get()

        self.client.post(reverse('cancel_order', args=[order.pk]))
        self.client.post(reverse('cancel_order', args=[order.pk]))

        self.product.refresh_from_db()
        order.refresh_from_db()
        self.assertEqual(order.status, Order.CANCELLED)
        self.assertEqual(self.product.stock, 5)


KCB_ENV = {
    'KCB_CONSUMER_KEY': 'k', 'KCB_CONSUMER_SECRET': 's',
    'KCB_BASE_URL': 'https://kcb.example', 'KCB_INVOICE_NUMBER': '123-Test',
}


class MpesaTokenTests(SimpleTestCase):
    @mock.patch('shops.mpesa.requests.post')
    def test_authorize_override_is_normalized_to_token_endpoint(self, post):
        post.return_value.status_code = 200
        post.return_value.json.return_value = {'access_token': 'token'}
        with mock.patch.dict(os.environ, {
            **KCB_ENV,
            'KCB_TOKEN_URL': 'https://api.buni.kcbgroup.com/authorize',
        }):
            self.assertEqual(mpesa.get_access_token(), 'token')

        args, kwargs = post.call_args
        self.assertEqual(args[0], 'https://kcb.example/token')

    @mock.patch('shops.mpesa.requests.post')
    def test_token_url_has_one_grant_type(self, post):
        post.return_value.status_code = 200
        post.return_value.json.return_value = {'access_token': 'token'}
        for token_url in (
            'https://kcb.example/token',
            'https://kcb.example/token?grant_type=client_credentials',
            'https://kcb.example/token?other=value',
        ):
            with self.subTest(token_url=token_url), mock.patch.dict(
                os.environ, {**KCB_ENV, 'KCB_TOKEN_URL': token_url}
            ):
                self.assertEqual(mpesa.get_access_token(), 'token')
                args, kwargs = post.call_args
                self.assertEqual(args[0], token_url.split('?', 1)[0])
                prepared = requests.Request('POST', args[0], params=kwargs['params']).prepare()
                query = parse_qs(urlsplit(prepared.url).query)
                self.assertEqual(query['grant_type'], ['client_credentials'])

    @mock.patch('shops.mpesa.requests.post')
    def test_token_request_logs_upstream_error_without_credentials(self, post):
        post.return_value.status_code = 401
        post.return_value.headers = {'CF-Ray': 'test-ray'}
        test_env = {
            **KCB_ENV,
            'KCB_CONSUMER_KEY': 'key-should-not-be-logged',
            'KCB_CONSUMER_SECRET': 'secret-should-not-be-logged',
            'KCB_TOKEN_URL': 'https://kcb.example/authorize',
        }
        post.return_value.json.return_value = {
            'error': 'invalid_client',
            'error_description': 'Rejected secret-should-not-be-logged',
        }
        with mock.patch.dict(os.environ, test_env):
            with self.assertLogs('shops.mpesa', level='ERROR') as logs:
                self.assertIsNone(mpesa.get_access_token())

        output = '\n'.join(logs.output)
        self.assertIn('status=401', output)
        self.assertIn('invalid_client', output)
        self.assertIn('Rejected [REDACTED]', output)
        self.assertIn('cf_ray=test-ray', output)
        self.assertNotIn(test_env['KCB_CONSUMER_KEY'], output)
        self.assertNotIn(test_env['KCB_CONSUMER_SECRET'], output)


@mock.patch.dict(os.environ, KCB_ENV)
class MpesaPaymentTests(CheckoutBase):
    def post_mpesa(self, phone='0712345678'):
        return self.client.post(reverse('checkout'), {
            f'fulfilment_{self.shop.pk}': Order.PICKUP,
            'phone': '0711111111',
            'payment_method': 'mpesa',
            'payment_phone': phone,
        }, headers={'x-requested-with': 'XMLHttpRequest'})

    def callback(self, payment, code=0, receipt='QWE123'):
        body = {'Body': {'stkCallback': {
            'MerchantRequestID': 'm1', 'CheckoutRequestID': 'c1',
            'ResultCode': code, 'ResultDesc': 'ok' if code == 0 else 'Cancelled by user',
            **({'CallbackMetadata': {'Item': [
                {'Name': 'Amount', 'Value': 100},
                {'Name': 'MpesaReceiptNumber', 'Value': receipt},
                {'Name': 'TransactionDate', 'Value': 20260101120000},
            ]}} if code == 0 else {}),
        }}}
        return self.client.post(
            reverse('mpesa_callback', args=[payment.callback_token]),
            json.dumps(body), content_type='application/json',
        )

    @mock.patch('shops.mpesa.stk_push', return_value=('m1', 'c1'))
    def test_stk_push_creates_pending_payment_with_normalized_phone(self, push):
        data = self.post_mpesa('0712345678').json()

        self.assertTrue(data['ok'])
        payment = Payment.objects.get()
        self.assertEqual(payment.phone, '254712345678')
        self.assertEqual(payment.checkout_request_id, 'c1')
        order = Order.objects.get()
        self.assertEqual(order.payment, payment)
        self.assertFalse(order.is_paid)
        push.assert_called_once()

    @mock.patch('shops.mpesa.stk_push', side_effect=mpesa.MpesaError('Down'))
    def test_failed_push_cancels_order_and_restores_stock(self, push):
        response = self.post_mpesa()

        self.assertEqual(response.status_code, 502)
        self.assertEqual(Order.objects.get().status, Order.CANCELLED)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 5)

    @mock.patch('shops.mpesa.stk_push', return_value=('m1', 'c1'))
    def test_successful_callback_saves_details_and_is_idempotent(self, push):
        self.post_mpesa()
        payment = Payment.objects.get()

        self.assertEqual(self.callback(payment).status_code, 200)
        self.callback(payment, receipt='OTHER')

        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.PAID)
        self.assertEqual(payment.receipt_number, 'QWE123')
        self.assertEqual(payment.amount_paid, Decimal('100'))
        self.assertIsNotNone(payment.transaction_date)
        self.assertTrue(Order.objects.get().is_paid)
        status = self.client.get(reverse('payment_status', args=[payment.pk])).json()
        self.assertEqual(status['status'], 'paid')

    @mock.patch('shops.mpesa.stk_push', return_value=('m1', 'c1'))
    def test_failed_callback_cancels_order_and_restores_stock(self, push):
        self.post_mpesa()
        payment = Payment.objects.get()

        self.callback(payment, code=1032)

        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.FAILED)
        self.assertEqual(payment.result_code, 1032)
        self.assertEqual(Order.objects.get().status, Order.CANCELLED)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 5)

    def test_callback_with_unknown_token_is_rejected(self):
        response = self.client.post(
            reverse('mpesa_callback', args=['nope']), '{}', content_type='application/json',
        )
        self.assertEqual(response.status_code, 404)

    def test_invalid_mpesa_phone_is_rejected(self):
        response = self.post_mpesa('12345')
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Order.objects.exists())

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