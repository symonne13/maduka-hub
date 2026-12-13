from django import forms
from django.contrib.auth.forms import PasswordResetForm, SetPasswordForm
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

User = get_user_model()

PASSWORD_INPUT_CLASS = (
    'w-full border border-gray-300 rounded-lg px-4 py-2 '
    'focus:outline-none focus:ring-2 focus:ring-brand'
)


class StyledPasswordResetForm(PasswordResetForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['email'].widget.attrs.update({
            'class': PASSWORD_INPUT_CLASS,
            'placeholder': 'you@example.com',
            'autocomplete': 'email',
        })


class StyledSetPasswordForm(SetPasswordForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.update({
                'class': PASSWORD_INPUT_CLASS,
                'autocomplete': 'new-password',
            })


class SignupForm(forms.Form):
    full_name = forms.CharField(max_length=150)
    phone = forms.CharField(max_length=15)
    email = forms.EmailField()
    password = forms.CharField(widget=forms.PasswordInput)
    confirm_password = forms.CharField(widget=forms.PasswordInput)

    def clean_email(self):
        email = self.cleaned_data['email'].lower()
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError('An account with this email already exists.')
        return email

    def clean(self):
        cleaned = super().clean()
        p1 = cleaned.get('password')
        p2 = cleaned.get('confirm_password')

        if p1 and p2 and p1 != p2:
            self.add_error('confirm_password', 'Passwords do not match.')

        if p1:
            try:
                validate_password(p1)
            except ValidationError as error:
                self.add_error('password', error)

        return cleaned


class LoginForm(forms.Form):
    email = forms.EmailField()
    password = forms.CharField(widget=forms.PasswordInput)