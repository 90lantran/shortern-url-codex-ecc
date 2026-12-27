"""Application settings loaded from the process environment."""

from dataclasses import dataclass
import os


@dataclass(frozen=True, slots=True)
class Settings:
    app_name: str = "URL Shortener API"
    app_version: str = "0.1.0"

    @classmethod
    def from_environment(cls) -> "Settings":
        """Build settings from environment variables with safe defaults."""
        return cls(
            app_name=os.environ.get("APP_NAME", "URL Shortener API"),
            app_version=os.environ.get("APP_VERSION", "0.1.0"),
        )
