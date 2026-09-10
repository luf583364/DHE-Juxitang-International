"""One fresh database authority check for every endpoint and service."""
from django.core.exceptions import PermissionDenied
from accounts.models import Company, User


def current_user(actor):
    if not actor or not getattr(actor, 'is_authenticated', False):
        raise PermissionDenied
    user = User.objects.filter(pk=actor.pk, is_active=True).first()
    if user is None:
        raise PermissionDenied
    return user


def require_admin(actor):
    actor = current_user(actor)
    if actor.role != User.Role.ADMIN:
        raise PermissionDenied
    return actor


def companies_for(actor):
    actor = current_user(actor)
    if actor.role == User.Role.ADMIN:
        return Company.objects.all()
    if actor.role == User.Role.SALES:
        return Company.objects.filter(assigned_sales=actor)
    return Company.objects.filter(memberships__user=actor)


def require_company(actor, company_id):
    company = companies_for(actor).filter(pk=company_id).first()
    if company is None:
        raise PermissionDenied
    return company
