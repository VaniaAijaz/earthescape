
from django.contrib.auth.models import User, Group
from accounts.decorators import admin_required
from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib import messages
from alerts.emails import (
    send_analyst_activation_email,
    send_analyst_pending_email,
)


# ==========================================
# GENERAL LOGIN (ADMIN + ANALYST)
# ==========================================

def login_view(request):

    if request.user.is_authenticated:

        if request.user.is_superuser:
            return redirect("/admin/")

        if request.user.groups.filter(name="Analyst").exists():
            return redirect("/dashboard/")

        return redirect("/user/dashboard/")

    if request.method == "POST":

        username = request.POST.get("username")
        password = request.POST.get("password")

        user = authenticate(
            request,
            username=username,
            password=password
        )

        if user is not None:

            if user.is_superuser:
                login(request, user)
                return redirect("/admin/")

            elif user.groups.filter(name="Analyst").exists():
                login(request, user)
                return redirect("/dashboard/")

            elif user.groups.filter(name="User").exists():
                login(request, user)
                return redirect("/user/dashboard/")

            else:
                messages.error(
                    request,
                    "You are not authorized to access this system."
                )

        else:
            messages.error(
                request,
                "Invalid username or password."
            )

    return render(request, "login.html")


# ==========================================
# SEPARATE ADMIN LOGIN
# ==========================================

def admin_login_view(request):

    if request.user.is_authenticated and request.user.is_superuser:
        return redirect("/admin/")

    if request.method == "POST":

        username = request.POST.get("username")
        password = request.POST.get("password")

        user = authenticate(
            request,
            username=username,
            password=password
        )

        if user is not None and user.is_superuser:

            login(request, user)
            return redirect("/admin/")

        else:
            messages.error(
                request,
                "Invalid Admin credentials."
            )

    return render(request, "login.html")


# ==========================================
# LOGOUT
# ==========================================

def logout_view(request):

    logout(request)

    messages.success(
        request,
        "You have logged out successfully."
    )

    return redirect("login")


# ==========================================
# REGISTRATION
# ==========================================

def register_view(request):

    if request.user.is_authenticated:

        # Admin may stay on the register page (e.g. creating an
        # account on behalf of someone). Only non-admin users are
        # bounced to their own dashboards.
        if request.user.is_superuser:
            pass

        elif request.user.groups.filter(name="Analyst").exists():
            return redirect("/dashboard/")

        else:
            return redirect("/user/dashboard/")

    if request.method == "POST":

        full_name  = request.POST.get("full_name", "").strip()
        email      = request.POST.get("email", "").strip()
        username   = request.POST.get("username", "").strip()
        role       = request.POST.get("role", "user").strip()
        password1  = request.POST.get("password1", "")
        password2  = request.POST.get("password2", "")

        if not all([full_name, email, username, password1, password2]):
            messages.error(request, "All fields are required.")

        elif password1 != password2:
            messages.error(request, "Passwords do not match.")

        elif len(password1) < 8:
            messages.error(request, "Password must be at least 8 characters.")

        elif User.objects.filter(username=username).exists():
            messages.error(request, "Username already taken.")

        elif User.objects.filter(email=email).exists():
            messages.error(request, "Email already registered.")

        else:
            user = User.objects.create_user(
                username=username,
                email=email,
                password=password1,
                first_name=full_name.split()[0],
                last_name=" ".join(full_name.split()[1:]) if len(full_name.split()) > 1 else ""
            )

            if role == "analyst":
                # Analyst: admin approval required
                analyst_group, _ = Group.objects.get_or_create(name="Analyst")
                user.is_active = False
                user.groups.add(analyst_group)
                user.save()

                # Notify all admins that a new analyst is pending approval
                send_analyst_pending_email(user)

                messages.success(
                    request,
                    "Analyst account created! An admin will review and activate your account."
                )

            else:
                # Normal User: instant access
                user_group, _ = Group.objects.get_or_create(name="User")
                user.is_active = True
                user.groups.add(user_group)
                user.save()

                messages.success(
                    request,
                    "Account created successfully! Welcome to EarthScape."
                )

            # A logged-in admin who created the account goes to
            # user management.
            if request.user.is_authenticated and request.user.is_superuser:
                return redirect("user_management")

            # Normal users are logged in automatically and sent to
            # the landing page (nav will show their name).
            if role == "user" and user is not None and user.is_active:
                login(request, user)
                return redirect("/")

            # Analysts (pending approval) go back to the landing page
            # — they must wait for admin activation before signing in.
            return redirect("/")

    return render(request, "register.html")


