# URL Shortener API

A Python 3.13+ FastAPI project. The current foundation provides only a health endpoint; URL management and persistence are planned for later phases.

## Set up a local environment

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[test]"
```

On Windows, create the environment with `py -3.13 -m venv .venv`, then activate it with `.venv\\Scripts\\Activate.ps1` before running the install command.

## Run the application

```bash
uvicorn app.main:app --reload
```

The health endpoint is available at `http://127.0.0.1:8000/health` and returns `{"status":"ok"}`.

## Run tests

```bash
pytest -q
```
