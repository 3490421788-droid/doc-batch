from __future__ import annotations

import csv
import datetime
import io
from pathlib import Path
from typing import Any

import openpyxl
import xlrd
from charset_normalizer import from_bytes


def _format_cell_value(val: Any, number_format: str | None = None) -> str:
    if val is None:
        return ""
    if isinstance(val, bool):
        return "是" if val else "否"
    if isinstance(val, datetime.datetime):
        if val.hour == 0 and val.minute == 0 and val.second == 0:
            return val.strftime("%Y-%m-%d")
        return val.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(val, datetime.date):
        return val.strftime("%Y-%m-%d")
    if isinstance(val, int):
        fmt = (number_format or "").strip()
        if fmt and set(fmt) == {"0"} and len(fmt) > 1:
            return str(val).zfill(len(fmt))
        return str(val)
    if isinstance(val, float):
        if val.is_integer():
            int_val = int(val)
            fmt = (number_format or "").strip()
            if fmt and set(fmt) == {"0"} and len(fmt) > 1:
                return str(int_val).zfill(len(fmt))
            return str(int_val)
        return f"{val:.6f}".rstrip("0").rstrip(".")
    return str(val).strip()


def _detect_header_row(rows: list[list[str]]) -> int:
    best_idx = 0
    best_score = -1.0
    scan_limit = min(len(rows), 8)
    for idx in range(scan_limit):
        row = rows[idx]
        non_empty = [c.strip() for c in row if c and c.strip()]
        if len(non_empty) < 2:
            continue
        unique_ratio = len(set(non_empty)) / max(len(non_empty), 1)
        alpha_like = sum(1 for c in non_empty if not c.replace(".", "").isdigit())
        score = len(non_empty) * 2.0 + unique_ratio * 3.0 + alpha_like * 1.2 - idx * 0.3
        if score > best_score:
            best_score = score
            best_idx = idx
    return best_idx


def _decode_text(raw: bytes) -> tuple[str, str]:
    for enc in ("utf-8-sig", "utf-8"):
        try:
            return raw.decode(enc), enc
        except UnicodeDecodeError:
            pass
    for enc in ("gb18030", "gbk", "big5"):
        try:
            return raw.decode(enc), enc
        except UnicodeDecodeError:
            pass
    best = from_bytes(raw).best()
    if best is not None:
        return str(best), best.encoding or "unknown"
    return raw.decode("utf-8", errors="replace"), "utf-8-replace"


def _infer_column_type(values: list[str], header: str) -> str:
    h = header.lower()
    non_empty = [v for v in values if v]
    if any(k in h for k in ("手机", "电话", "phone", "mobile", "tel")):
        return "phone"
    if any(k in h for k in ("身份证", "证件", "idcard", "id_no")):
        return "id_number"
    if any(k in h for k in ("日期", "时间", "date", "入职", "到期", "签约")):
        return "date"
    if any(k in h for k in ("薪资", "工资", "金额", "费用", "salary", "amount", "fee")):
        return "amount"
    if any(k in h for k in ("编号", "工号", "序号", "单号", "code", "id", "no")):
        return "serial"
    if any(k in h for k in ("姓名", "员工", "候选人", "负责人", "法人", "name")):
        return "person_name"
    if any(k in h for k in ("部门", "门店", "城市", "dept", "store")):
        return "department"
    if non_empty and all(len(v) in (11, 18) and v[:10].isdigit() for v in non_empty[:5]):
        return "id_number" if len(non_empty[0]) == 18 else "phone"
    return "text"


def read_table_bytes(
    table_bytes: bytes, filename: str, max_rows: int = 2000
) -> dict[str, Any]:
    suffix = Path(filename).suffix.lower()
    raw_rows: list[list[str]] = []
    encoding = "xlsx-binary"

    if suffix in (".xlsx", ".xlsm"):
        wb = openpyxl.load_workbook(
            io.BytesIO(table_bytes), data_only=True, read_only=True
        )
        ws = wb.active
        for row in ws.iter_rows(values_only=False):
            formatted = [_format_cell_value(cell.value, getattr(cell, "number_format", None)) for cell in row]
            if any(formatted):
                raw_rows.append(formatted)
        wb.close()
    elif suffix == ".xls":
        encoding = "xls-binary"
        book = xlrd.open_workbook(file_contents=table_bytes)
        sheet = book.sheet_by_index(0)
        for rx in range(sheet.nrows):
            row_vals: list[str] = []
            for cx in range(sheet.ncols):
                cell = sheet.cell(rx, cx)
                if cell.ctype == xlrd.XL_CELL_DATE:
                    dt = xlrd.xldate_as_datetime(cell.value, book.datemode)
                    row_vals.append(_format_cell_value(dt))
                else:
                    row_vals.append(_format_cell_value(cell.value))
            if any(row_vals):
                raw_rows.append(row_vals)
    elif suffix in (".csv", ".tsv"):
        text, encoding = _decode_text(table_bytes)
        delimiter = "\t" if suffix == ".tsv" else ","
        if suffix == ".csv":
            sample = text[:2048]
            if sample.count("\t") > sample.count(",") and "\t" in sample:
                delimiter = "\t"
        reader = csv.reader(io.StringIO(text), delimiter=delimiter)
        for row in reader:
            cleaned = [c.strip() for c in row]
            if any(cleaned):
                raw_rows.append(cleaned)
    else:
        raise ValueError(f"不支持的名册文件格式: {suffix}（请上传 .xlsx/.xlsm/.xls/.csv/.tsv）")

    if len(raw_rows) < 2:
        raise ValueError("数据表至少需要包含 1 行表头和 1 行数据")

    header_idx = _detect_header_row(raw_rows)
    raw_headers = raw_rows[header_idx]
    headers: list[str] = []
    seen_headers: dict[str, int] = {}
    for idx, h in enumerate(raw_headers):
        col_name = h.strip() or f"未命名列_{idx + 1}"
        if col_name in seen_headers:
            seen_headers[col_name] += 1
            col_name = f"{col_name}_{seen_headers[col_name]}"
        else:
            seen_headers[col_name] = 1
        headers.append(col_name)

    data_rows: list[dict[str, str]] = []
    for row in raw_rows[header_idx + 1 :]:
        if not any(c.strip() for c in row):
            continue
        record: dict[str, str] = {}
        for idx, col_name in enumerate(headers):
            record[col_name] = row[idx].strip() if idx < len(row) else ""
        data_rows.append(record)
        if len(data_rows) >= max_rows:
            break

    columns: list[dict[str, Any]] = []
    for col_name in headers:
        col_vals = [r[col_name] for r in data_rows]
        non_empty = [v for v in col_vals if v]
        columns.append(
            {
                "name": col_name,
                "inferred_type": _infer_column_type(non_empty, col_name),
                "non_empty_count": len(non_empty),
                "sample_values": non_empty[:3],
            }
        )

    return {
        "table_filename": filename,
        "encoding": encoding,
        "header_row_index": header_idx + 1,
        "total_raw_rows": len(raw_rows),
        "data_row_count": len(data_rows),
        "columns": columns,
        "records": data_rows,
    }
