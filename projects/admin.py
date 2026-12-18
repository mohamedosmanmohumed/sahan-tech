from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import User
from .models import UserProfile, Category, Project, ProjectFile, Purchase, Review

# Inline admin for UserProfile
class UserProfileInline(admin.StackedInline):
    model = UserProfile
    can_delete = False
    verbose_name_plural = 'Profile'

# Extend User admin
class UserAdmin(BaseUserAdmin):
    inlines = (UserProfileInline,)

# Re-register UserAdmin
admin.site.unregister(User)
admin.site.register(User, UserAdmin)

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'description', 'created_at']
    search_fields = ['name']
    list_filter = ['created_at']

class ProjectFileInline(admin.TabularInline):
    model = ProjectFile
    extra = 0
    readonly_fields = ['file_size', 'uploaded_at']

@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ['title', 'seller', 'category', 'price', 'status', 'views_count', 'downloads_count', 'created_at']
    list_filter = ['status', 'category', 'created_at']
    search_fields = ['title', 'description', 'seller__username']
    readonly_fields = ['views_count', 'downloads_count', 'created_at', 'updated_at']
    inlines = [ProjectFileInline]
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('title', 'short_description', 'description', 'price', 'category', 'seller', 'status', 'thumbnail')
        }),
        ('Project Details', {
            'fields': ('technologies_used', 'features', 'requirements')
        }),
        ('Statistics', {
            'fields': ('views_count', 'downloads_count', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

@admin.register(ProjectFile)
class ProjectFileAdmin(admin.ModelAdmin):
    list_display = ['project', 'file_type', 'original_filename', 'get_file_size_display', 'uploaded_at']
    list_filter = ['file_type', 'uploaded_at']
    search_fields = ['project__title', 'original_filename']
    readonly_fields = ['file_size', 'uploaded_at']

@admin.register(Purchase)
class PurchaseAdmin(admin.ModelAdmin):
    list_display = ['buyer', 'project', 'amount_paid', 'purchase_date', 'transaction_id']
    list_filter = ['purchase_date']
    search_fields = ['buyer__username', 'project__title', 'transaction_id']
    readonly_fields = ['purchase_date']

@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ['project', 'reviewer', 'rating', 'created_at']
    list_filter = ['rating', 'created_at']
    search_fields = ['project__title', 'reviewer__username']
    readonly_fields = ['created_at']
