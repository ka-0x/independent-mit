from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import AuditLog, Notification, Role, StudentProfile, User

admin.site.register(User, UserAdmin)
admin.site.register(Role)
admin.site.register(StudentProfile)
admin.site.register(AuditLog)
admin.site.register(Notification)
