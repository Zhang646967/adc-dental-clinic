"""Rebuild the Chinese acceptance report, retaining vector drawings and text."""
import argparse
import json
import re
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree
from xml.sax.saxutils import escape

from PIL import Image
from pypdf import PdfReader, PdfWriter, Transformation
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont, TTFError
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph, Table, TableStyle

from case_specifications import GROUPS, read_cases, specification_tables
from model_assets import load_assets

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
TARGET = REPO / "课程报告/课程报告_张加良_8210241102.pdf"
FONTS = Path("/System/Library/Fonts/Supplemental/Songti.ttc")
OPEN_FONT = REPO / "clinical/fonts/NotoSansSC-Regular.ttf"
IDENTIFIER = re.compile(r"[a-z][a-z0-9]*(?:_[a-z0-9]+)*[、，]?")
INTERVAL = re.compile(r"(\d{2}:\d{2})\s*[–—～〜-]\s*(?=\d{2}:\d{2})")
TITLE = "ADC 牙科连锁运营管理系统分析与设计"
W, H = A4
LEFT, RIGHT, TOP, BOTTOM = 79, 61, H - 83, 68
SPAN = W - LEFT - RIGHT
INK = colors.HexColor("#171717")
ROMAN = ("I", "II", "III", "IV", "V", "VI", "VII", "VIII")
ENGINEERING_INDEX = "附录 E　工程版本与实测索引"


def text_style(name, size, leading, *, bold=False, center=False, indent=0):
    return ParagraphStyle(
        name, fontName="SongBold" if bold else "Song", fontSize=size,
        leading=leading, textColor=INK, firstLineIndent=indent,
        alignment=TA_CENTER if center else 0, wordWrap="CJK",
        splitLongWords=1, spaceBefore=0, spaceAfter=0,
    )


def para(text, style):
    text = INTERVAL.sub(r"\1—", text)
    link = re.fullmatch(r"\[([^\]]+)\]\((https://[^\s<>\"]+)\)", text)
    if link:
        label, url = link.groups()
        return Paragraph(f'<link href="{escape(url)}" color="#244958"><u>{escape(label)}</u></link>', style)
    source = re.fullmatch(r'(\[\d+\].*?)\s*(https://[^\s<>"]+)', text)
    if source:
        citation, url = source.groups()
        return Paragraph(f'{escape(citation)}<br/><link href="{escape(url)}" color="#244958">'
                         f'<u>{escape(url)}</u></link>', style)
    return Paragraph(escape(text).replace("\n", "<br/>"), style)


def identifier_cell(value, style, width):
    """Pack tokens without breaking identifiers except immediately after an underscore."""
    def measure(word):
        return pdfmetrics.stringWidth(word, style.fontName, style.fontSize)

    words = []
    cursor = 0
    for token in IDENTIFIER.finditer(value):
        words.extend(value[cursor:token.start()])
        identifier = token.group()
        words.extend([identifier] if measure(identifier) <= width else
                     re.findall(r"[^_]+_?", identifier))
        cursor = token.end()
    words.extend(value[cursor:])
    lines, line = [], ""
    for word in words:
        if line and measure(line + word) > width:
            lines.append(line.rstrip())
            line = ""
        line += word if line else word.lstrip()
    lines.append(line)
    token_style = style.clone("identifiers", wordWrap="LTR", splitLongWords=0)
    return Paragraph("<br/>".join(escape(part).replace("_", "_<wbr/>") for part in lines), token_style)


