from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('marketplace/', views.marketplace, name='marketplace'),
    path('projects/', views.project_list, name='project_list'),
    path('projects/<int:pk>/', views.project_detail, name='project_detail'),
    path('projects/<int:pk>/purchase/', views.purchase_project, name='purchase_project'),
    path('projects/<int:pk>/download/<str:file_type>/', views.download_file, name='download_file'),
    path('login/', views.custom_login_view, name='login'),
    path('register/', views.register, name='register'),
    path('my-purchases/', views.my_purchases, name='my_purchases'),
    path('profile/', views.profile, name='profile'),
    
    # Vendor URLs
    path('vendor/dashboard/', views.vendor_dashboard, name='vendor_dashboard'),
    path('vendor/projects/', views.vendor_projects, name='vendor_projects'),
    path('vendor/projects/create/', views.create_project, name='create_project'),
    path('vendor/projects/<int:project_id>/edit/', views.edit_project, name='edit_project'),
    path('vendor/purchase-requests/', views.vendor_purchase_requests, name='vendor_purchase_requests'),
    
    # Admin URLs
    path('admin-dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('admin-create-vendor/', views.create_vendor, name='create_vendor'),
    path('admin-purchase-requests/', views.admin_purchase_requests, name='admin_purchase_requests'),
    path('admin-user-management/', views.admin_user_management, name='admin_user_management'),
    path('admin-user-action/<int:user_id>/', views.admin_user_action, name='admin_user_action'),
    path('manage-users/', views.manage_users, name='manage_users'),
    path('withdraw-project/<int:project_id>/', views.withdraw_project, name='withdraw_project'),
    
    # Purchase Management
    path('purchase/<int:purchase_id>/update/', views.update_purchase_status, name='update_purchase_status'),
    path('purchase/<int:purchase_id>/back/', views.back_purchase, name='back_purchase'),
    
    # Vendor Sold Projects
    path('vendor/sold-projects/', views.vendor_sold_projects, name='vendor_sold_projects'),
]
