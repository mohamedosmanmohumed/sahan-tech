from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth import login, authenticate
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.contrib.auth.models import User
from django.contrib import messages
from django.http import HttpResponse, Http404
from django.core.paginator import Paginator
from django.db.models import Q, Avg
from django.views.decorators.http import require_POST
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.urls import reverse
import json
import os
from .models import Project, Category, Purchase, UserProfile, ProjectFile, Review, ProjectWithdrawal
from .forms import ProjectForm, VendorCreationForm, ProjectFileForm, PurchaseForm
import uuid
from django.utils import timezone
from django.http import HttpResponseForbidden

# Helper functions for role checking
def is_vendor(user):
    try:
        return user.userprofile.user_type == 'vendor'
    except UserProfile.DoesNotExist:
        return False

def is_admin(user):
    return user.is_staff or user.is_superuser

def home(request):
    """Landing page - always redirect to login"""
    return redirect('login')

def marketplace(request):
    """Marketplace home page for customers after login"""
    if not request.user.is_authenticated:
        return redirect('login')
    
    # Get featured projects (latest 6)
    featured_projects = Project.objects.filter(status='active').select_related('category', 'seller')[:6]
    
    # Get categories with project count
    categories = Category.objects.all()
    
    # Get user stats
    total_projects = Project.objects.filter(status='active').count()
    total_users = User.objects.count()
    
    context = {
        'featured_projects': featured_projects,
        'categories': categories,
        'total_projects': total_projects,
        'total_users': total_users,
    }
    return render(request, 'projects/home.html', context)

def project_list(request):
    """List all projects with filtering and search"""
    projects = Project.objects.filter(status='active').select_related('category', 'seller')
    
    # Search functionality
    search_query = request.GET.get('search', '')
    if search_query:
        projects = projects.filter(
            Q(title__icontains=search_query) |
            Q(description__icontains=search_query) |
            Q(technologies_used__icontains=search_query)
        )
    
    # Category filter
    category_id = request.GET.get('category', '')
    if category_id:
        projects = projects.filter(category_id=category_id)
    
    # Price range filter
    min_price = request.GET.get('min_price', '')
    max_price = request.GET.get('max_price', '')
    if min_price:
        projects = projects.filter(price__gte=min_price)
    if max_price:
        projects = projects.filter(price__lte=max_price)
    
    # Sorting
    sort_by = request.GET.get('sort', '-created_at')
    if sort_by in ['-created_at', 'price', '-price', 'title', '-views_count']:
        projects = projects.order_by(sort_by)
    
    # Pagination
    paginator = Paginator(projects, 12)  # 12 projects per page
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    # Get categories for filter dropdown
    categories = Category.objects.all()
    
    context = {
        'page_obj': page_obj,
        'categories': categories,
        'search_query': search_query,
        'selected_category': category_id,
        'min_price': min_price,
        'max_price': max_price,
        'sort_by': sort_by,
    }
    return render(request, 'projects/project_list.html', context)

def project_detail(request, pk):
    """Project detail page"""
    project = get_object_or_404(Project, pk=pk, status='active')
    
    # Increment view count
    project.views_count += 1
    project.save(update_fields=['views_count'])
    
    # Get project files
    project_files = project.files.all()
    
    # Get reviews
    reviews = project.reviews.all().select_related('reviewer')
    avg_rating = reviews.aggregate(Avg('rating'))['rating__avg']
    
    # Check if user has purchased this project (only completed and non-backed purchases count as owned)
    has_purchased = False
    pending_purchase = None
    if request.user.is_authenticated:
        purchase = Purchase.objects.filter(buyer=request.user, project=project).first()
        if purchase:
            # User only owns the project if payment is completed AND not backed
            has_purchased = purchase.payment_status == 'completed' and not purchase.is_backed
            if purchase.payment_status == 'pending':
                pending_purchase = purchase
    
    # Related projects
    related_projects = Project.objects.filter(
        category=project.category,
        status='active'
    ).exclude(pk=project.pk)[:4]
    
    context = {
        'project': project,
        'project_files': project_files,
        'reviews': reviews,
        'avg_rating': avg_rating,
        'has_purchased': has_purchased,
        'pending_purchase': pending_purchase,
        'related_projects': related_projects,
    }
    return render(request, 'projects/project_detail.html', context)

