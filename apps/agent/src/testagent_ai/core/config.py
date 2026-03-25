"""
Core configuration module for TestAgent AI
"""

from typing import Optional
from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    """Application settings loaded from environment variables"""

    # LLM Configuration
    openai_api_key: Optional[str] = Field(default=None, env="OPENAI_API_KEY")
    anthropic_api_key: Optional[str] = Field(default=None, env="ANTHROPIC_API_KEY")
    llm_model: str = Field(default="gpt-4-turbo-preview", env="LLM_MODEL")
    llm_temperature: float = Field(default=0.1, env="LLM_TEMPERATURE")
    llm_max_tokens: int = Field(default=4096, env="LLM_MAX_TOKENS")

    # Browser Configuration
    browser_headless: bool = Field(default=True, env="BROWSER_HEADLESS")
    browser_timeout: int = Field(default=30000, env="BROWSER_TIMEOUT")
    browser_slow_mo: int = Field(default=0, env="BROWSER_SLOW_MO")
    browser_type: str = Field(default="chromium", env="BROWSER_TYPE")

    # Execution Configuration
    max_retries: int = Field(default=3, env="MAX_RETRIES")
    parallel_workers: int = Field(default=4, env="PARALLEL_WORKERS")
    screenshot_on_failure: bool = Field(default=True, env="SCREENSHOT_ON_FAILURE")
    video_recording: bool = Field(default=False, env="VIDEO_RECORDING")
    trace_recording: bool = Field(default=True, env="TRACE_RECORDING")

    # Self-Healing Configuration
    self_healing_enabled: bool = Field(default=True, env="SELF_HEALING_ENABLED")
    self_healing_confidence_threshold: float = Field(
        default=0.7, env="SELF_HEALING_CONFIDENCE_THRESHOLD"
    )
    self_healing_auto_apply: bool = Field(default=False, env="SELF_HEALING_AUTO_APPLY")

    # Storage Configuration
    output_dir: str = Field(default="./output", env="OUTPUT_DIR")
    artifacts_dir: str = Field(default="./artifacts", env="ARTIFACTS_DIR")
    reports_dir: str = Field(default="./reports", env="REPORTS_DIR")

    # Logging Configuration
    log_level: str = Field(default="INFO", env="LOG_LEVEL")
    log_format: str = Field(
        default="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        env="LOG_FORMAT",
    )

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"


# Global settings instance
settings = Settings()
