from __future__ import annotations

import json
import secrets
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, Header, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from .config import PROJECT_ROOT, Settings, get_settings
from .db import Database, utc_now_iso
from .engine.docx_inspector import inspect_docx_bytes
from .engine.filename_guard import suggest_default_pattern
from .engine.mapper import suggest_mappings
from .engine.renderer import build_delivery_zip, build_preview_payload
from .engine.samples import DEMO_PACKS, get_demo_pack_files
from .engine.table_reader import read_table_bytes
from .models import BatchConfigUpdate, SkillFulfillRequest
from .payment.alipay_skill import AlipaySkillPayProvider
from .payment.base import SkillPayProvider, sign_payment_proof
from .payment.sandbox import SandboxSkillPayProvider


def _make_provider(settings: Settings, db: Database) -> SkillPayProvider:
    if settings.payment_provider == "alipay_skill":
        return AlipaySkillPayProvider(settings, db)
    return SandboxSkillPayProvider(settings, db)


def create_app(custom_settings: Settings | None = None) -> FastAPI:
    settings = custom_settings or get_settings()
    db = Database(settings.data_dir / "docbatch.sqlite")
    provider = _make_provider(settings, db)

    app = FastAPI(
        title="名书 · DocBatch — Skill Pay 主赛道作品",
        version="1.0.0",
        description="模板保真批量生成独立命名文档包 · PAYATHON 2026 Skill Pay 主赛道",
    )
    app.state.settings = settings
    app.state.db = db
    app.state.provider = provider

    uploads_dir = settings.data_dir / "uploads"
    uploads_dir.mkdir(parents=True, exist_ok=True)

    def _enrich_unlock_state(preview: dict[str, Any]) -> dict[str, Any]:
        paid = db.get_paid_order_for_batch(
            preview["batch_id"], preview["config_hash"]
        )
        if paid:
            preview["is_unlocked"] = True
            preview["unlocked_order_no"] = paid["order_no"]
            preview["unlocked_plan"] = paid["plan_type"]
        else:
            preview["is_unlocked"] = False
            preview["unlocked_order_no"] = None
            preview["unlocked_plan"] = None
        return preview

    def _create_batch_from_bytes(
        *,
        template_filename: str,
        template_bytes: bytes,
        table_filename: str,
        table_bytes: bytes,
        filename_pattern: str | None = None,
        collision_policy: str = "auto_suffix",
    ) -> dict[str, Any]:
        if not template_filename.lower().endswith(".docx"):
            raise HTTPException(status_code=400, detail="模板文件必须为 .docx 格式")

        try:
            template_info = inspect_docx_bytes(template_bytes, template_filename)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"DOCX 模板解析失败: {exc}") from exc

        if not template_info["placeholders"]:
            raise HTTPException(
                status_code=400,
                detail="模板中未检测到 {{占位符}}，请使用双花括号标记替换字段（如 {{姓名}}）",
            )

        try:
            table_info = read_table_bytes(
                table_bytes, table_filename, max_rows=settings.max_rows_per_batch
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"名册数据解析失败: {exc}") from exc

        batch_id = f"db_{secrets.token_hex(6)}"
        batch_dir = uploads_dir / batch_id
        batch_dir.mkdir(parents=True, exist_ok=True)
        template_path = batch_dir / "template.docx"
        table_path = batch_dir / f"roster{Path(table_filename).suffix.lower()}"
        template_path.write_bytes(template_bytes)
        table_path.write_bytes(table_bytes)

        mappings = suggest_mappings(
            template_info["placeholders"],
            table_info["columns"],
            llm_api_key=settings.llm_api_key,
            llm_base_url=settings.llm_base_url,
            llm_model=settings.llm_model,
        )
        chosen_pattern = filename_pattern or suggest_default_pattern(
            template_info["placeholders"], template_filename
        )
        created_at = utc_now_iso()
        preview, cfg_hash = build_preview_payload(
            batch_id=batch_id,
            created_at=created_at,
            template_bytes=template_bytes,
            template_info=template_info,
            table_info=table_info,
            mappings=mappings,
            filename_pattern=chosen_pattern,
            collision_policy=collision_policy,
            free_preview_limit=settings.free_preview_doc_limit,
            price_single_batch_fen=settings.price_single_batch_fen,
            price_monthly_pass_fen=settings.price_monthly_pass_fen,
        )
        db.save_batch(
            batch_id=batch_id,
            created_at=created_at,
            template_filename=template_filename,
            table_filename=table_filename,
            template_path=str(template_path),
            table_path=str(table_path),
            config={
                "mappings": mappings,
                "filename_pattern": chosen_pattern,
                "collision_policy": collision_policy,
            },
            config_hash=cfg_hash,
            preview=preview,
        )
        return _enrich_unlock_state(preview)

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "service": "名书 · DocBatch",
            "track": "Skill Pay 主赛道",
            "payment_provider": settings.payment_provider,
            "protocol": "alipay-skill-pay-402/v1",
        }

    @app.get("/api/demos")
    def list_demos() -> list[dict[str, str]]:
        return [
            {
                "id": pack_id,
                "title": meta["title"],
                "template_filename": meta["template_filename"],
                "table_filename": meta["table_filename"],
            }
            for pack_id, meta in DEMO_PACKS.items()
        ]

    @app.post("/api/batches/demo/{pack_id}")
    def create_demo_batch(pack_id: str) -> dict[str, Any]:
        try:
            tpl_name, tpl_bytes, tbl_name, tbl_bytes, pattern = get_demo_pack_files(pack_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return _create_batch_from_bytes(
            template_filename=tpl_name,
            template_bytes=tpl_bytes,
            table_filename=tbl_name,
            table_bytes=tbl_bytes,
            filename_pattern=pattern,
            collision_policy="auto_suffix",
        )

    @app.post("/api/batches")
    async def create_batch(
        template: UploadFile = File(...),
        table: UploadFile = File(...),
        filename_pattern: str | None = Form(default=None),
        collision_policy: str = Form(default="auto_suffix"),
    ) -> dict[str, Any]:
        tpl_bytes = await template.read()
        tbl_bytes = await table.read()
        if collision_policy not in ("auto_suffix", "block"):
            raise HTTPException(status_code=400, detail="collision_policy 必须为 auto_suffix 或 block")
        return _create_batch_from_bytes(
            template_filename=template.filename or "template.docx",
            template_bytes=tpl_bytes,
            table_filename=table.filename or "roster.xlsx",
            table_bytes=tbl_bytes,
            filename_pattern=filename_pattern,
            collision_policy=collision_policy,
        )

    @app.get("/api/batches/{batch_id}")
    def get_batch(batch_id: str) -> dict[str, Any]:
        batch = db.get_batch(batch_id)
        if not batch:
            raise HTTPException(status_code=404, detail="批次不存在")
        return _enrich_unlock_state(batch["preview"])

    @app.put("/api/batches/{batch_id}/config")
    def update_batch_config(batch_id: str, payload: BatchConfigUpdate) -> dict[str, Any]:
        batch = db.get_batch(batch_id)
        if not batch:
            raise HTTPException(status_code=404, detail="批次不存在")

        template_bytes = Path(batch["template_path"]).read_bytes()
        table_bytes = Path(batch["table_path"]).read_bytes()
        template_info = inspect_docx_bytes(template_bytes, batch["template_filename"])
        table_info = read_table_bytes(
            table_bytes, batch["table_filename"], max_rows=settings.max_rows_per_batch
        )

        mappings_dicts = [m.model_dump() for m in payload.mappings]
        preview, cfg_hash = build_preview_payload(
            batch_id=batch_id,
            created_at=batch["created_at"],
            template_bytes=template_bytes,
            template_info=template_info,
            table_info=table_info,
            mappings=mappings_dicts,
            filename_pattern=payload.filename_pattern,
            collision_policy=payload.collision_policy,
            free_preview_limit=settings.free_preview_doc_limit,
            price_single_batch_fen=settings.price_single_batch_fen,
            price_monthly_pass_fen=settings.price_monthly_pass_fen,
        )
        db.save_batch(
            batch_id=batch_id,
            created_at=batch["created_at"],
            template_filename=batch["template_filename"],
            table_filename=batch["table_filename"],
            template_path=batch["template_path"],
            table_path=batch["table_path"],
            config={
                "mappings": mappings_dicts,
                "filename_pattern": payload.filename_pattern,
                "collision_policy": payload.collision_policy,
            },
            config_hash=cfg_hash,
            preview=preview,
        )
        return _enrich_unlock_state(preview)

    @app.post("/api/v1/skill/fulfill")
    def skill_fulfill(
        req: SkillFulfillRequest,
        request: Request,
        x_payment_proof: str | None = Header(default=None),
    ) -> Response:
        batch = db.get_batch(req.batch_id)
        if not batch:
            raise HTTPException(status_code=404, detail="批次不存在")

        paid_order = provider.authorize_fulfillment(
            batch_id=req.batch_id,
            config_hash=batch["config_hash"],
            payment_proof=x_payment_proof,
        )
        if not paid_order:
            subject = f"名书DocBatch-{batch['template_filename']}"
            pending_order = provider.get_or_create_pending_order(
                batch_id=req.batch_id,
                config_hash=batch["config_hash"],
                plan_type=req.plan_type,
                caller_agent=req.caller_agent,
                subject=subject,
            )
            payload_402 = provider.build_402_payload(pending_order)
            return JSONResponse(
                status_code=402,
                content=payload_402,
                headers={
                    "Payment-Needed": payload_402["payment_needed_header"],
                    "X-Payment-Order": payload_402["order_no"],
                    "Cache-Control": "no-store",
                },
            )

        accept = request.headers.get("accept", "")
        if "application/zip" in accept:
            zip_bytes = _build_zip_for_batch(batch, paid_order["order_no"], settings)
            return Response(
                content=zip_bytes,
                media_type="application/zip",
                headers={
                    "Content-Disposition": f'attachment; filename="DocBatch_{req.batch_id}.zip"',
                    "X-Fulfilled-Order": paid_order["order_no"],
                },
            )

        return JSONResponse(
            status_code=200,
            content={
                "status": "fulfilled",
                "order_no": paid_order["order_no"],
                "batch_id": req.batch_id,
                "config_hash": batch["config_hash"],
                "plan_type": paid_order["plan_type"],
                "payment_proof": paid_order["payment_proof"],
                "conservation": batch["preview"]["conservation"],
                "download_url": f"/api/batches/{req.batch_id}/download",
            },
        )

    def _build_zip_for_batch(
        batch: dict[str, Any], order_no: str, cfg: Settings
    ) -> bytes:
        template_bytes = Path(batch["template_path"]).read_bytes()
        table_bytes = Path(batch["table_path"]).read_bytes()
        template_info = inspect_docx_bytes(template_bytes, batch["template_filename"])
        table_info = read_table_bytes(
            table_bytes, batch["table_filename"], max_rows=cfg.max_rows_per_batch
        )
        b_cfg = batch["config"]
        return build_delivery_zip(
            batch_id=batch["batch_id"],
            order_no=order_no,
            template_bytes=template_bytes,
            template_info=template_info,
            table_info=table_info,
            mappings=b_cfg["mappings"],
            filename_pattern=b_cfg["filename_pattern"],
            collision_policy=b_cfg["collision_policy"],
        )

    @app.get("/api/batches/{batch_id}/download")
    def download_batch_zip(
        batch_id: str,
        x_payment_proof: str | None = Header(default=None),
    ) -> Response:
        batch = db.get_batch(batch_id)
        if not batch:
            raise HTTPException(status_code=404, detail="批次不存在")

        paid_order = provider.authorize_fulfillment(
            batch_id=batch_id,
            config_hash=batch["config_hash"],
            payment_proof=x_payment_proof,
        )
        if not paid_order:
            raise HTTPException(
                status_code=402,
                detail="该批次配置尚未付款解锁，请先通过 Skill Pay 402 完成支付或重新验签",
            )

        zip_bytes = _build_zip_for_batch(batch, paid_order["order_no"], settings)
        return Response(
            content=zip_bytes,
            media_type="application/zip",
            headers={
                "Content-Disposition": f'attachment; filename="DocBatch_{batch_id}.zip"',
                "X-Fulfilled-Order": paid_order["order_no"],
            },
        )

    @app.get("/api/payments/orders/{order_no}")
    def get_order_status(order_no: str) -> dict[str, Any]:
        order = db.get_order(order_no)
        if not order:
            raise HTTPException(status_code=404, detail="订单不存在")
        return {
            "order_no": order["order_no"],
            "batch_id": order["batch_id"],
            "config_hash": order["config_hash"],
            "plan_type": order["plan_type"],
            "amount_fen": order["amount_fen"],
            "amount_yuan": f"{order['amount_fen'] / 100:.2f}",
            "status": order["status"],
            "provider": order["provider"],
            "short_code": order["short_code"],
            "payment_short_link": order["payment_short_link"],
            "payment_proof": order["payment_proof"],
            "paid_at": order["paid_at"],
            "trade_no": order["trade_no"],
            "download_url": (
                f"/api/batches/{order['batch_id']}/download"
                if order["status"] == "paid"
                else None
            ),
        }

    @app.post("/api/payments/orders/{order_no}/sandbox-confirm")
    def sandbox_confirm_order(order_no: str) -> dict[str, Any]:
        if settings.payment_provider != "sandbox":
            raise HTTPException(
                status_code=403, detail="当前非沙箱模式，不允许调用沙箱模拟确认"
            )
        order = db.get_order(order_no)
        if not order:
            raise HTTPException(status_code=404, detail="订单不存在")
        assert isinstance(provider, SandboxSkillPayProvider)
        newly_paid, updated = provider.confirm_sandbox_payment(order)
        assert updated is not None
        return {
            "newly_paid": newly_paid,
            "order_no": updated["order_no"],
            "status": updated["status"],
            "trade_no": updated["trade_no"],
            "payment_proof": updated["payment_proof"],
            "download_url": f"/api/batches/{updated['batch_id']}/download",
        }

    @app.post("/api/payments/alipay/notify")
    async def alipay_async_notify(request: Request) -> PlainTextResponse:
        form = await request.form()
        form_data = {str(k): str(v) for k, v in form.items()}
        valid, reason = provider.verify_async_notify(form_data)
        if not valid:
            return PlainTextResponse(f"failure:{reason}", status_code=400)

        order_no = form_data.get("out_trade_no", "")
        trade_status = form_data.get("trade_status", "")
        total_amount = form_data.get("total_amount", "")
        trade_no = form_data.get("trade_no", f"ALI_{order_no}")
        notify_id = form_data.get("notify_id", f"notify_{order_no}_{trade_no}")

        order = db.get_order(order_no)
        if not order:
            return PlainTextResponse("failure:order_not_found", status_code=404)

        expected_yuan = f"{int(order['amount_fen']) / 100:.2f}"
        if total_amount != expected_yuan:
            return PlainTextResponse("failure:amount_mismatch", status_code=400)

        if trade_status in ("TRADE_SUCCESS", "TRADE_FINISHED"):
            proof = sign_payment_proof(
                order_no=order["order_no"],
                batch_id=order["batch_id"],
                config_hash=order["config_hash"],
                amount_fen=int(order["amount_fen"]),
                secret=settings.skill_pay_hmac_secret,
            )
            db.mark_order_paid(
                order_no=order_no,
                trade_no=trade_no,
                payment_proof=proof,
                event_id=notify_id,
                provider=provider.provider_name,
                raw_payload=form_data,
            )

        return PlainTextResponse("success", status_code=200)

    @app.get("/pay/short/{short_code}")
    def short_link_cashier(short_code: str) -> HTMLResponse:
        order = db.get_order_by_short_code(short_code)
        if not order:
            return HTMLResponse("<h1>支付短链无效或已过期</h1>", status_code=404)
        amount_yuan = f"{int(order['amount_fen']) / 100:.2f}"
        is_paid = order["status"] == "paid"
        html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>名书 · DocBatch Skill Pay 收银台</title>
  <style>
    body {{ font-family: system-ui, -apple-system, sans-serif; background: #0f172a; color: #f8fafc; margin: 0; padding: 2rem; display: grid; place-items: center; min-height: 100vh; }}
    .card {{ background: #1e293b; border: 1px solid #334155; border-radius: 16px; padding: 2rem; max-width: 440px; width: 100%; box-shadow: 0 24px 48px rgba(0,0,0,0.4); }}
    h1 {{ font-size: 1.25rem; margin: 0 0 0.75rem; }}
    .price {{ font-size: 2.25rem; font-weight: 700; color: #38bdf8; margin: 0.5rem 0 1rem; }}
    .meta {{ font-size: 0.9rem; color: #cbd5e1; line-height: 1.7; background: #0f172a; padding: 1rem; border-radius: 10px; margin-bottom: 1.25rem; word-break: break-all; }}
    button {{ width: 100%; padding: 0.85rem 1rem; border: 0; border-radius: 10px; font-size: 1rem; font-weight: 600; cursor: pointer; background: #0284c7; color: #fff; }}
    button:hover {{ background: #0369a1; }}
    .done {{ background: #064e3b; color: #a7f3d0; padding: 0.85rem; border-radius: 10px; font-size: 0.9rem; word-break: break-all; }}
  </style>
</head>
<body>
  <main class="card">
    <h1>支付宝 Skill Pay · 沙箱收银台</h1>
    <div class="price">¥ {amount_yuan}</div>
    <div class="meta">
      订单号：<code>{order['order_no']}</code><br/>
      批次编号：<code>{order['batch_id']}</code><br/>
      短链编码：<code>{order['short_code']}</code><br/>
      当前状态：<strong id="status-text">{order['status']}</strong>
    </div>
    {"<div class='done'>已完成付款！凭证：<br/><code>" + (order['payment_proof'] or '') + "</code></div>" if is_paid else "<button id='confirm-btn' type='button'>确认模拟付款并签发 Payment-Proof</button><div id='result'></div>"}
  </main>
  <script>
    const btn = document.getElementById('confirm-btn');
    if (btn) {{
      btn.addEventListener('click', async () => {{
        btn.disabled = true;
        btn.textContent = '正在验签签发凭证...';
        const resp = await fetch('/api/payments/orders/{order['order_no']}/sandbox-confirm', {{ method: 'POST' }});
        const data = await resp.json();
        document.getElementById('status-text').textContent = data.status;
        document.getElementById('result').innerHTML = "<div class='done' style='margin-top:1rem;'>付款成功！Payment-Proof 已签发：<br/><code>" + data.payment_proof + "</code></div>";
        btn.style.display = 'none';
      }});
    }}
  </script>
</body>
</html>"""
        return HTMLResponse(html)

    # Serve compiled React frontend if present
    frontend_dist = PROJECT_ROOT / "frontend" / "dist"
    assets_dir = frontend_dist / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/favicon.svg")
    def favicon() -> Response:
        fav_path = frontend_dist / "favicon.svg"
        if fav_path.is_file():
            return FileResponse(str(fav_path), media_type="image/svg+xml")
        return Response(status_code=404)

    @app.get("/{full_path:path}")
    def spa_fallback(full_path: str) -> Response:
        if full_path.startswith("api/") or full_path.startswith("pay/"):
            raise HTTPException(status_code=404, detail="Not Found")
        index_path = frontend_dist / "index.html"
        if index_path.is_file():
            return FileResponse(str(index_path), media_type="text/html")
        return JSONResponse(
            {
                "service": "名书 · DocBatch API",
                "hint": "前端尚未构建，请运行 vite build 或访问 /docs 查看 OpenAPI 文档",
            }
        )

    return app


app = create_app()
