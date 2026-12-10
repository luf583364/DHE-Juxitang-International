from datetime import timedelta
from concurrent.futures import ThreadPoolExecutor
from threading import Event
import re
from unittest.mock import patch
from django.db import connections
from django.test import TestCase, TransactionTestCase, Client, override_settings
from django.utils import timezone
from accounts.models import User, Company, LoginThrottle, RegistrationChallenge, RegistrationMail
from accounts.registration import digest, register_customer
from accounts.views import throttle_key
from django.core.exceptions import ValidationError
from tests.factories import account_case


@override_settings(REGISTRATION_EMAIL_MODE='local')
class RegistrationTests(TestCase):
    def data(self,**overrides):
        return dict(email='new@example.test',code='123456',password='Copper-river-92-TEST!',
            confirmation='Copper-river-92-TEST!',full_name='Test Buyer',country='Singapore',
            mobile='+65 555 0100',company_name='Existing Company',company_address='Test Road',**overrides)

    def challenge(self,identity='browser',code='123456'):
        now=timezone.now()
        return RegistrationChallenge.objects.create(email='new@example.test',session_digest=identity,
            code_digest=digest('new@example.test:'+code),expires_at=now+timedelta(minutes=10),sent_at=now)

    def test_signup_stores_identity_and_prefills_new_company_without_joining_existing_tenant(self):
        old=Company.objects.create(name='Existing Company')
        self.challenge()
        user=register_customer(data=self.data(),identity='browser')
        self.assertEqual(user.role,'customer')
        self.assertTrue(user.self_registered)
        self.assertTrue(user.check_password(self.data()['password']))
        self.assertNotEqual(user.password,self.data()['password'])
        self.assertIsNotNone(user.email_verified_at)
        self.assertEqual(user.full_name,'Test Buyer')
        self.assertEqual(user.mobile,'+65 555 0100')
        self.assertNotEqual(user.membership.company_id,old.pk)
        self.assertEqual(user.membership.company.registered_address,'Test Road')
        self.assertEqual(user.membership.company.verification_status,'draft')
        with self.assertRaises(ValidationError):
            register_customer(data=self.data(),identity='browser')
        self.assertEqual(User.objects.filter(email='new@example.test').count(),1)

    def test_wrong_session_expiry_attempt_limit_and_role_injection(self):
        challenge=self.challenge()
        with self.assertRaises(ValidationError):
            register_customer(data=self.data(),identity='other-browser')
        for _ in range(5):
            with self.assertRaises(ValidationError):
                register_customer(data={**self.data(),'code':'000000'},identity='browser')
        challenge.refresh_from_db()
        self.assertEqual(challenge.attempts,5)
        with self.assertRaises(ValidationError):
            register_customer(data=self.data(),identity='browser')
        challenge.attempts=0
        challenge.expires_at=timezone.now()-timedelta(seconds=1)
        challenge.save()
        with self.assertRaises(ValidationError):
            register_customer(data=self.data(),identity='browser')
        with self.assertRaises(ValidationError):
            register_customer(data={**self.data(),'role':'admin'},identity='browser')
        self.assertFalse(User.objects.exists())

    def test_verified_code_reports_an_existing_account(self):
        User.objects.create_user(email='new@example.test',password='Existing-account-92!')
        self.challenge()
        with self.assertRaisesMessage(ValidationError,'registration_account_exists'):
            register_customer(data=self.data(),identity='browser')

    def test_create_requires_a_sent_code_without_consuming_verification_attempts(self):
        for _ in range(6):
            response=self.client.post('/app/api/registration/create/',self.data(),content_type='application/json')
            self.assertEqual(response.status_code,400)
            self.assertEqual(response.json()['error'],'registration_code_required')
        self.assertFalse(LoginThrottle.objects.filter(
            key=throttle_key('email:registration-verify:new@example.test')).exists())
        self.assertFalse(User.objects.filter(email='new@example.test').exists())

    def set_captcha(self,client):
        session=client.session
        session['registration_captcha']={'digest':digest('ABCDE'),'expires':(timezone.now()+timedelta(minutes=5)).timestamp()}
        session.save()

    @override_settings(REGISTRATION_EMAIL_MODE='disabled')
    def test_disabled_mail_blocks_delivery_and_registration_even_with_an_existing_code(self):
        self.set_captcha(self.client)
        from accounts.registration import session_identity
        identity=session_identity(self.client.get('/app/login/').wsgi_request)
        challenge=self.challenge(identity=identity)
        with patch('accounts.registration.EmailMessage.send') as send:
            for path,data in [('code',{'email':'new@example.test','captcha':'ABCDE'}),('create',self.data())]:
                response=self.client.post('/app/api/registration/'+path+'/',data,content_type='application/json')
                self.assertEqual(response.status_code,503)
                self.assertEqual(response.json(),{'error':'registration_disabled'})
            send.assert_not_called()
        with self.assertRaisesMessage(ValidationError,'registration_disabled'):
            register_customer(data=self.data(),identity=identity)
        challenge.refresh_from_db()
        self.assertEqual(challenge.attempts,0)
        self.assertIsNone(challenge.consumed_at)
        self.assertFalse(RegistrationMail.objects.exists())
        self.assertFalse(User.objects.exists())
        self.assertFalse(LoginThrottle.objects.exists())

    @override_settings(REGISTRATION_EMAIL_MODE='disabled')
    def test_disabled_registration_shows_notice_and_keeps_login_and_admin_invitations(self):
        from accounts.services import create_invitation
        self.assertContains(self.client.get('/app/login/'),'自助注册暂时关闭')
        self.assertNotContains(self.client.get('/app/login/'),'/app/register/')
        self.assertRedirects(self.client.get('/app/register/'),'/app/login/')
        target='/app/?product=123#inquiry-new'
        response=self.client.get('/app/register/',{'next':target})
        self.assertRedirects(response,'/app/login/?next=%2Fapp%2F%3Fproduct%3D123%23inquiry-new')
        case=account_case()
        _,token=create_invitation(actor=case.admin,email='invited@example.test',role='customer',company_id=case.company.pk)
        response=self.client.post('/app/api/invitations/accept/',
            {'token':token,'email':'invited@example.test','password':self.data()['password']},content_type='application/json')
        self.assertEqual(response.status_code,201)
        response=self.client.post('/app/api/login/',
            {'email':'invited@example.test','password':self.data()['password']},content_type='application/json')
        self.assertEqual(response.status_code,200)

    def test_http_code_registration_csrf_and_private_local_mail(self):
        self.assertContains(self.client.get('/app/login/'),'/app/register/')
        self.assertContains(self.client.get('/app/register/'),'registration-form')
        image=self.client.get('/app/api/registration/captcha/')
        self.assertEqual(image.status_code,200)
        self.assertTrue(image.content.startswith(b'\x89PNG'))
        self.set_captcha(self.client)
        response=self.client.post('/app/api/registration/code/',{'email':'new@example.test','captcha':'ABCDE'},content_type='application/json')
        self.assertEqual(response.status_code,200)
        self.assertEqual(set(response.json()),{'sent','delivery'})
        code=re.search(r'\d{6}',RegistrationMail.objects.get().body).group()
        self.assertEqual(code,'111111')
        self.assertEqual(self.client.get('/app/api/registration/mail/').status_code,401)
        response=self.client.post('/app/api/registration/create/',{**self.data(),'code':code},content_type='application/json')
        self.assertEqual(response.status_code,201)
        self.assertEqual(response.json()['next'],'/app/login/')
        self.assertFalse(RegistrationMail.objects.exists())
        self.assertIsNone(self.client.get('/app/api/session/').json()['user'])
        login_page=self.client.get('/app/login/')
        self.assertContains(login_page,'Account created.')
        self.assertContains(login_page,'value="new@example.test"')
        self.assertNotContains(self.client.get('/app/login/'),'Account created.')
        signed_in=self.client.post('/app/api/login/',
            {'email':'new@example.test','password':self.data()['password']},content_type='application/json')
        self.assertEqual(signed_in.status_code,200)
        self.assertEqual(self.client.get('/app/api/session/').json()['user']['full_name'],'Test Buyer')
        self.assertRedirects(self.client.get('/app/register/'),'/app/',fetch_redirect_response=False)
        self.assertEqual(self.client.get('/app/api/registration/mail/').status_code,403)
        csrf=Client(enforce_csrf_checks=True)
        self.assertEqual(csrf.post('/app/api/registration/code/',{},content_type='application/json').status_code,403)

    def test_mail_only_admin_and_cooldown_and_failed_captcha(self):
        case=account_case()
        RegistrationMail.objects.create(recipient='test@example.test',body='123456',expires_at=timezone.now()+timedelta(minutes=5))
        for user,expected in [(case.customer,403),(case.sales,403),(case.admin,200)]:
            self.client.force_login(user)
            self.assertEqual(self.client.get('/app/api/registration/mail/').status_code,expected)
        self.client.logout()
        self.set_captcha(self.client)
        r=self.client.post('/app/api/registration/code/',{'email':'new@example.test','captcha':'WRONG'},content_type='application/json')
        self.assertEqual(r.json()['error'],'captcha_invalid')
        self.assertFalse(RegistrationChallenge.objects.exists())
        self.set_captcha(self.client)
        self.client.post('/app/api/registration/code/',{'email':'new@example.test','captcha':'ABCDE'},content_type='application/json')
        self.set_captcha(self.client)
        r=self.client.post('/app/api/registration/code/',{'email':'new@example.test','captcha':'ABCDE'},content_type='application/json')
        self.assertEqual(r.status_code,429)

    @override_settings(REGISTRATION_EMAIL_MODE='smtp')
    def test_smtp_failure_never_reports_delivery_success(self):
        self.set_captcha(self.client)
        with patch('accounts.registration.EmailMessage.send',side_effect=OSError('private smtp details')):
            r=self.client.post('/app/api/registration/code/',{'email':'new@example.test','captcha':'ABCDE'},content_type='application/json')
        self.assertEqual(r.status_code,503)
        self.assertEqual(r.json(),{'error':'registration_delivery_failed'})
        self.assertFalse(RegistrationChallenge.objects.exists())

    @override_settings(REGISTRATION_EMAIL_MODE='smtp', DEFAULT_FROM_EMAIL='sender@example.test')
    def test_smtp_success_uses_configured_sender_without_local_plaintext_code(self):
        self.set_captcha(self.client)
        with patch('accounts.registration.EmailMessage.send',autospec=True,return_value=1) as send, patch('accounts.registration.secrets.randbelow',return_value=222222):
            response=self.client.post('/app/api/registration/code/',
                {'email':'new@example.test','captcha':'ABCDE'},content_type='application/json')
        self.assertEqual(response.json(),{'sent':True,'delivery':'smtp'})
        send.assert_called_once()
        self.assertIn('222222',send.call_args.args[0].body)
        self.assertNotIn('111111',send.call_args.args[0].body)
        self.assertFalse(RegistrationMail.objects.exists())
        self.assertEqual(len(RegistrationChallenge.objects.get().code_digest),64)


