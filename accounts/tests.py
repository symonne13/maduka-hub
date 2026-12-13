import re

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class PasswordResetTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            email='buyer@example.com',
            password='Original-password-2026!',
            full_name='Marketplace Buyer',
        )

    def test_login_page_links_to_password_reset(self):
        response = self.client.get(reverse('login'))

        self.assertContains(response, reverse('password_reset'))

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.console.EmailBackend')
    def test_password_reset_done_page_explains_console_email_mode(self):
        response = self.client.get(reverse('password_reset_done'))

        self.assertContains(response, 'printed in the server terminal')
        self.assertContains(response, 'Configure SMTP settings')

    def test_registered_user_can_reset_password_from_email_link(self):
        response = self.client.post(
            reverse('password_reset'),
            {'email': self.user.email},
        )

        self.assertRedirects(response, reverse('password_reset_done'))
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.user.email])
        link = re.search(
            r'http://testserver(/accounts/reset/[^\s]+)',
            mail.outbox[0].body,
        )
        self.assertIsNotNone(link)

        response = self.client.get(link.group(1), follow=True)
        self.assertContains(response, 'Choose a new password')
        response = self.client.post(
            response.request['PATH_INFO'],
            {
                'new_password1': 'New-strong-password-2026!',
                'new_password2': 'New-strong-password-2026!',
            },
            follow=True,
        )

        self.assertContains(response, 'Password updated')
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('New-strong-password-2026!'))

    def test_unknown_email_does_not_send_a_reset_email(self):
        response = self.client.post(
            reverse('password_reset'),
            {'email': 'nobody@example.com'},
        )

        self.assertRedirects(response, reverse('password_reset_done'))
        self.assertEqual(len(mail.outbox), 0)
