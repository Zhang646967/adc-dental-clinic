"""Rebuild the Chinese acceptance report, retaining vector drawings and text."""
import argparse
import csv
import json
import re
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image
from pypdf import PdfReader, PdfWriter, Transformation
from reportlab.lib import colors, textsplit
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont, TTFError
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph, Table, TableStyle, paragraph

from case_specifications import GROUPS, formatted_rows, read_cases, specification_tables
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
ENGINEERING_INDEX = "附录 E　工程版本与实测索引"
CAPTION_NUMBER = re.compile(r"^([图表]) (\d+|E)-(\d+)　")
APPENDIX_A_NOTE = (
    "注：原 SU-20 为历史归并退役空号，为保持全书需求编号与代码测试映射稳定而保留空号不复用；"
    "附录 A 实收 24 项（表 A-1 至表 A-24），全书实计 176 项系统用例及 1 项共享核验（SF-01）。"
)
WECHAT_SCREENS = (
    ("rb-wechat-discovery", "图 6-15　微信小程序门店发现与服务目录实景"),
    ("rb-wechat-visits", "图 6-16　微信小程序患者首页与就诊安排实景"),
    ("rb-wechat-report", "图 6-17　微信小程序已发布检查报告查阅实景"),
    ("rb-wechat-delegate", "图 6-18　微信小程序预约代办权限隔离实景"),
)


def text_style(name, size, leading, *, bold=False, center=False, indent=0):
    return ParagraphStyle(
        name, fontName="SongBold" if bold else "Song", fontSize=size,
        leading=leading, textColor=INK, firstLineIndent=indent,
        alignment=TA_CENTER if center else 0, wordWrap="CJK",
        splitLongWords=1, allowWidows=0, allowOrphans=0, spaceBefore=0, spaceAfter=0,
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


def cell_flowable(text, style):
    """Split multi-line cells into independent Paragraphs so CJK wrap never leaves phantom blank lines."""
    if "\n" not in text:
        return para(text, style)
    lines = [line for line in text.split("\n") if line.strip()]
    return [para(line, style) for line in lines]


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
        cells = [cell_flowable(cell, style) for cell in row]
        if identifiers and i > 0:
            cells[0] = identifier_cell(row[0], style, widths[0] - 10)
        grid.append(cells)
    t = Table(grid, colWidths=widths, hAlign="LEFT", repeatRows=1)
    t.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEABOVE", (0, 0), (-1, 0), 1, INK),
        ("LINEBELOW", (0, 0), (-1, 0), .55, INK),
        ("LINEBELOW", (0, -1), (-1, -1), 1, INK),
        ("LINEBELOW", (0, "splitlast"), (-1, "splitlast"), 1, INK),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 5 * factor),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5 * factor),
    ]))
    return t


def wechat_gallery():
    """Embed 4 native WeChat Mini Program views (图 6-15..图 6-18) once registered in rb-public-evidence.json."""
    evidence = json.loads((HERE / "screens/rb-public-evidence.json").read_text())
    ready = all((name + ".png") in evidence and (HERE / "screens" / (name + ".png")).is_file()
                for name, _ in WECHAT_SCREENS)
    if not ready:
        return (
            "仓库 docs/wechat-screenshots/ 已归档基于微信开发者工具（390 逻辑宽、基础库 3.18.1）实跑截取的 8 张脱敏原生画面，"
            "与 v1.2.0 的 750 项结构合约检查及 22 组 638 项行为套件用例共同构成纯仓库小程序核验链；精选 4 张跨端实景画面（门店发现、患者首页、检查报告与代办隔离）"
            "已预留本节双列嵌入结构，待最终公网与小程序实拍图统一登记至清单后自动展开并连续编入本章图序列。"
        )
    (n1, c1), (n2, c2), (n3, c3), (n4, c4) = WECHAT_SCREENS
    return (
        "\n\n---\n\n"
        "### 微信小程序 390px 原生实景画面\n\n"
        "图 6-15 与图 6-16 展示微信开发者工具（iPhone 12／13 Pro 390 逻辑宽、基础库 3.18.2）连接香港公网 v1.2.0（832cabfa）"
        "实跑截取的访客找店目录（20 家门店）与患者本人「我的就诊」首页（含已到诊主卡与 1 条未读检查报告提醒），"
        "与网页端共享同一门店、排班及就诊领域服务。\n\n"
        f"@screen_pair {n1}|{c1}||{n2}|{c2}\n\n"
        "---\n\n"
        "图 6-17 与图 6-18 对照患者本人已发布第 2 版检查报告与预约代办隔离界面：图 6-17 完整呈现 #36[O] 远中邻咬合面深龋所见、"
        "2 周复查建议及北京时间发布时刻；图 6-18 在选定「课程儿童·星沙」后呈现琥珀色受托横幅与长沙星沙门店真实待到诊预约卡，"
        "同时严格隔离临床病历、报告正文与费用清单。\n\n"
        f"@screen_pair {n3}|{c3}||{n4}|{c4}"
    )


