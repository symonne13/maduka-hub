from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

User=get_user_model()

class SignupForm(forms.Form):
     full_name=forms.CharField(max_length=150)
     phone=forms.CharField(max_length=15)
     email=forms.EmailField()
     password=forms.CharField(widget=forms.PasswordInput)
     confrim_password=forms.CharField(widget=forms.PasswordInput)
     
     def clean_email(self):
         email=self.cleaned_data['email'].lower()
         if User.objects.filter(email__iexact=email).exists():
             raise ValidationError('An account with this email already exists.')
         return email
     
     def clean(self):
         cleaned=super().clean()
         p1=cleaned.get('password')
         p2=cleaned.get('confirm_password')
         
         if p1 and p2 and p1 !=p2:
             self.add_error('confirm_password', 'Passwords do not match.')
             
         if p1:
             try:
                 validate_password(p1)
             except ValidationError as error:
                 self.add('password', error)
         return cleaned
     
     class LoginForm(forms.Form):
         email=forms.EmailField()
         password=forms.CharField(widget=forms.PasswordInput)        