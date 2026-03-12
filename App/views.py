from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth import get_user_model, authenticate, login, logout
from django.core.validators import validate_email
from django.core.exceptions import ValidationError
from .models import *
from django.core.mail import send_mail
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.db.models import Q
import random
from django.http import JsonResponse
from datetime import date
from App.decorators import admin_required, tl_required, executive_required

User = get_user_model()

ALLOWED_DOMAINS = ["gmail.com", "yahoo.com", "outlook.com"]


# Create your views here.
def home(request):
    return render(request, 'home.html')


def about(request):
    return render(request, 'about.html')


def signup(request):
    departments = Department.objects.all()
    return render(request, "signup.html", {"departments": departments})


def signup_fun(request):
    departments = Department.objects.all()

    if request.method == "POST":

        fname = request.POST.get("fname")
        lname = request.POST.get("lname")
        uname = request.POST.get("uname")
        email = request.POST.get("mail")
        phone = request.POST.get("phone")
        address = request.POST.get("adrs")
        designation = request.POST.get("designation")
        dep_id = request.POST.get("department")
        image = request.FILES.get("image")

        # ---------- EMAIL VALIDATION ----------
        try:
            validate_email(email)
        except ValidationError:
            messages.error(request, "Please enter a valid email address!")
            return redirect("signup")

        domain = email.split('@')[-1]
        if domain not in ALLOWED_DOMAINS:
            messages.error(request, f"Email domain must be one of: {', '.join(ALLOWED_DOMAINS)}")
            return redirect("signup")

        # ---------- USERNAME DUPLICATE CHECK ----------
        if User.objects.filter(username=uname).exists():
            messages.error(request, "This username already exists!")
            return redirect("signup")

        # ---------- EMAIL DUPLICATE CHECK ----------
        if User.objects.filter(email=email).exists():
            messages.error(request, "This email is already registered!")
            return redirect("signup")

        # ---------- PHONE DUPLICATE CHECK ----------
        if TeamLeader.objects.filter(phone=phone).exists() or Executive.objects.filter(phone=phone).exists():
            messages.error(request, "This phone number is already registered!")
            return redirect("signup")

        # ---------- Department Selection Check ----------
        if not dep_id:
            messages.error(request, "Please select a department!")
            return redirect("signup")

        department = Department.objects.get(id=dep_id)

        # ---------- user_type setup ----------
        if designation == "Team Leader":
            user_type = 2
        else:
            user_type = 3

        # ---------- CREATE USER ----------
        user = User.objects.create(
            username=uname,
            first_name=fname,
            last_name=lname,
            email=email,
            user_type=user_type,
            status=0
        )

        user.set_unusable_password()
        user.save()

        # ---------- PROFILE CREATION ----------
        if user_type == 2:
            TeamLeader.objects.create(
                user=user,
                address=address,
                phone=phone,
                designation=designation,
                department=department,
                image=image
            )
        else:
            Executive.objects.create(
                user=user,
                address=address,
                phone=phone,
                designation=designation,
                department=department,
                image=image
            )

        # ---------- SEND EMAIL ----------
        subject = "Registration Confirmation"
        message = "Registration successful! Please wait for admin approval."

        send_mail(
            subject,
            f"Hello {uname}, {message}",
            settings.EMAIL_HOST_USER,
            [email],  # MUST be list
            fail_silently=False
        )

        messages.success(request, "Registration submitted! Wait for admin approval.")
        return redirect("login")

    return render(request, "signup.html", {"departments": departments})


def login_page(request):
    return render(request, 'login.html')


def login_fun(request):
    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")

        # authenticate
        user = authenticate(request, username=username, password=password)

        if user is None:
            messages.error(request, "Invalid username or password!")
            return redirect('login')

        # 🔥 SUPERUSER CHECK (IMPORTANT FIX)
        if user.is_superuser:
            login(request, user)
            messages.success(request, "Welcome Admin!")
            return redirect("admin_home")

        # 🔥 Approval check (for TL & Executive only)
        if user.status == 0:
            messages.error(request, "Your account is not approved yet!")
            return redirect('login')

        # login user
        login(request, user)

        # redirect based on role
        if user.user_type == 1:
            messages.success(request, "Welcome Admin!")
            return redirect("admin_home")

        elif user.user_type == 2:
            messages.success(request, "Welcome Team Leader!")
            return redirect("tl_home")

        elif user.user_type == 3:
            messages.success(request, "Welcome Executive!")
            return redirect("exec_home")

        else:
            messages.error(request, "Invalid user type!")
            return redirect("login")

    return render(request, "login.html")


@login_required(login_url='login')
def logout_fun(request):
    logout(request)
    messages.success(request, "Logged out successfully!")
    return redirect("login")


def no_permission(request):
    # Default redirect for NOT LOGGED-IN users
    redirect_url = "/login/"

    if request.user.is_authenticated:
        if request.user.user_type == 1:
            redirect_url = "/admin_home/"
        elif request.user.user_type == 2:
            redirect_url = "/tl_home/"
        elif request.user.user_type == 3:
            redirect_url = "/exec_home/"

    return render(request, "no_permission.html", {"redirect_url": redirect_url})


@admin_required
def admin_home(request):
    approval_count = User.objects.filter(~Q(user_type=1), status=0).count()
    service_count = Service.objects.count()
    department_count = Department.objects.count()
    task_count = Task.objects.count()

    context = {
        "approval_count": approval_count,
        "service_count": service_count,
        "department_count": department_count,
        "task_count": task_count,

    }
    return render(request, "admin_home.html", context)


@admin_required
def approval_page(request):
    usr = User.objects.filter(~Q(user_type=1)).order_by('-date_joined')  # Exclude admin
    approval_count = usr.filter(status=0).count()  # Pending approvals
    return render(request, 'approval_page.html', {'user': usr, 'approval_count': approval_count})


