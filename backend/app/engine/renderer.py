from __future__ import annotations

import hashlib
import io
import json
import zipfile
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill

from .docx_inspector import render_docx_bytes
from .filename_guard import validate_and_resolve_rows


def compute_config_hash(
    mappings: list[dict[str, Any]],
    filename_pattern: str,
    collision_policy: str,
) -> str:
    payload = {
        "mappings": [
            {
                "placeholder": m["placeholder"],
                "source_column": m.get("source_column"),
                "required": bool(m.get("required", True)),
            }
            for m in mappings
        ],
        "filename_pattern": filename_pattern,
        "collision_policy": collision_policy,
    }
    encoded = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()[:16]


def build_preview_payload(
    *,
    batch_id: str,
    created_at: str,
    template_bytes: bytes,
    template_info: dict[str, Any],
    table_info: dict[str, Any],
    mappings: list[dict[str, Any]],
    filename_pattern: str,
    collision_policy: str,
    free_preview_limit: int,
    price_single_batch_fen: int,
    price_monthly_pass_fen: int,
) -> tuple[dict[str, Any], str]:
    evaluated_rows = validate_and_resolve_rows(
        records=table_info["records"],
        mappings=mappings,
        filename_pattern=filename_pattern,
        collision_policy=collision_policy,
    )

    deliverable_rows = [r for r in evaluated_rows if r["status"] != "blocked"]
    blocked_rows = [r for r in evaluated_rows if r["status"] == "blocked"]
    warning_rows = [r for r in deliverable_rows if r["status"] == "warning"]

    preview_docs: list[dict[str, Any]] = []
    for row in deliverable_rows[:free_preview_limit]:
        _, snippets = render_docx_bytes(template_bytes, row["replacements"])
        row["rendered_snippets"] = snippets
        preview_docs.append(
            {
                "row_index": row["row_index"],
                "raw_filename": row["raw_filename"],
                "resolved_filename": row["resolved_filename"],
                "status": row["status"],
                "issues": row["issues"],
                "collision_adjusted": row["collision_adjusted"],
                "sanitized_chars": row["sanitized_chars"],
                "rendered_snippets": snippets,
            }
        )

    public_rows = [
        {
            "row_index": r["row_index"],
            "raw_filename": r["raw_filename"],
            "resolved_filename": r["resolved_filename"],
            "status": r["status"],
            "issues": r["issues"],
            "collision_adjusted": r["collision_adjusted"],
            "sanitized_chars": r["sanitized_chars"],
            "rendered_snippets": r["rendered_snippets"],
        }
        for r in evaluated_rows
    ]

    total_input = len(evaluated_rows)
    deliverable_count = len(deliverable_rows)
    blocked_count = len(blocked_rows)
    cfg_hash = compute_config_hash(mappings, filename_pattern, collision_policy)

    preview = {
        "batch_id": batch_id,
        "created_at": created_at,
        "config_hash": cfg_hash,
        "template": template_info,
        "table": {
            "table_filename": table_info["table_filename"],
            "encoding": table_info["encoding"],
            "header_row_index": table_info["header_row_index"],
            "total_raw_rows": table_info["total_raw_rows"],
            "data_row_count": table_info["data_row_count"],
            "columns": table_info["columns"],
        },
        "mappings": mappings,
        "filename_pattern": filename_pattern,
        "collision_policy": collision_policy,
        "conservation": {
            "total_input_rows": total_input,
            "deliverable_count": deliverable_count,
            "blocked_count": blocked_count,
            "warning_count": len(warning_rows),
            "split_runs_repaired": template_info["split_runs_repaired"],
            "balanced": total_input == (deliverable_count + blocked_count),
        },
        "rows": public_rows,
        "preview_docs": preview_docs,
        "is_unlocked": False,
        "unlocked_order_no": None,
        "unlocked_plan": None,
        "price_single_batch_fen": price_single_batch_fen,
        "price_monthly_pass_fen": price_monthly_pass_fen,
    }
    return preview, cfg_hash


