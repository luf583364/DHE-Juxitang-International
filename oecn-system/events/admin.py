from django.contrib import admin
from django.core.exceptions import PermissionDenied

from accounts.policies import require_admin
from events.models import AuditEvent, TestMail


class ReadOnlyEventAdmin(admin.ModelAdmin):
    actions = None

    def has_module_permission(self, request):
        try:
            require_admin(request.user)
        except PermissionDenied:
            return False
        return True

    def has_view_permission(self, request, obj=None):
        return self.has_module_permission(request)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(AuditEvent)
class AuditEventAdmin(ReadOnlyEventAdmin):
    list_display = ['created_at', 'actor', 'action', 'target', 'version', 'company']
    list_filter = ['action']
    search_fields = ['target']


@admin.register(TestMail)
class TestMailAdmin(ReadOnlyEventAdmin):
    list_display = ['created_at', 'recipient', 'subject', 'delivery_status']

    @admin.display(description='发送状态')
    def delivery_status(self, obj):
        return '未发送 / Not sent'
