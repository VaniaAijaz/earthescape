from functools import wraps
from django.shortcuts import redirect
from django.contrib import messages


# ==========================================
# ANALYST OR ADMIN ACCESS
# ==========================================

def analyst_or_admin_required(view_func):

    @wraps(view_func)
    def wrapper(request, *args, **kwargs):

        if not request.user.is_authenticated:
            return redirect("login")

        is_admin = request.user.is_superuser

        is_analyst = request.user.groups.filter(
            name="Analyst"
        ).exists()

        if is_admin or is_analyst:
            return view_func(request, *args, **kwargs)

        messages.error(
            request,
            "You are not authorized to access this page."
        )

        return redirect("login")

    return wrapper


# ==========================================
# ADMIN ONLY ACCESS
# ==========================================

def admin_required(view_func):

    @wraps(view_func)
    def wrapper(request, *args, **kwargs):

        if not request.user.is_authenticated:
            return redirect("login")

        if request.user.is_superuser:
            return view_func(request, *args, **kwargs)

        messages.error(
            request,
            "Access Denied! Only Admin can access this page."
        )

        return redirect("login")

    return wrapper


# ==========================================
# NORMAL USER ACCESS
# ==========================================

def normal_user_required(view_func):

    @wraps(view_func)
    def wrapper(request, *args, **kwargs):

        if not request.user.is_authenticated:
            return redirect("login")

        if request.user.groups.filter(name="User").exists():
            return view_func(request, *args, **kwargs)

        messages.error(
            request,
            "You are not authorized to access this page."
        )

        return redirect("login")

    return wrapper


# ==========================================
# ANY AUTHENTICATED USER (admin, analyst
# or normal user) — for read-only pages
# ==========================================

def any_authenticated_required(view_func):

    @wraps(view_func)
    def wrapper(request, *args, **kwargs):

        if not request.user.is_authenticated:
            return redirect("login")

        return view_func(request, *args, **kwargs)

    return wrapper
