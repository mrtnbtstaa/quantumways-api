"""Test-run settings: identical to quantumways.settings but with a no-op cache.

The TokenBucketThrottle stores its buckets in the cache; with DummyCache every
request starts with a full bucket, so the endpoint test suite is never
rate-limited. Used only for the local endpoint verification run.
"""
from quantumways.settings import *  # noqa: F401,F403

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.dummy.DummyCache",
    }
}

# Print emails to the server console instead of SMTP so account-creation
# flows can be exercised without credentials.
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