def _write_ledger_xlsx(
    headers: list[str], rows: list[list[str]], sheet_title: str
) -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = sheet_title

    header_fill = PatternFill("solid", fgColor="1E293B")
    header_font = Font(bold=True, color="FFFFFF")
    ws.append(headers)
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="left", vertical="center")

    for row in rows:
        ws.append(row)
        curr_row = ws.max_row
        for col_idx in range(1, len(headers) + 1):
            c = ws.cell(row=curr_row, column=col_idx)
            c.number_format = "@"

    for col_cells in ws.columns:
        col_letter = openpyxl.utils.get_column_letter(col_cells[0].column)
        max_len = max((len(str(c.value or "")) for c in col_cells), default=10)
        ws.column_dimensions[col_letter].width = min(max(max_len + 4, 14), 48)

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def build_delivery_zip(
    *,
    batch_id: str,
    order_no: str,
    template_bytes: bytes,
    template_info: dict[str, Any],
    table_info: dict[str, Any],
    mappings: list[dict[str, Any]],
    filename_pattern: str,
    collision_policy: str,
) -> bytes:
    evaluated_rows = validate_and_resolve_rows(
        records=table_info["records"],
        mappings=mappings,
        filename_pattern=filename_pattern,
        collision_policy=collision_policy,
    )

    placeholders = [m["placeholder"] for m in mappings]
    manifest_headers = [
        "序号",
        "输出文件名",
        "状态",
        "异常/处理说明",
        "DOCX SHA-256 指纹",
        *[f"字段:{ph}" for ph in placeholders],
    ]
    manifest_rows: list[list[str]] = []

    raw_col_names = [c["name"] for c in table_info["columns"]]
    quarantine_headers = ["序号", "拟定文件名", "拦截原因", *raw_col_names]
    quarantine_rows: list[list[str]] = []

    zip_buf = io.BytesIO()
    deliverable_count = 0
    blocked_count = 0
    warning_count = 0

    with zipfile.ZipFile(zip_buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for row in evaluated_rows:
            if row["status"] == "blocked":
                blocked_count += 1
                quarantine_rows.append(
                    [
                        str(row["row_index"]),
                        row["resolved_filename"],
                        "；".join(row["issues"]),
                        *[row["raw_record"].get(c, "") for c in raw_col_names],
                    ]
                )
                continue

            deliverable_count += 1
            if row["status"] == "warning":
                warning_count += 1

            docx_bytes, _ = render_docx_bytes(template_bytes, row["replacements"])
            sha256_hex = hashlib.sha256(docx_bytes).hexdigest()
            zf.writestr(f"docs/{row['resolved_filename']}", docx_bytes)

            manifest_rows.append(
                [
                    str(row["row_index"]),
                    row["resolved_filename"],
                    "已重命名/清洗后出件" if row["status"] == "warning" else "正常出件",
                    "；".join(row["issues"]) if row["issues"] else "完整校验通过",
                    sha256_hex,
                    *[row["replacements"].get(ph, "") for ph in placeholders],
                ]
            )

        manifest_xlsx = _write_ledger_xlsx(
            manifest_headers, manifest_rows, "批量出件清单"
        )
        zf.writestr("01_批量出件守恒与命名清单.xlsx", manifest_xlsx)

        quarantine_xlsx = _write_ledger_xlsx(
            quarantine_headers, quarantine_rows, "拦截隔离表"
        )
        zf.writestr("02_异常与拦截隔离表.xlsx", quarantine_xlsx)

        recipe = {
            "schema_version": "docbatch-recipe/v1",
            "batch_id": batch_id,
            "template_filename": template_info["template_filename"],
            "filename_pattern": filename_pattern,
            "collision_policy": collision_policy,
            "mappings": mappings,
        }
        zf.writestr(
            "03_模板映射与命名配方.json",
            json.dumps(recipe, ensure_ascii=False, indent=2).encode("utf-8"),
        )

        total_rows = len(evaluated_rows)
        report_md = "\n".join(
            [
                "# 名书 · DocBatch 批量出件验收报告",
                "",
                f"- **批次编号**：`{batch_id}`",
                f"- **履约订单号**：`{order_no}`",
                f"- **模板文件**：`{template_info['template_filename']}`",
                f"- **数据名册**：`{table_info['table_filename']}`（编码：`{table_info['encoding']}`，表头位于第 {table_info['header_row_index']} 行）",
                f"- **命名规则**：`{filename_pattern}.docx`（碰撞策略：`{collision_policy}`）",
                "",
                "## 数据守恒与隔离核对",
                "",
                f"- **输入数据总行数**：`{total_rows}`",
                f"- **成功出件独立文档数**：`{deliverable_count}`（其中含自动防重/清洗告警：`{warning_count}`）",
                f"- **拦截隔离异常行数**：`{blocked_count}`",
                f"- **守恒等式验证**：`{total_rows} == {deliverable_count} + {blocked_count}` → **{'守恒通过' if total_rows == deliverable_count + blocked_count else '异常'}**",
                "",
                "## Word XML 跨节点修复统计",
                "",
                f"- 扫描占位符总出现次数：`{template_info['occurrences_total']}`",
                f"- 自动缝合修复的 XML 跨 Run 断裂占位符：`{template_info['split_runs_repaired']}` 处",
                f"- 覆盖区域统计：`{json.dumps(template_info['locations_summary'], ensure_ascii=False)}`",
            ]
        )
        zf.writestr("04_批量出件验收报告.md", report_md.encode("utf-8"))

    return zip_buf.getvalue()
