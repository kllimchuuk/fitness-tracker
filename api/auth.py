from django.http import HttpRequest
from ninja.security import django_auth

from authentication.models import User


async def async_django_auth(request: HttpRequest) -> User | None:
    user = await request.auser()
    return user if user.is_authenticated else None


__all__ = ["async_django_auth", "django_auth"]
