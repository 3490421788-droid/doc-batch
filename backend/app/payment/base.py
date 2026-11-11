from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
from abc import ABC, abstractmethod
from datetime import datetime, timedelta, timezone
from typing import Any

from ..config import Settings
from ..db import Database, utc_now_iso


def _fen_to_yuan(amount_fen: int) -> str:
    return f"{amount_fen / 100:.2f}"


def sign_payment_proof(
    *,
    order_no: str,
    batch_id: str,
    config_hash: str,
    amount_fen: int,
    secret: str,
) -> str:
    payload = {
        "order_no": order_no,
        "batch_id": batch_id,
        "config_hash": config_hash,
        "amount_fen": amount_fen,
        "issued_at": utc_now_iso(),
    }
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    b64_payload = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
    sig = hmac.new(secret.encode("utf-8"), b64_payload.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{b64_payload}.{sig}"


def verify_payment_proof(token: str, secret: str) -> dict[str, Any] | None:
    if not token or "." not in token:
        return None
    parts = token.strip().split(".", 1)
    if len(parts) != 2:
        return None
    b64_payload, sig = parts
    expected_sig = hmac.new(
        secret.encode("utf-8"), b64_payload.encode("ascii"), hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(sig, expected_sig):
        return None
    pad = "=" * (-len(b64_payload) % 4)
    try:
        decoded = base64.urlsafe_b64decode((b64_payload + pad).encode("ascii"))
        return json.loads(decoded.decode("utf-8"))
    except Exception:
        return None


def build_payment_needed_header(
    *,
    order_no: str,
    batch_id: str,
    amount_fen: int,
    payment_short_link: str,
    provider: str,
) -> str:
    bill = {
        "protocol": "alipay-skill-pay-402/v1",
        "order_no": order_no,
        "batch_id": batch_id,
        "amount": _fen_to_yuan(amount_fen),
        "currency": "CNY",
        "provider": provider,
        "payment_short_link": payment_short_link,
    }
    raw = json.dumps(bill, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii")


class SkillPayProvider(ABC):
    provider_name: str

    def __init__(self, settings: Settings, db: Database) -> None:
        self.settings = settings
        self.db = db

    @abstractmethod
    def create_short_link(
        self, *, order_no: str, batch_id: str, subject: str, amount_fen: int
    ) -> tuple[str, str, str]:
        """Returns (short_code, payment_short_link, cashier_url)."""

    @abstractmethod
    def verify_async_notify(self, form_data: dict[str, str]) -> tuple[bool, str]:
        """Verifies gateway async notification signature. Returns (valid, reason)."""

    def plan_amount_fen(self, plan_type: str) -> int:
        if plan_type == "monthly_pass":
            return self.settings.price_monthly_pass_fen
        return self.settings.price_single_batch_fen

    def get_or_create_pending_order(
        self,
        *,
        batch_id: str,
        config_hash: str,
        plan_type: str,
        caller_agent: str,
        subject: str,
    ) -> dict[str, Any]:
        existing = self.db.get_latest_pending_order(batch_id, config_hash, plan_type)
        if existing:
            return existing

        amount_fen = self.plan_amount_fen(plan_type)
        order_no = f"SP{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}{secrets.token_hex(3).upper()}"
        short_code, short_link, _ = self.create_short_link(
            order_no=order_no,
            batch_id=batch_id,
            subject=subject,
            amount_fen=amount_fen,
        )
        expires_at = (
            datetime.now(timezone.utc) + timedelta(minutes=30)
        ).replace(microsecond=0).isoformat()

        order = {
            "order_no": order_no,
            "batch_id": batch_id,
            "config_hash": config_hash,
            "plan_type": plan_type,
            "amount_fen": amount_fen,
            "status": "pending",
            "provider": self.provider_name,
            "short_code": short_code,
            "payment_short_link": short_link,
            "payment_proof": None,
            "trade_no": None,
            "caller_agent": caller_agent,
            "created_at": utc_now_iso(),
            "paid_at": None,
            "expires_at": expires_at,
        }
        self.db.create_order(order)
        return order

    def build_402_payload(self, order: dict[str, Any]) -> dict[str, Any]:
        amount_fen = int(order["amount_fen"])
        cashier_url = f"{self.settings.base_url}/pay/short/{order['short_code']}"
        header_val = build_payment_needed_header(
            order_no=order["order_no"],
            batch_id=order["batch_id"],
            amount_fen=amount_fen,
            payment_short_link=order["payment_short_link"],
            provider=order["provider"],
        )
        return {
            "code": "PAYMENT_REQUIRED",
            "message": "该批次文档渲染与守恒 ZIP 交付需完成 Skill Pay 授权支付；请打开支付短链后携带 X-Payment-Proof 重试。",
            "order_no": order["order_no"],
            "batch_id": order["batch_id"],
            "config_hash": order["config_hash"],
            "plan_type": order["plan_type"],
            "amount_fen": amount_fen,
            "amount_yuan": _fen_to_yuan(amount_fen),
            "currency": "CNY",
            "provider": order["provider"],
            "short_code": order["short_code"],
            "payment_short_link": order["payment_short_link"],
            "cashier_url": cashier_url,
            "payment_needed_header": header_val,
            "expires_at": order["expires_at"],
        }

    def authorize_fulfillment(
        self,
        *,
        batch_id: str,
        config_hash: str,
        payment_proof: str | None = None,
    ) -> dict[str, Any] | None:
        if payment_proof:
            claims = verify_payment_proof(
                payment_proof, self.settings.skill_pay_hmac_secret
            )
            if not claims:
                return None
            order = self.db.get_order(claims.get("order_no", ""))
            if not order or order["status"] != "paid":
                return None
            if order["batch_id"] != batch_id:
                return None
            if (
                order["plan_type"] != "monthly_pass"
                and order["config_hash"] != config_hash
            ):
                return None
            return order

        return self.db.get_paid_order_for_batch(batch_id, config_hash)
