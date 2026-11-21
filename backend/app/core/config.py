from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

BACKEND_DIR = Path(__file__).resolve().parents[2]
AUTHORIZED_TABLES = ("categories", "customers", "products", "orders", "order_items")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    mysql_host: str = "127.0.0.1"
    mysql_port: int = Field(default=3306, ge=1, le=65535)
    app_db_name: Literal["analyst_app"] = "analyst_app"
    app_db_user: str = "analyst_app_user"
    app_db_password: SecretStr = SecretStr("")
    demo_db_name: Literal["analyst_demo"] = "analyst_demo"
    demo_db_user: str = "analyst_reader"
    demo_db_password: SecretStr = SecretStr("")
    demo_seed_user: str = "analyst_seed"
    demo_seed_password: SecretStr = SecretStr("")
    mysql_admin_user: str = "root"
    mysql_admin_password: SecretStr = SecretStr("")
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    qwen_model: str = "qwen-plus"
    qwen_api_key: SecretStr = SecretStr("")
    qwen_base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"

    def configured(self, role: Literal["app", "demo"]) -> bool:
        return bool(getattr(self, f"{role}_db_password").get_secret_value())

    def database_url(self, role: Literal["app", "demo", "seed", "admin"]) -> URL:
        credentials = {
            "app": (self.app_db_user, self.app_db_password, self.app_db_name),
            "demo": (self.demo_db_user, self.demo_db_password, self.demo_db_name),
            "seed": (self.demo_seed_user, self.demo_seed_password, self.demo_db_name),
            "admin": (self.mysql_admin_user, self.mysql_admin_password, None),
        }
        user, password, database = credentials[role]
        return URL.create(
            "mysql+pymysql", username=user, password=password.get_secret_value(),
            host=self.mysql_host, port=self.mysql_port, database=database,
            query={"charset": "utf8mb4"},
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
