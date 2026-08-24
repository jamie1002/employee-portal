"""集中的環境變數設定（≒ Node 版 config/env.js）。"""
import sys
from pathlib import Path

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# 明確指向專案根目錄的 .env，不依賴目前工作目錄（見 Node 版 env.js 的同一考量）。
_ROOT_ENV_PATH = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=str(_ROOT_ENV_PATH), extra="ignore")

    NODE_ENV: str = "development"
    PORT: int = 3000
    APP_TIMEZONE: str = "Asia/Taipei"
    DATABASE_URL: str
    TEST_DATABASE_URL: str | None = None
    JWT_SECRET: str
    JWT_EXPIRES_IN: str = "8h"
    CORS_ORIGINS: str | None = None
    SMTP_HOST: str | None = None
    SMTP_PORT: int | None = None
    SMTP_USER: str | None = None
    SMTP_PASS: str | None = None
    SMTP_FROM: str | None = None
    # 公開展示環境需要定期自動重置（見 jobs/demo_auto_reset.py）。設為 0 可關閉。
    DEMO_RESET_IDLE_MINUTES: int = 15

    @model_validator(mode="after")
    def _validate_node_env(self):
        if self.NODE_ENV not in ("development", "test", "production"):
            raise ValueError("NODE_ENV 必須為 development、test 或 production")
        return self


def _load_settings() -> Settings:
    try:
        return Settings()
    except Exception as exc:  # noqa: BLE001 - 對齊 Node 版啟動失敗即列印並結束的行為
        print("環境變數驗證失敗，應用程式無法啟動：")
        print(f"  - {exc}")
        sys.exit(1)


settings = _load_settings()

# 正式環境下 CORS_ORIGINS 未設定或為萬用字元，一律拒絕啟動（規則原封不動保留）。
if settings.NODE_ENV == "production":
    if not settings.CORS_ORIGINS or settings.CORS_ORIGINS.strip() == "*":
        print(
            "錯誤：正式環境（NODE_ENV=production）下 CORS_ORIGINS 未設定或設為萬用字元 \"*\"，"
            "為避免不安全的設定上線，應用程式拒絕啟動。請於環境變數中明確列出允許的來源網域。"
        )
        sys.exit(1)
