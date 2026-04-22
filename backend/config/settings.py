"""Application settings for the SENTINEL FastAPI backend."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration loaded from environment variables."""

    APP_NAME: str = "SENTINEL API"
    APP_VERSION: str = "0.1.0"
    DATABASE_URL: str = "sqlite+aiosqlite:///./dev.db"
    DEBUG: str | bool = True
    FRONTEND_URL: str = ""
    ANTHROPIC_API_KEY: str = ""
    CLAUDE_API_KEY: str = ""

    @property
    def debug_enabled(self) -> bool:
        """Normalize common environment strings to a boolean debug flag."""

        if isinstance(self.DEBUG, bool):
            return self.DEBUG

        normalized = self.DEBUG.strip().lower()
        if normalized in {"1", "true", "yes", "on", "debug", "dev", "development"}:
            return True
        if normalized in {"0", "false", "no", "off", "release", "prod", "production"}:
            return False
        return bool(normalized)

    @property
    def allowed_origins(self) -> list[str]:
        """Return the CORS allow-list for the current deployment context."""

        if self.FRONTEND_URL:
            return [self.FRONTEND_URL]
        return ["*"]

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
