"""Seed (or reset) a smoke-test user with the top-management role."""
import os

import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quantumways.settings')
django.setup()

from authentication_app.models import User, UserRole
from quantumways.constants import Role

EMAIL = "endpoint-smoke@qwb-test.local"
PASSWORD = "EndpointSmoke!2026"

# Remove any previous smoke user (cascades to role/profile/info)
User.objects.filter(email=EMAIL).delete()

user = User.objects.create_user(
    email=EMAIL,
    password=PASSWORD,
    first_name="Endpoint",
    last_name="Smoke",
)
user.is_active = True
user.is_user_active = True
user.save()

UserRole.objects.create(user=user, role=Role.TOP_MANAGEMENT)

# A second user with a KNOWN password, for the change-password endpoint test
PWD_EMAIL = "pwd-change-smoke@qwb-test.local"
User.objects.filter(email=PWD_EMAIL).delete()
pwd_user = User.objects.create_user(
    email=PWD_EMAIL,
    password="ChangeMe!2026x",
    first_name="Pwd",
    last_name="Change",
)
UserRole.objects.create(user=pwd_user, role=Role.CONSTRUCTION)

print("SEEDED:", EMAIL)
print("PASSWORD:", PASSWORD)
print("ID:", user.id)
print("PWD_USER:", PWD_EMAIL)
