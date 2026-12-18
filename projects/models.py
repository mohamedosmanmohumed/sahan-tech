from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator
from django.urls import reverse
from django.utils import timezone
import os

class UserProfile(models.Model):
    USER_TYPES = [
        ('student', 'Student'),
        ('enterprise', 'Enterprise'),
        ('vendor', 'Project Vendor'),
    ]
    
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    user_type = models.CharField(max_length=20, choices=USER_TYPES, default='student')
    company_name = models.CharField(max_length=200, blank=True, null=True)
    phone = models.CharField(max_length=20, blank=True, null=True)
    bio = models.TextField(blank=True, null=True)
    profile_picture = models.ImageField(upload_to='profiles/', blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"{self.user.username} - {self.get_user_type_display()}"

class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    icon = models.CharField(max_length=50, default='fas fa-folder')  # FontAwesome icon class
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        verbose_name_plural = "Categories"
    
    def __str__(self):
        return self.name

class Project(models.Model):
    STATUS_CHOICES = [
        ('active', 'Active'),
        ('sold', 'Sold'),
        ('draft', 'Draft'),
        ('archived', 'Archived'),
    ]
    
    TARGET_AUDIENCE_CHOICES = [
        ('students', 'Students'),
        ('enterprises', 'Enterprises'),
        ('both', 'Students & Enterprises'),
    ]
    
    title = models.CharField(max_length=200)
    description = models.TextField()
    short_description = models.CharField(max_length=300, help_text="Brief description for card display")
    price = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name='projects')
    seller = models.ForeignKey(User, on_delete=models.CASCADE, related_name='projects')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
    target_audience = models.CharField(max_length=20, choices=TARGET_AUDIENCE_CHOICES, default='both', 
                                     help_text="Who is this project intended for?")
    
    # Project details
    technologies_used = models.CharField(max_length=500, help_text="Comma-separated list of technologies")
    features = models.TextField(help_text="Key features of the project")
    requirements = models.TextField(help_text="System requirements")
    
    # Metadata
    views_count = models.PositiveIntegerField(default=0)
    downloads_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    # SEO and display
    thumbnail = models.ImageField(upload_to='project_thumbnails/', blank=True, null=True)
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return self.title
    
    def get_absolute_url(self):
        return reverse('project_detail', kwargs={'pk': self.pk})
    
    def get_technologies_list(self):
        return [tech.strip() for tech in self.technologies_used.split(',') if tech.strip()]

def project_file_upload_path(instance, filename):
    return f'projects/{instance.project.id}/{filename}'

class ProjectFile(models.Model):
    FILE_TYPES = [
        ('zip', 'ZIP File'),
        ('database', 'Database File'),
        ('proposal', 'Proposal Document'),
        ('additional', 'Additional Information'),
    ]
    
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='files')
    file_type = models.CharField(max_length=20, choices=FILE_TYPES)
    file = models.FileField(upload_to=project_file_upload_path)
    original_filename = models.CharField(max_length=255)
    file_size = models.PositiveIntegerField(help_text="File size in bytes")
    description = models.CharField(max_length=500, blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ['project', 'file_type']
    
    def __str__(self):
        return f"{self.project.title} - {self.get_file_type_display()}"
    
    def get_file_size_display(self):
        """Return human-readable file size"""
        size = self.file_size
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size < 1024.0:
                return f"{size:.1f} {unit}"
            size /= 1024.0
        return f"{size:.1f} TB"

class Purchase(models.Model):
    PAYMENT_STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
        ('cancelled', 'Cancelled'),
        ('refunded', 'Refunded'),
    ]
    
    PAYMENT_METHOD_CHOICES = [
        ('card', 'Credit/Debit Card'),
        ('paypal', 'PayPal'),
        ('bank_transfer', 'Bank Transfer'),
        ('crypto', 'Cryptocurrency'),
        ('zaad', 'Zaad Service'),
        ('edahab', 'Edahab'),
    ]
    
    buyer = models.ForeignKey(User, on_delete=models.CASCADE, related_name='purchases')
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='purchases')
    purchase_date = models.DateTimeField(auto_now_add=True)
    amount_paid = models.DecimalField(max_digits=10, decimal_places=2)
    transaction_id = models.CharField(max_length=100, unique=True)
    payment_status = models.CharField(max_length=20, choices=PAYMENT_STATUS_CHOICES, default='pending')
    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHOD_CHOICES, default='card')
    payment_reference = models.CharField(max_length=200, blank=True, null=True)
    download_count = models.PositiveIntegerField(default=0)
    download_limit = models.PositiveIntegerField(default=5)  # Allow 5 downloads
    expires_at = models.DateTimeField(blank=True, null=True)  # Optional expiration
    notes = models.TextField(blank=True, null=True)
    is_backed = models.BooleanField(default=False)  # Track if purchase was backed/refunded
    backed_date = models.DateTimeField(blank=True, null=True)  # When it was backed
    backed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='backed_purchases')  # Who backed it
    
    class Meta:
        unique_together = ['buyer', 'project']
        ordering = ['-purchase_date']
    
    def __str__(self):
        return f"{self.buyer.username} - {self.project.title} ({self.payment_status})"
    
    def can_download(self):
        """Check if user can still download files"""
        if self.payment_status != 'completed':
            return False
        if self.download_limit and self.download_count >= self.download_limit:
            return False
        if self.expires_at and self.expires_at < timezone.now():
            return False
        return True
    
    def get_download_url(self, file_type):
        """Get secure download URL for file type"""
        if self.can_download():
            return reverse('download_file', kwargs={'pk': self.project.pk, 'file_type': file_type})
        return None

class Review(models.Model):
    RATING_CHOICES = [
        (1, '1 Star'),
        (2, '2 Stars'),
        (3, '3 Stars'),
        (4, '4 Stars'),
        (5, '5 Stars'),
    ]
    
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='reviews')
    reviewer = models.ForeignKey(User, on_delete=models.CASCADE, related_name='reviews')
    rating = models.IntegerField(choices=RATING_CHOICES)
    comment = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ['project', 'reviewer']
    
    def __str__(self):
        return f"{self.reviewer.username} - {self.project.title} ({self.rating} stars)"

class ProjectWithdrawal(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE)
    withdrawn_by = models.ForeignKey(User, on_delete=models.CASCADE)
    withdrawal_date = models.DateTimeField(auto_now_add=True)
    reason = models.TextField()
    
    class Meta:
        db_table = 'project_withdrawal'  # Changed from db_model to db_table
        verbose_name = 'Project Withdrawal'
        verbose_name_plural = 'Project Withdrawals'
