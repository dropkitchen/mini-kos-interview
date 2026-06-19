"""Tiny DynamoDB repository.

A thin wrapper over a boto3 DynamoDB resource. Each aggregate gets its own
table with a single ``pk`` partition key. This is deliberately minimal so the
domain logic stays readable; it could be swapped for PynamoDB or SQLModel.
"""

from __future__ import annotations

import json
from decimal import Decimal
from typing import Any

import boto3

from kitchenos.core.config import get_settings


def _to_dynamo(item: dict[str, Any]) -> dict[str, Any]:
    # DynamoDB has no float type; round-trip through JSON to turn floats into Decimal.
    return json.loads(json.dumps(item), parse_float=Decimal)


def _from_dynamo(value: Any) -> Any:
    # Convert DynamoDB Decimals back into plain ints/floats for Pydantic.
    if isinstance(value, list):
        return [_from_dynamo(v) for v in value]
    if isinstance(value, dict):
        return {k: _from_dynamo(v) for k, v in value.items()}
    if isinstance(value, Decimal):
        return int(value) if value % 1 == 0 else float(value)
    return value


class Repository:
    def __init__(self, table_name: str) -> None:
        settings = get_settings()
        self._resource = boto3.resource("dynamodb", region_name=settings.aws_region)
        self._table = self._resource.Table(table_name)

    def put(self, item: dict[str, Any]) -> None:
        self._table.put_item(Item=_to_dynamo(item))

    def get(self, pk: str) -> dict[str, Any] | None:
        item = self._table.get_item(Key={"pk": pk}).get("Item")
        return _from_dynamo(item) if item is not None else None

    def scan(self) -> list[dict[str, Any]]:
        return [_from_dynamo(item) for item in self._table.scan().get("Items", [])]


def create_tables_for_local() -> None:
    """Create all tables on the (moto-mocked or local) DynamoDB endpoint."""
    settings = get_settings()
    resource = boto3.resource("dynamodb", region_name=settings.aws_region)
    for name in (settings.devices_table, settings.sessions_table, settings.recipes_table):
        resource.create_table(
            TableName=name,
            KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}],
            AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}],
            BillingMode="PAY_PER_REQUEST",
        )