@admin_required
def approve(request, id):
    usr = get_object_or_404(User, id=id)

    # Generate random password
    password = str(random.randint(100000, 999999))

    usr.status = 1  # Approved
    usr.set_password(password)
    usr.save()

    # Check user type and get details
    if usr.user_type == 2:  # TeamLeader
        profile = get_object_or_404(TeamLeader, user=id)
    elif usr.user_type == 3:  # Executive
        profile = get_object_or_404(Executive, user=id)
    else:
        messages.error(request, "Invalid user type.")
        return redirect('approval_page')

    # Email details
    username = usr.username
    email = usr.email

    subject = "Account Approved"
    message = (
        f"Hello {username},\n\n"
        f"Your account has been approved.\n\n"
        f"Username: {username}\n"
        f"Password: {password}\n"
        f"Email: {email}\n\n"
        "Please change your password after login.\n\n"
        "Thank you!"
    )

    send_mail(subject, message, settings.EMAIL_HOST_USER, [email])

    messages.success(request, "User Approved Successfully")
    return redirect('approval_page')


@admin_required
def disapprove(request, id):
    usr = get_object_or_404(User, id=id)

    usr.status = 2  # Disapproved
    usr.save()

    subject = "Account Disapproved"
    message = f"Hello {usr.username},\n\nYour registration has been disapproved by the admin."

    send_mail(subject, message, settings.EMAIL_HOST_USER, [usr.email])

    messages.warning(request, "User Disapproved")
    return redirect('approval_page')


@admin_required
def delete_user(request, id):
    user = get_object_or_404(User, id=id)

    # Prevent admin deletion if needed
    if user.user_type == 1:
        messages.error(request, "Cannot delete admin user.")
        return redirect('approval_page')

    # Map user_type to designation
    designation_map = {
        2: "Team Leader",
        3: "Executive"
    }
    designation = designation_map.get(user.user_type, "User")

    # Delete profile
    if user.user_type == 2:
        TeamLeader.objects.filter(user=user).delete()
    elif user.user_type == 3:
        Executive.objects.filter(user=user).delete()

    # Delete user
    username = user.username
    user.delete()

    messages.success(request, f"{designation} {username} and their profile deleted successfully!")
    return redirect('approval_page')


@admin_required
def services(request):
    return render(request, 'services.html')


@admin_required
def add_service(request):
    if request.method == 'POST':
        name = request.POST.get('name')

        if Service.objects.filter(serviceName=name).exists():
            return JsonResponse({'success': False, 'error': 'This service already exists.'})

        Service.objects.create(serviceName=name)
        return JsonResponse({'success': True})


@admin_required
def get_services(request):
    items = Service.objects.all()
    data = [{'id': i.id, 'name': i.serviceName} for i in items]
    return JsonResponse(data, safe=False)


@admin_required
def update_service(request):
    if request.method == 'POST':
        id = request.POST.get('id')
        name = request.POST.get('name')

        if Service.objects.filter(serviceName=name).exclude(id=id).exists():
            return JsonResponse({'success': False, 'error': 'Service name already exists.'})

        ser = Service.objects.filter(id=id).first()
        if not ser:
            return JsonResponse({'success': False, 'error': 'Service not found.'})

        ser.serviceName = name
        ser.save()
        return JsonResponse({'success': True})


@admin_required
def delete_service(request):
    if request.method == 'POST':
        item_id = request.POST.get('id')
        Service.objects.filter(id=item_id).delete()
        return JsonResponse({'success': True})


@admin_required
def departments(request):
    return render(request, 'departments.html')


@admin_required
def add_department(request):
    if request.method == 'POST':
        name = request.POST.get('name')
        if Department.objects.filter(deptName=name).exists():
            return JsonResponse({'success': False, 'error': 'Department already exists.'})
        Department.objects.create(deptName=name)
        return JsonResponse({'success': True})


@admin_required
def get_departments(request):
    depts = Department.objects.all()
    data = []
    for d in depts:
        data.append({
            'id': d.id,
            'name': d.deptName,
            'tl_count': TeamLeader.objects.filter(department=d, user__status=1).count(),
            'exec_count': Executive.objects.filter(department=d, user__status=1).count()
        })
    return JsonResponse(data, safe=False)


@admin_required
def update_department(request):
    if request.method == 'POST':
        id = request.POST.get('id')
        name = request.POST.get('name')
        dept = Department.objects.filter(id=id).first()
        if not dept: return JsonResponse({'success': False, 'error': 'Department not found.'})
        if Department.objects.filter(deptName=name).exclude(id=id).exists():
            return JsonResponse({'success': False, 'error': 'Department already exists.'})
        dept.deptName = name
        dept.save()
        return JsonResponse({'success': True})


@admin_required
def delete_department(request):
    if request.method == 'POST':
        id = request.POST.get('id')
        Department.objects.filter(id=id).delete()
        return JsonResponse({'success': True})


@admin_required
def generate_task(request):
    services = Service.objects.all()
    departments = Department.objects.all()

    context = {
        'services': services,
        'departments': departments
    }
    return render(request, "generate_task.html", context)