@login_required
def my_purchases(request):
    """Display user's purchase history"""
    purchases = Purchase.objects.filter(buyer=request.user).select_related('project').order_by('-created_at')
    
    context = {
        'purchases': purchases,
    }
    return render(request, 'projects/my_purchases.html', context)

@login_required
def purchase_project(request, pk):
    """Handle project purchase with checkout page"""
    project = get_object_or_404(Project, pk=pk, status='active')
    
    # Check if user already has a purchase for this project
    existing_purchase = Purchase.objects.filter(
        buyer=request.user, 
        project=project
    ).first()
    
    # If user already has a completed purchase, redirect to their purchases
    if existing_purchase and existing_purchase.payment_status == 'completed':
        messages.info(request, 'You have already purchased this project!')
        return redirect('my_purchases')
    
    if request.method == 'POST':
        form = PurchaseForm(request.POST, user=request.user)
        if form.is_valid():
            payment_method = form.cleaned_data['payment_method']
            full_name = form.cleaned_data['full_name']
            email = form.cleaned_data['email']
            phone = form.cleaned_data['phone']
            
            # Create or update purchase record
            if existing_purchase:
                # Update existing pending purchase
                purchase = existing_purchase
                purchase.payment_method = payment_method
                purchase.amount_paid = project.price  # Update price in case it changed
                messages.info(request, 'Updated your existing purchase request.')
            else:
                # Create new purchase record
                try:
                    transaction_id = str(uuid.uuid4())
                    purchase = Purchase.objects.create(
                        buyer=request.user,
                        project=project,
                        amount_paid=project.price,
                        transaction_id=transaction_id,
                        payment_method=payment_method,
                        payment_status='pending',
                        notes=f"Name: {full_name}, Email: {email}, Phone: {phone}"
                    )
                    messages.success(request, 'Purchase request created successfully!')
                except Exception as e:
                    messages.error(request, 'An error occurred while processing your purchase. Please try again.')
                    return redirect('project_detail', pk=project.pk)
            
            # Update user data in purchase notes
            purchase.notes = f"Name: {full_name}, Email: {email}, Phone: {phone}"
            purchase.save()
            
            # Handle mobile payment methods (Zaad and Edahab only)
            if payment_method in ['zaad', 'edahab']:
                # Generate USSD code
                if payment_method == 'zaad':
                    ussd_code = f"*880*634373630*{int(project.price)}#"
                else:  # edahab
                    ussd_code = f"*880*654373630*{int(project.price)}#"
                
                # For mobile payment, show USSD code and mark as pending for manual verification
                context = {
                    'project': project,
                    'purchase': purchase,
                    'ussd_code': ussd_code,
                    'payment_method': payment_method,
                    'amount': int(project.price),
                    'form': form,
                    'whatsapp_number': '+252634373630',
                }
                return render(request, 'projects/payment_ussd.html', context)
    else:
        form = PurchaseForm(user=request.user)
    
    # GET request - show checkout page
    context = {
        'project': project,
        'existing_purchase': existing_purchase,
        'form': form,
    }
    return render(request, 'projects/checkout.html', context)

@login_required
def download_file(request, pk, file_type):
    """Download project file (only for purchased projects)"""
    project = get_object_or_404(Project, pk=pk)
    
    # Check if user purchased the project and payment is completed
    purchase = Purchase.objects.filter(
        buyer=request.user, 
        project=project, 
        payment_status='completed'
    ).first()
    
    if not purchase:
        messages.error(request, "You need to purchase this project first to download files.")
        return redirect('project_detail', pk=pk)
    
    # Check download limits
    if not purchase.can_download():
        if purchase.download_count >= purchase.download_limit:
            messages.error(request, f"Download limit reached ({purchase.download_limit} downloads).")
        elif purchase.expires_at and purchase.expires_at < timezone.now():
            messages.error(request, "Download access has expired.")
        else:
            messages.error(request, "Download not available.")
        return redirect('my_purchases')
    
    # Get the file
    project_file = get_object_or_404(ProjectFile, project=project, file_type=file_type)
    
    # Increment download count
    purchase.download_count += 1
    purchase.save(update_fields=['download_count'])
    
    # Serve the file
    response = HttpResponse(project_file.file.read(), content_type='application/octet-stream')
    response['Content-Disposition'] = f'attachment; filename="{project_file.original_filename}"'
    return response

