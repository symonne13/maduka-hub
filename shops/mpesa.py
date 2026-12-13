"""KCB Buni M-Pesa STK Push client."""
import base64
import logging
import math
import os
import re
from datetime import datetime
from urllib.parse import parse_qs, urlencode, urlsplit, urlunsplit

import requests
from django.utils import timezone

logger = logging.getLogger(__name__)

TIMEOUT = 30


class MpesaError(Exception):
    """Raised with a message that is safe to show to the buyer."""


DEFAULT_INVOICE_NUMBER = '7932911-Maduka Hub T/A Kim Technologies'


def is_configured():
    return all(os.getenv(name) for name in (
        'KCB_CONSUMER_KEY', 'KCB_CONSUMER_SECRET', 'KCB_BASE_URL',
    ))


def normalize_phone(value):
    """Return 2547XXXXXXXX / 2541XXXXXXXX, or None when the number is not valid."""
    phone = re.sub(r'[\s-]', '', value or '')
    if phone.startswith('+'):
        phone = phone[1:]
    if phone.startswith('0'):
        phone = '254' + phone[1:]
    return phone if re.fullmatch(r'254[17]\d{8}', phone) else None


def get_access_token():
    client_id = os.getenv('KCB_CONSUMER_KEY')
    client_secret = os.getenv('KCB_CONSUMER_SECRET')
    base_url = os.getenv('KCB_BASE_URL')

    if not client_id or not client_secret or not base_url:
        return None

    auth_value = base64.b64encode(f"{client_id}:{client_secret}".encode()).decode()
    token_url = os.getenv('KCB_TOKEN_URL') or f"{base_url.rstrip('/')}/token"
    parsed_url = urlsplit(token_url)
    query = parse_qs(parsed_url.query)
    query.pop('grant_type', None)
    token_url = urlunsplit((
        parsed_url.scheme,
        parsed_url.netloc,
        parsed_url.path,
        urlencode(query, doseq=True),
        parsed_url.fragment,
    ))

    headers = {
        'Content-Type': 'application/x-www-form-urlencoded',
        'Authorization': f'Basic {auth_value}'
    }
    try:
        response = requests.post(
            token_url,
            headers=headers,
            params={'grant_type': 'client_credentials'},
            timeout=TIMEOUT,
        )
        if response.status_code == 200:
            access_token = response.json().get('access_token')
            if access_token:
                return access_token
            logger.error('KCB token response did not contain an access token')
        else:
            logger.error('KCB token request failed: status=%s', response.status_code)
    except (requests.RequestException, ValueError):
        logger.exception('KCB token request failed')
        return None

    return None



def stk_push(phone, amount, callback_url, description='Maduka Hub order'):
    """Send the STK Push prompt. Returns (merchant_request_id, checkout_request_id)."""
    token = get_access_token()
    if not token:
        raise MpesaError('Could not reach the payment service. Please try again.')

    payload = {
        'phoneNumber': phone,
        'amount': str(math.ceil(amount)),
        'invoiceNumber': os.getenv('KCB_INVOICE_NUMBER') or DEFAULT_INVOICE_NUMBER,
        'sharedShortCode': True,
        'orgShortCode': os.getenv('KCB_ORG_SHORTCODE', ''),
        'orgPassKey': os.getenv('KCB_ORG_PASSKEY', ''),
        'callbackUrl': callback_url,
        'transactionDescription': description,
    }
    url = f"{os.getenv('KCB_BASE_URL', '').rstrip('/')}/mm/api/request/1.0.0/stkpush"
    try:
        response = requests.post(
            url,
            headers={'Authorization': f'Bearer {token}', 'Content-Type': 'application/json'},
            json=payload,
            timeout=TIMEOUT,
        )
        body = response.json()
    except (requests.RequestException, ValueError):
        logger.exception('KCB STK push request failed')
        raise MpesaError('Could not reach the payment service. Please try again.')

    data = body.get('response') or {}
    if response.status_code == 200 and str(data.get('ResponseCode')) == '0':
        return data.get('MerchantRequestID', ''), data.get('CheckoutRequestID', '')

    logger.error('KCB STK push rejected: status=%s code=%s', response.status_code, data.get('ResponseCode'))
    raise MpesaError(data.get('ResponseDescription') or 'The M-Pesa request was not accepted. Please try again.')


def parse_callback(payload):
    """Flatten the Daraja style callback body into a dict."""
    callback = (payload.get('Body') or {}).get('stkCallback') or {}
    items = {}
    for item in (callback.get('CallbackMetadata') or {}).get('Item') or []:
        items[item.get('Name')] = item.get('Value')

    transaction_date = None
    raw_date = items.get('TransactionDate')
    if raw_date:
        try:
            parsed = datetime.strptime(str(raw_date), '%Y%m%d%H%M%S')
            transaction_date = timezone.make_aware(parsed)
        except ValueError:
            pass

    return {
        'result_code': callback.get('ResultCode'),
        'result_desc': callback.get('ResultDesc', ''),
        'merchant_request_id': callback.get('MerchantRequestID', ''),
        'checkout_request_id': callback.get('CheckoutRequestID', ''),
        'amount': items.get('Amount'),
        'receipt_number': items.get('MpesaReceiptNumber') or '',
        'transaction_date': transaction_date,
    }