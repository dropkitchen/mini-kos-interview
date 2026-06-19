"""Shared construct: build a REST API straight from an OpenAPI spec.

A small, simplified echo of KitchenOS's `KitchenOSRestApiGateway`
(`infrastructure/shared/rest_api_gateway.py`): the OpenAPI spec is the source of
truth, and `aws_apigateway.SpecRestApi` creates the routes + integrations from
it. Each operation's `x-amazon-apigateway-integration.uri` carries a
`x-lambda://<LogicalId>` placeholder; we swap it for the real Lambda invoke ARN
and grant API Gateway permission to call the function (`allow_invoke`).

Differences from production (kept simple on purpose): the real construct loads a
Redocly-bundled spec from the separate `platform-specs` submodule and supports
caching/auth/stage options. Here we read a local `openapi/<folder>/openapi.yaml`.
"""

from __future__ import annotations

import copy
from pathlib import Path

import aws_cdk as cdk
import yaml
from aws_cdk import aws_apigateway as apigw
from aws_cdk import aws_lambda as lambda_
from constructs import Construct

OPENAPI_ROOT = Path(__file__).resolve().parent.parent / "openapi"
_LAMBDA_PLACEHOLDER = "x-lambda://"


class KitchenOSRestApiGateway(Construct):
    """Create a SpecRestApi for a service from its OpenAPI spec."""

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        api_mapping_path: str,
        service_openapi_spec_folder: str,
        lambdas: dict[str, lambda_.IFunction],
        rest_api_name: str | None = None,
    ) -> None:
        super().__init__(scope, construct_id)

        spec = self._load_spec(service_openapi_spec_folder)
        spec = self._bind_lambda_integrations(spec, lambdas)

        self._api = apigw.SpecRestApi(
            self,
            "Resource",
            rest_api_name=rest_api_name or f"kitchenos-{api_mapping_path}",
            api_definition=apigw.ApiDefinition.from_inline(spec),
            deploy_options=apigw.StageOptions(stage_name="dev"),
        )

        # Let API Gateway invoke each referenced function (mirrors `allow_invoke`).
        for fn in lambdas.values():
            self.allow_invoke(fn)

    @property
    def rest_api_id(self) -> str:
        return self._api.rest_api_id

    def allow_invoke(self, fn: lambda_.IFunction) -> None:
        fn.add_permission(
            f"AllowInvoke{fn.node.id}",
            principal=cdk.aws_iam.ServicePrincipal("apigateway.amazonaws.com"),
            source_arn=self._api.arn_for_execute_api(),
        )

    # ---- helpers ------------------------------------------------------------
    @staticmethod
    def _load_spec(folder: str) -> dict:
        spec_path = OPENAPI_ROOT / folder / "openapi.yaml"
        return yaml.safe_load(spec_path.read_text())

    def _bind_lambda_integrations(
        self, spec: dict, lambdas: dict[str, lambda_.IFunction]
    ) -> dict:
        """Replace every `x-lambda://<LogicalId>` uri with the real invoke ARN."""
        spec = copy.deepcopy(spec)
        region = cdk.Stack.of(self).region
        for methods in spec.get("paths", {}).values():
            for operation in methods.values():
                integration = operation.get("x-amazon-apigateway-integration")
                if not integration:
                    continue
                uri = integration.get("uri", "")
                if not uri.startswith(_LAMBDA_PLACEHOLDER):
                    continue
                logical_id = uri[len(_LAMBDA_PLACEHOLDER):]
                fn = lambdas.get(logical_id)
                if fn is None:
                    raise KeyError(
                        f"OpenAPI integration references unknown Lambda '{logical_id}'. "
                        f"Provide it in `lambdas=` (have: {sorted(lambdas)})."
                    )
                integration["uri"] = (
                    f"arn:aws:apigateway:{region}:lambda:path/2015-03-31/"
                    f"functions/{fn.function_arn}/invocations"
                )
        return spec
