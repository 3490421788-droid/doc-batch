from __future__ import annotations

import base64
import hashlib
import json
import secrets
from datetime import datetime, timezone
from urllib.parse import urlencode

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding

from .base import SkillPayProvider


def _wrap_pem(key_body: str, header: str, footer: str) -> str:
    stripped = key_body.strip()
    if "BEGIN " in stripped:
        return stripped
    lines = [stripped[i : i + 64] for i in range(0, len(stripped), 64)]
    return "\n".join([header, *lines, footer])


class AlipaySkillPayProvider(SkillPayProvider):
    """Official Alipay Skill Pay / A2M 402 adapter with RSA2 signing and callback verification."""

    provider_name = "alipay_skill"

    def _rsa2_sign(self, unsigned_str: str) -> str:
        pem = _wrap_pem(
            self.settings.alipay_private_key,
            "-----BEGIN PRIVATE KEY-----",
            "-----END PRIVATE KEY-----",
        )
        private_key = serialization.load_pem_private_key(pem.encode("utf-8"), password=None)
        signature = private_key.sign(
            unsigned_str.encode("utf-8"), padding.PKCS1v15(), hashes.SHA256()
        )
        return base64.b64encode(signature).decode("ascii")

    def create_short_link(
        self, *, order_no: str, batch_id: str, subject: str, amount_fen: int
    ) -> tuple[str, str, str]:
        if not self.settings.alipay_app_id or not self.settings.alipay_private_key:
            raise RuntimeError(
                "尚未配置 ALIPAY_APP_ID / ALIPAY_PRIVATE_KEY，请切换到 sandbox 模式或补充 .env 凭证"
            )
        short_code = hashlib.sha256(order_no.encode("utf-8")).hexdigest()[:8]
        biz_content = {
            "out_trade_no": order_no,
            "total_amount": f"{amount_fen / 100:.2f}",
            "subject": subject[:128],
            "product_code": "FAST_INSTANT_TRADE_PAY",
            "service_id": self.settings.alipay_service_id,
        }
        params = {
            "app_id": self.settings.alipay_app_id,
            "method": "alipay.trade.page.pay",
            "format": "JSON",
            "charset": "utf-8",
            "sign_type": "RSA2",
            "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
            "version": "1.0",
            "notify_url": self.settings.alipay_notify_url,
            "biz_content": json.dumps(biz_content, ensure_ascii=False, separators=(",", ":")),
        }
        unsigned = "&".join(f"{k}={params[k]}" for k in sorted(params) if params[k])
        params["sign"] = self._rsa2_sign(unsigned)
        cashier_url = f"{self.settings.alipay_gateway}?{urlencode(params)}"
        short_link = f"alipay-skill://{self.settings.alipay_service_id or 'default'}/{short_code}?out_trade_no={order_no}"
        return short_code, short_link, cashier_url

    def verify_async_notify(self, form_data: dict[str, str]) -> tuple[bool, str]:
        sign_b64 = form_data.get("sign", "")
        sign_type = form_data.get("sign_type", "RSA2")
        if not sign_b64 or sign_type != "RSA2" or not self.settings.alipay_public_key:
            return False, "missing sign or alipay public key"

        filtered = {
            k: v
            for k, v in form_data.items()
            if k not in ("sign", "sign_type") and v != ""
        }
        unsigned = "&".join(f"{k}={filtered[k]}" for k in sorted(filtered))
        pem = _wrap_pem(
            self.settings.alipay_public_key,
            "-----BEGIN PUBLIC KEY-----",
            "-----END PUBLIC KEY-----",
        )
        try:
            pub_key = serialization.load_pem_public_key(pem.encode("utf-8"))
            pub_key.verify(
                base64.b64decode(sign_b64),
                unsigned.encode("utf-8"),
                padding.PKCS1v15(),
                hashes.SHA256(),
            )
        except Exception as exc:
            return False, f"RSA2 verify failed: {exc}"

        if form_data.get("app_id") != self.settings.alipay_app_id:
            return False, "app_id mismatch"
        return True, "ok"