def table(rows, width, factor):
    columns = len(rows[0])
    ratios = {2: (.23, .77), 3: (.23, .355, .415), 4: (.25, .25, .25, .25),
              5: (.16, .24, .24, .27, .09)}[columns]
    if columns == 3 and rows[0][-1] == "结论":
        ratios = (.33, .57, .10)
    identifiers = columns == 2 and rows[0][0] == "外键或约束"
    widths = [width * value for value in ratios]
    if identifiers:
        tokens = (token for row in rows[1:] for token in IDENTIFIER.findall(row[0]))
        largest = max(pdfmetrics.stringWidth(token, "Song", 10.5 * factor) for token in tokens)
        widths[0] = min(width * .42, max(widths[0], largest + 16))
        widths[1] = width - widths[0]
    grid = []
    for i, row in enumerate(rows):
        if len(row) != columns:
            raise ValueError(f"Table row has {len(row)} columns, expected {columns}")
        style = text_style("table", 10.5 * factor, 15.6 * factor, bold=i == 0)
        cells = [para(cell, style) for cell in row]
        if identifiers and i > 0:
            cells[0] = identifier_cell(row[0], style, widths[0] - 10)
        grid.append(cells)
    t = Table(grid, colWidths=widths, hAlign="LEFT", repeatRows=1)
    t.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEABOVE", (0, 0), (-1, 0), 1, INK),
        ("LINEBELOW", (0, 0), (-1, 0), .55, INK),
        ("LINEBELOW", (0, -1), (-1, -1), 1, INK),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 5 * factor),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5 * factor),
    ]))
    return t


def report_pages():
    text = (HERE / "正文.md").read_text()
    evidence = json.loads((HERE / "验收记录.json").read_text())
    text = text.replace("@device", re.sub(r"先前版本 [0-9a-f]{7,40}", "历史手机验收（见附录 E-01）", evidence["iphone"]))
    rows = evidence["appointment_readability"]["confirm_page_sizes"]
    size_table = ["| 屏宽（逻辑像素） | 标准字号 16 | 较大字号 19 | 大字号 26 |"]
    for width in [375, 390, 430]:
        cells = []
        for setting in [16, 19, 26]:
            row = next(item for item in rows if (item["width"], item["setting"]) == (width, setting))
            cells.append(f'{row["title_px"]} / {row["time_px"]}')
        size_table.append("| " + " | ".join([str(width), *cells]) + " |")
    text = text.replace("@appointment_metrics", "\n".join(size_table))
    business, requirements = (HERE / "business_additions.md").read_text().split("## 3.8", 1)
    text = text.replace("# 第三章", business.strip().removesuffix("---").rstrip() + "\n\n---\n\n# 第三章", 1)
    text = text.replace("# 第四章", "## 3.8" + requirements.strip("\n") + "\n\n---\n\n"
                        + (HERE / "nonfunctional_requirements.md").read_text().strip()
                        + "\n\n---\n\n# 第四章", 1)
    marker = "## 4.6　检查报告、发布事件与复诊指示"
    text = text.replace(marker, (HERE / "architecture_additions.md").read_text().strip()
                        + "\n\n---\n\n" + marker, 1)
    design = [(HERE / file).read_text().strip() for file in
              ("clinical_additions.md", "er_additions.md", "analysis_responsibilities.md")]
    design.append(design_details())
    text = text.replace("# 第五章", "\n\n---\n\n".join(design) + "\n\n---\n\n# 第五章", 1)
    verification, references = (HERE / "verification_additions.md").read_text().split("## 参考文献", 1)
    text += "\n\n---\n\n" + verification.strip()
    text += "\n\n---\n\n" + (HERE / "chapter6_summary.md").read_text().strip()
    text += "\n\n---\n\n## 6.4　参考文献" + references
    return split_pages(number_additions(text))


def split_pages(text):
    return [[line.strip() for line in part.splitlines() if line.strip()]
            for part in re.split(r"^---\s*$", text.strip(), flags=re.M)]


