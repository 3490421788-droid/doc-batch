from __future__ import annotations

import secrets
from typing import Any

from .base import SkillPayProvider, sign_payment_proof


class SandboxSkillPayProvider(SkillPayProvider):
    provider_name = "sandbox"

    def create_short_link(
        self, *, order_no: str, batch_id: str, subject: str, amount_fen: int
    ) -> tuple[str, str, str]:
        short_code = secrets.token_urlsafe(6).replace("-", "").replace("_", "")[:8]
        cashier_url = f"{self.settings.base_url}/pay/short/{short_code}"
        short_link = f"https://aipay-sandbox.local/s/{short_code}"
        return short_code, short_link, cashier_url

    def verify_async_notify(self, form_data: dict[str, str]) -> tuple[bool, str]:
        if form_data.get("sandbox_secret") != self.settings.skill_pay_hmac_secret:
            return False, "invalid sandbox signature"
        return True, "ok"

    def confirm_sandbox_payment(
        self, order: dict[str, Any], trade_no: str | None = None
    ) -> tuple[bool, dict[str, Any] | None]:
        proof = sign_payment_proof(
            order_no=order["order_no"],
            batch_id=order["batch_id"],
            config_hash=order["config_hash"],
            amount_fen=int(order["amount_fen"]),
            secret=self.settings.skill_pay_hmac_secret,
        )
        tx_id = trade_no or f"202611112200{secrets.token_hex(4).upper()}"
        return self.db.mark_order_paid(
            order_no=order["order_no"],
            trade_no=tx_id,
            payment_proof=proof,
            event_id=f"sandbox:{order['order_no']}",
            provider=self.provider_name,
            raw_payload={"mode": "sandbox", "trade_no": tx_id},
        )
