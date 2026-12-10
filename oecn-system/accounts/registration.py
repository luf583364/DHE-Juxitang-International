"""Public customer registration with session-bound, single-use email challenges."""
from datetime import timedelta
from io import BytesIO
import hmac
import secrets
import smtplib
from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.contrib.auth.password_validation import validate_password
from django.core.mail import get_connection, EmailMessage
from django.db import transaction, IntegrityError
from django.http import HttpResponse, JsonResponse
from django.utils import timezone
from django.utils.crypto import salted_hmac
from PIL import Image, ImageDraw, ImageFont
from accounts.models import User, Company, Membership, RegistrationChallenge, RegistrationMail
from accounts.policies import require_admin
from accounts.services import valid_email
from accounts.views import permit_attempt
from config.api import endpoint, payload
from events.services import record_event
from trading.services import invalid

FIELDS=('email','code','password','confirmation','full_name','country','mobile','company_name','company_address')


def digest(value):
    return salted_hmac('oecn.registration',value,algorithm='sha256').hexdigest()


def session_identity(request):
    if not request.session.session_key:
        request.session.create()
    return digest(request.session.session_key)


@endpoint('GET',public=True)
def captcha(request):
    answer=''.join(secrets.choice('23456789ABCDEFGHJKLMNPQRSTUVWXYZ') for _ in range(5))
    request.session['registration_captcha']={'digest':digest(answer),'expires':(timezone.now()+timedelta(minutes=5)).timestamp()}
    image=Image.new('RGB',(180,54),'#f4efe6')
    draw=ImageDraw.Draw(image)
    try: font=ImageFont.truetype('arial.ttf',28)
    except OSError: font=ImageFont.load_default(size=28)
    for _ in range(10):
        draw.line((secrets.randbelow(180),secrets.randbelow(54),secrets.randbelow(180),secrets.randbelow(54)),fill='#b8c8be')
    for i,char in enumerate(answer):
        draw.text((12+i*31,8+secrets.randbelow(7)),char,font=font,fill='#304c44')
    out=BytesIO();image.save(out,format='PNG')
    response=HttpResponse(out.getvalue(),content_type='image/png')
    response['Cache-Control']='no-store'
    return response


def check_captcha(request, value):
    saved=request.session.pop('registration_captcha',{})
    if (not isinstance(value,str) or len(value)>20 or saved.get('expires',0)<timezone.now().timestamp()
        or not hmac.compare_digest(saved.get('digest',''),digest(value.strip().upper()))):
        invalid('captcha_invalid')


@endpoint('POST',public=True)
def send_code(request):
    if settings.REGISTRATION_EMAIL_MODE == 'disabled':
        return JsonResponse({'error':'registration_disabled'},status=503)
    if request.user.is_authenticated:
        invalid('registration_signed_in')
    data=payload(request,('email','captcha'),('email','captcha'))
    email=valid_email(data['email'])
    if not permit_attempt('registration-send:'+email,request.META.get('REMOTE_ADDR','')):
        return JsonResponse({'error':'too_many_attempts'},status=429)
    check_captcha(request,data['captcha'])
    now=timezone.now()
    identity=session_identity(request)
    code='111111' if settings.REGISTRATION_EMAIL_MODE=='local' else f'{secrets.randbelow(1000000):06d}'
    with transaction.atomic():
        previous=RegistrationChallenge.objects.filter(email=email).first()
        if previous and previous.sent_at>now-timedelta(seconds=60):
            return JsonResponse({'error':'registration_cooldown'},status=429)
        # Do not deliver codes for an existing account; keep the public response identical.
        deliver=not User.objects.filter(email=email).exists()
        smtp=deliver and settings.REGISTRATION_EMAIL_MODE=='smtp'
        challenge,_=RegistrationChallenge.objects.update_or_create(email=email,defaults={
            'session_digest':identity,'code_digest':digest(email+':'+code),
            'expires_at':now if smtp else now+timedelta(minutes=10),
            'sent_at':now,'attempts':0,'consumed_at':None})
        if deliver:
            body=f'OECN registration code: {code}\nValid for 10 minutes. Do not share this code.'
            if not smtp:
                RegistrationMail.objects.filter(expires_at__lte=now).delete()
                RegistrationMail.objects.filter(recipient=email).delete()
                RegistrationMail.objects.create(recipient=email,body=body,expires_at=challenge.expires_at)
    if smtp:
        # Reserve the cooldown first; only activate this exact code after delivery, without holding a DB lock.
        pending=RegistrationChallenge.objects.filter(pk=challenge.pk,session_digest=identity,
            code_digest=challenge.code_digest,sent_at=now,consumed_at__isnull=True)
        try:
            connection=get_connection('django.core.mail.backends.smtp.EmailBackend',timeout=15)
            sent=EmailMessage('OECN registration verification',body,settings.DEFAULT_FROM_EMAIL,[email],connection=connection).send()
            if sent!=1:
                raise OSError('No email delivered')
        except (OSError,smtplib.SMTPException):
            pending.delete()
            return JsonResponse({'error':'registration_delivery_failed'},status=503)
        if not pending.update(expires_at=timezone.now()+timedelta(minutes=10)):
            return JsonResponse({'error':'registration_delivery_failed'},status=503)
    return JsonResponse({'sent':True,'delivery':settings.REGISTRATION_EMAIL_MODE})