def number_additions(text):
    """Assign captions by report order, independently of the vector sheet order."""
    chapter = 0
    counts = {"section": 0, "figure": 0, "table": 0}
    numbered = []
    for line in text.splitlines():
        if line.startswith("# 第"):
            chapter += 1
            counts = dict.fromkeys(counts, 0)
        if line.startswith("## 4."):
            counts["section"] += 1
            line = re.sub(r"^## 4\.(?:\d+|X)", f"## 4.{counts['section']}", line)
        for marker, kind in ((r"^@(?:model|screen) .+?\| 图 ", "figure"), (r"^### 表 ", "table")):
            if match := re.match(f"({marker})(\\d+)-(?:\\d+|X)(?=　)", line):
                if int(match[2]) != chapter:
                    raise ValueError(f"Caption outside chapter {chapter}: {line}")
                counts[kind] += 1
                line = f"{match[1]}{chapter}-{counts[kind]}" + line[match.end():]
        numbered.append(line)
    return "\n".join(numbered)


def diagram_pages():
    doc = ElementTree.parse(HERE / "门诊模型.drawio")
    return {node.attrib["id"]: i for i, node in enumerate(doc.findall("diagram"))}


def figures(pages, *, include_screens=False):
    for page, lines in enumerate(pages, 1):
        for kind, label in runs(lines):
            if kind == "model" or (kind == "screen" and include_screens):
                identifier, caption = label
                yield identifier, caption, page


def design_details():
    return """## 4.X　身份关系与专业授权范围

患者档案、本人绑定、预约代办及医疗代理分别留存依据。权限判断同时核对操作者、选定就诊人、当前门店、业务目的及授权有效期。代办可在授权范围内预约，报告正文仍限本人及相应临床岗位。跨店转诊仅在确定接收人并接受限范围授权后提供指定资料版本，记录查阅人和版本。

## 4.X　公开资料版本与患者选诊

门店发布范围决定公开可查的服务、医师介绍和收费说明。任职与专业资格分别核验。新预约在提交时核对发布版本及资源，保留原邀约或改期的约定。定位经用户发起，拒绝后仍可按城市查找。公开介绍与对当前接诊的医疗判断分别呈现。

## 4.X　医保政策测算与资金事实

院内按待遇及政策版本保留测算依据、分担明细和复核记录。无法匹配的目录或资格须先核实。患者预收、账单抵扣、撤销分配与实际退款各自确认，原资金来源始终可追溯。第三方医保受理与实际银行到账共用业务编号核对，但各以渠道凭据为依据。"""


def runs(lines):
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                rows.append([c.strip() for c in lines[i].strip("|").split("|")])
                i += 1
            yield "table", rows
            continue
        if line.startswith("@"):
            key, label = line.split("|", 1)
            kind, name = key.split()
            yield kind[1:], (name, label.strip())
        elif line.startswith("### 表 "):
            yield "caption", line[4:]
        elif line.startswith("#"):
            depth = len(line) - len(line.lstrip("#"))
            yield f"h{depth}", line[depth:].strip()
        else:
            yield "p", line
        i += 1


def section_level(kind, value):
    if kind == "h1":
        return 0
    if kind == "h2" or (kind == "h3" and re.match(r"^\d+\.\d+", value)):
        return 1
    return None


