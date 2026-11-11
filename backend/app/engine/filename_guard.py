from __future__ import annotations

import re
from typing import Any

ILLEGAL_FILENAME_CHARS = re.compile(r'[\\/:*?"<>|\x00-\x1f]+')
TOKEN_PATTERN = re.compile(r"\{([^{}]+)\}")
WINDOWS_RESERVED = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    "COM1",
    "COM2",
    "COM3",
    "COM4",
    "COM5",
    "COM6",
    "COM7",
    "COM8",
    "COM9",
    "LPT1",
    "LPT2",
    "LPT3",
    "LPT4",
    "LPT5",
    "LPT6",
    "LPT7",
    "LPT8",
    "LPT9",
}


def suggest_default_pattern(placeholders: list[str], template_filename: str) -> str:
    stem = re.sub(r"\.docx$", "", template_filename, flags=re.IGNORECASE)
    stem = re.sub(r"(模板|template|空白)", "", stem, flags=re.IGNORECASE).strip("_- ")
    suffix = stem[:24] if stem else "交付文档"

    preferred = [
        p
        for p in placeholders
        if any(k in p for k in ("部门", "门店", "城市", "姓名", "负责人", "工号", "编号"))
    ]
    chosen = preferred[:2] if preferred else placeholders[:2]
    if not chosen:
        return f"{{序号:03d}}_{suffix}"
    tokens = "_".join(f"{{{p}}}" for p in chosen)
    return f"{{序号:03d}}_{tokens}_{suffix}"


def evaluate_filename(
    pattern: str,
    *,
    row_index: int,
    replacements: dict[str, str],
    raw_record: dict[str, str],
) -> tuple[str, str, bool]:
    """Returns (raw_stem, sanitized_filename_with_ext, had_sanitized_chars)."""
    clean_pattern = re.sub(r"\.docx$", "", (pattern or "").strip(), flags=re.IGNORECASE)
    if not clean_pattern:
        clean_pattern = "{序号:03d}_文档"

    empty_tokens: list[str] = []

    def _replace_token(match: re.Match[str]) -> str:
        expr = match.group(1).strip()
        if expr == "序号":
            return str(row_index)
        m_pad = re.fullmatch(r"序号:0(\d+)d", expr)
        if m_pad:
            width = min(max(int(m_pad.group(1)), 1), 8)
            return str(row_index).zfill(width)
        val = replacements.get(expr)
        if val is None:
            val = raw_record.get(expr, "")
        val = val.strip()
        if not val:
            empty_tokens.append(expr)
            return "未填"
        return val

    raw_stem = TOKEN_PATTERN.sub(_replace_token, clean_pattern)
    sanitized_stem = ILLEGAL_FILENAME_CHARS.sub("_", raw_stem)
    sanitized_stem = re.sub(r"_+", "_", sanitized_stem).strip(" ._")
    if not sanitized_stem:
        sanitized_stem = f"doc_{row_index:03d}"
    if sanitized_stem.upper() in WINDOWS_RESERVED:
        sanitized_stem = f"doc_{sanitized_stem}"
    sanitized_stem = sanitized_stem[:120].rstrip(" ._")

    had_sanitized = sanitized_stem != raw_stem.strip()
    return raw_stem, f"{sanitized_stem}.docx", had_sanitized


def validate_and_resolve_rows(
    *,
    records: list[dict[str, str]],
    mappings: list[dict[str, Any]],
    filename_pattern: str,
    collision_policy: str,
) -> list[dict[str, Any]]:
    seen_filenames: set[str] = set()
    evaluated: list[dict[str, Any]] = []

    for idx, raw_record in enumerate(records, start=1):
        replacements: dict[str, str] = {}
        issues: list[str] = []
        blocked = False

        for m in mappings:
            ph = m["placeholder"]
            src_col = m.get("source_column")
            required = bool(m.get("required", True))
            val = raw_record.get(src_col, "").strip() if src_col else ""
            replacements[ph] = val
            if required:
                if not src_col:
                    issues.append(f"占位符「{ph}」尚未映射到数据列")
                    blocked = True
                elif not val:
                    issues.append(f"缺少必填字段「{ph}」（列：{src_col}）")
                    blocked = True

        raw_fname, sanitized_fname, had_sanitized = evaluate_filename(
            filename_pattern,
            row_index=idx,
            replacements=replacements,
            raw_record=raw_record,
        )
        if had_sanitized:
            issues.append("文件名含系统禁用字符（如 / : * ? 等），已清洗为安全下划线")

        resolved_fname = sanitized_fname
        collision_adjusted = False

        if not blocked:
            lower_key = resolved_fname.lower()
            if lower_key in seen_filenames:
                if collision_policy == "block":
                    blocked = True
                    issues.append(f"文件名「{resolved_fname}」与其他记录重复，已按严格模式拦截")
                else:
                    stem = resolved_fname[:-5]
                    suffix_num = 2
                    candidate = f"{stem}_{suffix_num}.docx"
                    while candidate.lower() in seen_filenames:
                        suffix_num += 1
                        candidate = f"{stem}_{suffix_num}.docx"
                    resolved_fname = candidate
                    collision_adjusted = True
                    issues.append(
                        f"检测到重名冲突，已自动重命名为「{resolved_fname}」防止文件覆盖"
                    )
            if not blocked:
                seen_filenames.add(resolved_fname.lower())

        status = "blocked" if blocked else ("warning" if issues else "ok")
        evaluated.append(
            {
                "row_index": idx,
                "raw_filename": raw_fname,
                "resolved_filename": resolved_fname,
                "status": status,
                "issues": issues,
                "collision_adjusted": collision_adjusted,
                "sanitized_chars": had_sanitized,
                "replacements": replacements,
                "raw_record": raw_record,
                "rendered_snippets": [],
            }
        )

    return evaluated
