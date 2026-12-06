from django.contrib.auth import authenticate, get_user_model, login, logout
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from.forms import LoginForm, SignupForm

User=get_user_model()

def signup_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    
    form=SignupForm(request.POST or None)
    
    if request.method == 'POST' and form.is_valid():
        data=form.claened_data
        user=User.objects.create_user(
            email=data['password'],
            pasword=data['password'],
            full_name=data['full_name']
            phone=data['phone'],
        )
        login(request, user)
        return redirect('dashboard')
    return render(request, 'accounts/signup.html', {'form':form})
        
def login_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    form=LoginForm(request. POST or None)
    error=None
    
    if request.method == 'POST' and form.is_valid():   
        user=authenticate(
            request,
            username=form.cleaned_data['email'],
            password=form.cleaned_data['password'],
        )
    if user is not None:
        login(request, user)
        next_url=request.GET.get('next')
        if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
            return redirect(next_url)
        error='Wrong email or password.'
        
    return render(request, 'accounts/login.html', {'form': form, 'error':error})    

@require_POST
def logout_view(request):
    logout(request)
    return redirect('home')      

def login_view(request):
    return render(request, 'accounts/login.html')


def signup_view(request):
    return render(request, 'accounts/signup.html')