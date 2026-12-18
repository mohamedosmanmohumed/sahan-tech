from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from .models import Project, Category, UserProfile, Purchase

class VendorCreationForm(UserCreationForm):
    """Form for admin to create vendor accounts"""
    email = forms.EmailField(required=True)
    first_name = forms.CharField(max_length=30, required=True)
    last_name = forms.CharField(max_length=30, required=True)
    company_name = forms.CharField(max_length=200, required=True)
    phone = forms.CharField(max_length=20, required=False)
    bio = forms.CharField(widget=forms.Textarea(attrs={'rows': 3}), required=False)

    class Meta:
        model = User
        fields = ('username', 'first_name', 'last_name', 'email', 'password1', 'password2')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Add CSS classes to form fields
        for field_name, field in self.fields.items():
            field.widget.attrs['class'] = 'form-input'
            
        self.fields['company_name'].widget.attrs['class'] = 'form-input'
        self.fields['phone'].widget.attrs['class'] = 'form-input'
        self.fields['bio'].widget.attrs['class'] = 'form-textarea'

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        user.first_name = self.cleaned_data['first_name']
        user.last_name = self.cleaned_data['last_name']
        if commit:
            user.save()
        return user

class ProjectForm(forms.ModelForm):
    """Form for vendors to create/edit projects"""
    
    class Meta:
        model = Project
        fields = [
            'title', 'short_description', 'description', 'price', 'category', 'target_audience',
            'technologies_used', 'features', 'requirements', 'thumbnail', 'status'
        ]
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'Enter project title'}),
            'short_description': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'Brief description for card display'}),
            'description': forms.Textarea(attrs={'class': 'form-textarea', 'rows': 5, 'placeholder': 'Detailed project description'}),
            'price': forms.NumberInput(attrs={'class': 'form-input', 'min': '0', 'step': '0.01'}),
            'category': forms.Select(attrs={'class': 'form-select'}),
            'target_audience': forms.Select(attrs={'class': 'form-select'}),
            'technologies_used': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'e.g., Python, Django, React, MySQL'}),
            'features': forms.Textarea(attrs={'class': 'form-textarea', 'rows': 4, 'placeholder': 'Key features of your project'}),
            'requirements': forms.Textarea(attrs={'class': 'form-textarea', 'rows': 3, 'placeholder': 'System requirements'}),
            'thumbnail': forms.FileInput(attrs={'class': 'form-input', 'accept': 'image/*'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Set initial status to active for new projects
        if not self.instance.pk:
            self.fields['status'].initial = 'active'

class ProjectFileForm(forms.Form):
    """Form for uploading project files"""
    file_type = forms.ChoiceField(
        choices=[
            ('zip', 'ZIP Archive'),
            ('database', 'Database File'),
            ('proposal', 'Proposal Document'),
            ('additional', 'Additional Information'),
        ],
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    file = forms.FileField(
        widget=forms.FileInput(attrs={'class': 'form-input'})
    )
    description = forms.CharField(
        max_length=200,
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'File description (optional)'})
    )

class UserProfileForm(forms.ModelForm):
    """Form for editing user profiles"""
    
    class Meta:
        model = UserProfile
        fields = ['company_name', 'phone', 'bio', 'profile_picture']
        widgets = {
            'company_name': forms.TextInput(attrs={'class': 'form-input'}),
            'phone': forms.TextInput(attrs={'class': 'form-input'}),
            'bio': forms.Textarea(attrs={'class': 'form-textarea', 'rows': 4}),
            'profile_picture': forms.FileInput(attrs={'class': 'form-input', 'accept': 'image/*'}),
        }

class PurchaseForm(forms.Form):
    """Form for collecting user data during purchase"""
    PAYMENT_METHOD_CHOICES = [
        ('zaad', 'Zaad Service'),
        ('edahab', 'Edahab'),
    ]
    
    # User information
    full_name = forms.CharField(
        max_length=100,
        widget=forms.TextInput(attrs={
            'class': 'w-full px-4 py-3 bg-slate-700 border border-slate-600 rounded-lg text-white placeholder-slate-400 focus:ring-2 focus:ring-blue-500 focus:border-transparent',
            'placeholder': 'Enter your full name'
        })
    )
    
    email = forms.EmailField(
        widget=forms.EmailInput(attrs={
            'class': 'w-full px-4 py-3 bg-slate-700 border border-slate-600 rounded-lg text-white placeholder-slate-400 focus:ring-2 focus:ring-blue-500 focus:border-transparent',
            'placeholder': 'Enter your email address'
        })
    )
    
    phone = forms.CharField(
        max_length=20,
        widget=forms.TextInput(attrs={
            'class': 'w-full px-4 py-3 bg-slate-700 border border-slate-600 rounded-lg text-white placeholder-slate-400 focus:ring-2 focus:ring-blue-500 focus:border-transparent',
            'placeholder': 'Enter your phone number'
        })
    )
    
    # Payment method
    payment_method = forms.ChoiceField(
        choices=PAYMENT_METHOD_CHOICES,
        widget=forms.RadioSelect(attrs={'class': 'payment-method-radio'})
    )
    

    
    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        
        # Pre-fill user data if available
        if user:
            self.fields['full_name'].initial = user.get_full_name() or user.username
            self.fields['email'].initial = user.email
            try:
                profile = user.userprofile
                if profile.phone:
                    self.fields['phone'].initial = profile.phone
            except UserProfile.DoesNotExist:
                pass