@admin_required
def generate_task_fun(request):
    if request.method == "POST":
        # FORM VALUES
        client_name = request.POST.get("client_name")
        client_email = request.POST.get("client_email")
        client_address = request.POST.get("client_address")

        work_requirement = request.POST.get("work_requirement")
        task_description = request.POST.get("task_description")

        start_date = request.POST.get("start_date")
        end_date = request.POST.get("end_date")

        service_id = request.POST.get("service")
        department_id = request.POST.get("department")

        attachment = request.FILES.get("attachment")

        # CREATE NEW TASK (no TL assigned yet)
        task = Task.objects.create(
            client_name=client_name,
            client_email=client_email,
            client_address=client_address,

            work_requirement=work_requirement,
            task_description=task_description,

            start_date=start_date,
            end_date=end_date,

            service_id=service_id,
            department_id=department_id,  # NEW FIELD

            attachment=attachment,
        )

        messages.success(request, "Task generated successfully!")
        return redirect("admin_task_assign_list")  # Change as per your design

    # IF GET REQUEST → LOAD DROPDOWNS
    services = Service.objects.all()
    departments = Department.objects.all()

    context = {
        "services": services,
        "departments": departments
    }

    return render(request, "generate_task.html", context)


@admin_required
def task_assign(request, task_id):
    try:
        task = Task.objects.select_related("service", "department").get(id=task_id)
    except Task.DoesNotExist:
        messages.error(request, "Task not found.")
        return redirect("admin_task_assign_list")  # or any page you want

    # Team leaders in the same department as the task
    teamleaders = TeamLeader.objects.select_related("user").filter(
        department=task.department,
        user__status=1
    )

    context = {
        "task": task,
        "teamleaders": teamleaders,
    }
    return render(request, "task_assign.html", context)


@admin_required
def task_assign_fun(request, task_id):
    if request.method == "POST":
        assigned_tl_id = request.POST.get("assigned_tl")

        try:
            task = Task.objects.get(id=task_id)
            assigned_user = User.objects.get(id=assigned_tl_id)
        except (Task.DoesNotExist, User.DoesNotExist):
            messages.error(request, "Invalid task or TL selection.")
            return redirect("admin_task_assign_list")  # or your generated task list page

        # Ensure TL is in the same department as task
        if assigned_user.teamleader.department != task.department:
            messages.error(request, "Selected TL does not belong to this task's department.")
            return redirect("admin_task_assign_list")

        # Assign TL
        task.assigned_tl = assigned_user
        task.save()

        # TL Notification
        TLNotification.objects.create(
            user=task.assigned_tl,
            task=task
        )

        messages.success(request, f"Task assigned to {assigned_user.get_full_name()} successfully!")
        return redirect("admin_task_assign_list")

    return redirect("admin_task_assign_list")


@admin_required
def view_assigned_tasks(request):
    tasks = Task.objects.filter(assigned_tl__isnull=False).order_by('-created_at')
    return render(request, "view_assigned_tasks.html", {"tasks": tasks})


@login_required
def admin_task_assign_list(request):
    tasks = Task.objects.all().order_by('-id')
    departments = Department.objects.all()

    for t in tasks:
        # get latest TL status (use updated_at if available)
        tl_status = TLTaskStatus.objects.filter(task=t).order_by('-updated_at').first()

        if tl_status:
            t.has_tl_update = True
            # Use exact string that you store in DB; adjust case if needed
            t.tl_is_completed = (tl_status.status == "Completed")
        else:
            t.has_tl_update = False
            t.tl_is_completed = False

    return render(request, 'admin_task_assign_list.html', {
        'tasks': tasks,
        'departments': departments
    })


@admin_required
def delete_task(request, id):
    task = get_object_or_404(Task, id=id)
    task.delete()
    messages.success(request, "Task deleted successfully!")
    return redirect("admin_task_assign_list")


@admin_required
def edit_task(request, id):
    task = get_object_or_404(Task, id=id)
    services = Service.objects.all()
    departments = Department.objects.all()

    # Check if TL submitted anything
    tl_submitted = TLTaskStatus.objects.filter(task=task).exists()

    return render(request, "edit_task.html", {
        "task": task,
        "services": services,
        "departments": departments,
        "tl_submitted": tl_submitted,  # send flag to template
    })


@admin_required
def edit_task_fun(request, id):
    task = get_object_or_404(Task, id=id)

    if request.method == "POST":

        # Basic fields
        task.client_name = request.POST.get("client_name")
        task.client_email = request.POST.get("client_email")
        task.client_address = request.POST.get("client_address")

        task.work_requirement = request.POST.get("work_requirement")
        task.task_description = request.POST.get("task_description")

        task.start_date = request.POST.get("start_date")
        task.end_date = request.POST.get("end_date")

        # Foreign keys
        service_id = request.POST.get("service")
        task.service = get_object_or_404(Service, id=service_id)

        department_id = request.POST.get("department")
        task.department = get_object_or_404(Department, id=department_id)

        # Handle attachment
        if "attachment" in request.FILES:
            task.attachment = request.FILES["attachment"]

        # Save task
        task.save()

        messages.success(request, "Task updated successfully!")
        return redirect("admin_task_assign_list")

    return redirect("edit_task", id=id)


@admin_required
def admin_task_status(request):
    today = date.today()
    tasks = Task.objects.filter(assigned_tl__isnull=False).select_related("assigned_tl", "service").order_by(
        '-created_at')

    final_status = {}

    for task in tasks:
        # Start assuming Pending
        status = "Pending"

        # Check TL status
        tl_status_obj = TLTaskStatus.objects.filter(task=task).first()
        if tl_status_obj:
            status = tl_status_obj.status

        # Check executive submissions
        exec_states = ExecutiveTaskStatus.objects.filter(task=task)
        if exec_states.exists():
            all_completed = True
            any_submission = False
            for es in exec_states:
                latest_sub = es.executivetasksubmission_set.order_by('-updated_at').first()
                if latest_sub:
                    any_submission = True
                    if latest_sub.status != "Completed":
                        all_completed = False
                else:
                    all_completed = False  # no submission → not completed

            if all_completed:
                status = "Completed"
            elif any_submission:
                status = "In Progress"
            elif not any_submission and status == "Pending":
                status = "Pending"

        # Overdue check
        if task.end_date < today and status != "Completed":
            status = "Not Completed"

        final_status[task.id] = status

    return render(request, "admin_task_status.html", {
        "tasks": tasks,
        "final_status": final_status
    })


