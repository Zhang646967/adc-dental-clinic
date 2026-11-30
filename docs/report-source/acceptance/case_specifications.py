"""Read the report's numbered use cases and separately indexed shared validation."""

import json
import re


GROUPS = (
    ("A", "基础业务"),
    ("B", "资料维护、排班协调与站内消息"),
    ("C", "患者服务、诊疗、药事及经营业务"),
    ("D", "公共校验规则／共享子功能"),
)
USE_CASE_FIELDS = (
    "执行者与触发", "前置条件", "基本路径", "替代与异常路径",
    "成功结果与数据效果", "最低保证与权限边界",
)
SHARED_FIELDS = ("调用关系", "适用输入与前置条件", "检验行为", "结果与最低保证")
LAST_USE_CASE = 177
SHARED_CASE = "SF-01"
USE_CASE_IDS = tuple(f"SU-{number:02d}" for number in range(1, LAST_USE_CASE + 1) if number != 20)
CASE_HEADING = re.compile(r"^#### ((?:SU-\d{2,3}|SF-01))[ \u3000]+([^\n]+)$", re.M)
APPENDIX_HEADING = re.compile(r"^## 附录 ([A-D])　([^\n]+)$", re.M)
CAPTION = re.compile(r"^表([A-D])-(\d+) ((?:SU-\d{2,3}|SF-01))　(.+)规约$", re.M)


def _group(identifier):
    if identifier == SHARED_CASE:
        return "D"
    number = int(identifier.partition("-")[2])
    if number <= 25:
        return "A"
    if number <= 38:
        return "B"
    return "C"


def _case_rows(case, identifier):
    lines = [line for line in case.splitlines() if line.startswith("|")]
    if lines[:2] != ["| 规约栏目 | 办理内容 |", "| --- | --- |"]:
        raise ValueError(f"{identifier} does not use the standard specification table")
    rows = []
    for line in lines[2:]:
        name, separator, content = line.removeprefix("|").removesuffix("|").partition("|")
        if not separator or not content.strip():
            raise ValueError(f"{identifier} has an incomplete field")
        rows.append([name.strip(), content.strip()])

    expected = SHARED_FIELDS if identifier == SHARED_CASE else USE_CASE_FIELDS
    if tuple(name for name, _ in rows) != expected:
        raise ValueError(f"{identifier} has missing, duplicate, or out-of-order fields")
    return rows


def read_cases(source, index):
    entries = json.loads(index.read_text())
    body = source.read_text()
    appendices = list(APPENDIX_HEADING.finditer(body))
    if tuple(heading.groups() for heading in appendices) != GROUPS:
        raise ValueError("Report specification appendix headings are incomplete or out of order")
    matches = list(CASE_HEADING.finditer(body))
    ids = tuple(match[1] for match in matches)
    if ids != USE_CASE_IDS + (SHARED_CASE,):
        raise ValueError("Use-case sequence must preserve the retired number and end with the shared item")
    if entries != [{"id": match[1], "title": match[2]} for match in matches]:
        raise ValueError("Use-case index and report differ in number, order, or title")

    specifications = []
    caption_keys = set()
    for position, match in enumerate(matches):
        identifier, title = match.groups()
        end = matches[position + 1].start() if position + 1 < len(matches) else len(body)
        case = body[match.end():end]
        group = _group(identifier)
        headings = [heading for heading in appendices if heading.start() < match.start()]
        if not headings or headings[-1][1] != group:
            raise ValueError(f"{identifier} occurs outside its required appendix")

        captions = CAPTION.findall(case)
        if len(captions) != 1 or captions[0][0] != group or captions[0][2:] != (identifier, title):
            raise ValueError(f"{identifier} lacks a matching table caption")
        number = captions[0][1]
        if (group, number) in caption_keys:
            raise ValueError(f"{identifier} duplicates table {group}-{number}")
        caption_keys.add((group, number))
        specifications.append({
            "id": identifier, "group": group, "number": number, "title": title,
            "rows": _case_rows(case, identifier),
        })
    return specifications


def formatted_rows(entries):
    steps = re.compile(r"(?:\s+|(?<=[。；]))(?=\d{1,2}(?:）|\.\s))")
    return [["规约栏目", "办理内容"]] + [
        [
            name,
            "\n".join(steps.split(value.replace(" / ", " "))) if name == "基本路径"
            else value.replace(" / ", "\n") if name == "替代与异常路径"
            else value,
        ]
        for name, value in entries
    ]


def specification_tables(specification, make_table, width, available_height):
    from reportlab.platypus import Table

    table = make_table(formatted_rows(specification["rows"]), width, 1)
    if not isinstance(table, Table):
        raise TypeError("Expected a structured case table")
    fragments = []
    while True:
        _, height = table.wrap(width, available_height)
        if height <= available_height:
            fragments.append(table)
            return fragments
        pieces = table.split(width, available_height)
        if len(pieces) != 2:
            raise ValueError(f"Cannot split {specification['id']} at row boundary")
        fragments.append(pieces[0])
        table = pieces[1]