# ==========================================
# ADMIN: USER MANAGEMENT
# ==========================================

@admin_required
def user_management(request):

    analyst_group, created = Group.objects.get_or_create(
        name="Analyst"
    )

    if request.method == "POST":

        username = request.POST.get("username")
        email = request.POST.get("email")
        password = request.POST.get("password")

        if not username or not email or not password:

            messages.error(
                request,
                "All fields are required."
            )

        elif User.objects.filter(username=username).exists():

            messages.error(
                request,
                "Username already exists."
            )

        else:

            analyst = User.objects.create_user(
                username=username,
                email=email,
                password=password
            )

            analyst.groups.add(analyst_group)

            messages.success(
                request,
                "New Analyst account created successfully!"
            )

    analysts = User.objects.filter(
        groups__name="Analyst"
    ).distinct().order_by("username")

    # Normal users (read-only dashboard users)
    normal_users = User.objects.filter(
        groups__name="User",
        is_superuser=False
    ).distinct().order_by("username")

    return render(
        request,
        "user_management.html",
        {
            "analysts": analysts,
            "normal_users": normal_users
        }
    )


# ==========================================
# ADMIN: ACTIVATE / DEACTIVATE NORMAL USER
# ==========================================

@admin_required
def toggle_user_status(request, user_id):

    if request.method == "POST":

        try:

            normal_user = User.objects.get(
                id=user_id,
                groups__name="User",
                is_superuser=False
            )

            if normal_user.is_active:

                normal_user.is_active = False

                messages.success(
                    request,
                    f"{normal_user.username} account deactivated successfully."
                )

            else:

                normal_user.is_active = True

                messages.success(
                    request,
                    f"{normal_user.username} account activated successfully."
                )

            normal_user.save()

        except User.DoesNotExist:

            messages.error(request, "User account not found.")

    return redirect("user_management")


# ==========================================
# ADMIN: DELETE NORMAL USER
# ==========================================

@admin_required
def delete_user(request, user_id):

    if request.method == "POST":

        try:

            normal_user = User.objects.get(
                id=user_id,
                groups__name="User",
                is_superuser=False
            )

            username = normal_user.username

            normal_user.delete()

            messages.success(
                request,
                f"{username} account deleted successfully."
            )

        except User.DoesNotExist:

            messages.error(request, "User account not found.")

    return redirect("user_management")


# ==========================================
# ADMIN: ACTIVATE / DEACTIVATE ANALYST
# ==========================================

@admin_required
def toggle_analyst_status(request, user_id):

    if request.method == "POST":

        try:

            analyst = User.objects.get(
                id=user_id,
                groups__name="Analyst"
            )

            if analyst.is_active:
                analyst.is_active = False
                analyst.save()
                messages.success(
                    request,
                    f"{analyst.username} account deactivated successfully."
                )
            else:
                analyst.is_active = True
                analyst.save()
                # Email the analyst so they know they can now log in
                send_analyst_activation_email(analyst)
                messages.success(
                    request,
                    f"{analyst.username} account activated successfully."
                )

        except User.DoesNotExist:
            messages.error(
                request,
                "Analyst account not found."
            )

    return redirect("user_management")


# ==========================================
# ADMIN: DELETE ANALYST
# ==========================================

@admin_required
def delete_analyst(request, user_id):

    if request.method == "POST":

        try:

            analyst = User.objects.get(
                id=user_id,
                groups__name="Analyst",
                is_superuser=False
            )

            username = analyst.username

            analyst.delete()

            messages.success(
                request,
                f"{username} account deleted successfully."
            )

        except User.DoesNotExist:

            messages.error(
                request,
                "Analyst account not found."
            )

    return redirect("user_management")
