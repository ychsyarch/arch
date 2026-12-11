from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

BACKEND_DIR = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    api_host: str = "127.0.0.1"
    api_port: int = Field(default=8000, ge=1, le=65535)
    mysql_host: str = "127.0.0.1"
    mysql_port: int = Field(default=3307, ge=1, le=65535)
    mysql_database: str = "ych_arch"
    mysql_user: str = "ych_user"
    mysql_password: str = "change-me"
    s3_public_url_template: str = "https://{bucket}.s3.amazonaws.com/{key}"
    database_url_override: str | None = Field(
        default=None, validation_alias="DATABASE_URL"
    )
    auto_migrate: bool = True
    jwt_secret: str = ""
    cookie_secure: bool = False
    cookie_samesite: str = "lax"
    cors_origins: str = "http://127.0.0.1:5500,http://localhost:5500"
    access_token_minutes: int = Field(default=30, ge=1)

    @property
    def database_url(self) -> str:
        if self.database_url_override:
            return self.database_url_override

        return URL.create(
            drivername="mysql+pymysql",
            username=self.mysql_user,
            password=self.mysql_password,
            host=self.mysql_host,
            port=self.mysql_port,
            database=self.mysql_database,
            query={"charset": "utf8mb4"},
        ).render_as_string(hide_password=False)

    @property
    def allowed_origins(self) -> list[str]:
        return list(
            dict.fromkeys(
                origin.strip()
                for origin in self.cors_origins.split(",")
                if origin.strip()
            )
        )


settings = Settings()
