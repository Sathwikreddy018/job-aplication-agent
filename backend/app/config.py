from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache
from typing import Optional

class Settings(BaseSettings):
    """
    Application settings loaded from environment variables and .env file.
    """
    # Core Application
    app_name: str = "Job Application Agent"
    debug: bool = False
    server_host: str = "0.0.0.0"
    server_port: int = 8000

    # Supabase Secrets (Must be set!)
    supabase_url: str
    supabase_key: str

    # LLM/AI Secrets (Must be set!)
    openai_api_key: str

    # Job API Secrets (Adzuna is optional but recommended)
    adzuna_app_id: Optional[str] = None
    adzuna_app_key: Optional[str] = None
    
    # ATS Scoring Threshold
    min_ats_score: float = 75.0

    # Pydantic Configuration
    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore"
    )

@lru_cache()
def get_settings() -> Settings:
    """
    Returns the cached Settings object. This function is used as a 
    FastAPI dependency to ensure settings are loaded only once.
    """
    return Settings()