def register(request):
    """User registration"""
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        user_type = request.POST.get('user_type', 'student')
        company_name = request.POST.get('company_name', '')
        
        if form.is_valid():
            user = form.save()
            
            # Create user profile
            UserProfile.objects.create(
                user=user,
                user_type=user_type,
                company_name=company_name if user_type == 'enterprise' else ''
            )
            
            username = form.cleaned_data.get('username')
            messages.success(request, f'Account created for {username}!')
            
            # Auto login
            user = authenticate(username=user.username, password=form.cleaned_data['password1'])
            if user:
                login(request, user)
                return redirect('home')
    else:
        form = UserCreationForm()
    
    return render(request, 'registration/register.html', {'form': form})

# Vendor Projects List
@login_required
@user_passes_test(is_vendor)
def vendor_projects(request):
    projects = Project.objects.filter(seller=request.user).order_by('-created_at')
    
    paginator = Paginator(projects, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'page_obj': page_obj,
    }
    return render(request, 'projects/vendor_projects.html', context)

@login_required
def my_purchases(request):
    """User's purchased projects"""
    purchases = Purchase.objects.filter(buyer=request.user).select_related('project').order_by('-purchase_date')
    
    paginator = Paginator(purchases, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    return render(request, 'projects/my_purchases.html', {'page_obj': page_obj})

@login_required
def profile(request):
    """User profile page"""
    try:
        user_profile = request.user.userprofile
    except UserProfile.DoesNotExist:
        user_profile = UserProfile.objects.create(user=request.user)
    
    # Get user's projects if they're a seller
    user_projects = Project.objects.filter(seller=request.user).order_by('-created_at')
    
    # Get user's purchases
    user_purchases = Purchase.objects.filter(buyer=request.user).order_by('-purchase_date')[:5]
    
    context = {
        'user_profile': user_profile,
        'user_projects': user_projects,
        'user_purchases': user_purchases,
    }
    return render(request, 'projects/profile.html', context)

# Helper functions for role checking
def is_vendor(user):
    try:
        return user.userprofile.user_type == 'vendor'
    except UserProfile.DoesNotExist:
        return False

def is_admin(user):
    return user.is_staff or user.is_superuser

# Vendor Dashboard
@login_required
@user_passes_test(is_vendor)
def vendor_dashboard(request):
    try:
        user_profile = request.user.userprofile
    except UserProfile.DoesNotExist:
        user_profile = UserProfile.objects.create(user=request.user, user_type='vendor')
    
    vendor_projects = Project.objects.filter(seller=request.user).order_by('-created_at')
    total_projects = vendor_projects.count()
    active_projects = vendor_projects.filter(status='active').count()
    total_sales = Purchase.objects.filter(project__seller=request.user).count()
    total_revenue = sum(p.project.price for p in Purchase.objects.filter(project__seller=request.user))
    
    context = {
        'user_profile': user_profile,
        'vendor_projects': vendor_projects[:10],
        'total_projects': total_projects,
        'active_projects': active_projects,
        'total_sales': total_sales,
        'total_revenue': total_revenue,
    }
    return render(request, 'projects/vendor_dashboard.html', context)

# Admin Dashboard
@login_required
@user_passes_test(is_admin)
def admin_dashboard(request):
    total_users = User.objects.count()
    total_vendors = UserProfile.objects.filter(user_type='vendor').count()
    total_customers = UserProfile.objects.filter(user_type__in=['student', 'enterprise']).count()
    total_projects = Project.objects.count()
    total_sales = Purchase.objects.count()
    recent_vendors = UserProfile.objects.filter(user_type='vendor').order_by('-created_at')[:5]
    recent_projects = Project.objects.order_by('-created_at')[:5]
    
    context = {
        'total_users': total_users,
        'total_vendors': total_vendors,
        'total_customers': total_customers,
        'total_projects': total_projects,
        'total_sales': total_sales,
        'recent_vendors': recent_vendors,
        'recent_projects': recent_projects,
    }
    return render(request, 'projects/admin_dashboard.html', context)

# Create Vendor (Admin only)
@login_required
@user_passes_test(is_admin)
def create_vendor(request):
    if request.method == 'POST':
        form = VendorCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            UserProfile.objects.create(
                user=user,
                user_type='vendor',
                company_name=form.cleaned_data.get('company_name'),
                phone=form.cleaned_data.get('phone'),
                bio=form.cleaned_data.get('bio')
            )
            messages.success(request, f'Vendor account created successfully for {user.username}')
            return redirect('admin_dashboard')
    else:
        form = VendorCreationForm()
    
    return render(request, 'projects/create_vendor.html', {'form': form})

# Create/Edit Project (Vendor only)
@login_required
@user_passes_test(is_vendor)
def create_project(request):
    if request.method == 'POST':
        form = ProjectForm(request.POST, request.FILES)
        if form.is_valid():
            project = form.save(commit=False)
            project.seller = request.user
            project.save()
            messages.success(request, 'Project created successfully!')
            return redirect('vendor_dashboard')
    else:
        form = ProjectForm()
    
    return render(request, 'projects/create_project.html', {'form': form})

@login_required
@user_passes_test(is_vendor)
def edit_project(request, project_id):
    project = get_object_or_404(Project, id=project_id, seller=request.user)
    
    if request.method == 'POST':
        form = ProjectForm(request.POST, request.FILES, instance=project)
        if form.is_valid():
            form.save()
            messages.success(request, 'Project updated successfully!')
            return redirect('vendor_dashboard')
    else:
        form = ProjectForm(instance=project)
    
    return render(request, 'projects/edit_project.html', {'form': form, 'project': project})

def custom_login_view(request):
    """Custom login view - always shows login page as landing page"""
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            username = form.cleaned_data.get('username')
            password = form.cleaned_data.get('password')
            user = authenticate(username=username, password=password)
            if user is not None:
                login(request, user)
                messages.success(request, f'Welcome back, {user.get_full_name() or user.username}!')
                return redirect_user_by_role(user)
    else:
        form = AuthenticationForm()
    
    # Always show login page, even if user is already authenticated
    return render(request, 'registration/login.html', {'form': form})

def redirect_user_by_role(user):
    """Redirect user based on their role"""
    try:
        if user.is_staff or user.is_superuser:
            return redirect('admin_dashboard')
        
        user_profile = user.userprofile
        if user_profile.user_type == 'vendor':
            return redirect('vendor_dashboard')
        else:
            # Customer users (student/enterprise) go to marketplace
            return redirect('marketplace')
    except UserProfile.DoesNotExist:
        # Create profile for users without one and redirect to marketplace
        UserProfile.objects.create(user=user, user_type='student')
        return redirect('marketplace')

@login_required
def profile(request):
    """User profile page"""
    try:
        user_profile = request.user.userprofile
    except UserProfile.DoesNotExist:
        user_profile = UserProfile.objects.create(user=request.user)
    
    # Redirect based on user type
    if user_profile.user_type == 'vendor':
        return redirect('vendor_dashboard')
    elif request.user.is_staff:
        return redirect('admin_dashboard')
    
    user_projects = Project.objects.filter(seller=request.user)[:5]
    # In the profile view, change:
    # recent_purchases = Purchase.objects.filter(user=request.user)
    # to:
    recent_purchases = Purchase.objects.filter(buyer=request.user).order_by('-created_at')[:5]
    
    context = {
        'user_profile': user_profile,
        'user_projects': user_projects,
        'recent_purchases': recent_purchases,
    }
    return render(request, 'projects/profile.html', context)

@login_required
@user_passes_test(is_vendor)
def vendor_purchase_requests(request):
    """View purchase requests for vendor's projects"""
    vendor_projects = Project.objects.filter(seller=request.user)
    purchase_requests = Purchase.objects.filter(
        project__in=vendor_projects,
        payment_status='pending'
    ).select_related('buyer', 'project').order_by('-purchase_date')
    
    context = {
        'purchase_requests': purchase_requests,
    }
    return render(request, 'projects/vendor_purchase_requests.html', context)

@login_required
@user_passes_test(is_admin)
def admin_purchase_requests(request):
    """View all purchase requests for admin"""
    purchase_requests = Purchase.objects.filter(
        payment_status='pending'
    ).select_related('buyer', 'project').order_by('-purchase_date')
    
    context = {
        'purchase_requests': purchase_requests,
    }
    return render(request, 'projects/admin_purchase_requests.html', context)

@login_required
@require_POST
def update_purchase_status(request, purchase_id):
    """Update purchase status (approve/reject) - for vendors and admins"""
    purchase = get_object_or_404(Purchase, id=purchase_id)
    
    # Check permissions
    is_vendor_owner = is_vendor(request.user) and purchase.project.seller == request.user
    is_admin_user = is_admin(request.user)
    
    if not (is_vendor_owner or is_admin_user):
        messages.error(request, 'You do not have permission to update this purchase.')
        return redirect('marketplace')
    
    action = request.POST.get('action')
    
    if action == 'approve':
        purchase.payment_status = 'completed'
        purchase.payment_reference = f"VERIFIED_{uuid.uuid4().hex[:12].upper()}"
        purchase.save()
        
        # Increment download count
        purchase.project.downloads_count += 1
        purchase.project.save(update_fields=['downloads_count'])
        
        messages.success(request, f'Purchase approved for {purchase.buyer.username}')
    elif action == 'reject':
        purchase.payment_status = 'failed'
        purchase.save()
        messages.success(request, f'Purchase rejected for {purchase.buyer.username}')
    
    # Redirect back to appropriate dashboard
    if is_admin_user:
        return redirect('admin_purchase_requests')
    else:
        return redirect('vendor_purchase_requests')


@login_required
@user_passes_test(lambda u: u.is_superuser)
def admin_user_management(request):
    users = User.objects.all().exclude(id=request.user.id)
    
    if request.method == 'POST':
        user_id = request.POST.get('user_id')
        action = request.POST.get('action')
        
        if user_id and action:
            try:
                user = User.objects.get(id=user_id)
                if action == 'terminate':
                    user.is_active = False
                    messages.success(request, f'User {user.username} has been terminated.')
                elif action == 'activate':
                    user.is_active = True
                    messages.success(request, f'User {user.username} has been activated.')
                elif action == 'delete':
                    username = user.username
                    user.delete()
                    messages.success(request, f'User {username} has been deleted.')
                    return redirect('admin_user_management')
                user.save()
            except User.DoesNotExist:
                messages.error(request, 'User not found.')
    
    return render(request, 'projects/manage_users.html', {'users': users})

@login_required
@user_passes_test(lambda u: u.is_superuser)
def admin_user_action(request, user_id):
    if request.method == 'POST':
        action = request.POST.get('action')
        try:
            user = User.objects.get(id=user_id)
            if action == 'deactivate':
                user.is_active = False
                user.save()
                messages.success(request, f'User {user.username} has been deactivated.')
            elif action == 'activate':
                user.is_active = True
                user.save()
                messages.success(request, f'User {user.username} has been activated.')
            elif action == 'delete':
                username = user.username
                user.delete()
                messages.success(request, f'User {username} has been deleted.')
        except User.DoesNotExist:
            messages.error(request, 'User not found.')
    
    return redirect('admin_user_management')

@login_required
@user_passes_test(lambda u: u.is_superuser)
def manage_users(request):
    users = User.objects.all().order_by('-date_joined')
    
    if request.method == 'POST':
        user_id = request.POST.get('user_id')
        action = request.POST.get('action')
        
        if user_id and action:
            try:
                user = User.objects.get(id=user_id)
                if action == 'terminate':
                    user.is_active = False
                    messages.success(request, f'User {user.username} has been terminated.')
                elif action == 'activate':
                    user.is_active = True
                    messages.success(request, f'User {user.username} has been activated.')
                elif action == 'delete':
                    username = user.username
                    user.delete()
                    messages.success(request, f'User {username} has been deleted.')
                    return redirect('manage_users')
                user.save()
            except User.DoesNotExist:
                messages.error(request, 'User not found.')
    
    return render(request, 'projects/manage_users.html', {'users': users})


# Project Backing (Refund) Views
@login_required
@require_POST
def back_purchase(request, purchase_id):
    """Back/refund a purchase (vendor or admin only)"""
    purchase = get_object_or_404(Purchase, id=purchase_id)
    
    # Check permissions
    is_vendor_owner = is_vendor(request.user) and purchase.project.seller == request.user
    is_admin_user = is_admin(request.user)
    
    if not (is_vendor_owner or is_admin_user):
        messages.error(request, 'You do not have permission to back this purchase.')
        return redirect('marketplace')
    
    # Only back completed purchases
    if purchase.payment_status != 'completed':
        messages.error(request, 'Only completed purchases can be backed.')
        return redirect('admin_purchase_requests' if is_admin_user else 'vendor_purchase_requests')
    
    # Back the purchase
    purchase.is_backed = True
    purchase.backed_date = timezone.now()
    purchase.backed_by = request.user
    purchase.payment_status = 'refunded'  # Add new status
    purchase.save()
    
    # Decrease download count for the project
    if purchase.project.downloads_count > 0:
        purchase.project.downloads_count -= 1
        purchase.project.save(update_fields=['downloads_count'])
    
    messages.success(request, f'Purchase has been backed. Customer {purchase.buyer.username} no longer owns this project.')
    
    # Redirect back to appropriate dashboard
    if is_admin_user:
        return redirect('admin_purchase_requests')
    else:
        return redirect('vendor_purchase_requests')


@login_required
def vendor_sold_projects(request):
    """View for vendors to see their sold projects and manage them"""
    if not is_vendor(request.user):
        messages.error(request, 'Access denied. Vendors only.')
        return redirect('home')
    
    # Get vendor's projects with completed purchases
    vendor_projects = Project.objects.filter(seller=request.user)
    sold_purchases = Purchase.objects.filter(
        project__in=vendor_projects,
        payment_status='completed'
    ).select_related('buyer', 'project').order_by('-purchase_date')
    
    context = {'sold_purchases': sold_purchases}
    return render(request, 'projects/vendor_sold_projects.html', context)


@login_required
@user_passes_test(is_admin)
def admin_sold_projects(request):
    """Admin view to see all sold projects and manage them"""
    sold_purchases = Purchase.objects.filter(
        payment_status='completed'
    ).select_related('buyer', 'project', 'project__seller').order_by('-purchase_date')
    
    context = {'sold_purchases': sold_purchases}
    return render(request, 'projects/admin_sold_projects.html', context)

@login_required
def withdraw_project(request, project_id):
    project = get_object_or_404(Project, id=project_id)
    
    # Check if user is admin or the vendor of the project
    # In the withdraw_project view, change:
    # if not (request.user.is_superuser or request.user == project.vendor):
    # to:
    if not (request.user.is_superuser or request.user == project.seller):
        return HttpResponseForbidden()
    
    if request.method == 'POST':
        reason = request.POST.get('reason')
        project.is_withdrawn = True
        project.withdrawal_date = timezone.now()
        project.save()
        
        ProjectWithdrawal.objects.create(
            project=project,
            withdrawn_by=request.user,
            reason=reason
        )
        
        messages.success(request, 'Project has been withdrawn successfully.')
        return redirect('project_list')
        
    return render(request, 'projects/withdraw_project.html', {'project': project})
