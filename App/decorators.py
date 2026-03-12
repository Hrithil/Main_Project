from django.shortcuts import redirect
from functools import wraps

def admin_required(view_func):
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect("login")

        if request.user.user_type != 1:
            return redirect("no_permission")
        return view_func(request, *args, **kwargs)
    return wrapper


def tl_required(view_func):
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect("login")

        if request.user.user_type != 2:
            return redirect("no_permission")
        return view_func(request, *args, **kwargs)
    return wrapper


def executive_required(view_func):
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect("login")

        if request.user.user_type != 3:
            return redirect("no_permission")
        return view_func(request, *args, **kwargs)
    return wrapper
