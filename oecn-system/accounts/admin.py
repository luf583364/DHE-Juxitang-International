"""Accounts are managed through audited services, never raw admin field edits."""
from django.contrib import admin
from accounts.models import Company, Invitation, Membership, User


class ReadOnlyAccountAdmin(admin.ModelAdmin):
    def has_module_permission(self, request):
        return request.user.is_active and request.user.role == 'admin'

    def has_view_permission(self, request, obj=None):
        return self.has_module_permission(request)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(User)
class AccountAdmin(ReadOnlyAccountAdmin):
    fields = ['email', 'role', 'is_active', 'language', 'date_joined']
    list_display = ['email', 'role', 'is_active']


@admin.register(Invitation)
class InvitationAdmin(ReadOnlyAccountAdmin):
    fields = ['email', 'role', 'company', 'expires_at', 'consumed_at', 'revoked_at', 'created_by']
    list_display = ['email', 'role', 'expires_at', 'consumed_at']


admin.site.register(Membership, ReadOnlyAccountAdmin)
# Company admin is owned by trading because changes must invalidate verification.
