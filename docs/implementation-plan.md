x# Python URL Shortener API Implementation Plan

## Goal and stack

Build a small Python-only URL shortener API. Use Python 3.13+, FastAPI, Pydantic, SQLAlchemy, SQLite, and pytest. Use `.venv/` for the local virtual environment and declare runtime/development dependencies in `pyproject.toml`. Include Uvicorn as the ASGI server for local/runtime serving and HTTPX as a test-only dependency for FastAPI's HTTP test client. Do not add Go or other dependencies without a demonstrated need.

The MVP provides public redirects and a single-owner authenticated link management API. It targets one service instance with a persistent local SQLite file and backups. It does not include user registration, anonymous link creation, custom aliases, destination editing, expiration, or click analytics.

## Architecture

Use a small layered FastAPI application:

- **API layer (`app/api/`)**: FastAPI routers, bearer-key auth dependencies, request parsing, and mapping application outcomes to HTTP responses. Keep handlers thin.
- **Schemas (`app/schemas/`)**: Pydantic request and response models. Do not expose SQLAlchemy models as API responses.
- **Services (`app/services/`)**: link creation rules, short-code collision handling and transaction boundaries.
- **Persistence (`app/models/`, `app/database.py`)**: SQLAlchemy models, SQLite engine/session setup, and focused queries called by services. Do not add a repository wrapper until persistence needs justify it.
- **Application setup (`app/main.py`, `app/config.py`, `app/errors.py`)**: app factory/lifespan, typed settings, and shared error mapping.
- **Tests (`tests/unit/`, `tests/integration/`)**: pytest unit and API/database integration coverage using an isolated temporary SQLite database.

Persist an immutable UUIDv4 resource ID, generated public code, destination URL, creation time, and enabled state. Store `id` as a canonical 36-character UUID string in SQLite, as the `PRIMARY KEY NOT NULL`; store `code` as `VARCHAR(7) NOT NULL UNIQUE` with a SQLite `CHECK` requiring exactly seven ASCII alphanumeric characters. Enforce the same code shape at the API boundary and retry a bounded number of times on generated-code collisions. V1 has one configured bearer key and no per-link owner column; anyone holding that key can manage the complete link collection. Generate `id` once on creation and never update it. Keep schema evolution simple for the MVP; reassess a migration dependency if schema changes need a formal migration workflow.

## API contract

Management requests use `Authorization: Bearer <API_KEY>`. Redirect requests are public. JSON request and response bodies use UTF-8. Every link has an immutable UUIDv4 `id` used by management endpoints and as a deterministic list-order tie-breaker; it is never used in redirect URLs. Every link has a unique generated public `code` used in redirect URLs. Expose UUID IDs as canonical 36-character UUID strings. Generated codes must match ASCII `[A-Za-z0-9]{7}`; custom aliases are not accepted. Create requests accept only the `url` field; unknown fields, including client-supplied `id` or `code`, return `422 Unprocessable Entity`.

### `POST /api/v1/links` — create a link

**Request**

```http
POST /api/v1/links
Authorization: Bearer <API_KEY>
Content-Type: application/json
```

```json
{"url": "https://example.com/article?id=42"}
```

**Response: `201 Created`**

`Location` points to the new management resource. The response body explicitly returns the resource `id` and generated redirect `code`.

```http
Location: /api/v1/links/550e8400-e29b-41d4-a716-446655440000
```

```json
{
  "data": {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "code": "aB3xYz9",
    "url": "https://example.com/article?id=42",
    "created_at": "2026-12-27T15:04:05Z",
    "enabled": true
  }
}
```

The API does not make an outbound request to the submitted URL.

### `GET /api/v1/links/{id}` — retrieve a link

Requires the bearer key. The path `id` is the UUID string returned by create; it is distinct from the public short `code`. No request body. A malformed UUID returns `422 Unprocessable Entity` using the standard error envelope.

**Request**

```http
GET /api/v1/links/550e8400-e29b-41d4-a716-446655440000
Authorization: Bearer <API_KEY>
```

**Response: `200 OK`** — same `data` link object shown above. A valid API-key holder can retrieve disabled links; `enabled` is `false` after deletion.

**Response: `404 Not Found`** — no link exists for that UUID. A well-formed UUID that does not identify a resource returns 404.

