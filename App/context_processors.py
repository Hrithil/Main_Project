# myapp/context_processors.py
from .models import User
from django.db.models import Q

def approval_count(request):
    if request.user.is_authenticated and request.user.user_type == 1:  # Admin
        count = User.objects.filter(~Q(user_type=1), status=0).count()  # Pending approvals
    else:
        count = 0
    return {'approval_count': count}