def validate_registration(data):
    if set(data)!=set(FIELDS):
        invalid('invalid_fields')
    email=valid_email(data['email'])
    for key,limit in [('full_name',200),('country',100),('mobile',60),('company_name',200),('company_address',500)]:
        if not isinstance(data[key],str) or not data[key].strip() or len(data[key])>limit or any(ord(c)<32 for c in data[key]):
            invalid('invalid_fields')
    if not isinstance(data['password'],str) or len(data['password'])>128 or data['password']!=data['confirmation']:
        invalid('registration_password_mismatch')
    if not isinstance(data['code'],str) or len(data['code'])!=6 or not data['code'].isascii() or not data['code'].isdigit():
        invalid('registration_code_invalid')
    validate_password(data['password'],User(email=email,first_name=data['full_name'][:150]))
    return email


def register_customer(*, data, identity):
    if settings.REGISTRATION_EMAIL_MODE == 'disabled':
        invalid('registration_disabled')
    email=validate_registration(data)
    expected=digest(email+':'+data['code'])
    # Failed attempts must persist even when account creation is refused.
    with transaction.atomic():
        challenge=RegistrationChallenge.objects.filter(email=email).first()
        valid=bool(challenge and challenge.session_digest==identity and challenge.consumed_at is None
                   and challenge.expires_at>timezone.now() and challenge.attempts<5)
        if valid:
            challenge.attempts+=1
            challenge.save(update_fields=['attempts'])
            valid=hmac.compare_digest(challenge.code_digest,expected)
    if not valid:
        invalid('registration_code_invalid')
    password_hash=make_password(data['password'])
    try:
        with transaction.atomic():
            challenge=RegistrationChallenge.objects.get(email=email)
            if (challenge.session_digest!=identity or challenge.consumed_at is not None
                or challenge.expires_at<=timezone.now() or challenge.code_digest!=expected
                ):
                invalid('registration_code_invalid')
            if User.objects.filter(email=email).exists():
                invalid('registration_account_exists')
            # A matching company name never grants access to an existing tenant.
            company=Company.objects.create(name=data['company_name'].strip(),
                full_registered_name=data['company_name'].strip(),registered_address=data['company_address'].strip(),
                head_office_address=data['company_address'].strip(),country=data['country'].strip(),phone=data['mobile'].strip())
            user=User.objects.create(email=email,password=password_hash,role='customer',
                full_name=data['full_name'].strip(),country=data['country'].strip(),mobile=data['mobile'].strip(),
                self_registered=True,email_verified_at=timezone.now())
            Membership.objects.create(user=user,company=company)
            challenge.consumed_at=timezone.now()
            challenge.save(update_fields=['consumed_at'])
            RegistrationMail.objects.filter(recipient=email).delete()
            record_event(actor=user,action='account.registered',target=f'account:{user.pk}',company=company)
    except IntegrityError:
        invalid('registration_code_invalid')
    return user


@endpoint('POST',public=True)
def register(request):
    if settings.REGISTRATION_EMAIL_MODE == 'disabled':
        return JsonResponse({'error':'registration_disabled'},status=503)
    if request.user.is_authenticated:
        invalid('registration_signed_in')
    data=payload(request,FIELDS,FIELDS)
    email=valid_email(data['email'])
    identity=session_identity(request)
    if not RegistrationChallenge.objects.filter(email=email,session_digest=identity,
            consumed_at__isnull=True,expires_at__gt=timezone.now(),attempts__lt=5).exists():
        return JsonResponse({'error':'registration_code_required'},status=400)
    if not permit_attempt('registration-verify:'+email,request.META.get('REMOTE_ADDR','')):
        return JsonResponse({'error':'too_many_attempts'},status=429)
    user=register_customer(data=data,identity=identity)
    request.session['registration_complete_email']=user.email
    return JsonResponse({'next':'/app/login/'},status=201)


@endpoint('GET')
def local_mail(request):
    require_admin(request.user)
    rows=RegistrationMail.objects.filter(expires_at__gt=timezone.now()).order_by('-id')[:100]
    return JsonResponse({'items':[{'id':r.pk,'recipient':r.recipient,'body':r.body,
        'created_at':r.created_at,'expires_at':r.expires_at} for r in rows]})