### `GET /api/v1/links` — list links

Requires the bearer key. No request body. Query parameters: `limit` defaults to 20 and must be 1–100; `offset` defaults to 0 and must be nonnegative. Ordering is `created_at DESC, id DESC` (UUID as the deterministic tie-breaker). Invalid query values return `422 Unprocessable Entity` using the standard error envelope.

**Request**

```http
GET /api/v1/links?limit=20&offset=0
Authorization: Bearer <API_KEY>
```

**Response: `200 OK`**

```json
{
  "data": [
    {
      "id": "550e8400-e29b-41d4-a716-446655440000",
      "code": "aB3xYz9",
      "url": "https://example.com/article?id=42",
      "created_at": "2026-12-27T15:04:05Z",
      "enabled": true
    }
  ],
  "meta": {
    "limit": 20,
    "offset": 0,
    "has_more": false,
    "next_offset": null
  }
}
```

`next_offset` is `offset + limit` when `has_more` is true and `null` otherwise. The API does not return a total count in v1.

### `DELETE /api/v1/links/{id}` — disable a link

Requires the bearer key. The path `id` must be the UUID returned by create, not the public code. No request body. A malformed UUID returns `422 Unprocessable Entity`. This operation is idempotent for an existing link in the managed collection: it marks the link disabled and never reuses its code.

**Request**

```http
DELETE /api/v1/links/550e8400-e29b-41d4-a716-446655440000
Authorization: Bearer <API_KEY>
```

**Response: `204 No Content`** — no response body. Repeating the request for the same existing ID also returns 204.

**Response: `404 Not Found`** — no link exists for that UUID. A well-formed UUID that does not identify a resource returns 404.

### `GET /{code}` — redirect

Public; no API key and no request body. The path value is the public short code, never the management UUID. A code must be exactly seven alphanumeric characters; invalid code shape returns `404 Not Found` to avoid exposing code-validation details.

**Request**

```http
GET /aB3xYz9
```

**Response: `302 Found`** — `Location` is the stored destination and `Cache-Control` is `no-store`. The response has no JSON body.

**Response: `404 Not Found`** — code does not exist or the link is disabled. Expiration is not supported in v1.

### URL validation

Accept an absolute URL of at most 2,048 characters with an `http` or `https` scheme and a hostname. Reject leading/trailing whitespace, control characters, embedded user credentials, `localhost` names, and literal loopback, link-local, and private IP addresses. Validate without rewriting the submitted URL; store and return its exact submitted string. Serialize `created_at` as an ISO 8601 UTC timestamp ending in `Z`. Do not resolve or fetch destinations. This literal-address restriction is a destination policy, not a complete SSRF defense for a future feature that makes outbound requests.

### Error response format

All API errors use this envelope; omit `details` when not useful:

```json
{
  "error": {
    "code": "validation_error",
    "message": "Request validation failed",
    "details": [
      {"field": "url", "code": "invalid_url", "message": "Must be an absolute HTTP or HTTPS URL"}
    ]
  }
}
```

Use `400` for malformed JSON, `422` for invalid fields, UUIDs, or query parameters, `401` for missing/invalid API key, `404` for unknown/disabled redirects or a well-formed UUID with no resource, `429` when the deployment boundary rate limit is exceeded, and `500` with code `internal_error` for unexpected failures. All application and deployment-generated API errors, including `429`, must use the same envelope. Never expose SQL, stack traces, secrets, or raw exception messages. There are no custom-alias conflicts in v1.

## Decisions recorded for the MVP