@admin_required
def task_updates(request, task_id):
    task = get_object_or_404(Task, id=task_id)
    today = date.today()

    # =========================
    # TL UPDATES: Only latest submission per TL (simple method)
    # =========================
    all_tl_updates = TLTaskStatus.objects.filter(task=task).order_by('-updated_at')
    latest_tl_dict = {}  # key: teamleader.id, value: TLTaskStatus

    for tl in all_tl_updates:
        if tl.teamleader.id not in latest_tl_dict:
            # first (latest) submission for this TL
            latest_tl_dict[tl.teamleader.id] = tl
            # add display_status
            if tl.status != "Completed" and task.end_date < today:
                tl.display_status = "Not Completed"
            else:
                tl.display_status = tl.status

    # final list of latest TL updates
    tl_updates = list(latest_tl_dict.values())

    # =========================
    # EXECUTIVE UPDATES: Only latest submission per executive
    # =========================
    exec_updates_all = ExecutiveTaskStatus.objects.filter(task=task)
    exec_updates = []

    for ex in exec_updates_all:
        latest = ex.executivetasksubmission_set.order_by("-updated_at").first()
        if latest:
            ex.latest_submission = latest
            if latest.status != "Completed" and ex.end_date < today:
                latest.display_status = "Not Completed"
            else:
                latest.display_status = latest.status
            exec_updates.append(ex)

    # Order executives by latest submission
    exec_updates = sorted(exec_updates, key=lambda x: x.latest_submission.updated_at, reverse=True)

    context = {
        "task": task,
        "tl_updates": tl_updates,
        "exec_updates": exec_updates,
    }

    return render(request, "task_updates.html", context)


@admin_required
def admin_tl_all_history(request, task_id):
    # Admin can view any task's TL submissions
    task = get_object_or_404(Task, id=task_id)

    # Get all TL submissions for this task (newest first)
    submissions = TLTaskStatus.objects.filter(
        task=task
    ).order_by('-updated_at')

    today = date.today()

    # Add display_status for color logic (use task.end_date)
    for s in submissions:
        if s.status != "Completed" and task.end_date < today:
            s.display_status = "Not Completed"
        else:
            s.display_status = s.status

    return render(request, "admin_tl_all_history.html", {
        "task": task,
        "submissions": submissions
    })


@admin_required
def admin_exec_all_history(request, assignment_id):
    # Admin can view any assignment's submissions
    assignment = get_object_or_404(ExecutiveTaskStatus, id=assignment_id)

    # Get all exec submissions for this assignment (newest first)
    submissions = ExecutiveTaskSubmission.objects.filter(
        assignment=assignment
    ).order_by('-updated_at')

    today = date.today()

    # Add display_status for color logic (use assignment.end_date)
    for s in submissions:
        if s.status != "Completed" and assignment.end_date < today:
            s.display_status = "Not Completed"
        else:
            s.display_status = s.status

    return render(request, "admin_exec_all_history.html", {
        "assignment": assignment,
        "submissions": submissions
    })


@admin_required
def reset_page(request):
    return render(request, 'reset_page.html')


@admin_required
def reset_password_fun(request):
    if request.method == 'POST':
        current_password = request.POST['currentpass']
        new_password = request.POST['newpass']
        confirm_password = request.POST['confirmpass']

        if not request.user.check_password(current_password):
            messages.error(request, 'Current password is incorrect.')
            return redirect('reset_page')

        if new_password != confirm_password:
            messages.error(request, 'Passwords do not match.')
            return redirect('reset_page')

        if len(new_password) < 8 \
                or not any(char.isupper() for char in new_password) \
                or not any(char.isdigit() for char in new_password) \
                or not any(char in '!@#$%^&*()_+-=[]{}|;:,.<>?/~' for char in new_password):
            messages.error(request,
                           'Password must be at least 8 characters long and contain at least one uppercase letter, one digit, and one special character.')
            return redirect('reset_page')

        request.user.set_password(new_password)
        request.user.save()
        messages.success(request, 'Password reset successfully.')
        return redirect('login')

    return render(request, 'reset_page.html')


@tl_required
def tl_home(request):
    tasks = TLTaskStatus.objects.filter(teamleader=request.user).select_related("task")
    ctasks = Task.objects.filter(assigned_tl=request.user)

    total_tasks = ctasks.count()
    pending_tasks = ctasks.filter(status="Pending").count()
    completed_tasks = ctasks.filter(status="Completed").count()
    overdue_tasks = ctasks.filter(
        status__in=["Pending", "In Progress", "On Hold"],  # not completed yet
        end_date__lt=date.today()
    ).count()

    notifications = TLNotification.objects.filter(
        user=request.user,
        is_viewed=False
    ).select_related("task").order_by("-created_at")

    notification_count = notifications.count()

    return render(request, "tl_home.html", {
        "tasks": tasks,
        "total_tasks": total_tasks,
        "pending_tasks": pending_tasks,
        "completed_tasks": completed_tasks,
        "overdue_tasks": overdue_tasks,
        "notifications": notifications,
        "notification_count": notification_count
    })


@tl_required
def mark_tl_notification_read(request, notification_id):
    if request.method == "POST":
        notif = TLNotification.objects.filter(id=notification_id, user=request.user).first()
        if notif:
            notif.is_viewed = True
            notif.save()
            return JsonResponse({"success": True})
    return JsonResponse({"success": False})


