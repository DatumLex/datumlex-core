"""PostgreSQL CI settings restricted to the disposable loopback database."""

import os
import re
from urllib.parse import urlsplit
from uuid import uuid4

from .test_settings import *  # noqa: F403

url = urlsplit(os.environ.get("CI_DATABASE_URL", ""))
if (
    url.scheme not in {"postgres", "postgresql"}
    or url.hostname not in {"127.0.0.1", "localhost", "::1"}
    or url.path != "/datumlex_ci"
    or url.username != "datumlex_ci"
):
    raise ValueError("CI_DATABASE_URL must identify the disposable loopback datumlex_ci database/user")

test_database = os.environ.get("CI_TEST_DATABASE", f"test_datumlex_ci_{uuid4().hex[:12]}")
if not re.fullmatch(r"test_datumlex_ci_[a-z0-9]{8,16}", test_database):
    raise ValueError("CI_TEST_DATABASE must be a unique disposable test_datumlex_ci_<run> name")

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": "datumlex_ci",
        "USER": "datumlex_ci",
        "PASSWORD": url.password or "",
        "HOST": url.hostname,
        "PORT": url.port or 5432,
        "OPTIONS": {"connect_timeout": 10},
        "TEST": {"NAME": test_database},
    }
}
