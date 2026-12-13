"""KCB Buni M-Pesa STK Push client."""
import base64
import logging
import math
import os
import re
from datetime import datetime
from urllib.parse import parse_qs, urlsplit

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
    if token_url.rstrip('/').endswith('/authorize'):
        token_url = f"{base_url.rstrip('/')}/token"
    parsed_url = urlsplit(token_url)
    params = parse_qs(parsed_url.query, keep_blank_values=True)
    params['grant_type'] = ['client_credentials']
    url = parsed_url._replace(query='').geturl()

    headers = {
        'Content-Type': 'application/x-www-form-urlencoded',
        'Authorization': f'Basic {auth_value}',
        'Accept': 'application/json',
        'User-Agent': 'Maduka-Hub/1.0',
    }
    try:
        response = requests.post(
            url,
            params=params,
            headers=headers,
            timeout=TIMEOUT,
        )
    except requests.RequestException:
        logger.exception(
            'KCB access-token request failed: host=%s path=%s',
            parsed_url.hostname,
            parsed_url.path,
        )
        return None

    if response.status_code != 200:
        try:
            response_data = response.json()
        except ValueError:
            response_data = {}
        error_code = ''
        error_detail = ''
        if isinstance(response_data, dict):
            error_code = (
                response_data.get('error')
                or response_data.get('code')
                or response_data.get('ResponseCode')
                or ''
            )
            error_detail = (
                response_data.get('error_description')
                or response_data.get('message')
                or response_data.get('detail')
                or response_data.get('title')
                or ''
            )
        if not error_detail:
            error_detail = response.text
        error_detail = str(error_detail)
        for credential in (client_id, client_secret, auth_value):
            if credential:
                error_detail = error_detail.replace(credential, '[REDACTED]')
        error_detail = re.sub(r'[\r\n\t]+', ' ', error_detail)[:300]
        cf_ray = response.headers.get('CF-Ray', '')
        logger.error(
            'KCB access-token request rejected: status=%s error=%s detail=%s host=%s path=%s cf_ray=%s',
            response.status_code,
            str(error_code)[:100],
            error_detail,
            parsed_url.hostname,
            parsed_url.path,
            cf_ray,
        )
        return None

    try:
        response_data = response.json()
    except ValueError:
        logger.error(
            'KCB access-token response was not valid JSON: host=%s path=%s',
            parsed_url.hostname,
            parsed_url.path,
        )
        return None

    if not isinstance(response_data, dict):
        logger.error(
            'KCB access-token response was not a JSON object: host=%s path=%s',
            parsed_url.hostname,
            parsed_url.path,
        )
        return None

    token = response_data.get('access_token')
    if not token:
        logger.error(
            'KCB access-token response is missing access_token: fields=%s host=%s path=%s',
            sorted(response_data.keys()),
            parsed_url.hostname,
            parsed_url.path,
        )
    return token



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
            headers={
                'Authorization': f'Bearer {token}',
                'Content-Type': 'application/json',
                'Accept': 'application/json',
                'User-Agent': 'Maduka-Hub/1.0',
            },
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