@tl_required
def tl_my_tasks(request):
    tasks = Task.objects.filter(assigned_tl=request.user).order_by('-created_at')
    today = date.today()

    # Add display_status for overdue logic
    for t in tasks:
        if t.end_date < today and t.status != "Completed":
            t.display_status = "Not Completed"
        else:
            t.display_status = t.status

    return render(request, 'tl_my_tasks.html', {'tasks': tasks})


@tl_required
def tl_task_details(request, task_id):
    task = get_object_or_404(Task, id=task_id, assigned_tl=request.user)
    today = date.today()

    # Add display_status for overdue logic
    if task.end_date < today and task.status != "Completed":
        task.display_status = "Not Completed"
    else:
        task.display_status = task.status

    return render(request, 'tl_task_details.html', {'task': task})


@tl_required
def tl_submit_task_list(request):
    tasks = Task.objects.filter(assigned_tl=request.user).order_by('-created_at')
    today = date.today()

    # Add display_status for overdue logic
    for t in tasks:
        if t.end_date < today and t.status != "Completed":
            t.display_status = "Not Completed"
        else:
            t.display_status = t.status

    return render(request, "tl_submit_task_list.html", {"tasks": tasks})


@tl_required
def tl_submit_task(request, task_id):
    task = get_object_or_404(Task, id=task_id, assigned_tl=request.user)

    if request.method == "POST":
        progress = request.POST.get("progress")
        status = request.POST.get("status")
        daily_update = request.POST.get("daily_update")
        attachment = request.FILES.get("attachment")

        # Always create NEW submission
        TLTaskStatus.objects.create(
            task=task,
            teamleader=request.user,
            progress=progress,
            status=status,
            daily_update=daily_update,
            attachment=attachment if attachment else None
        )

        # Update main task
        task.status = status
        task.save()

        messages.success(request, "Task submitted successfully!")
        return redirect('tl_submit_task_list')

    # latest record for prefill (optional)
    latest = TLTaskStatus.objects.filter(task=task, teamleader=request.user).order_by('-id').first()

    return render(request, 'tl_submit_task.html', {
        'task': task,
        'progress_obj': latest
    })


@tl_required
def tl_assign_task_list(request):
    tasks = Task.objects.filter(assigned_tl=request.user).order_by('-created_at')
    today = date.today()

    # Add display_status for overdue logic
    for t in tasks:
        if t.end_date < today and t.status != "Completed":
            t.display_status = "Not Completed"
        else:
            t.display_status = t.status

    return render(request, "tl_assign_task_list.html", {"tasks": tasks})


@tl_required
def tl_assign_task(request, task_id):
    task = get_object_or_404(Task, id=task_id, assigned_tl=request.user)

    # Get executives under TL's department
    tl_dept = request.user.teamleader.department
    executives = Executive.objects.filter(department=tl_dept, user__status=1)

    if request.method == "POST":
        exec_id = request.POST.get("executive")  # Executive.id
        portion = request.POST.get("portion")
        start_date = request.POST.get("start_date")
        end_date = request.POST.get("end_date")
        file = request.FILES.get("attachment")

        # ---------- VALIDATIONS ----------
        if not exec_id:
            messages.error(request, "Please select an executive.")
            return redirect("tl_assign_task", task_id=task_id)

        if start_date and end_date and start_date > end_date:
            messages.error(request, "End Date cannot be earlier than Start Date.")
            return redirect("tl_assign_task", task_id=task_id)

        # Get the Executive object
        executive = Executive.objects.get(id=exec_id)

        # ---------- CREATE EXECUTIVE TASK RECORD ----------
        assignment = ExecutiveTaskStatus.objects.create(
            task=task,
            executive=executive.user,  # store the USER, not Executive object
            portion_of_task=portion,
            start_date=start_date,
            end_date=end_date,
            attachment=file if file else None
        )

        # ---------- CREATE NOTIFICATION ----------
        ExecutivesNotification.objects.create(
            user=assignment.executive,
            exec_task=assignment
        )

        messages.success(request, "Task assigned to executive successfully!")
        return redirect("tl_view_assigned_tasks")

    return render(request, "tl_assign_task.html", {
        "task": task,
        "executives": executives
    })


@tl_required
def tl_view_assigned_tasks(request):
    if not hasattr(request.user, 'teamleader'):
        return redirect('tl_home')

    tl_tasks = request.user.task_set.all()

    submissions = ExecutiveTaskStatus.objects.filter(
        task__in=tl_tasks
    ).select_related('task', 'executive').order_by('-assigned_at')

    today = date.today()

    for sub in submissions:
        if sub.status != "Completed" and sub.end_date < today:
            sub.display_status = "Not Completed"
        else:
            sub.display_status = sub.status

        # NEW FLAGS
        sub.has_submission = sub.executivetasksubmission_set.exists()
        sub.is_completed = (sub.status == "Completed")

    return render(request, 'tl_view_assigned_tasks.html', {
        'submissions': submissions
    })


@tl_required
def tl_edit_task(request, submission_id):
    submission = get_object_or_404(ExecutiveTaskStatus, id=submission_id)

    tl_dept = request.user.teamleader.department
    executives = Executive.objects.filter(department=tl_dept)

    # NEW: check if this executive has submitted anything
    exec_has_submitted = ExecutiveTaskSubmission.objects.filter(
        assignment=submission
    ).exists()

    if request.method == "POST":

        # Block editing if already submitted
        if exec_has_submitted:
            messages.error(request, "Executive already submitted work. Editing disabled.")
            return redirect("tl_view_assigned_tasks")

        submission.executive_id = request.POST.get("executive")
        submission.portion_of_task = request.POST.get("portion")
        submission.start_date = request.POST.get("start_date")
        submission.end_date = request.POST.get("end_date")

        if request.FILES.get("attachment"):
            submission.attachment = request.FILES["attachment"]

        submission.save()
        messages.success(request, "Task updated!")
        return redirect("tl_view_assigned_tasks")

    return render(request, "tl_edit_task.html", {
        "submission": submission,
        "executives": executives,
        "exec_has_submitted": exec_has_submitted,  # 🔥 send flag
    })


