from __future__ import annotations

import io
import zipfile
from docx import Document
from docx.shared import RGBColor
from lxml import etree

from app.engine.docx_inspector import inspect_docx_bytes, render_docx_bytes
from app.engine.filename_guard import validate_and_resolve_rows
from app.engine.mapper import suggest_mappings
from app.engine.renderer import build_delivery_zip
from app.engine.samples import get_demo_pack_files
from app.engine.table_reader import read_table_bytes


def _make_complex_docx() -> bytes:
    doc = Document()

    hdr = doc.sections[0].header
    hp = hdr.paragraphs[0]
    hp.add_run("编号：{{合")
    hp.add_run("同号}}")

    p = doc.add_paragraph()
    p.add_run("甲方聘请 ")
    r1 = p.add_run("{{")
    r1.bold = True
    r1.font.color.rgb = RGBColor(0xB9, 0x1C, 0x1C)
    r2 = p.add_run("姓")
    r2.bold = True
    r2.font.color.rgb = RGBColor(0xB9, 0x1C, 0x1C)
    r3 = p.add_run("名}}")
    r3.bold = True
    r3.font.color.rgb = RGBColor(0xB9, 0x1C, 0x1C)
    p.add_run("，入职部门：{{部门}}{{岗位}}。")

    # Outer table with nested table
    outer_tbl = doc.add_table(rows=1, cols=2)
    outer_tbl.cell(0, 0).text = "身份证：{{身份证号}}"
    inner_tbl = outer_tbl.cell(0, 1).add_table(rows=1, cols=1)
    inner_tbl.cell(0, 0).text = "嵌套月薪：{{月薪}}"

    # Add a textbox inside a paragraph drawing/pict to confirm textbox traversal
    p_box = doc.add_paragraph()
    txbx_xml = """
    <w:r xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"
         xmlns:v="urn:schemas-microsoft-com:vml">
      <w:pict>
        <v:shape>
          <v:textbox>
            <w:txbxContent>
              <w:p>
                <w:r><w:t>文本框城市：{{城市}}</w:t></w:r>
              </w:p>
            </w:txbxContent>
          </v:textbox>
        </v:shape>
      </w:pict>
    </w:r>
    """
    p_box._p.append(etree.fromstring(txbx_xml))

    ftr = doc.sections[0].footer
    ftr.paragraphs[0].add_run("页脚电话：{{手机}}")

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def test_split_run_preservation_nested_tables_and_textbox() -> None:
    tpl_bytes = _make_complex_docx()
    info = inspect_docx_bytes(tpl_bytes, "complex.docx")

    assert set(info["placeholders"]) == {
        "合同号",
        "姓名",
        "部门",
        "岗位",
        "身份证号",
        "月薪",
        "城市",
        "手机",
    }
    assert info["split_runs_repaired"] >= 2
    assert "header" in info["locations_summary"]
    assert "footer" in info["locations_summary"]
    assert "nested_table_cell" in info["locations_summary"]
    assert "textbox" in info["locations_summary"]

    out_bytes, snippets = render_docx_bytes(
        tpl_bytes,
        {
            "合同号": "HT-009",
            "姓名": "林晓晴",
            "部门": "研发部",
            "岗位": "架构师",
            "身份证号": "31010120000101123X",
            "月薪": "30000",
            "城市": "上海",
            "手机": "13800138000",
        },
    )
    assert len(snippets) >= 5

    rendered_doc = Document(io.BytesIO(out_bytes))
    assert "编号：HT-009" in rendered_doc.sections[0].header.paragraphs[0].text
    assert "页脚电话：13800138000" in rendered_doc.sections[0].footer.paragraphs[0].text

    body_p = rendered_doc.paragraphs[0]
    assert body_p.text == "甲方聘请 林晓晴，入职部门：研发部架构师。"
    # Confirm bold & color run formatting on replaced name was preserved
    styled_runs = [r for r in body_p.runs if "林晓晴" in r.text]
    assert len(styled_runs) == 1
    assert styled_runs[0].bold is True
    assert styled_runs[0].font.color.rgb == RGBColor(0xB9, 0x1C, 0x1C)

    # Confirm nested table and textbox values were replaced cleanly
    all_xml_text = etree.tostring(rendered_doc.element.body, encoding="unicode")
    assert "31010120000101123X" in all_xml_text
    assert "嵌套月薪：30000" in all_xml_text
    assert "文本框城市：上海" in all_xml_text
    assert "{{" not in all_xml_text


def test_filename_guard_collisions_sanitization_and_conservation() -> None:
    records = [
        {"姓名": "张伟", "部门": "技术/一组", "身份证": "110101200001011111"},
        {"姓名": "张伟", "部门": "技术/一组", "身份证": "110101200001012222"},
        {"姓名": "CON", "部门": "法务部", "身份证": "110101200001013333"},
        {"姓名": "缺证人", "部门": "市场部", "身份证": ""},
    ]
    mappings = [
        {"placeholder": "姓名", "source_column": "姓名", "required": True},
        {"placeholder": "部门", "source_column": "部门", "required": True},
        {"placeholder": "身份证", "source_column": "身份证", "required": True},
    ]

    auto_rows = validate_and_resolve_rows(
        records=records,
        mappings=mappings,
        filename_pattern="{部门}_{姓名}",
        collision_policy="auto_suffix",
    )
    assert auto_rows[0]["resolved_filename"] == "技术_一组_张伟.docx"
    assert auto_rows[0]["sanitized_chars"] is True
    assert auto_rows[1]["resolved_filename"] == "技术_一组_张伟_2.docx"
    assert auto_rows[1]["collision_adjusted"] is True
    assert auto_rows[2]["status"] == "ok"
    assert auto_rows[3]["status"] == "blocked"

    block_rows = validate_and_resolve_rows(
        records=records,
        mappings=mappings,
        filename_pattern="{姓名}",
        collision_policy="block",
    )
    assert block_rows[1]["status"] == "blocked"
    assert block_rows[2]["resolved_filename"] == "doc_CON.docx"


def test_demo_packs_end_to_end_zip_and_gbk_csv() -> None:
    for pack_id, expected_total, expected_deliverable, expected_blocked in [
        ("campus_offers", 6, 5, 1),
        ("franchise_auth", 4, 3, 1),
    ]:
        tpl_name, tpl_bytes, tbl_name, tbl_bytes, pattern = get_demo_pack_files(pack_id)
        tpl_info = inspect_docx_bytes(tpl_bytes, tpl_name)
        tbl_info = read_table_bytes(tbl_bytes, tbl_name)
        mappings = suggest_mappings(tpl_info["placeholders"], tbl_info["columns"])

        zip_bytes = build_delivery_zip(
            batch_id=f"test_{pack_id}",
            order_no="SP_TEST_001",
            template_bytes=tpl_bytes,
            template_info=tpl_info,
            table_info=tbl_info,
            mappings=mappings,
            filename_pattern=pattern,
            collision_policy="auto_suffix",
        )
        with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
            names = zf.namelist()
            docx_files = [n for n in names if n.startswith("docs/") and n.endswith(".docx")]
            assert len(docx_files) == expected_deliverable
            assert len(set(n.lower() for n in docx_files)) == expected_deliverable
            assert "01_批量出件守恒与命名清单.xlsx" in names
            assert "02_异常与拦截隔离表.xlsx" in names
            assert "03_模板映射与命名配方.json" in names
            assert "04_批量出件验收报告.md" in names
            report = zf.read("04_批量出件验收报告.md").decode("utf-8")
            assert f"`{expected_total} == {expected_deliverable} + {expected_blocked}`" in report
