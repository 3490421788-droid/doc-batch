from __future__ import annotations

import csv
import io
from typing import Any

from docx import Document
from docx.shared import Pt, RGBColor
import openpyxl


def _build_offer_template_docx() -> bytes:
    doc = Document()

    # Header with split-run placeholder
    hdr = doc.sections[0].header
    hp = hdr.paragraphs[0]
    hp.add_run("文档编号：HR-OFFER-{{")
    r_split = hp.add_run("通知书编号")
    r_split.bold = True
    hp.add_run("}}  |  保密文件")

    title = doc.add_heading("2026 届校园招聘录用通知书", level=1)
    title.runs[0].font.color.rgb = RGBColor(0x1E, 0x3A, 0x8A)

    # Paragraph with deliberately split XML runs and styling
    p1 = doc.add_paragraph()
    p1.add_run("尊敬的 ")
    r1 = p1.add_run("{{")
    r1.bold = True
    r1.font.color.rgb = RGBColor(0x0F, 0x76, 0x6E)
    r2 = p1.add_run("候选人")
    r2.bold = True
    r2.font.color.rgb = RGBColor(0x0F, 0x76, 0x6E)
    r3 = p1.add_run("}}")
    r3.bold = True
    r3.font.color.rgb = RGBColor(0x0F, 0x76, 0x6E)
    p1.add_run(" 同学：")

    p2 = doc.add_paragraph()
    p2.add_run("经公司综合评估，现正式录用您加入 ")
    r_dept = p2.add_run("{{所属部门}}")
    r_dept.bold = True
    p2.add_run("，担任 ")
    r_role = p2.add_run("{{录用岗位}}")
    r_role.underline = True
    p2.add_run(" 一职。")

    # Table with placeholders & split run inside table cell
    table = doc.add_table(rows=4, cols=2)
    table.style = "Table Grid"
    cells = [
        ("身份证号码（核验用）", "{{身份证号}}"),
        ("预计报到日期", "{{报到日期}}"),
        ("税前月薪标准", "人民币 {{税前月薪}} 元/月"),
        ("工作地点", "{{工作地点}}"),
    ]
    for idx, (label, val) in enumerate(cells):
        table.cell(idx, 0).text = label
        if idx == 0:
            p_cell = table.cell(idx, 1).paragraphs[0]
            p_cell.add_run("{{")
            c_mid = p_cell.add_run("身份证")
            c_mid.bold = True
            p_cell.add_run("号}}")
        else:
            table.cell(idx, 1).text = val

    ftr = doc.sections[0].footer
    fp = ftr.paragraphs[0]
    fp.add_run("人力资源部签发  |  候选人联系电话：{{联系电话}}")

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _build_offer_roster_xlsx() -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "校招录用名单"
    # Leading banner row to demonstrate smart header-row penetration
    ws.append(["2026 秋招第二批录用待发证花名册（HR 导出表 · 含重名与缺项演示）"])
    ws.append(
        [
            "工号/通知书号",
            "姓名",
            "部门",
            "岗位名称",
            "身份证号",
            "手机号",
            "入职日期",
            "月薪",
            "办公城市",
        ]
    )
    rows = [
        ["OFF-2026-001", "林晓晴", "产品研发中心", "后端开发工程师", "31010120020314122X", "13800138101", "2026-07-01", "24000", "上海"],
        ["OFF-2026-002", "张伟", "AI 商业化部", "算法工程师", "110105200111083319", "13912345602", "2026-07-01", "28000", "北京"],
        ["OFF-2026-003", "张伟", "AI 商业化部", "算法工程师（增长组）", "330106200205194412", "13700010003", "2026-07-08", "26500", "杭州"],
        ["OFF-2026-004", "陈思远", "设计/体验组", "交互设计师", "440305200209121134", "13688889904", "2026-07-15", "22000", "深圳"],
        ["OFF-2026-005", "周子涵", "产品研发中心", "数据安全专员", "", "13522223305", "2026-07-01", "21000", "上海"],
        ["OFF-2026-006", "王雨桐", "运营增长部", "商业化运营", "320102200208225528", "13866667706", "2026-07-08", "19500", "南京"],
    ]
    for r in rows:
        ws.append(r)
        for col_idx in (1, 5, 6):
            ws.cell(row=ws.max_row, column=col_idx).number_format = "@"

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _build_franchise_template_docx() -> bytes:
    doc = Document()
    hdr = doc.sections[0].header
    hdr.paragraphs[0].add_run("授权书编号：{{授权编号}}")

    h = doc.add_heading("品牌门店特许经营授权确认函", level=1)
    h.runs[0].font.size = Pt(18)

    p = doc.add_paragraph()
    p.add_run("兹授权 ")
    r1 = p.add_run("{{门店")
    r1.bold = True
    r2 = p.add_run("名称}}")
    r2.bold = True
    p.add_run("（法定代表人/负责人：{{负责人}}，所在城市：{{所在城市}}）作为品牌合作门店。")

    p2 = doc.add_paragraph()
    p2.add_run("授权有效期：{{生效日期}} 至 {{到期日期}}。门店联系电话：{{联系电话}}。")

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _build_franchise_roster_gbk_csv() -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["授权编号", "门店名称", "法人", "城市", "生效日期", "到期日期", "联系电话"])
    writer.writerow(["FR-SH-01", "静安寺旗舰店", "赵明哲", "上海", "2026-01-01", "2027-12-31", "13900112201"])
    writer.writerow(["FR-BJ-02", "朝阳/三里屯概念店", "孙丽华", "北京", "2026-02-01", "2028-01-31", "13900112202"])
    writer.writerow(["FR-HZ-03", "西湖银泰店", "赵明哲", "杭州", "2026-03-01", "2028-02-28", "13900112203"])
    writer.writerow(["FR-CD-04", "春熙路快闪店", "", "成都", "2026-04-01", "2027-03-31", "13900112204"])
    return buf.getvalue().encode("gbk")


DEMO_PACKS: dict[str, dict[str, Any]] = {
    "campus_offers": {
        "title": "2026 校招录用通知书批量发件包（6 份 · 含跨 Run 断字/重名/斜杠/缺身份证）",
        "template_filename": "2026校招录用通知书_模板.docx",
        "table_filename": "校招录用花名册_第二批.xlsx",
        "filename_pattern": "{部门}_{姓名}_录用通知书",
        "build_template": _build_offer_template_docx,
        "build_table": _build_offer_roster_xlsx,
    },
    "franchise_auth": {
        "title": "连锁门店授权书批量出件包（GBK CSV + 页眉编号 + 门店名含斜杠 / 拦截缺法人）",
        "template_filename": "门店特许授权书_模板.docx",
        "table_filename": "全国门店授权清单_GBK编码.csv",
        "filename_pattern": "{授权编号}_{门店名称}_授权书",
        "build_template": _build_franchise_template_docx,
        "build_table": _build_franchise_roster_gbk_csv,
    },
}


def get_demo_pack_files(pack_id: str) -> tuple[str, bytes, str, bytes, str]:
    if pack_id not in DEMO_PACKS:
        raise KeyError(f"未找到演示数据包: {pack_id}")
    pack = DEMO_PACKS[pack_id]
    return (
        pack["template_filename"],
        pack["build_template"](),
        pack["table_filename"],
        pack["build_table"](),
        pack["filename_pattern"],
    )