@tl_required
def tl_delete_task(request, assignment_id):
    # Fetch the specific assignment
    assignment = get_object_or_404(ExecutiveTaskStatus, id=assignment_id)

    # Check that the logged-in TL owns this task
    if assignment.task.assigned_tl != request.user:
        messages.error(request, "You do not have permission to delete this assignment.")
        return redirect("tl_view_assigned_tasks")

    # Delete related notification
    ExecutivesNotification.objects.filter(exec_task_id=assignment.id).delete()

    # Delete the assignment
    assignment.delete()
    messages.success(request, "Executive assignment removed successfully!")

    return redirect("tl_view_assigned_tasks")


@tl_required
def tl_exec_submissions(request):
    today = date.today()

    # Get all submissions of tasks assigned by this TL
    all_submissions = ExecutiveTaskSubmission.objects.select_related(
        'assignment',
        'assignment__task',
        'assignment__executive'
    ).filter(
        assignment__task__assigned_tl=request.user
    ).order_by('-updated_at')

    # Keep only the latest submission per assignment
    seen_assignments = set()
    latest_submissions = []

    for sub in all_submissions:
        if sub.assignment_id not in seen_assignments:
            seen_assignments.add(sub.assignment_id)

            # Apply display status
            if sub.status != "Completed" and sub.assignment.end_date < today:
                sub.display_status = "Not Completed"
            else:
                sub.display_status = sub.status

            latest_submissions.append(sub)

    return render(request, 'tl_exec_submissions.html', {
        'submissions': latest_submissions
    })


@tl_required
def tl_all_exec_submissions(request, assignment_id):
    # Get assignment (must belong to TL)
    assignment = get_object_or_404(
        ExecutiveTaskStatus,
        id=assignment_id,
        task__assigned_tl=request.user  # TL ownership check
    )

    # Get all submissions for this assignment
    submissions = ExecutiveTaskSubmission.objects.filter(
        assignment=assignment
    ).order_by('-id')

    today = date.today()

    # Add display status
    for s in submissions:
        if s.status != "Completed" and assignment.end_date < today:
            s.display_status = "Not Completed"
        else:
            s.display_status = s.status

    return render(request, "tl_all_exec_submissions.html", {
        "assignment": assignment,
        "submissions": submissions
    })


@tl_required
def tl_task_history(request):
    # All submissions by this TL
    all_history = (
        TLTaskStatus.objects
        .select_related('task')
        .filter(task__assigned_tl=request.user)
        .order_by('-updated_at')  # latest first inside each task group
    )

    latest_history = {}
    today = date.today()

    # Keep only the latest submission for each unique task
    for item in all_history:
        if item.task_id not in latest_history:
            # First time → this is the latest submission
            # Add display_status check
            if item.status != "Completed" and item.task.end_date < today:
                item.display_status = "Not Completed"
            else:
                item.display_status = item.status

            latest_history[item.task_id] = item

    # Convert dict → list
    history = list(latest_history.values())

    return render(request, 'tl_task_history.html', {'history': history})


@tl_required
def tl_all_task_history(request, task_id):
    task = get_object_or_404(Task, id=task_id, assigned_tl=request.user)

    # Get all submissions for the task
    submissions = TLTaskStatus.objects.filter(
        task=task,
        teamleader=request.user
    ).order_by('-id')

    today = date.today()

    # Add display_status for color logic
    for s in submissions:
        if s.status != "Completed" and task.end_date < today:
            s.display_status = "Not Completed"
        else:
            s.display_status = s.status

    return render(request, "tl_all_task_history.html", {
        "task": task,
        "submissions": submissions
    })


@tl_required
def tl_profile(request):
    tl = TeamLeader.objects.get(user=request.user)
    return render(request, 'tl_profile.html', {'tl': tl})


@tl_required
def tl_edit_profile(request):
    tl = TeamLeader.objects.get(user=request.user)
    departments = Department.objects.all()

    DESIGNATIONS = ["Team Leader", "Executive"]

    if request.method == "POST":

        new_designation = request.POST.get("designation")
        email = request.POST.get("email")
        username = request.POST.get("username")
        phone = request.POST.get("phone")

        # ---------------------------------------
        # EMAIL FORMAT VALIDATION
        # ---------------------------------------
        try:
            validate_email(email)
        except ValidationError:
            messages.error(request, "Please enter a valid email address!")
            return redirect("tl_edit_profile")

        # ---------------------------------------
        # EMAIL DOMAIN VALIDATION
        # ---------------------------------------
        domain = email.split('@')[-1]
        if domain not in ALLOWED_DOMAINS:
            messages.error(request, f"Email domain must be one of: {', '.join(ALLOWED_DOMAINS)}")
            return redirect("tl_edit_profile")

        # ---------------------------------------
        # USERNAME DUPLICATE CHECK
        # ---------------------------------------
        if User.objects.filter(username=username).exclude(id=request.user.id).exists():
            messages.error(request, "This username is already taken by another user!")
            return redirect("tl_edit_profile")

        # ---------------------------------------
        # EMAIL DUPLICATE CHECK
        # ---------------------------------------
        if User.objects.filter(email=email).exclude(id=request.user.id).exists():
            messages.error(request, "This email is already registered by another user!")
            return redirect("tl_edit_profile")

        # ---------------------------------------
        # PHONE DUPLICATE CHECK
        # ---------------------------------------
        if TeamLeader.objects.filter(phone=phone).exclude(id=tl.id).exists() or \
                Executive.objects.filter(phone=phone).exclude(user=request.user).exists():
            messages.error(request, "This phone number is already registered!")
            return redirect("tl_edit_profile")

        # ---------------------------------------
        # UPDATE BASIC DETAILS
        # ---------------------------------------
        tl.address = request.POST.get("address")
        tl.phone = phone
        tl.department_id = request.POST.get("department")
        tl.designation = new_designation

        request.user.first_name = request.POST.get("first_name")
        request.user.last_name = request.POST.get("last_name")
        request.user.username = username
        request.user.email = email
        request.user.save()

        # IMAGE UPDATE
        if request.FILES.get("image"):
            tl.image = request.FILES.get("image")

        tl.save()

        # ---------------------------------------
        #  TL → EXECUTIVE TABLE MIGRATION
        # ---------------------------------------
        if new_designation == "Executive":
            Executive.objects.create(
                user=request.user,
                address=tl.address,
                phone=tl.phone,
                designation="Executive",
                department=tl.department,
                image=tl.image
            )

            tl.delete()

            messages.success(request, "Profile updated! You are now an Executive.")
            return redirect("exec_dashboard")

        # Normal TL redirect
        messages.success(request, "Profile updated successfully!")
        return redirect("tl_profile")

    return render(request, "tl_edit_profile.html", {
        "tl": tl,
        "departments": departments,
        "designations": DESIGNATIONS
    })


