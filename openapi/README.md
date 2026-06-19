# OpenAPI specs — the source of truth

These per-service specs drive **three** things, the same way the real KitchenOS
platform does:

1. **Infrastructure.** The shared `KitchenOSRestApiGateway` CDK construct
   (`infra/rest_api_gateway.py`) builds an `aws_apigateway.SpecRestApi` directly
   from a service's `openapi.yaml`. Routes and integrations come from the spec —
   each method's `x-amazon-apigateway-integration` links to a Lambda by **logical
   id** (e.g. `CookingSessionsApiLambda`), and the construct substitutes the real
   invoke ARN at synth time.
2. **Local routing.** `scripts/local_harness.py` loads these specs and prints the
   spec-defined routes on startup, so the same contract is visible locally.
3. **Docs / clients.** (This sample stops at infra + local; the real platform
   also generates Bruno collections and mkdocs from the same specs.)

## How this differs from production

In the real `platform-kitchenos`, the specs are **not** committed here — they
live in a separate **`platform-specs`** repo, pulled in as a git submodule,
authored with `$ref`s (`openapi_wrefs.yaml`) and **bundled by Redocly CLI** into
`openapi.yaml`. The CDK construct, runtime **request/response validation**
(`ValidationError` / `NonCompliantError`), Bruno, and the docs all consume that
bundled spec. We inline a single bundled `openapi.yaml` per service here to keep
this sample self-contained.