- **Authentication and ownership:** one configured bearer API key; no user accounts or per-link owner column. The valid key grants management access to the full collection. Refuse application startup if the key is not configured; when configured, return 401 for missing or invalid request credentials. Keep the key outside source control, compare safely, and never log it. Revisit before multi-user deployment.
- **Anonymous creation:** disabled; link creation and management require the bearer key.
- **Custom aliases:** unsupported in v1; all codes are generated and uniqueness is enforced by SQLite.
- **Expiration and editing:** unsupported in v1; destinations are immutable after creation.
- **Deletion:** soft-disable links; `DELETE` returns `204`, disabled links resolve as `404`, and codes are never reused.
- **Redirect:** `302 Found` with `Cache-Control: no-store` so disable behavior is not undermined by permanent client caching.
- **URL safety:** accept absolute HTTP(S) URLs up to 2,048 characters; reject surrounding whitespace, credentials, control characters, localhost names, and literal private/loopback/link-local IPs; preserve the submitted URL string. Never fetch a target. Any future outbound fetch/preview feature requires a separate SSRF design with connection-time DNS/IP checks and redirect revalidation.
- **Errors:** stable `{error: {code, message, details?}}` envelope and centralized mapping.
- **Pagination:** offset pagination, default limit 20 and maximum 100, offset default 0, stable order by creation time then ID descending. Revisit cursor pagination if scale or consistency needs change.
- **Analytics:** excluded from v1 to avoid extra write load and privacy/retention scope. Disabled records are retained in SQLite in v1, and their codes are never reused.
- **Deployment:** one service instance, persistent local SQLite file, and backups.

## Suggested project directory structure

```text
.
├── app/
│   ├── __init__.py
│   ├── main.py                 # FastAPI app factory and router registration
│   ├── config.py               # typed settings from environment
│   ├── database.py             # SQLite engine and SQLAlchemy session setup
│   ├── errors.py               # application errors and HTTP error mapping
│   ├── api/
│   │   ├── __init__.py
│   │   ├── dependencies.py     # DB and auth dependencies
│   │   └── routes/
│   │       ├── __init__.py
│   │       ├── links.py        # versioned management endpoints
│   │       └── redirects.py    # public short-code redirect
│   ├── schemas/
│   │   ├── __init__.py
│   │   └── links.py            # Pydantic request/response models
│   ├── services/
│   │   ├── __init__.py
│   │   └── links.py            # business rules, SQLAlchemy queries, transactions
│   ├── models/
│   │   ├── __init__.py
│   │   └── link.py             # SQLAlchemy link model
├── tests/
│   ├── conftest.py
│   ├── unit/
│   └── integration/
├── docs/
│   └── implementation-plan.md
├── pyproject.toml
└── README.md
```

The repository is currently small, so keep modules grouped by responsibility and avoid adding abstractions that do not solve a present need.

## Implementation phases and acceptance criteria

Complete these as small, reviewable increments. Every feature follows TDD: write a focused pytest that fails for the intended reason, implement the smallest change, make the test pass, then refactor.

### Phase 1: Confirm scope and API contract

Record the approved MVP decisions above, including bearer-key ownership, URL rules, endpoint behavior, error envelope, pagination, and single-instance SQLite deployment.

**Acceptance criteria:** The API contract and all decisions are documented consistently; the hosting platform may remain deferred, with a deployment boundary required to emit the shared 429 error envelope; no other product choice blocks implementation; no code is required in this phase.

### Phase 2: Establish Python project foundation

Declare Python 3.13+ in `pyproject.toml`, document `.venv` setup, and configure FastAPI, Pydantic, SQLAlchemy, Uvicorn, pytest, and test-only HTTPX dependencies. Establish app settings and the FastAPI app factory.

**Acceptance criteria:** A clean environment can install the declared project dependencies; the app imports and starts; pytest discovers a minimal smoke test; no Go or unrelated dependency is added.

### Phase 3: Add SQLite persistence

Configure SQLAlchemy engine/session setup for SQLite and add the link persistence model with UUID `id` primary key, unique/non-null `code`, non-null URL and timestamp, and non-null enabled state. Provide isolated temporary SQLite setup for tests; do not add a per-link owner column in the single-key MVP.

**Acceptance criteria:** Pytest integration coverage can create and clean an isolated database; `id` is a canonical UUID string primary key and is generated once; `code` is non-null and unique; destination, creation time, and enabled state are non-null; duplicate codes and invalid code shapes are rejected by SQLite; disabled state persists; sessions are closed reliably.

### Phase 4: Implement authenticated link creation

Use TDD for bearer-key auth, HTTP(S) URL validation, generated short-code creation, collision handling, service behavior, and `POST /api/v1/links`.

