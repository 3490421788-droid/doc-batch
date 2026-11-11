from __future__ import annotations

import copy
import io
import re
from dataclasses import dataclass
from typing import Any

from docx import Document
from docx.oxml.ns import qn

PLACEHOLDER_PATTERN = re.compile(r"\{\{\s*([^{}]+?)\s*\}\}")
XML_SPACE_ATTR = "{http://www.w3.org/XML/1998/namespace}space"


@dataclass
class RunSegment:
    start: int
    end: int
    r_elem: Any
    t_elem: Any
    text: str


def _is_inside_mc_fallback(elem: Any) -> bool:
    curr = elem.getparent()
    while curr is not None:
        if curr.tag.endswith("}Fallback") or curr.tag == "Fallback":
            return True
        curr = curr.getparent()
    return False


def _classify_paragraph(p_elem: Any, root_kind: str) -> str:
    if root_kind in ("header", "footer"):
        return root_kind
    tc_depth = 0
    in_textbox = False
    curr = p_elem.getparent()
    while curr is not None:
        tag = curr.tag
        if tag == qn("w:txbxContent"):
            in_textbox = True
        elif tag == qn("w:tc"):
            tc_depth += 1
        curr = curr.getparent()
    if in_textbox:
        return "textbox"
    if tc_depth >= 2:
        return "nested_table_cell"
    if tc_depth == 1:
        return "table_cell"
    return "body_paragraph"


def _collect_direct_run_segments(p_elem: Any) -> list[RunSegment]:
    """Collects <w:t> elements belonging strictly to this paragraph (not nested textboxes)."""
    run_elems: list[Any] = []
    wrapper_tags = {qn("w:hyperlink"), qn("w:ins"), qn("w:smartTag"), qn("w:sdtContent")}
    for child in p_elem:
        if child.tag == qn("w:r"):
            run_elems.append(child)
        elif child.tag in wrapper_tags:
            for sub in child:
                if sub.tag == qn("w:r"):
                    run_elems.append(sub)
        elif child.tag == qn("w:sdt"):
            for sub in child:
                if sub.tag == qn("w:sdtContent"):
                    for sub2 in sub:
                        if sub2.tag == qn("w:r"):
                            run_elems.append(sub2)

    segments: list[RunSegment] = []
    cursor = 0
    for r_elem in run_elems:
        for child in r_elem:
            if child.tag == qn("w:t"):
                text = child.text or ""
                segments.append(
                    RunSegment(
                        start=cursor,
                        end=cursor + len(text),
                        r_elem=r_elem,
                        t_elem=child,
                        text=text,
                    )
                )
                cursor += len(text)
    return segments


def _iter_document_roots(doc: Document) -> list[tuple[str, Any]]:
    roots: list[tuple[str, Any]] = [("body", doc.element.body)]
    seen_elements: set[int] = {id(doc.element.body)}
    for section in doc.sections:
        for hdr in (section.header, section.first_page_header, section.even_page_header):
            elem = hdr._element
            if id(elem) not in seen_elements:
                seen_elements.add(id(elem))
                roots.append(("header", elem))
        for ftr in (section.footer, section.first_page_footer, section.even_page_footer):
            elem = ftr._element
            if id(elem) not in seen_elements:
                seen_elements.add(id(elem))
                roots.append(("footer", elem))
    return roots


def _set_text_preserve(t_elem: Any, text: str) -> None:
    t_elem.text = text
    if text.startswith(" ") or text.endswith(" ") or "\n" in text:
        t_elem.set(XML_SPACE_ATTR, "preserve")
    elif XML_SPACE_ATTR in t_elem.attrib:
        del t_elem.attrib[XML_SPACE_ATTR]


