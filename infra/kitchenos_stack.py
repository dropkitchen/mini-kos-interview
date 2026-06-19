"""KitchenOS infrastructure as code.

Three DynamoDB tables, one EventBridge bus, and per-service Lambda functions
fronted by a single HTTP API. Event consumers are fed by EventBridge rules that
target per-consumer SQS queues (the classic rule -> queue -> Lambda fan-out).

Kept deliberately compact and readable.
"""

from __future__ import annotations

from pathlib import Path

import aws_cdk as cdk
from aws_cdk import aws_apigatewayv2 as apigw
from aws_cdk import aws_apigatewayv2_integrations as integrations
from aws_cdk import aws_dynamodb as dynamodb
from aws_cdk import aws_events as events
from aws_cdk import aws_events_targets as targets
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_lambda_event_sources as sources
from aws_cdk import aws_sqs as sqs
from constructs import Construct
from rest_api_gateway import KitchenOSRestApiGateway

SRC = str(Path(__file__).resolve().parent.parent / "src")


class KitchenOsStack(cdk.Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        bus = events.EventBus(self, "KitchenOsBus", event_bus_name="kitchenos-bus")

        devices = self._table("kitchenos-devices")
        sessions = self._table("kitchenos-sessions")
        recipes = self._table("kitchenos-recipes")

        common_env = {
            "KITCHENOS_EVENT_BUS_NAME": bus.event_bus_name,
            "KITCHENOS_BUS_TRANSPORT": "eventbridge",
            "POWERTOOLS_SERVICE_NAME": "kitchenos",
        }

        # --- API Lambdas -----------------------------------------------------
        sessions_api = self._fn("SessionsApi", "cooking_sessions", "api_handler", common_env)
        devices_api = self._fn("DevicesApi", "device_control", "api_handler", common_env)
        recipes_api = self._fn("RecipesApi", "recipes", "api_handler", common_env)

        sessions.grant_read_write_data(sessions_api)
        devices.grant_read_write_data(devices_api)
        recipes.grant_read_write_data(recipes_api)
        for fn in (sessions_api, devices_api):
            bus.grant_put_events_to(fn)

        # cooking-session: API built from its OpenAPI spec via the shared construct
        # (the worked example of our spec-driven pattern). The Lambda's logical id
        # must match the `x-lambda://CookingSessionsApiLambda` integration in
        # openapi/cooking-session/openapi.yaml.
        sessions_api.node.default_child.override_logical_id("CookingSessionsApiLambda")
        cooking_api = KitchenOSRestApiGateway(
            self,
            "CookingSessionApi",
            api_mapping_path="cooking-session",
            service_openapi_spec_folder="cooking-session",
            lambdas={"CookingSessionsApiLambda": sessions_api},
            rest_api_name="Cooking Session API",
        )

        # device-control and recipes are fronted by a plain HTTP API; cooking-session
        # uses the spec-driven SpecRestApi construct above.
        http_api = apigw.HttpApi(self, "KitchenOsApi")
        self._route(http_api, "/devices/{proxy+}", devices_api)
        self._route(http_api, "/recipes/{proxy+}", recipes_api)

        # --- Event consumers (rule -> SQS -> Lambda) -------------------------
        devices_events = self._fn("DevicesEvents", "device_control", "events_handler", common_env)
        sessions_events = self._fn(
            "SessionsEvents", "cooking_sessions", "events_handler", common_env
        )
        devices.grant_read_write_data(devices_events)
        sessions.grant_read_write_data(sessions_events)
        bus.grant_put_events_to(devices_events)

        self._subscribe(bus, "SessionStartedToDevices", ["cooking.session.started"], devices_events)
        self._subscribe(
            bus,
            "TelemetryToSessions",
            ["device.telemetry.reported"],
            sessions_events,
        )

        cdk.CfnOutput(self, "HttpApiUrl", value=http_api.url or "")
        cdk.CfnOutput(self, "CookingApiId", value=cooking_api.rest_api_id)

    # ---- helpers ------------------------------------------------------------
    def _table(self, name: str) -> dynamodb.Table:
        return dynamodb.Table(
            self,
            name,
            table_name=name,
            partition_key=dynamodb.Attribute(name="pk", type=dynamodb.AttributeType.STRING),
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
            removal_policy=cdk.RemovalPolicy.DESTROY,
        )

    def _fn(self, cid: str, service: str, handler: str, env: dict[str, str]) -> lambda_.Function:
        return lambda_.Function(
            self,
            cid,
            runtime=lambda_.Runtime.PYTHON_3_14,
            handler=f"kitchenos.services.{service}.handler.{handler}",
            code=lambda_.Code.from_asset(
                SRC,
                bundling=cdk.BundlingOptions(
                    image=lambda_.Runtime.PYTHON_3_14.bundling_image,
                    command=[
                        "bash",
                        "-c",
                        "pip install aws-lambda-powertools aws-xray-sdk pydantic pydantic-settings "
                        "-t /asset-output && cp -r . /asset-output",
                    ],
                ),
            ),
            environment=env,
            tracing=lambda_.Tracing.ACTIVE,
            timeout=cdk.Duration.seconds(15),
        )

    def _route(self, api: apigw.HttpApi, path: str, fn: lambda_.Function) -> None:
        api.add_routes(
            path=path,
            methods=[apigw.HttpMethod.ANY],
            integration=integrations.HttpLambdaIntegration(f"{fn.node.id}Int", fn),
        )

    def _subscribe(
        self,
        bus: events.EventBus,
        cid: str,
        detail_types: list[str],
        fn: lambda_.Function,
    ) -> None:
        queue = sqs.Queue(self, f"{cid}Queue", visibility_timeout=cdk.Duration.seconds(60))
        events.Rule(
            self,
            f"{cid}Rule",
            event_bus=bus,
            event_pattern=events.EventPattern(detail_type=detail_types),
            targets=[targets.SqsQueue(queue)],
        )
        fn.add_event_source(sources.SqsEventSource(queue, batch_size=10))
