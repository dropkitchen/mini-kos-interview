"""Powertools-based observability helpers.

The real platform wires structured logging, distributed tracing and metrics
through aws-lambda-powertools and ships them to Datadog. Here we expose the
same primitives so handlers look and feel like production code.
"""

from __future__ import annotations

from aws_lambda_powertools import Logger, Metrics, Tracer


def build_observability(service: str) -> tuple[Logger, Tracer, Metrics]:
    logger = Logger(service=service)
    tracer = Tracer(service=service)
    metrics = Metrics(namespace="KitchenOS", service=service)
    return logger, tracer, metrics