def page_content(c, blocks, chapter_page, model_assets, overlays, factor, draw, *, section_page=None):
    y = TOP
    for index, (kind, val) in enumerate(blocks):
        level = section_level(kind, val)
        if draw and section_page is not None and level is not None:
            mark(c, f"section{section_page}-{index}", val, level=level, top=y + 8)
        if kind in ("model", "screen"):
            name, title = val
            if kind == "screen":
                asset = HERE / "screens" / (name + ".png")
                with Image.open(asset) as im:
                    raw_w, raw_h = im.size
                max_height = 320 * factor
            else:
                box = model_assets[name].cropbox
                raw_w, raw_h = float(box.width), float(box.height)
                max_height = (315 if name in ("1", "2", "3", "4", "6", "7", "9")
                              else 365 if name.startswith("e-") else 435) * factor
            scale = min((SPAN - 8) / raw_w, max_height / raw_h)
            w, h = raw_w * scale, raw_h * scale
            x = LEFT + (SPAN - w) / 2
            y -= h + 5
            if draw and kind == "screen":
                c.drawImage(str(asset), x, y, width=w, height=h)
                if name.startswith("site-exam-"):
                    c.saveState()
                    c.setLineWidth(.5)
                    c.setStrokeColor(colors.HexColor("#a4a4a4"))
                    c.rect(x, y, w, h)
                    c.restoreState()
            if draw and kind == "model":
                overlays.append((chapter_page, name, x, y, scale))
            y -= 7
            item = para(title, text_style("fig", 10.4, 15, center=True))
            after = 14 * factor
        elif kind == "table":
            item, after = table(val, SPAN, factor), 12 * factor
        else:
            settings = {
                "h1": (19, 28, True, True, 0, 18), "h2": (14.5, 22, True, False, 0, 9),
                "h3": (12.2, 19, True, False, 0, 5), "caption": (10.7, 16, False, True, 0, 4),
                "p": (12, 21.5, False, False, 24, 8),
            }
            size, leading, bold, center, indent, after = settings[kind]
            if kind == "p" and val.startswith("["):
                indent, size, leading = 0, 10.6, 18
            item = para(val, text_style(kind, size * factor, leading * factor,
                                        bold=bold, center=center, indent=indent * factor))
            after *= factor
        _, height = item.wrap(SPAN, H)
        y -= height
        if draw:
            item.drawOn(c, LEFT, y)
        y -= after
    return y


def header_footer(c, label, page):
    c.setFont("Song", 9)
    c.setFillColor(INK)
    c.drawString(LEFT, H - 44, "中南大学　系统分析与设计")
    c.drawRightString(W - RIGHT, H - 44, label)
    c.setStrokeColor(INK)
    c.setLineWidth(.65)
    c.line(LEFT, H - 50, W - RIGHT, H - 50)
    c.setFont("Song", 10)
    c.drawCentredString(W / 2, 37, page)


def mark(c, key, title, level=0, top=None):
    if top is None:
        c.bookmarkPage(key)
    else:
        c.bookmarkPage(key, fit="FitH", top=top)
    c.addOutlineEntry(title, key, level=level)


def contents_line(c, label, number, x, y, font, size):
    c.setFont(font, size)
    end = W - RIGHT
    label_end = x + pdfmetrics.stringWidth(label, font, size)
    number_start = end - pdfmetrics.stringWidth(str(number), font, size)
    if label_end >= number_start - 10:
        raise ValueError(f"Contents entry is too wide: {label}")
    c.drawString(x, y, label)
    c.drawRightString(end, y, str(number))
    step = pdfmetrics.stringWidth("· ", "Song", 8)
    c.setFont("Song", 8)
    c.drawString(label_end + 6, y, "· " * max(0, int((number_start - label_end - 12) / step)))


