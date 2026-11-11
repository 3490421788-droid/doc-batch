from __future__ import annotations

import base64
import io
import json
import zipfile
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def _make_test_client(tmp_path: Path) -> TestClient:
    settings = Settings(
        app_host="127.0.0.1",
        app_port=8010,
        data_dir=tmp_path / "data",
        base_url="http://127.0.0.1:8010",
        price_single_batch_fen=990,
        price_monthly_pass_fen=2990,
        free_preview_doc_limit=3,
        max_rows_per_batch=500,
        payment_provider="sandbox",
        skill_pay_hmac_secret="test-secret-key",
        alipay_app_id="",
        alipay_private_key="",
        alipay_public_key="",
        alipay_service_id="",
        alipay_gateway="",
        alipay_notify_url="",
        llm_api_key="",
        llm_base_url="",
        llm_model="gpt-4o-mini",
    )
    return TestClient(create_app(settings))


def test_skill_pay_402_fulfill_idempotency_and_tamper_guard(tmp_path: Path) -> None:
    client = _make_test_client(tmp_path)

    # 1. Load demo pack (free diagnostic preview)
    demo_resp = client.post("/api/batches/demo/campus_offers")
    assert demo_resp.status_code == 200
    batch = demo_resp.json()
    batch_id = batch["batch_id"]
    assert batch["conservation"]["total_input_rows"] == 6
    assert batch["conservation"]["deliverable_count"] == 5
    assert batch["conservation"]["blocked_count"] == 1
    assert batch["conservation"]["balanced"] is True
    assert batch["template"]["split_runs_repaired"] >= 2
    assert len(batch["preview_docs"]) == 3
    assert batch["is_unlocked"] is False

    # 2. Call Skill Pay fulfill without proof -> must return HTTP 402 + Payment-Needed
    r402 = client.post(
        "/api/v1/skill/fulfill",
        json={"batch_id": batch_id, "plan_type": "single_batch", "caller_agent": "pytest-agent"},
    )
    assert r402.status_code == 402
    payment_needed = r402.headers.get("Payment-Needed")
    assert payment_needed
    pad = "=" * (-len(payment_needed) % 4)
    bill = json.loads(base64.urlsafe_b64decode(payment_needed + pad).decode("utf-8"))
    order_no = r402.json()["order_no"]
    assert bill["order_no"] == order_no
    assert bill["amount"] == "9.90"

    # 3. Direct download without payment must be blocked with 402
    dl_blocked = client.get(f"/api/batches/{batch_id}/download")
    assert dl_blocked.status_code == 402

    # 4. Penny-tampered async notify must be rejected
    tamper_notify = client.post(
        "/api/payments/alipay/notify",
        data={
            "sandbox_secret": "test-secret-key",
            "out_trade_no": order_no,
            "total_amount": "0.01",
            "trade_status": "TRADE_SUCCESS",
            "trade_no": "FAKE_TX",
            "notify_id": "evt_tamper",
        },
    )
    assert tamper_notify.status_code == 400

    # 5. Sandbox payment confirmation + idempotency check
    confirm1 = client.post(f"/api/payments/orders/{order_no}/sandbox-confirm")
    assert confirm1.status_code == 200
    assert confirm1.json()["newly_paid"] is True
    proof = confirm1.json()["payment_proof"]
    assert proof

    confirm2 = client.post(f"/api/payments/orders/{order_no}/sandbox-confirm")
    assert confirm2.status_code == 200
    assert confirm2.json()["newly_paid"] is False
    assert confirm2.json()["payment_proof"] == proof

    # 6. Retry Skill Pay fulfill with X-Payment-Proof and Accept: application/zip
    r200 = client.post(
        "/api/v1/skill/fulfill",
        headers={"X-Payment-Proof": proof, "Accept": "application/zip"},
        json={"batch_id": batch_id, "plan_type": "single_batch"},
    )
    assert r200.status_code == 200
    assert r200.headers["content-type"].startswith("application/zip")
    with zipfile.ZipFile(io.BytesIO(r200.content)) as zf:
        docx_files = [n for n in zf.namelist() if n.startswith("docs/")]
        assert len(docx_files) == 5

    # 7. Mutating config on single_batch invalidates old config_hash unlock
    cfg_resp = client.put(
        f"/api/batches/{batch_id}/config",
        json={
            "mappings": batch["mappings"],
            "filename_pattern": "{姓名}_{部门}_改名后",
            "collision_policy": "block",
        },
    )
    assert cfg_resp.status_code == 200
    updated_batch = cfg_resp.json()
    assert updated_batch["is_unlocked"] is False
    assert updated_batch["conservation"]["blocked_count"] == 2  # missing ID + duplicate 张伟
    assert updated_batch["conservation"]["deliverable_count"] == 4
