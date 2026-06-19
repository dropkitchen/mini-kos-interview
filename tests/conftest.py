"""Shared pytest fixtures.

Every test runs against a moto-mocked DynamoDB and the in-memory event bus, so
the suite is fast, hermetic, and needs no AWS account.
"""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("AWS_DEFAULT_REGION", "eu-west-1")
os.environ.setdefault("AWS_ACCESS_KEY_ID", "testing")
os.environ.setdefault("AWS_SECRET_ACCESS_KEY", "testing")
os.environ["KITCHENOS_BUS_TRANSPORT"] = "memory"

from moto import mock_aws  # noqa: E402

from kitchenos.core.config import reset_settings  # noqa: E402
from kitchenos.core.storage import create_tables_for_local  # noqa: E402


@pytest.fixture(autouse=True)
def aws_backend():
    with mock_aws():
        reset_settings()
        create_tables_for_local()
        yield
