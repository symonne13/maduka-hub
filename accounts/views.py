from django.contrib.auth import authenticate, get_user_model, login, logout
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from.forms import LoginForm, SignupForm

User=


def login_view(request):
    return render(request, 'accounts/login.html')


def signup_view(request):
    return render(request, 'accounts/signup.html')