def report_pages():
    text = "\n\n---\n\n".join((HERE / name).read_text().strip() for name in
                              ("正文.md", "rb_domain.md", "rb_design.md", "rb_delivery.md"))
    evidence = json.loads((HERE / "验收记录.json").read_text())
    rows = evidence["appointment_readability"]["confirm_page_sizes"]
    size_table = ["| 屏宽（逻辑像素） | 标准字号 16 | 较大字号 19 | 大字号 26 |"]
    for width in [375, 390, 430]:
        cells = []
        for setting in [16, 19, 26]:
            row = next(item for item in rows if (item["width"], item["setting"]) == (width, setting))
            cells.append(f'{row["title_px"]} / {row["time_px"]}')
        size_table.append("| " + " | ".join([str(width), *cells]) + " |")
    text = text.replace("@appointment_metrics", "\n".join(size_table))
    text = text.replace("@business_trace", business_trace())
    text = text.replace("@wechat_gallery", wechat_gallery())
    cases = {case["id"]: case for case in read_cases(HERE.parent / "REPORT.md", HERE / "用例目录.json")}

    def case_table(match):
        case = cases[match[1]]
        caption = f'### 表 3-X　{case["id"]} {case["title"]}用例规约'
        return caption + "\n" + markdown_table(formatted_rows(case["rows"]))

    text = re.sub(r"^@case (SU-\d+)$", case_table, text, flags=re.M)
    references = (HERE / "verification_additions.md").read_text().split("## 参考文献", 1)[1]
    text += "\n\n---\n\n# 参考文献" + references
    return split_pages(number_tables(text))


def markdown_table(rows):
    return "\n".join("| " + " | ".join(cell.replace("\n", "<br>") for cell in row) + " |"
                     for row in rows)


def business_trace():
    inventory = json.loads((HERE / "astah/models.json").read_text())
    with (HERE / "astah/业务序列与系统用例核对.tsv").open(encoding="utf-8", newline="") as source:
        records = list(csv.reader(source, delimiter="\t"))[1:]
    all_rows = []
    for key, sender, actor, name, args, target, case in records:
        origin = f'图 {inventory[key]["planned_figure"]}'
        agent = sender if sender == actor else f"{sender} → {actor}"
        value = f"{name}（{args}）" if args else name
        all_rows.append([origin, agent, value, f'图 {inventory[target]["planned_figure"]} ／ {case}'])
    tables = []
    for index in range(0, len(all_rows), 9):
        chunk = all_rows[index:index + 9]
        caption = f"### 表 2-X　业务入站消息到系统用例（第 {index + 1}—{index + len(chunk)} 条）"
        tables.append(caption + "\n" + markdown_table([
            ["来源图", "发起者／系统执行者", "入站消息与业务输入", "同名用例图／规约"], *chunk,
        ]))
    return "\n\n---\n\n".join(tables)


def split_pages(text):
    return [[line.strip() for line in part.splitlines() if line.strip()]
            for part in re.split(r"^---\s*$", text.strip(), flags=re.M)]