def front(c, pages, group_starts, engineering_page, case_count):
    mark(c, "cover", "封面")
    for y, txt, size, font in [
        (710, "中 南 大 学", 29, "SongBold"), (681, "CENTRAL SOUTH UNIVERSITY", 12, "Times-Roman"),
        (591, "系统分析与设计", 22, "Song"), (544, "课 程 项 目 报 告", 28, "SongBold"),
        (445, "ADC 牙科连锁运营管理系统", 22, "SongBold"), (410, "分析与设计", 22, "SongBold"),
    ]:
        c.setFont(font, size)
        c.drawCentredString(W / 2, y, txt)
    for n, (label, name) in enumerate([
        ("学　　院", "商学院"), ("专业班级", "信管 T2401"), ("姓　　名", "张加良"),
        ("学　　号", "8210241102"), ("指导教师", "毕文杰 教授"),
    ]):
        y = 308 - n * 30
        c.setFont("Song", 13)
        c.drawString(168, y, label)
        c.drawString(269, y, name)
    c.setFont("Song", 13)
    c.drawCentredString(W / 2, 105, "二〇二六年十一月")
    c.showPage()
    mark(c, "abstract", "摘要")
    header_footer(c, "摘　要", "I")
    intro = [
        ("h1", TITLE), ("h2", "摘　要"),
        ("p", "在连锁口腔门诊中，一次改期会同时影响患者的到店计划、前台的身份核对和医师的接诊安排。若仅保留新时间、用姓名识别人，或者把正在修订的病历作为当前确认版，三个岗位将看到互不一致的事实。"),
        ("p", "本报告以患者预约、门店接待和医师检查记录为主线，结合报告发布、复诊接续与离店结算，说明门诊中的责任移交。以业务用例和业务序列表达组织对外服务，再用系统用例、分析类、协作序列和状态机解释办理过程。物理关系图以 PostgreSQL 中的外键与唯一性约束为依据。"),
        ("p", f"验收时可分别从患者、前台和医师入口核对改期前后的预约、同名患者的编号、草稿与确认版。在正式配置下，三个岗位沿同一笔就诊核对报告发布、本人提醒和复诊预约。附录收录 {case_count} 项系统用例和一项共享核验。"),
        ("h3", "关键词：口腔连锁门诊；预约改期；临床记录；资金核对；系统验收"),
    ]
    abstract_bottom = page_content(c, intro, 1, None, [], 1, True)
    c.setFont("Times-Bold", 13)
    c.drawString(LEFT, abstract_bottom - 14, "Abstract")
    english = Paragraph(
        "This report presents the analysis and design of an information system for a dental clinic chain. "
        "The system preserves the relationship between original and rescheduled appointments, supports "
        "patient identification at reception, and distinguishes clinical drafts from confirmed records. "
        "It assigns examination report review, publication, patient notification and follow-up to specific roles. "
        "Prescribing, independent prescription review, dispensing and nursing execution retain their own evidence. "
        "Advance-payment allocation and financial review can be traced to the relevant accounts and invoices. "
        "Professional clinical interfaces support examination, treatment planning and record review. "
        "Security governance separates clinic-level approvals and privileged account operations. "
        "Observed results are tied to the same encounter and reconciled with role-specific screens and physical database constraints.",
        ParagraphStyle("abstract_en", fontName="Times-Roman", fontSize=11.5, leading=17),
    )
    _, en_h = english.wrap(SPAN, H)
    en_y = abstract_bottom - 24 - en_h
    english.drawOn(c, LEFT, en_y)
    keywords = Paragraph(
        "<b>Keywords:</b> dental clinic chain, appointment rescheduling, clinical records, "
        "financial reconciliation, system acceptance",
        ParagraphStyle("keywords_en", fontName="Times-Roman", fontSize=11, leading=15),
    )
    _, key_h = keywords.wrap(SPAN, H)
    if en_y - key_h - 12 < BOTTOM:
        raise ValueError("Bilingual abstract exceeds its page")
    keywords.drawOn(c, LEFT, en_y - key_h - 12)
    c.showPage()
    mark(c, "toc", "目录")
    header_footer(c, "目　录", "II")
    c.setFont("SongBold", 20)
    c.drawCentredString(W / 2, H - 99, "目　录")
    rows = []
    for i, lines in enumerate(pages, 1):
        for index, (kind, value) in enumerate(runs(lines)):
            level = section_level(kind, value)
            if level is not None:
                rows.append((value, i, level == 0, f"section{i}-{index}"))
    for group, title in GROUPS:
        number = group_starts[group]
        rows.append((f"附录 {group}　{title}", number, True, f"part{number}"))
    rows.append((ENGINEERING_INDEX, engineering_page, True, f"part{engineering_page}"))
    entries = 31
    for index in range(0, len(rows), entries):
        if index:
            header_footer(c, "目　录", ROMAN[index // entries + 1])
            c.setFont("SongBold", 20)
            c.drawCentredString(W / 2, H - 99, "目　录（续）")
        y = H - 138
        for label, number, main, key in rows[index:index + entries]:
            x = LEFT if main else LEFT + 18
            contents_line(c, label, number, x, y, "SongBold" if main else "Song", 12.8 if main else 11)
            c.linkRect("", key, (x, y - 3, W - RIGHT, y + 14), relative=0, thickness=0)
            y -= 19.3
        c.showPage()
    roman_index = (len(rows) + entries - 1) // entries + 1
    illustrations = list(figures(pages, include_screens=True))
    for offset in range(0, len(illustrations), entries):
        if offset == 0:
            mark(c, "figures", "图目录")
        header_footer(c, "图目录", ROMAN[roman_index + offset // entries])
        c.setFont("SongBold", 20)
        c.drawCentredString(W / 2, H - 99, "图目录" if not offset else "图目录（续）")
        y = H - 138
        for _, label, number in illustrations[offset:offset + entries]:
            contents_line(c, label, number, LEFT, y, "Song", 11)
            c.linkRect("", f"part{number}", (LEFT, y - 3, W - RIGHT, y + 14), relative=0, thickness=0)
            y -= 19.3
        c.showPage()


def appendix(c, specifications, first_page, parts):
    number = first_page
    for group, title in GROUPS:
        for index, case in enumerate(item for item in specifications if item["group"] == group):
            label = f"附录 {group}　{title}"
            case_title = f"{case['id']}　{case['title']}"
            for i, fragment in enumerate(parts[case["id"]]):
                header_footer(c, label, str(number))
                if index == i == 0:
                    mark(c, f"part{number}", label)
                if i == 0:
                    mark(c, f"case-{case['id']}", case_title, level=1)
                heading = para(case_title + ("（续）" if i else ""), text_style("case", 15, 22, bold=True))
                _, h = heading.wrap(SPAN, H)
                heading.drawOn(c, LEFT, TOP - h)
                caption = f"表 {group}-{case['number']}　{case['title']}用例规约" + ("（续）" if i else "")
                c.setFont("Song", 10.5)
                c.drawCentredString(W / 2, TOP - h - 22, caption)
                _, height = fragment.wrap(SPAN, H)
                fragment.drawOn(c, LEFT, TOP - h - 33 - height)
                number += 1
                c.showPage()


def register_fonts(override=None):
    if override:
        candidates = ((override, 6, override, 1) if override.name == FONTS.name
                      else (override, 0, override, 0),)
    else:
        noto = Path("/usr/share/fonts/opentype/noto")
        candidates = (
            (FONTS, 6, FONTS, 1),
            (noto / "NotoSerifCJK-Regular.ttc", 2, noto / "NotoSerifCJK-Bold.ttc", 2),
            (noto / "NotoSansCJK-Regular.ttc", 2, noto / "NotoSansCJK-Bold.ttc", 2),
            (OPEN_FONT, 0, OPEN_FONT, 0),
        )
    for normal, index, bold, bold_index in candidates:
        if not normal.is_file() or not bold.is_file():
            continue
        try:
            body = TTFont("Song", str(normal), subfontIndex=index)
            heading = TTFont("SongBold", str(bold), subfontIndex=bold_index)
        except (OSError, TTFError):
            continue
        pdfmetrics.registerFont(body)
        pdfmetrics.registerFont(heading)
        return normal.name
    raise ValueError("No supported embeddable Chinese font was found")


def build(destination, fonts):
    print("Body font:", register_fonts(fonts))
    pages = report_pages()
    specifications = read_cases(HERE.parent / "REPORT.md", HERE / "用例目录.json")
    parts = {case["id"]: specification_tables(case, table, SPAN, TOP - BOTTOM - 81)
             for case in specifications}
    group_starts = {}
    next_page = len(pages) + 1
    for group, _ in GROUPS:
        group_starts[group] = next_page
        next_page += sum(len(parts[case["id"]]) for case in specifications if case["group"] == group)
    plots = PdfReader(HERE / "门诊模型.pdf")
    lookup = diagram_pages()
    if len(plots.pages) != len(lookup):
        raise ValueError("Vector drawing file differs from its editable source")
    model_assets = load_assets([key for key, _, _ in figures(pages)],
                               {key: plots.pages[index] for key, index in lookup.items()})
    base = BytesIO()
    c = canvas.Canvas(base, pagesize=A4, invariant=1, pageCompression=1)
    c.setAuthor("张加良")
    c.setTitle(TITLE)
    c.setSubject("门诊业务、系统设计与岗位验收")
    c.setCreator("中南大学商学院")
    front(c, pages, group_starts, next_page, len(specifications) - 1)
    front_pages = c.getPageNumber() - 1
    overlays, page_stats = [], []
    chapter = ""
    for i, lines in enumerate(pages, 1):
        blocks = list(runs(lines))
        new_chapter = lines[0].startswith("# ")
        if new_chapter:
            chapter = lines[0][2:]
        c.bookmarkPage(f"part{i}")
        header_footer(c, chapter, str(i))
        for factor in (1, .98, .96, .94, .92, .9):
            last = page_content(c, blocks, i + front_pages - 1, model_assets, [], factor, False)
            if last >= BOTTOM:
                break
        else:
            raise ValueError(f"Page {i} does not fit: {last:.1f}pt")
        page_content(c, blocks, i + front_pages - 1, model_assets, overlays, factor, True, section_page=i)
        page_stats.append((i, factor, round(last, 1)))
        c.showPage()
    appendix(c, specifications, len(pages) + 1, parts)
    for index, lines in enumerate(split_pages((HERE / "engineering_index.md").read_text())):
        number = next_page + index
        header_footer(c, ENGINEERING_INDEX, str(number))
        if index == 0:
            mark(c, f"part{number}", ENGINEERING_INDEX)
        blocks = list(runs(lines))
        if page_content(c, blocks, number, None, [], 1, False) < BOTTOM:
            raise ValueError(f"Engineering index page {number} exceeds its page")
        page_content(c, blocks, number, None, [], 1, True)
        c.showPage()
    c.save()
    base.seek(0)
    output = PdfWriter(clone_from=base)
    inventory = json.loads((HERE / "验收记录.json").read_text())
    site_record = json.loads((HERE / inventory["site_report_chain"]).read_text())
    server_record = json.loads((HERE / inventory["server_report_chain"]).read_text())
    captured = max(datetime.fromisoformat(timestamp.replace("Z", "+00:00")) for timestamp in
                   (site_record["capture_time_utc"], server_record["run_utc"],
                    inventory["appointment_readability"]["last_observation_utc"],
                    inventory["patient_navigation"]["last_observation_utc"])).astimezone(timezone.utc)
    output.add_metadata({"/CreationDate": "D:20261127000000Z", "/ModDate": captured.strftime("D:%Y%m%d%H%M%SZ")})
    for page_no, diagram_id, x, y, scale in overlays:
        drawing = model_assets[diagram_id]
        box = drawing.cropbox
        matrix = Transformation().translate(-float(box.left), -float(box.bottom)).scale(scale).translate(x, y)
        output.pages[page_no].merge_transformed_page(drawing, matrix, over=True)
    if sorted(item[1] for item in overlays) != sorted(model_assets):
        raise ValueError("Each editable model must be placed exactly once")
    with destination.open("wb") as stream:
        output.write(stream)
    print(f"{len(output.pages)} pages; {len(overlays)} vector diagrams; {len(specifications)} full specifications")
    print("Body page, scale and text bottom (pt)", page_stats)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=TARGET)
    parser.add_argument("--songti", type=Path, help="Override the embedded Chinese font path")
    options = parser.parse_args()
    build(options.output, options.songti)
