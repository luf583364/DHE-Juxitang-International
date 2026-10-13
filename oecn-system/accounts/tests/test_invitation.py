from datetime import timedelta
import hashlib
import secrets
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from django.utils import timezone
from accounts.models import Invitation, User
from accounts.services import accept_invitation, change_password, create_invitation
from tests.factories import account_case


class InvitationTests(TestCase):
    def setUp(self):
        self.case = account_case()
        self.password = secrets.token_urlsafe(24)

    def invite(self, **changes):
        fields = dict(actor=self.case.admin, email='NEW@example.test', role='customer',
                      company_id=self.case.company.pk)
        return create_invitation(**(fields | changes))

    def test_binding_hashing_password_and_single_use(self):
        invite, token = self.invite()
        self.assertEqual(invite.token_digest, hashlib.sha256(token.encode()).hexdigest())
        self.assertNotEqual(invite.token_digest, token)
        user = accept_invitation(token=token, email='new@example.test', password=self.password)
        self.assertEqual(user.email, 'new@example.test')
        self.assertEqual(user.membership.company_id, self.case.company.pk)
        self.assertEqual(user.role, 'customer')
        self.assertFalse(user.is_staff)
        self.assertNotEqual(user.password, self.password)
        self.assertTrue(user.password.startswith('pbkdf2_sha256$'))
        self.assertTrue(user.check_password(self.password))
        with self.assertRaises(ValidationError):
            accept_invitation(token=token, email=user.email, password=self.password)

    def test_eight_character_personal_password_across_account_flows(self):
        from accounts.registration import validate_registration
        invite, token = self.invite(email='lufteam8@example.test')
        for password, code in [('Desk-77', 'password_too_short'),
                               ('password', 'password_too_common'),
                               ('94627183', 'password_entirely_numeric')]:
            with self.subTest(password=password), self.assertRaises(ValidationError) as error:
                accept_invitation(token=token, email=invite.email, password=password)
            self.assertIn(code, [item.code for item in error.exception.error_list])
        user = accept_invitation(token=token, email=invite.email, password='lufteam8')
        self.assertTrue(user.check_password('lufteam8'))
        changed = change_password(actor=user, old_password='lufteam8', new_password='lufteam9')
        self.assertTrue(changed.check_password('lufteam9'))
        data = {'email': invite.email, 'code': '123456', 'password': 'lufteam8', 'confirmation': 'lufteam8',
                'full_name': 'lufteam8', 'country': 'Singapore', 'mobile': '+65 555 0100',
                'company_name': 'Test Company', 'company_address': 'Test Road'}
        self.assertEqual(validate_registration(data), invite.email)

    def test_expired_revoked_wrong_email_and_weak_password(self):
        for mode in ['expired', 'revoked', 'wrong_email', 'weak_password']:
            with self.subTest(mode=mode):
                invite, token = self.invite(email=f'{mode}@example.test')
                if mode == 'expired':
                    Invitation.objects.filter(pk=invite.pk).update(expires_at=timezone.now() - timedelta(seconds=1))
                if mode == 'revoked':
                    Invitation.objects.filter(pk=invite.pk).update(revoked_at=timezone.now())
                with self.assertRaises(ValidationError):
                    accept_invitation(token=token, email='wrong@example.test' if mode == 'wrong_email' else invite.email,
                                      password='123' if mode == 'weak_password' else self.password)
                invite.refresh_from_db()
                self.assertIsNone(invite.consumed_at)
                self.assertFalse(User.objects.filter(email=invite.email).exists())

    def test_resend_revokes_previous_token(self):
        first, old_token = self.invite()
        second, token = self.invite()
        first.refresh_from_db()
        self.assertIsNotNone(first.revoked_at)
        with self.assertRaises(ValidationError):
            accept_invitation(token=old_token, email=first.email, password=self.password)
        self.assertEqual(accept_invitation(token=token, email=second.email, password=self.password).role, 'customer')

    def test_only_active_admin_can_invite(self):
        for actor in [self.case.customer, self.case.sales, self.case.unlinked]:
            with self.subTest(role=actor.role), self.assertRaises(PermissionDenied):
                self.invite(actor=actor)
        User.objects.filter(pk=self.case.admin.pk).update(is_active=False)
        with self.assertRaises(PermissionDenied):
            self.invite()  # Stale in-memory actor must not retain authority.

    def test_invalid_bindings_roles_and_existing_account_rejected(self):
        for fields in [{'role': 'owner'}, {'email': 'not email'}, {'company_id': None},
                       {'role': 'sales'}, {'email': self.case.customer.email}, {'company_id': 99999}]:
            with self.subTest(fields=fields), self.assertRaises(ValidationError):
                self.invite(**fields)

    def test_reset_preserves_membership_and_role(self):
        self.case.customer.set_password(self.password)
        self.case.customer.save()
        invite, token = self.invite(email=self.case.customer.email, reset=True)
        user = accept_invitation(token=token, email=invite.email, password=secrets.token_urlsafe(24))
        self.assertEqual(user.pk, self.case.customer.pk)
        self.assertEqual(user.membership.company_id, self.case.company.pk)
        self.assertEqual(user.role, 'customer')
        self.assertFalse(user.check_password(self.password))

    def test_reset_cannot_change_role_or_company(self):
        with self.assertRaises(ValidationError):
            self.invite(email=self.case.customer.email, reset=True, role='admin', company_id=None)

    def test_disabled_account_cannot_consume_reset(self):
        invite, token = self.invite(email=self.case.customer.email, reset=True)
        User.objects.filter(pk=self.case.customer.pk).update(is_active=False)
        with self.assertRaises(ValidationError):
            accept_invitation(token=token, email=invite.email, password=self.password)

    def test_password_change_revokes_pending_reset_invitation(self):
        self.case.customer.set_password(self.password)
        self.case.customer.save()
        invite, token = self.invite(email=self.case.customer.email, reset=True)
        change_password(actor=self.case.customer, old_password=self.password, new_password=secrets.token_urlsafe(24))
        with self.assertRaises(ValidationError):
            accept_invitation(token=token, email=invite.email, password=self.password)
