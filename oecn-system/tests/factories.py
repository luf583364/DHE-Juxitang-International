from types import SimpleNamespace
import secrets
from accounts.models import Company, Membership, User


def account_case():
    """Test data only: two tenants, two assigned sales, one unlinked customer."""
    admin = User.objects.create_superuser('admin@example.test', secrets.token_urlsafe(24))
    sales = User.objects.create_user('sales@example.test', role=User.Role.SALES)
    other_sales = User.objects.create_user('other-sales@example.test', role=User.Role.SALES)
    company = Company.objects.create(name='Test Company A', assigned_sales=sales)
    other_company = Company.objects.create(name='Test Company B', assigned_sales=other_sales)
    customer = User.objects.create_user('buyer@example.test')
    colleague = User.objects.create_user('colleague@example.test')
    outsider = User.objects.create_user('outsider@example.test')
    unlinked = User.objects.create_user('unlinked@example.test')
    for user, tenant in [(customer, company), (colleague, company), (outsider, other_company)]:
        Membership.objects.create(user=user, company=tenant)
    return SimpleNamespace(**locals())
