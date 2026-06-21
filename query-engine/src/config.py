"""Configuration settings for query engine."""

from functools import lru_cache
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Genome Variation Query Engine"
    app_version: str = "1.0.0"
    debug: bool = False

    host: str = "0.0.0.0"
    port: int = 8000

    clickhouse_host: str = "localhost"
    clickhouse_port: int = 8123
    clickhouse_user: str = "default"
    clickhouse_password: str = ""
    clickhouse_db: str = "genome_viz"

    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_user: str = "postgres"
    postgres_password: str = "postgres"
    postgres_db: str = "genome_viz"

    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_db: int = 0
    cache_ttl: int = 300

    cors_origins: str = "*"

    max_query_limit: int = 100000
    default_query_limit: int = 10000

    vcf_parser_url: str = "http://vcf-parser:8000"
    analysis_service_url: str = "http://analysis-service:8000"

    upload_dir: str = "/tmp/uploads"
    max_upload_size: int = 10 * 1024 * 1024 * 1024  # 10GB


@lru_cache
def get_settings() -> Settings:
    """Get cached application settings."""
    return Settings()
