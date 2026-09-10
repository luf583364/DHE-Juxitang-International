from django.contrib import admin
from accounts.models import Company
from trading.models import CompanySubmission, Product


class ReadOnlyAdmin(admin.ModelAdmin):
    # Writes use the business endpoints; Django admin must not bypass review/version checks.
    def has_module_permission(self, request):
        return request.user.is_active and request.user.role == 'admin'

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_view_permission(self, request, obj=None):
        return request.user.is_active and request.user.role == 'admin'


admin.site.register(Product, ReadOnlyAdmin)
admin.site.register(CompanySubmission, ReadOnlyAdmin)
admin.site.register(Company, ReadOnlyAdmin)
