from __future__ import annotations

import json
import re
from difflib import SequenceMatcher
from typing import Any

import httpx

SYNONYM_GROUPS: list[tuple[str, set[str]]] = [
    ("person_name", {"姓名", "员工姓名", "候选人", "候选人姓名", "学生姓名", "学员姓名", "受让人", "乙方姓名", "name", "fullname"}),
    ("department", {"部门", "所属部门", "事业部", "中心", "科室", "dept", "department"}),
    ("role", {"岗位", "职位", "录用岗位", "岗位名称", "职务", "title", "position", "role"}),
    ("id_number", {"身份证号", "身份证", "证件号", "证件号码", "idcard", "idno"}),
    ("phone", {"手机号", "手机", "联系电话", "电话", "mobile", "phone", "tel"}),
    ("start_date", {"入职日期", "报到日期", "生效日期", "起始日期", "签订日期", "startdate", "joindate"}),
    ("end_date", {"到期日期", "截止日期", "有效期至", "结束日期", "enddate", "expiredate"}),
    ("salary", {"月薪", "薪资", "工资", "试用期月薪", "税前月薪", "报酬", "salary", "pay"}),
    ("serial", {"编号", "工号", "合同编号", "通知书编号", "授权编号", "序号", "code", "docno", "employeeno"}),
    ("store", {"门店名称", "门店", "加盟商名称", "加盟商", "店铺", "商户名称", "store", "storename"}),
    ("city", {"城市", "所在城市", "工作地点", "办公地点", "办公城市", "工作城市", "签约地点", "地区", "区域", "city", "region", "location"}),
    ("legal_rep", {"法人", "法定代表人", "负责人", "联系人", "contact", "owner"}),
    ("work_place", {"详细地址", "地址", "通讯地址", "address"}),
]


def _normalize_token(text: str) -> str:
    return re.sub(r"[\s_\-./()（）:：]+", "", text.strip().lower())


def _find_synonym_group(token: str) -> str | None:
    norm = _normalize_token(token)
    for group_name, aliases in SYNONYM_GROUPS:
        if any(_normalize_token(a) == norm for a in aliases):
            return group_name
    for group_name, aliases in SYNONYM_GROUPS:
        if any(_normalize_token(a) in norm or norm in _normalize_token(a) for a in aliases if len(_normalize_token(a)) >= 2):
            return group_name
    return None


def suggest_mappings(
    placeholders: list[str],
    columns: list[dict[str, Any]],
    *,
    llm_api_key: str = "",
    llm_base_url: str = "",
    llm_model: str = "",
) -> list[dict[str, Any]]:
    col_names = [c["name"] for c in columns]
    col_norm_map = {_normalize_token(c["name"]): c for c in columns}
    results: list[dict[str, Any]] = []
    unmapped_indices: list[int] = []

    for idx, ph in enumerate(placeholders):
        ph_norm = _normalize_token(ph)
        if ph in col_names:
            results.append(
                {
                    "placeholder": ph,
                    "source_column": ph,
                    "confidence": 1.0,
                    "method": "exact",
                    "required": True,
                }
            )
            continue

        if ph_norm in col_norm_map:
            results.append(
                {
                    "placeholder": ph,
                    "source_column": col_norm_map[ph_norm]["name"],
                    "confidence": 0.96,
                    "method": "normalized",
                    "required": True,
                }
            )
            continue

        ph_group = _find_synonym_group(ph)
        best_col: str | None = None
        best_score = 0.0
        best_method = "unmapped"

        for col in columns:
            cname = col["name"]
            cnorm = _normalize_token(cname)
            if ph_group and _find_synonym_group(cname) == ph_group:
                score = 0.90
                method = "synonym"
            elif ph_group and col.get("inferred_type") == ph_group:
                score = 0.80
                method = "type_hint"
            else:
                ratio = SequenceMatcher(None, ph_norm, cnorm).ratio()
                if ph_norm and cnorm and (ph_norm in cnorm or cnorm in ph_norm):
                    ratio = max(ratio, 0.78)
                score = ratio
                method = "fuzzy"
            if score > best_score:
                best_score = score
                best_col = cname
                best_method = method

        if best_col and best_score >= 0.65:
            results.append(
                {
                    "placeholder": ph,
                    "source_column": best_col,
                    "confidence": round(best_score, 2),
                    "method": best_method,
                    "required": True,
                }
            )
        else:
            results.append(
                {
                    "placeholder": ph,
                    "source_column": None,
                    "confidence": 0.0,
                    "method": "unmapped",
                    "required": True,
                }
            )
            unmapped_indices.append(idx)

    if unmapped_indices and llm_api_key:
        try:
            _enhance_with_llm(
                results,
                unmapped_indices,
                col_names,
                api_key=llm_api_key,
                base_url=llm_base_url,
                model=llm_model,
            )
        except Exception:
            pass

    return results


def _enhance_with_llm(
    results: list[dict[str, Any]],
    unmapped_indices: list[int],
    col_names: list[str],
    *,
    api_key: str,
    base_url: str,
    model: str,
) -> None:
    targets = [results[i]["placeholder"] for i in unmapped_indices]
    prompt = (
        "Map each DOCX placeholder to the most likely column name from the candidate list, "
        "or null if none matches. Return strict JSON object mapping placeholder->column.\n"
        f"Placeholders: {json.dumps(targets, ensure_ascii=False)}\n"
        f"Columns: {json.dumps(col_names, ensure_ascii=False)}"
    )
    resp = httpx.post(
        f"{base_url}/chat/completions",
        headers={"Authorization": f"Bearer {api_key}"},
        json={
            "model": model,
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "messages": [{"role": "user", "content": prompt}],
        },
        timeout=8.0,
    )
    resp.raise_for_status()
    content = resp.json()["choices"][0]["message"]["content"]
    parsed = json.loads(content)
    for idx in unmapped_indices:
        ph = results[idx]["placeholder"]
        cand = parsed.get(ph)
        if isinstance(cand, str) and cand in col_names:
            results[idx]["source_column"] = cand
            results[idx]["confidence"] = 0.85
            results[idx]["method"] = "llm"