@tl_required
def tl_reset_page(request):
    return render(request, 'tl_reset_page.html')


@tl_required
def tl_reset_password_fun(request):
    if request.method == 'POST':
        current_password = request.POST['currentpass']
        new_password = request.POST['newpass']
        confirm_password = request.POST['confirmpass']

        if not request.user.check_password(current_password):
            messages.error(request, 'Current password is incorrect.')
            return redirect('tl_reset_page')

        if new_password != confirm_password:
            messages.error(request, 'Passwords do not match.')
            return redirect('tl_reset_page')

        if len(new_password) < 8 \
                or not any(char.isupper() for char in new_password) \
                or not any(char.isdigit() for char in new_password) \
                or not any(char in '!@#$%^&*()_+-=[]{}|;:,.<>?/~' for char in new_password):
            messages.error(request,
                           'Password must be at least 8 characters long and contain at least one uppercase letter, one digit, and one special character.')
            return redirect('tl_reset_page')

        request.user.set_password(new_password)
        request.user.save()
        messages.success(request, 'Password reset successfully.')
        return redirect('login')

    return render(request, 'tl_reset_page.html')


@executive_required
def exec_home(request):
    # All tasks assigned to this executive
    tasks = ExecutiveTaskStatus.objects.filter(executive=request.user) \
        .select_related('task') \
        .prefetch_related('executivetasksubmission_set')

    # Dashboard stats
    total_tasks = tasks.count()
    pending_tasks = sum(1 for t in tasks if t.status == "Pending")
    completed_tasks = sum(1 for t in tasks if t.status == "Completed")
    overdue_tasks = sum(
        1 for t in tasks
        if t.status in ["Pending", "In Progress", "On Hold"] and t.end_date < date.today()
    )

    # Unread notifications
    notifications = ExecutivesNotification.objects.filter(
        user=request.user,
        is_viewed=False
    ).select_related('exec_task__task').order_by('-created_at')
    notification_count = notifications.count()

    return render(request, "exec_home.html", {
        'tasks': tasks,
        'total_tasks': total_tasks,
        'pending_tasks': pending_tasks,
        'completed_tasks': completed_tasks,
        'overdue_tasks': overdue_tasks,
        'notifications': notifications,
        'notification_count': notification_count
    })


@executive_required
def mark_notification_read(request, notification_id):
    if request.method == 'POST':
        notification = ExecutivesNotification.objects.filter(id=notification_id, user=request.user).first()
        if notification:
            notification.is_viewed = True
            notification.save()
            return JsonResponse({'success': True})
    return JsonResponse({'success': False})


@executive_required
def exec_profile(request):
    if not hasattr(request.user, 'executive'):
        return redirect('exec_home')

    exec = request.user.executive
    return render(request, 'exec_profile.html', {'exec': exec})


@executive_required
def exec_edit_profile(request):
    exec = Executive.objects.get(user=request.user)
    departments = Department.objects.all()
    DESIGNATIONS = ["Team Leader", "Executive"]  # only two designations

    if request.method == "POST":
        new_designation = request.POST.get("designation")
        email = request.POST.get("email")
        username = request.POST.get("username")
        phone = request.POST.get("phone")

        # ----------------------------
        # Email format validation
        # ----------------------------
        try:
            validate_email(email)
        except ValidationError:
            messages.error(request, "Please enter a valid email address!")
            return redirect("exec_edit_profile")

        # ----------------------------
        # Email domain validation
        # ----------------------------
        domain = email.split('@')[-1]
        if domain not in ALLOWED_DOMAINS:
            messages.error(request, f"Email domain must be one of: {', '.join(ALLOWED_DOMAINS)}")
            return redirect("exec_edit_profile")

        # ----------------------------
        # Username duplicate check
        # ----------------------------
        if User.objects.filter(username=username).exclude(id=request.user.id).exists():
            messages.error(request, "This username is already taken!")
            return redirect("exec_edit_profile")

        # ----------------------------
        # Email duplicate check
        # ----------------------------
        if User.objects.filter(email=email).exclude(id=request.user.id).exists():
            messages.error(request, "This email is already registered!")
            return redirect("exec_edit_profile")

        # ----------------------------
        # Phone duplicate check
        # ----------------------------
        if Executive.objects.filter(phone=phone).exclude(user=request.user).exists() or \
                TeamLeader.objects.filter(phone=phone).exists():
            messages.error(request, "This phone number is already registered!")
            return redirect("exec_edit_profile")

        # ----------------------------
        # Update executive details
        # ----------------------------
        exec.address = request.POST.get("address")
        exec.phone = phone
        exec.department_id = request.POST.get("department")
        exec.designation = new_designation

        request.user.first_name = request.POST.get("first_name")
        request.user.last_name = request.POST.get("last_name")
        request.user.username = username
        request.user.email = email
        request.user.save()

        # Image update
        if request.FILES.get("image"):
            exec.image = request.FILES.get("image")

        exec.save()

        messages.success(request, "Profile updated successfully!")
        return redirect("exec_profile")  # redirect to executive profile page

    return render(request, "exec_edit_profile.html", {
        "exec": exec,
        "departments": departments,
        "designations": DESIGNATIONS
    })


