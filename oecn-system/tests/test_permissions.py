from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from accounts.models import Company, Membership, User
from accounts.policies import companies_for, require_company
from accounts.services import assign_sales, link_member
from tests.factories import account_case


class PermissionTests(TestCase):
    def setUp(self):
        self.case = account_case()

    def test_company_scope(self):
        c = self.case
        for actor, expected in [(c.admin, [c.company.pk, c.other_company.pk]), (c.customer, [c.company.pk]),
                                (c.colleague, [c.company.pk]), (c.sales, [c.company.pk]),
                                (c.outsider, [c.other_company.pk]), (c.unlinked, [])]:
            with self.subTest(actor=actor.email):
                self.assertCountEqual(companies_for(actor).values_list('pk', flat=True), expected)

    def test_detail_scope_rechecks_actor_and_membership(self):
        c = self.case
        with self.assertRaises(PermissionDenied):
            require_company(c.customer, c.other_company.pk)
        self.assertEqual(require_company(c.customer, c.company.pk).pk, c.company.pk)
        Membership.objects.filter(user=c.customer).delete()
        with self.assertRaises(PermissionDenied):
            require_company(c.customer, c.company.pk)
        User.objects.filter(pk=c.admin.pk).update(is_active=False)
        with self.assertRaises(PermissionDenied):
            require_company(c.admin, c.company.pk)

    def test_only_admin_links_members(self):
        c = self.case
        with self.assertRaises(PermissionDenied):
            link_member(actor=c.customer, user_id=c.unlinked.pk, company_id=c.company.pk)
        link_member(actor=c.admin, user_id=c.unlinked.pk, company_id=c.company.pk)
        self.assertEqual(require_company(c.unlinked, c.company.pk).pk, c.company.pk)
        link_member(actor=c.admin, user_id=c.unlinked.pk, company_id=None)
        self.assertFalse(companies_for(c.unlinked).exists())
        with self.assertRaises(ValidationError):
            link_member(actor=c.admin, user_id=c.sales.pk, company_id=c.company.pk)

    def test_assignment_revokes_previous_sales_access(self):
        c = self.case
        with self.assertRaises(PermissionDenied):
            assign_sales(actor=c.sales, company_id=c.company.pk, sales_id=c.other_sales.pk)
        assign_sales(actor=c.admin, company_id=c.company.pk, sales_id=c.other_sales.pk)
        with self.assertRaises(PermissionDenied):
            require_company(c.sales, c.company.pk)
        self.assertEqual(require_company(c.other_sales, c.company.pk).pk, c.company.pk)
        with self.assertRaises(ValidationError):
            assign_sales(actor=c.admin, company_id=c.company.pk, sales_id=c.customer.pk)

    def test_same_name_never_grants_membership(self):
        c = self.case
        duplicate = Company.objects.create(name=c.company.name)
        with self.assertRaises(PermissionDenied):
            require_company(c.customer, duplicate.pk)
