from django.db import models
from django.contrib.auth.models import AbstractUser
from django.conf import settings


# Create your models here.
class User(AbstractUser):
    user_type = models.IntegerField(default=1)
    status = models.IntegerField(default=0)

    def __str__(self):
        return self.username


class Department(models.Model):
    deptName = models.CharField(max_length=255)

    def __str__(self):
        return self.deptName


class TeamLeader(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, null=True)
    address = models.CharField(max_length=255)
    phone = models.CharField(max_length=20)
    designation = models.CharField(max_length=255)
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True)
    image = models.ImageField(upload_to='images/', null=True)

    def __str__(self):
        return f"TL: {self.user.username}"


class Executive(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, null=True)
    address = models.CharField(max_length=255)
    phone = models.CharField(max_length=20)
    designation = models.CharField(max_length=255)
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True)
    image = models.ImageField(upload_to='images/', null=True)

    def __str__(self):
        return f"Exec: {self.user.username}"


class Service(models.Model):
    serviceName = models.CharField(max_length=200, unique=True)

    def __str__(self):
        return self.serviceName


class Task(models.Model):
    client_name = models.CharField(max_length=100)
    client_email = models.EmailField()
    client_address = models.CharField(max_length=255)

    work_requirement = models.TextField()
    task_description = models.TextField()
    attachment = models.FileField(upload_to='task_attachments/', null=True, blank=True)

    start_date = models.DateField()
    end_date = models.DateField()

    service = models.ForeignKey(Service, on_delete=models.CASCADE)

    department = models.ForeignKey(Department, on_delete=models.CASCADE, null=True)
    assigned_tl = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True)

    STATUS_CHOICES = [
        ("Pending", "Pending"),
        ("In Progress", "In Progress"),
        ("Completed", "Completed"),
        ("Not Completed", "Not Completed"),
        ("On Hold", "On Hold"),
    ]

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="Pending"
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.client_name} - {self.service}"


class TLTaskStatus(models.Model):
    task = models.ForeignKey(Task, on_delete=models.CASCADE)
    teamleader = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    progress = models.IntegerField(default=0)
    attachment = models.FileField(upload_to='tl_submissions/', null=True, blank=True)

    STATUS_CHOICES = [
        ("Pending", "Pending"),
        ("In Progress", "In Progress"),
        ("Completed", "Completed"),
        ("Not Completed", "Not Completed"),
        ("On Hold", "On Hold"),
    ]

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="Pending")
    updated_at = models.DateTimeField(auto_now=True)
    daily_update = models.TextField(null=True, blank=True)

    def __str__(self):
        return f"{self.task} - {self.teamleader}"


class ExecutiveTaskStatus(models.Model):
    task = models.ForeignKey(Task, on_delete=models.CASCADE)
    executive = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    portion_of_task = models.TextField(null=True, blank=True)
    start_date = models.DateField()
    end_date = models.DateField()
    assigned_at = models.DateTimeField(auto_now_add=True)
    attachment = models.FileField(upload_to="exec_attachments/", null=True, blank=True)  # optional

    def __str__(self):
        return f"{self.task} - {self.executive}"

    @property
    def status(self):
        """Return the status from the latest submission, or 'Pending' if none exists."""
        latest_submission = self.executivetasksubmission_set.order_by('-updated_at').first()
        if latest_submission:
            return latest_submission.status
        return "Pending"


class ExecutiveTaskSubmission(models.Model):
    assignment = models.ForeignKey(ExecutiveTaskStatus, on_delete=models.CASCADE)
    progress = models.IntegerField(default=0)
    status = models.CharField(
        max_length=20,
        choices=[
            ("Pending", "Pending"),
            ("In Progress", "In Progress"),
            ("Completed", "Completed"),
            ("Not Completed", "Not Completed"),
            ("On Hold", "On Hold"),
        ],
        default="Pending"
    )
    daily_update = models.TextField(blank=True, null=True)
    attachment = models.FileField(upload_to="exec_submissions/", null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Submission for {self.assignment.task} by {self.assignment.executive}"


class ExecutivesNotification(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    exec_task = models.ForeignKey(ExecutiveTaskStatus, on_delete=models.CASCADE)  # Link directly to the task
    is_viewed = models.BooleanField(default=False)  # Mark if executive clicked "View Task"
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Notification for {self.user.username} - {self.task.client_name}"


class TLNotification(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    task = models.ForeignKey(Task, on_delete=models.CASCADE)
    is_viewed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Notification for TL: {self.user.username} - {self.task.client_name}"