@override_settings(REGISTRATION_EMAIL_MODE='smtp', DEFAULT_FROM_EMAIL='sender@example.test')
class RegistrationDeliveryTests(TransactionTestCase):
    set_captcha = RegistrationTests.set_captcha

    def test_waiting_smtp_releases_write_lock_and_keeps_code_inactive_until_delivery(self):
        for succeed in (True, False):
            with self.subTest(succeed=succeed):
                client = Client()
                self.set_captcha(client)
                email = f'waiting-{str(succeed).lower()}@example.test'
                started, release = Event(), Event()
                atomic_states = []
                def send_email(message):
                    atomic_states.append(connections['default'].in_atomic_block)
                    started.set()
                    if not release.wait(10):
                        raise OSError('Test delivery timed out')
                    if not succeed:
                        raise OSError('Test delivery failure')
                    return 1
                def request_code():
                    try:
                        return client.post('/app/api/registration/code/',
                            {'email':email,'captcha':'ABCDE'},content_type='application/json')
                    finally:
                        connections.close_all()
                with patch('accounts.registration.EmailMessage.send', autospec=True, side_effect=send_email):
                    with ThreadPoolExecutor(max_workers=1) as executor:
                        result = executor.submit(request_code)
                        try:
                            self.assertTrue(started.wait(5))
                            Company.objects.create(name='Business write while SMTP waits')
                            self.assertEqual(atomic_states, [False])
                            self.assertTrue(RegistrationChallenge.objects.filter(email=email).exists())
                            self.assertFalse(RegistrationChallenge.objects.filter(
                                email=email,expires_at__gt=timezone.now()).exists())
                        finally:
                            release.set()
                        response = result.result(timeout=10)
                self.assertEqual(response.status_code, 200 if succeed else 503)
                if succeed:
                    self.assertTrue(RegistrationChallenge.objects.filter(
                        email=email,expires_at__gt=timezone.now()).exists())
                else:
                    self.assertFalse(RegistrationChallenge.objects.filter(email=email).exists())

    def test_failed_old_delivery_does_not_remove_a_newer_challenge(self):
        self.set_captcha(self.client)
        def replace_then_fail(message):
            RegistrationChallenge.objects.filter(email='new@example.test').update(
                code_digest=digest('new@example.test:333333'),
                sent_at=timezone.now()+timedelta(seconds=61),
                expires_at=timezone.now()+timedelta(minutes=10))
            raise OSError('Old delivery failed')
        with patch('accounts.registration.EmailMessage.send', autospec=True, side_effect=replace_then_fail):
            response = self.client.post('/app/api/registration/code/',
                {'email':'new@example.test','captcha':'ABCDE'},content_type='application/json')
        self.assertEqual(response.status_code, 503)
        self.assertEqual(RegistrationChallenge.objects.get(email='new@example.test').code_digest,
                         digest('new@example.test:333333'))