def inspect_docx_bytes(docx_bytes: bytes, filename: str) -> dict[str, Any]:
    doc = Document(io.BytesIO(docx_bytes))
    ordered_placeholders: list[str] = []
    seen_placeholders: set[str] = set()
    occurrences_total = 0
    split_runs_repaired = 0
    locations_summary: dict[str, int] = {}
    location_details: list[dict[str, Any]] = []

    for root_kind, root_elem in _iter_document_roots(doc):
        for p_elem in root_elem.xpath(".//w:p"):
            if _is_inside_mc_fallback(p_elem):
                continue
            segments = _collect_direct_run_segments(p_elem)
            if not segments:
                continue
            full_text = "".join(seg.text for seg in segments)
            matches = list(PLACEHOLDER_PATTERN.finditer(full_text))
            if not matches:
                continue

            loc_type = _classify_paragraph(p_elem, root_kind)
            loc_placeholders: list[str] = []
            loc_split_count = 0

            for m in matches:
                key = m.group(1).strip()
                if not key:
                    continue
                occurrences_total += 1
                loc_placeholders.append(key)
                if key not in seen_placeholders:
                    seen_placeholders.add(key)
                    ordered_placeholders.append(key)

                ms, me = m.start(), m.end()
                first_idx = next(
                    (i for i, s in enumerate(segments) if s.start <= ms < s.end), None
                )
                last_idx = next(
                    (i for i, s in enumerate(segments) if s.start < me <= s.end), None
                )
                if first_idx is not None and last_idx is not None and first_idx != last_idx:
                    split_runs_repaired += 1
                    loc_split_count += 1

            if loc_placeholders:
                locations_summary[loc_type] = locations_summary.get(loc_type, 0) + len(
                    loc_placeholders
                )
                location_details.append(
                    {
                        "location_type": loc_type,
                        "placeholders": loc_placeholders,
                        "split_runs_detected": loc_split_count,
                        "snippet": full_text.strip()[:180],
                    }
                )

    return {
        "template_filename": filename,
        "placeholders": ordered_placeholders,
        "occurrences_total": occurrences_total,
        "split_runs_repaired": split_runs_repaired,
        "locations_summary": locations_summary,
        "location_details": location_details,
    }


def _patch_paragraph(
    p_elem: Any, replacements: dict[str, str]
) -> tuple[str, str] | None:
    segments = _collect_direct_run_segments(p_elem)
    if not segments:
        return None
    full_text = "".join(seg.text for seg in segments)
    matches = list(PLACEHOLDER_PATTERN.finditer(full_text))
    if not matches:
        return None

    changed = False
    for m in reversed(matches):
        key = m.group(1).strip()
        if key not in replacements:
            continue
        val = replacements[key]
        ms, me = m.start(), m.end()

        first_idx = next(
            (i for i, s in enumerate(segments) if s.start <= ms < s.end), None
        )
        last_idx = next(
            (i for i, s in enumerate(segments) if s.start < me <= s.end), None
        )
        if first_idx is None or last_idx is None:
            continue

        if first_idx == last_idx:
            seg = segments[first_idx]
            ls = ms - seg.start
            le = me - seg.start
            new_text = seg.text[:ls] + val + seg.text[le:]
            _set_text_preserve(seg.t_elem, new_text)
            seg.text = new_text
        else:
            first_seg = segments[first_idx]
            last_seg = segments[last_idx]
            ls = ms - first_seg.start
            le = me - last_seg.start

            # If opening delimiter run had no explicit formatting, inherit formatting from key run.
            if ls == 0 and first_seg.r_elem.find(qn("w:rPr")) is None:
                for k in range(first_idx + 1, last_idx + 1):
                    donor_rpr = segments[k].r_elem.find(qn("w:rPr"))
                    if donor_rpr is not None:
                        first_seg.r_elem.insert(0, copy.deepcopy(donor_rpr))
                        break

            new_first = first_seg.text[:ls] + val
            _set_text_preserve(first_seg.t_elem, new_first)
            first_seg.text = new_first

            for k in range(first_idx + 1, last_idx):
                _set_text_preserve(segments[k].t_elem, "")
                segments[k].text = ""

            new_last = last_seg.text[le:]
            _set_text_preserve(last_seg.t_elem, new_last)
            last_seg.text = new_last

        changed = True

    if not changed:
        return None

    after_text = "".join(seg.t_elem.text or "" for seg in segments)
    return full_text.strip(), after_text.strip()


def render_docx_bytes(
    template_bytes: bytes, replacements: dict[str, str]
) -> tuple[bytes, list[dict[str, str]]]:
    doc = Document(io.BytesIO(template_bytes))
    snippets: list[dict[str, str]] = []

    for root_kind, root_elem in _iter_document_roots(doc):
        for p_elem in root_elem.xpath(".//w:p"):
            res = _patch_paragraph(p_elem, replacements)
            if res is not None and not _is_inside_mc_fallback(p_elem):
                before, after = res
                snippets.append(
                    {
                        "location_type": _classify_paragraph(p_elem, root_kind),
                        "before": before[:180],
                        "after": after[:180],
                    }
                )

    out_buf = io.BytesIO()
    doc.save(out_buf)
    return out_buf.getvalue(), snippets
