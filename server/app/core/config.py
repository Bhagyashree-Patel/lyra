from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import model_validator
from typing import Optional, Self, Literal

class Settings(BaseSettings):
    app_name: str = "Lyra Backend"
    database_url: str
    lyra_local: bool = False
    lyra_model: str = "qwen2.5:1.5b"
    lyra_ollama: Literal["http://127.0.0.1:11434", "http://ollama:11434"] = "http://127.0.0.1:11434"
    # Login tokens are verified with one of these. Set SUPABASE_URL for projects on
    # asymmetric signing keys (the Supabase default), or SUPABASE_JWT_SECRET for
    # projects still on the legacy shared secret.
    supabase_url: Optional[str] = None
    supabase_jwt_secret: Optional[str] = None

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @model_validator(mode="after")
    def require_token_verification(self) -> Self:
        if self.lyra_local:
            if not self.database_url.startswith("sqlite:///") or "cloud" in self.lyra_model.lower():
                raise ValueError("Local mode requires SQLite and a local Ollama model")
            return self
        if not self.supabase_url and not self.supabase_jwt_secret:
            raise ValueError("Set SUPABASE_URL or SUPABASE_JWT_SECRET so login tokens can be verified")
        return self

settings = Settings()