def number_tables(text):
    """Assign body table numbers after inserting specifications and the trace."""
    chapter = 0
    count = 0
    numbered = []
    for line in text.splitlines():
        if line.startswith("# 第"):
            chapter += 1
            count = 0
        if match := re.match(r"^### 表 (\d+)-(?:\d+|X)(?=　)", line):
            if int(match[1]) != chapter:
                raise ValueError(f"Caption outside chapter {chapter}: {line}")
            count += 1
            line = f"### 表 {chapter}-{count}" + line[match.end():]
        numbered.append(line)
    return "\n".join(numbered)


def figures(pages, *, include_screens=False):
    for page, lines in enumerate(pages, 1):
        for kind, label in runs(lines):
            if kind == "model" or (kind == "screen" and include_screens):
                identifier, caption = label
                yield identifier, caption, page
            elif kind == "screen_pair" and include_screens:
                for identifier, caption in label:
                    yield identifier, caption, page


def tables(pages):
    for number, lines in enumerate(pages, 1):
        for kind, caption in runs(lines):
            if kind == "caption":
                yield table_key(caption), caption, number


def table_key(caption):
    match = CAPTION_NUMBER.match(caption)
    return f"table-{match[2]}-{match[3]}"


def runs(lines):
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                rows.append([c.strip().replace("<br>", "\n") for c in lines[i].strip("|").split("|")])
                i += 1
            yield "table", rows
            continue
        if line.startswith("@screen_pair "):
            left_raw, right_raw = line[len("@screen_pair "):].split("||", 1)
            l_name, l_cap = left_raw.split("|", 1)
            r_name, r_cap = right_raw.split("|", 1)
            yield "screen_pair", ((l_name.strip(), l_cap.strip()), (r_name.strip(), r_cap.strip()))
        elif line.startswith("@"):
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
        if draw and section_page is not None and kind == "caption":
            c.bookmarkPage(table_key(val), fit="FitH", top=y + 8)
        if kind == "screen_pair":
            gap = 18
            col_w = (SPAN - gap) / 2
            max_h = 430 * factor
            specs = []
            for name, title in val:
                asset = HERE / "screens" / (name + ".png")
                with Image.open(asset) as im:
                    raw_w, raw_h = im.size
                scale = min((col_w - 4) / raw_w, max_h / raw_h)
                w, h = raw_w * scale, raw_h * scale
                cap = para(title, text_style("fig", 9.8, 14, center=True))
                _, ch = cap.wrap(col_w, H)
                specs.append((name, asset, w, h, cap, ch))
            img_h = max(item[3] for item in specs)
            cap_h = max(item[5] for item in specs)
            top_y = y
            img_bottom = top_y - img_h - 5
            for col, (name, asset, w, h, cap, ch) in enumerate(specs):
                col_x = LEFT + col * (col_w + gap)
                ix = col_x + (col_w - w) / 2
                iy = img_bottom + (img_h - h) / 2
                if draw and section_page is not None:
                    c.bookmarkPage(f"fig-{name}", fit="FitH", top=top_y + 8)
                if draw:
                    c.drawImage(str(asset), ix, iy, width=w, height=h)
                    c.saveState()
                    c.setLineWidth(.5)
                    c.setStrokeColor(colors.HexColor("#a4a4a4"))
                    c.rect(ix, iy, w, h)
                    c.restoreState()
                    cap.drawOn(c, col_x, img_bottom - 7 - ch)
            y = img_bottom - 7 - cap_h - 14 * factor
            continue
        if kind in ("model", "screen"):
            name, title = val
            if kind == "screen":
                asset = HERE / "screens" / (name + ".png")
                with Image.open(asset) as im:
                    raw_w, raw_h = im.size
                max_height = (400 if name == "rb-role-center" else 320) * factor
            else:
                box = model_assets[name].cropbox
                raw_w, raw_h = float(box.width), float(box.height)
                max_height = 455 * factor
            scale = min((SPAN - 8) / raw_w, max_height / raw_h)
            w, h = raw_w * scale, raw_h * scale
            x = LEFT + (SPAN - w) / 2
            if draw and section_page is not None:
                c.bookmarkPage(f"fig-{name}", fit="FitH", top=y + 8)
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
    end = W - RIGHT
    label_end = x + pdfmetrics.stringWidth(label, font, size)
    number_start = end - pdfmetrics.stringWidth(str(number), font, size)
    if label_end >= number_start - 10:
        size *= (end - x - 24) / (label_end - x)
        if size < 8.4:
            raise ValueError(f"Contents entry is too wide: {label}")
        label_end = x + pdfmetrics.stringWidth(label, font, size)
        number_start = end - pdfmetrics.stringWidth(str(number), font, size)
    c.setFont(font, size)
    c.drawString(x, y, label)
    c.drawRightString(end, y, str(number))
    step = pdfmetrics.stringWidth("· ", "Song", 8)
    c.setFont("Song", 8)
    c.drawString(label_end + 6, y, "· " * max(0, int((number_start - label_end - 12) / step)))