@executive_required
def exec_my_tasks(request):
    tasks = ExecutiveTaskStatus.objects.filter(executive=request.user).order_by('-assigned_at')

    today = date.today()
    for t in tasks:
        # Only for display in template
        if t.end_date < today and t.status != "Completed":
            t.display_status = "Not Completed"
        else:
            t.display_status = t.status

    return render(request, "exec_my_tasks.html", {"tasks": tasks})


@executive_required
def exec_submit_task_list(request):
    tasks = ExecutiveTaskStatus.objects.filter(executive=request.user).order_by('-assigned_at')

    today = date.today()
    for t in tasks:
        if t.end_date < today and t.status != "Completed":
            t.display_status = "Not Completed"
        else:
            t.display_status = t.status

    return render(request, 'exec_submit_task_list.html', {'tasks': tasks})


@executive_required
def exec_submit_task(request, assignment_id):
    assignment = get_object_or_404(
        ExecutiveTaskStatus,
        id=assignment_id,
        executive=request.user
    )

    # Get last submission only for display / pre-fill
    progress_obj = ExecutiveTaskSubmission.objects.filter(
        assignment=assignment
    ).order_by("-updated_at").first()

    if request.method == "POST":
        progress = request.POST.get("progress")
        status = request.POST.get("status")
        daily_update = request.POST.get("daily_update")
        attachment = request.FILES.get("attachment")

        if not progress:
            messages.error(request, "Please enter progress percentage.")
            return redirect("exec_submit_task", assignment_id=assignment.id)

        progress = int(progress)
        if progress < 0 or progress > 100:
            messages.error(request, "Progress must be between 0 and 100.")
            return redirect("exec_submit_task", assignment_id=assignment.id)

        # ⭐ ALWAYS create new submission – history maintained
        ExecutiveTaskSubmission.objects.create(
            assignment=assignment,
            progress=progress,
            status=status,
            daily_update=daily_update,
            attachment=attachment
        )

        messages.success(request, "Task submitted successfully!")
        return redirect("exec_submit_task_list")

    return render(request, "exec_submit_task.html", {
        "assignment": assignment,
        "progress_obj": progress_obj,  # but only used for pre-fill
        "status_choices": ExecutiveTaskSubmission._meta.get_field("status").choices
    })


@executive_required
def exec_task_history(request):
    today = date.today()

    # Get all submissions by the executive, ordered by assignment and latest first
    all_submissions = ExecutiveTaskSubmission.objects.filter(
        assignment__executive=request.user
    ).select_related('assignment', 'assignment__task').order_by('-updated_at')

    # Keep only the latest submission per assignment (portion)
    seen_assignments = set()
    latest_submissions = []
    for sub in all_submissions:
        if sub.assignment_id not in seen_assignments:
            seen_assignments.add(sub.assignment_id)
            # Add display_status
            if sub.status != "Completed" and sub.assignment.end_date < today:
                sub.display_status = "Not Completed"
            else:
                sub.display_status = sub.status
            latest_submissions.append(sub)

    return render(request, 'exec_task_history.html', {
        'history': latest_submissions
    })


@executive_required
def exec_all_task_history(request, assignment_id):
    # Get the assignment
    assignment = get_object_or_404(
        ExecutiveTaskStatus,
        id=assignment_id,
        executive=request.user
    )

    # Fetch all submissions for this assignment only
    submissions = ExecutiveTaskSubmission.objects.filter(
        assignment=assignment
    ).order_by('-id')

    today = date.today()

    # Add display_status for each submission
    for s in submissions:
        if s.status != "Completed" and assignment.end_date < today:
            s.display_status = "Not Completed"
        else:
            s.display_status = s.status

    return render(request, "exec_all_task_history.html", {
        "assignment": assignment,
        "submissions": submissions
    })


@executive_required
def exec_reset_page(request):
    return render(request, 'exec_reset_page.html')


@executive_required
def exec_reset_password_fun(request):
    if request.method == 'POST':
        current_password = request.POST['currentpass']
        new_password = request.POST['newpass']
        confirm_password = request.POST['confirmpass']

        if not request.user.check_password(current_password):
            messages.error(request, 'Current password is incorrect.')
            return redirect('exec_reset_page')

        if new_password != confirm_password:
            messages.error(request, 'Passwords do not match.')
            return redirect('exec_reset_page')

        if len(new_password) < 8 \
                or not any(char.isupper() for char in new_password) \
                or not any(char.isdigit() for char in new_password) \
                or not any(char in '!@#$%^&*()_+-=[]{}|;:,.<>?/~' for char in new_password):
            messages.error(request,
                           'Password must be at least 8 characters long and contain at least one uppercase letter, one digit, and one special character.')
            return redirect('exec_reset_page')

        request.user.set_password(new_password)
        request.user.save()
        messages.success(request, 'Password reset successfully.')
        return redirect('login')

    return render(request, 'exec_reset_page.html')