**Acceptance criteria:** Application startup fails if the key is unconfigured; with a key configured, missing/invalid request credentials return `401`; valid authenticated creation returns `201`, UUID `id`, unique public `code`, and `Location: /api/v1/links/{id}`; non-URL extra fields return `422`; URL length over 2,048, surrounding whitespace, malformed/unsupported schemes, credentials, localhost, and private/loopback/link-local literal IPs return the documented error shape; accepted URL text is preserved exactly; collision handling is bounded and unit-tested; no destination fetch occurs.

### Phase 5: Implement public redirects

Use TDD for code lookup and active, disabled, and missing link behavior. Implement the agreed `302 Found` redirect and `Cache-Control: no-store` header.

**Acceptance criteria:** A valid active code redirects to its stored destination with status 302 and no-store; missing and disabled codes return 404; tests verify response status, location, and cache header; redirects require no API key.

### Phase 6: Add authenticated link management

Use TDD to add bearer-key-protected detail, list, and disable endpoints. The single valid API key grants access to the complete link collection; use the agreed offset pagination.

**Acceptance criteria:** Management operations return 401 without a valid key; detail and delete address the immutable UUID `id` (not the public `code`); malformed UUIDs return 422 and unknown well-formed UUIDs return 404; list returns both `id` and `code` for every resource, uses limit 20 by default, rejects limits over 100 and negative offsets, and orders by creation time then UUID descending; delete disables and returns 204, including repeated deletes; disabled links return 404 from redirect; unit and API integration tests cover these cases.

### Phase 7: Harden and document the API

Finalize centralized error mapping, structured logging, OpenAPI descriptions, key handling, and deployment rate-limit requirements. Review destination URL handling; custom aliases are out of scope.

**Acceptance criteria:** All application and deployment API errors, including 429, use the agreed envelope; unexpected failures return safe 500 `internal_error`; no key, sensitive URL, or internal exception detail appears in responses or logs; URL validation matches the contract; creation and redirect rate-limit requirements and the envelope requirement are documented for the eventual deployment boundary without adding an application rate-limit package; OpenAPI describes the implemented contract; no high-severity ECC security finding remains open, and every lower-severity finding has a documented disposition.

### Phase 8: Review and release readiness

Run the project checks and review the complete change set. Smoke-test the API in the selected target environment.

**Acceptance criteria:** Full pytest suite and configured Python lint/type checks pass; ECC code review findings are resolved or recorded; health and create/redirect smoke checks pass; setup and operational instructions are documented; any unrun check is reported.

## Testing strategy

- **Unit tests (pytest):** UUID creation/immutability; ASCII short-code format and collision retry; URL length/scheme/host/credential/IP validation and exact-string preservation; enabled state; API-key auth and fail-closed configuration; error mapping.
- **Integration tests (pytest + FastAPI test client):** authenticated create, public redirect, list, UUID detail/delete, malformed input, missing/disabled links, and missing/invalid auth. Use an isolated temporary SQLite database and clean fixtures (HTTPX is test-only).
- **Persistence checks:** verify UUID primary-key/non-null behavior, unique/non-null code constraint, required link fields, session cleanup, and database behavior across app startup/test setup.
- **Contract checks:** UUID ID immutability and path parsing, unique public codes, both fields in create/list responses, `Location: /api/v1/links/{id}`, status codes, response schemas, redirect target/status, and generated OpenAPI schema.
- **Security checks:** unsupported URL schemes, credential-bearing URLs, localhost/private literal IP rejection, unauthorized management access, no destination fetches, and no internal exception details in client responses.
- Follow ECC TDD: write a failing test, confirm it fails for the intended reason, implement the smallest change, then refactor. Do not add tests that couple to implementation details.

## ECC skills and workflows

Use these installed ECC skills and workflows as appropriate:

- `python-patterns` for Python 3.13+ coding conventions, typing, and package organization.
- `fastapi-patterns` and `api-design` for FastAPI boundaries, Pydantic schemas, dependencies, and HTTP contract design.
- `python-testing` and `tdd-workflow` for pytest fixtures, focused test design, and red-green-refactor development.
- `security-review` for URL handling, auth/ownership, input validation, and abuse controls.
- `source-command-review-pr` for a final code review of implementation changes.

No sub-agents are planned for this small project unless implementation scope later splits into independent workstreams.

## Out of scope

This plan does not create application functionality, migrations, or tests. No Go code or unnecessary dependencies are part of the project.