def roman(number):
    value = []
    for count, letter in ((10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")):
        repeats, number = divmod(number, count)
        value.append(letter * repeats)
    return "".join(value)


def contents(c, title, key, rows, roman_index):
    if key == "toc" and len(rows) <= 35:
        entries, start_y, step_y = 35, H - 132, 17.8
    else:
        entries, start_y, step_y = 32, H - 135, 18.8
    mark(c, key, title)
    for offset in range(0, len(rows), entries):
        header_footer(c, title, roman(roman_index + offset // entries))
        c.setFont("SongBold", 20)
        c.drawCentredString(W / 2, H - 99, title + ("（续）" if offset else ""))
        y = start_y
        for label, number, anchor, emphasize, indent in rows[offset:offset + entries]:
            x = LEFT + indent
            contents_line(c, label, number, x, y, "SongBold" if emphasize else "Song",
                          12.8 if emphasize else 11)
            c.linkRect("", anchor, (x, y - 3, W - RIGHT, y + 14), relative=0, thickness=0)
            y -= step_y
        c.showPage()
    return roman_index + (len(rows) + entries - 1) // entries


def front(c, pages, group_starts, case_rows, engineering_page, engineering_pages):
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
    c.drawCentredString(W / 2, 105, "二〇二六年十二月")
    c.showPage()
    mark(c, "abstract", "摘要")
    header_footer(c, "摘　要", "I")
    intro = [
        ("h1", TITLE), ("h2", "摘　要"),
        ("p", "在连锁口腔门诊中，一次改期会同时影响患者的到店计划、前台的身份核对和医师的接诊安排。若仅保留新时间、用姓名识别人，或者把正在修订的病历作为当前确认版，三个岗位将看到互不一致的事实。"),
        ("p", "报告依次给出愿景和涉众利益、组织业务、系统用例规约、领域分析、系统和数据设计与交付验证。业务建模识别外部价值和内部职责，分析模型解释对象之间的协作和状态约束。物理关系图以 PostgreSQL 目录的外键和唯一约束为依据。"),
        ("p", f"公开虚构体验覆盖十二个岗位入口。网页与微信小程序验收核对同一预约链、报告版本及授权范围。全书使用 69 张原生矢量模型图，附录收录 {len(case_rows) - 1} 项系统用例（原 SU-20 为历史归并退役空号）和一项共享核验。"),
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
    rows = []
    for i, lines in enumerate(pages, 1):
        for index, (kind, value) in enumerate(runs(lines)):
            level = section_level(kind, value)
            if level is not None:
                rows.append((value, i, f"section{i}-{index}", level == 0, 0 if level == 0 else 18))
    for group, title in GROUPS:
        number = group_starts[group]
        rows.append((f"附录 {group}　{title}", number, f"part{number}", True, 0))
    rows.append((ENGINEERING_INDEX, engineering_page, f"part{engineering_page}", True, 0))
    roman_index = contents(c, "目录", "toc", rows, 2)
    illustrations = ordered_figures(pages)
    roman_index = contents(c, "图目录", "figures", [(label, page, f"fig-{key}", False, 0)
                           for key, label, page in illustrations], roman_index)
    contents(c, "表目录", "tables", [(label, page, key, False, 0)
                                    for key, label, page in tables(pages)] + case_rows +
             [(label, engineering_page + page - 1, key, False, 0)
              for key, label, page in tables(engineering_pages)], roman_index)


def ordered_figures(pages):
    def caption_order(row):
        match = CAPTION_NUMBER.match(row[1])
        return int(match[2]), int(match[3])

    return sorted(figures(pages, include_screens=True), key=caption_order)


def appendix_a_note_item():
    return para(APPENDIX_A_NOTE, text_style("appendix-note", 9.8, 14.5))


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
                cursor_y = TOP
                if group == "A" and index == i == 0:
                    note = appendix_a_note_item()
                    _, nh = note.wrap(SPAN, H)
                    note.drawOn(c, LEFT, cursor_y - nh)
                    cursor_y -= nh + 12
                heading = para(case_title + ("（续）" if i else ""), text_style("case", 15, 22, bold=True))
                _, h = heading.wrap(SPAN, H)
                heading.drawOn(c, LEFT, cursor_y - h)
                caption = appendix_caption(case) + ("（续）" if i else "")
                caption_item = para(caption, text_style("appendix-caption", 10.5, 15, center=True))
                _, ch = caption_item.wrap(SPAN, H)
                caption_item.drawOn(c, LEFT, cursor_y - h - ch - 10)
                _, height = fragment.wrap(SPAN, H)
                bottom = cursor_y - h - ch - 18 - height
                if bottom < BOTTOM:
                    raise ValueError(f"{case['id']}: appendix table exceeds its page")
                fragment.drawOn(c, LEFT, bottom)
                number += 1
                c.showPage()


def appendix_caption(case):
    return f"表 {case['group']}-{case['number']}　{case['id']} {case['title']}规约"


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
    # ReportLab's CJK defaults omit widely used full-width Chinese punctuation.
    terminal = "".join(dict.fromkeys(textsplit.ALL_CANNOT_START + "．，；：？！》）”’"))
    textsplit.ALL_CANNOT_START = paragraph.ALL_CANNOT_START = terminal
    print("Body font:", register_fonts(fonts))
    pages = report_pages()
    specifications = read_cases(HERE.parent / "REPORT.md", HERE / "用例目录.json")
    _, note_h = appendix_a_note_item().wrap(SPAN, H)
    parts = {
        case["id"]: specification_tables(
            case, table, SPAN, TOP - BOTTOM - 81 - (note_h + 12 if case["id"] == "SU-01" else 0),
        )
        for case in specifications
    }
    group_starts = {}
    case_rows = []
    next_page = len(pages) + 1
    for group, _ in GROUPS:
        group_starts[group] = next_page
        for case in (item for item in specifications if item["group"] == group):
            case_rows.append((appendix_caption(case), next_page, f"case-{case['id']}", False, 0))
            next_page += len(parts[case["id"]])
    model_assets = load_assets([key for key, _, _ in figures(pages)], {})
    engineering_pages = split_pages((HERE / "engineering_index.md").read_text())
    base = BytesIO()
    c = canvas.Canvas(base, pagesize=A4, invariant=1, pageCompression=1)
    c.setAuthor("张加良")
    c.setTitle(TITLE)
    c.setSubject("门诊业务、系统设计与岗位验收")
    c.setCreator("中南大学商学院")
    front(c, pages, group_starts, case_rows, next_page, engineering_pages)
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
            raise ValueError(f"Page {i} does not fit: {last:.1f}pt ({lines[0]})")
        page_content(c, blocks, i + front_pages - 1, model_assets, overlays, factor, True, section_page=i)
        page_stats.append((i, factor, round(last, 1)))
        c.showPage()
    appendix(c, specifications, len(pages) + 1, parts)
    for index, lines in enumerate(engineering_pages):
        number = next_page + index
        header_footer(c, ENGINEERING_INDEX, str(number))
        if index == 0:
            mark(c, f"part{number}", ENGINEERING_INDEX)
        blocks = list(runs(lines))
        if page_content(c, blocks, number, None, [], 1, False) < BOTTOM:
            raise ValueError(f"Engineering index page {number} exceeds its page")
        page_content(c, blocks, number, None, [], 1, True, section_page=number)
        c.showPage()
    c.save()
    base.seek(0)
    output = PdfWriter(clone_from=base)
    output.add_metadata({"/CreationDate": "D:20261130000000Z", "/ModDate": "D:20261218000000Z"})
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
