from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _load_dotenv(env_path: Path) -> None:
    if not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


_load_dotenv(PROJECT_ROOT / ".env")


@dataclass(frozen=True)
class Settings:
    app_host: str
    app_port: int
    data_dir: Path
    base_url: str
    price_single_batch_fen: int
    price_monthly_pass_fen: int
    free_preview_doc_limit: int
    max_rows_per_batch: int
    payment_provider: str
    skill_pay_hmac_secret: str
    alipay_app_id: str
    alipay_private_key: str
    alipay_public_key: str
    alipay_service_id: str
    alipay_gateway: str
    alipay_notify_url: str
    llm_api_key: str
    llm_base_url: str
    llm_model: str


def get_settings() -> Settings:
    raw_data_dir = os.getenv("APP_DATA_DIR", "./backend/data")
    data_dir = Path(raw_data_dir)
    if not data_dir.is_absolute():
        data_dir = (PROJECT_ROOT / data_dir).resolve()
    data_dir.mkdir(parents=True, exist_ok=True)
    return Settings(
        app_host=os.getenv("APP_HOST", "127.0.0.1"),
        app_port=int(os.getenv("APP_PORT", "8010")),
        data_dir=data_dir,
        base_url=os.getenv("APP_BASE_URL", "http://127.0.0.1:8010").rstrip("/"),
        price_single_batch_fen=int(os.getenv("PRICE_SINGLE_BATCH_FEN", "990")),
        price_monthly_pass_fen=int(os.getenv("PRICE_MONTHLY_PASS_FEN", "2990")),
        free_preview_doc_limit=int(os.getenv("FREE_PREVIEW_DOC_LIMIT", "3")),
        max_rows_per_batch=int(os.getenv("MAX_ROWS_PER_BATCH", "2000")),
        payment_provider=os.getenv("PAYMENT_PROVIDER", "sandbox"),
        skill_pay_hmac_secret=os.getenv(
            "SKILL_PAY_HMAC_SECRET", "docbatch-sandbox-dev-secret-change-in-prod"
        ),
        alipay_app_id=os.getenv("ALIPAY_APP_ID", ""),
        alipay_private_key=os.getenv("ALIPAY_PRIVATE_KEY", ""),
        alipay_public_key=os.getenv("ALIPAY_PUBLIC_KEY", ""),
        alipay_service_id=os.getenv("ALIPAY_SERVICE_ID", ""),
        alipay_gateway=os.getenv(
            "ALIPAY_GATEWAY", "https://openapi-sandbox.dl.alipaydev.com/gateway.do"
        ),
        alipay_notify_url=os.getenv("ALIPAY_NOTIFY_URL", ""),
        llm_api_key=os.getenv("LLM_API_KEY", ""),
        llm_base_url=os.getenv("LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/"),
        llm_model=os.getenv("LLM_MODEL", "gpt-4o-mini"),
    )
