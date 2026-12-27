"""Health route for the application foundation."""

from fastapi import APIRouter

router = APIRouter()


@router.get("/health", tags=["health"])
def health() -> dict[str, str]:
    """Report that the application process is responding."""
    return {"status": "ok"}
