from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from django.db.models.functions import Lower
from django.utils.crypto import salted_hmac


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, email, password=None, **extra):
        user = self.model(email=email.strip().lower(), **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra):
        extra.update(role='admin', is_staff=True, is_superuser=True)
        return self.create_user(email, password, **extra)


class User(AbstractUser):
    class Role(models.TextChoices):
        CUSTOMER = 'customer', 'Customer'
        SALES = 'sales', 'Sales'
        ADMIN = 'admin', 'Administrator'

    full_name = models.CharField(max_length=200, blank=True)
    country = models.CharField(max_length=100, blank=True)
    mobile = models.CharField(max_length=60, blank=True)
    self_registered = models.BooleanField(default=False)
    email_verified_at = models.DateTimeField(null=True, blank=True)
    username = None
    email = models.EmailField(unique=True)
    role = models.CharField(max_length=12, choices=Role.choices, default=Role.CUSTOMER)
    language = models.CharField(max_length=7, choices=[('en', 'English'), ('zh-hans', '中文')], default='en')
    session_version = models.PositiveIntegerField(default=0)
    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = []
    objects = UserManager()

    class Meta:
        constraints = [models.UniqueConstraint(Lower('email'), name='user_email_case_insensitive')]

    def save(self, *args, **kwargs):
        self.email = self.email.strip().lower()
        super().save(*args, **kwargs)

    def _get_session_auth_hash(self, secret=None):
        return salted_hmac('oecn.session', f'{self.password}:{self.session_version}',
                           secret=secret, algorithm='sha256').hexdigest()


class Company(models.Model):
    name = models.CharField(max_length=200)
    full_registered_name = models.CharField(max_length=250, blank=True)
    immediate_parent = models.CharField(max_length=250, blank=True)
    ultimate_parent = models.CharField(max_length=250, blank=True)
    registered_address = models.CharField(max_length=500, blank=True)
    head_office_address = models.CharField(max_length=500, blank=True)
    phone = models.CharField(max_length=60, blank=True)
    fax = models.CharField(max_length=60, blank=True)
    country = models.CharField(max_length=100, blank=True)
    registration_number = models.CharField(max_length=120, blank=True)
    ownership_status = models.CharField(max_length=120, blank=True)
    exchange_symbol = models.CharField(max_length=120, blank=True)
    website = models.URLField(blank=True)
    documents = models.JSONField(default=dict, blank=True)
    revision = models.PositiveIntegerField(default=0)
    verification_status = models.CharField(max_length=12, default='draft', choices=[
        ('draft', 'Draft'), ('pending', 'Pending review'), ('approved', 'Approved'), ('returned', 'Returned')])
    assigned_sales = models.ForeignKey(User, null=True, blank=True, on_delete=models.PROTECT,
                                      related_name='assigned_companies', limit_choices_to={'role': 'sales'})
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class Membership(models.Model):
    user = models.OneToOneField(User, on_delete=models.PROTECT, related_name='membership')
    company = models.ForeignKey(Company, on_delete=models.PROTECT, related_name='memberships')


class Invitation(models.Model):
    email = models.EmailField()
    role = models.CharField(max_length=12, choices=User.Role.choices)
    company = models.ForeignKey(Company, null=True, blank=True, on_delete=models.PROTECT)
    token_digest = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField()
    consumed_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    reset_user = models.ForeignKey(User, null=True, blank=True, on_delete=models.PROTECT, related_name='reset_invites')
    created_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='created_invites')
    created_at = models.DateTimeField(auto_now_add=True)


class LoginThrottle(models.Model):
    """Database-backed throttling survives restart; keys are digests, not emails."""
    key = models.CharField(max_length=64, primary_key=True)
    attempts = models.PositiveIntegerField(default=0)
    window_start = models.DateTimeField()


class RegistrationChallenge(models.Model):
    email = models.EmailField(unique=True)
    session_digest = models.CharField(max_length=64)
    code_digest = models.CharField(max_length=64)
    expires_at = models.DateTimeField()
    sent_at = models.DateTimeField()
    attempts = models.PositiveIntegerField(default=0)
    consumed_at = models.DateTimeField(null=True, blank=True)


class RegistrationMail(models.Model):
    recipient = models.EmailField()
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
