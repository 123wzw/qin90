from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    clickhouse_host: str = "localhost"
    clickhouse_port: int = 8123
    clickhouse_user: str = "default"
    clickhouse_password: Optional[str] = None
    clickhouse_database: str = "genome_viz"

    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_user: str = "postgres"
    postgres_password: str = "postgres"
    postgres_database: str = "genome_viz"

    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_db: int = 0

    api_host: str = "0.0.0.0"
    api_port: int = 8001

    cache_ttl: int = 300

    @property
    def clickhouse_url(self) -> str:
        auth = f"{self.clickhouse_user}:{self.clickhouse_password}@" if self.clickhouse_password else ""
        return f"http://{auth}{self.clickhouse_host}:{self.clickhouse_port}/{self.clickhouse_database}"

    @property
    def postgres_dsn(self) -> str:
        return f"postgresql://{self.postgres_user}:{self.postgres_password}@{self.postgres_host}:{self.postgres_port}/{self.postgres_database}"

    @property
    def redis_url(self) -> str:
        return f"redis://{self.redis_host}:{self.redis_port}/{self.redis_db}"


settings = Settings()
