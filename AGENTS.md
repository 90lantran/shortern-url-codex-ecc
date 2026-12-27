# Repository Instructions

## Python conventions

- This is a Python-only backend. Target Python 3.13+ and use FastAPI, Pydantic, SQLAlchemy, SQLite, Uvicorn, pytest, and test-only HTTPX as the project stack.
- Use type hints on public functions, readable PEP 8 style, and small functions. Keep dependencies in `pyproject.toml` and use the repository `.venv/` locally.
- Do not add Go, a second database backend, or extra dependencies without a clear project need.

## Architecture

- `app/api/`: FastAPI routers, HTTP dependencies, authentication, and HTTP request/response handling. Keep route handlers thin.
- `app/schemas/`: Pydantic request and response models; do not expose SQLAlchemy models directly.
- `app/services/`: business rules and transaction boundaries; use SQLAlchemy sessions directly for this small MVP. Add a repository layer only when it removes real duplication or complexity.
- `app/models/`: SQLAlchemy models. `app/database.py` owns SQLite engine/session setup.
- `app/config.py`, `app/main.py`, `app/errors.py`: typed settings, app setup/lifecycle, and shared error mapping.
- `tests/unit/` and `tests/integration/`: pytest unit and API/database integration tests. Keep dependencies flowing from API to services to persistence; lower layers must not depend on routers.

## Testing

- Follow TDD for features and bug fixes: write a focused failing pytest first, confirm the expected failure, implement the smallest change, then refactor.
- Add unit tests for business rules and validation; add integration tests for changed API/database behavior using an isolated temporary SQLite database.
- Cover success and relevant invalid-input, conflict, not-found, and authorization cases. Keep tests deterministic and independent; never use production data or services.
- Run relevant pytest checks and configured Python lint/type checks before calling a feature done. Do not claim checks passed unless run.

## Errors and logging

- Use specific application errors and map them centrally to stable HTTP status codes and safe JSON error responses.
- Never expose stack traces, SQL, secrets, or internal exception text to clients.
- Use structured logs with useful operational context and request correlation where available. Never log credentials, tokens, or full sensitive URLs; avoid `print` and duplicate error logs.

## Security

- Validate input at the API boundary. Redirect destinations must use supported `http` or `https` schemes.
- Require the configured bearer API key for every link-management read or mutation. V1 is single-owner with no per-link owner column; fail closed if the key is not configured.
- Apply appropriate rate limits to public endpoints when included in scope; avoid leaking protected-resource existence when policy calls for concealment.
- Keep secrets out of source control, use parameterized SQLAlchemy operations, and use least-privilege credentials.
- Treat destination URLs as untrusted input and enforce the documented validation rules. V1 does not accept custom aliases. Enforce short-code uniqueness in SQLite.

## Definition of done

A feature is done when its behavior and scope are documented, validation and authorization are in place, relevant pytest unit and integration tests pass, errors and logs are safe, and configured Python lint/type checks pass. Update OpenAPI-facing schemas or docs when the contract changes. Run the ECC security and code review workflows for meaningful feature changes. Report checks that could not be run.
