from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password


class RegisterForm(UserCreationForm):
    email = forms.EmailField(required=True)

    class Meta:
        model = User
        fields = ['username', 'email', 'password1', 'password2']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Label dan placeholder ditulis di sini. Tanpa label eksplisit Django
        # menurunkannya dari nama field, jadi form berbahasa Indonesia ini
        # menampilkan "Password1" dan "Password2".
        specs = {
            'username': ('Username', 'Pilih username', 'username'),
            'email': ('Email', 'nama@email.com', 'email'),
            'password1': ('Kata sandi', 'Minimal 8 karakter', 'new-password'),
            'password2': ('Ulangi kata sandi', 'Ketik ulang kata sandinya', 'new-password'),
        }
        for name, (label, placeholder, autocomplete) in specs.items():
            self.fields[name].label = label
            self.fields[name].widget.attrs.update({
                'placeholder': placeholder,
                'autocomplete': autocomplete,
            })
            self.fields[name].help_text = ''

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('Email ini sudah terdaftar.')
        return email


class LoginForm(forms.Form):
    # Namanya tetap identifier karena field ini memang menerima username
    # maupun email, dan view-nya mencari keduanya. Yang dilihat pengguna
    # adalah labelnya, dan "Identifier" bukan kata yang dipakai orang.
    # Placeholder-nya menyebut email supaya yang hanya ingat emailnya tidak
    # mengira harus punya username.
    identifier = forms.CharField(
        label='Username',
        widget=forms.TextInput(attrs={
            'placeholder': 'Username atau email kamu',
            'autocomplete': 'username',
        })
    )
    password = forms.CharField(
        label='Kata sandi',
        widget=forms.PasswordInput(attrs={
            'placeholder': 'Kata sandimu',
            'autocomplete': 'current-password',
        })
    )
    remember = forms.BooleanField(label='Ingat saya', required=False)


class ForgotPasswordForm(forms.Form):
    email = forms.EmailField(
        label='Email',
        widget=forms.EmailInput(attrs={
            'placeholder': 'Email yang kamu pakai mendaftar',
            'autocomplete': 'email',
        })
    )


class OtpForm(forms.Form):
    code = forms.CharField(
        label='Kode enam digit',
        min_length=6,
        max_length=6,
        widget=forms.TextInput(attrs={
            'placeholder': '000000',
            'inputmode': 'numeric',
            'autocomplete': 'one-time-code',
            'maxlength': '6',
            'style': 'text-align:center;letter-spacing:0.6em;font-weight:800;font-size:1.5rem;',
        })
    )

    def clean_code(self):
        code = self.cleaned_data['code'].strip()
        if not code.isdigit():
            raise forms.ValidationError('Kode harus berupa 6 digit angka.')
        return code


class NewPasswordForm(forms.Form):
    password1 = forms.CharField(
        label='Kata sandi baru',
        widget=forms.PasswordInput(attrs={
            'placeholder': 'Minimal 8 karakter',
            'autocomplete': 'new-password',
        })
    )
    password2 = forms.CharField(
        label='Ulangi kata sandi baru',
        widget=forms.PasswordInput(attrs={
            'placeholder': 'Ketik ulang kata sandinya',
            'autocomplete': 'new-password',
        })
    )

    def __init__(self, user, *args, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned = super().clean()
        password1 = cleaned.get('password1')
        password2 = cleaned.get('password2')
        if password1 and password2:
            if password1 != password2:
                self.add_error('password2', 'Konfirmasi password tidak sama.')
            else:
                try:
                    validate_password(password1, self.user)
                except forms.ValidationError as error:
                    self.add_error('password1', error)
        return cleaned
