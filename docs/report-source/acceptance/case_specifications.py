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
    "执行者与触发", "涉众及其利益", "前置条件", "成功保证", "最小保证",
    "主成功场景", "扩展与异常分支", "特殊需求",
)
SHARED_FIELDS = ("调用关系", "适用输入与前置条件", "检验行为", "结果与最低保证")
LAST_USE_CASE = 177
SHARED_CASE = "SF-01"
USE_CASE_IDS = tuple(f"SU-{number:02d}" for number in range(1, LAST_USE_CASE + 1) if number != 20)
CASE_HEADING = re.compile(r"^#### ((?:SU-\d{2,3}|SF-01))[ \u3000]+([^\n]+)$", re.M)
APPENDIX_HEADING = re.compile(r"^## 附录 ([A-D])　([^\n]+)$", re.M)
CAPTION = re.compile(r"^表([A-D])-(\d+) ((?:SU-\d{2,3}|SF-01))　(.+)规约$", re.M)
ACTOR_AND_TRIGGER = re.compile(r"[^\s；。][^；。\n]*；[^\s；。][^；。\n]{5,}。")
STEP = re.compile(r"([1-9]\d*)\. (\S.+)")
EXTENSION = re.compile(r"([1-9]\d*)([a-z])\. (\S.+)")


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
        name = name.strip()
        # Keep the editable source's scope label while printing the shorter guarantee term.
        if name == "最低保证与权限边界":
            name = "最小保证"
        rows.append([name, content.strip().replace("<br>", "\n")])

    expected = SHARED_FIELDS if identifier == SHARED_CASE else USE_CASE_FIELDS
    if tuple(name for name, _ in rows) != expected:
        raise ValueError(f"{identifier} has missing, duplicate, or out-of-order fields")
    if identifier != SHARED_CASE:
        validate_case_fields(identifier, dict(rows))
    return rows


def validate_case_fields(identifier, fields):
    if not ACTOR_AND_TRIGGER.fullmatch(fields["执行者与触发"]):
        raise ValueError(f"{identifier} must state an actor and a concrete trigger as 执行者；触发事件。")
    interests = fields["涉众及其利益"].splitlines()
    if len(interests) < 2 or len(set(interests)) != len(interests):
        raise ValueError(f"{identifier} must record distinct interests of at least two stakeholders")
    steps = fields["主成功场景"].splitlines()
    if len(steps) < 2:
        raise ValueError(f"{identifier} must have a numbered actor–system scenario")
    for number, text in enumerate(steps, 1):
        match = STEP.fullmatch(text)
        if not match or int(match[1]) != number:
            raise ValueError(f"{identifier} has a missing or invalid success step {number}")
    anchors = {}
    for text in fields["扩展与异常分支"].splitlines():
        match = EXTENSION.fullmatch(text)
        if not match or int(match[1]) > len(steps):
            raise ValueError(f"{identifier} has an invalid extension anchor: {text}")
        step = int(match[1])
        expected = chr(ord("a") + anchors.get(step, 0))
        if match[2] != expected:
            raise ValueError(f"{identifier} extension at step {step} expected branch {expected}")
        anchors[step] = anchors.get(step, 0) + 1
    if not anchors:
        raise ValueError(f"{identifier} must document at least one conditional result")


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
    for group, _ in GROUPS:
        numbers = [int(item["number"]) for item in specifications if item["group"] == group]
        if numbers != list(range(1, len(numbers) + 1)):
            raise ValueError(f"Appendix {group} table numbers must be consecutive 1..{len(numbers)}, got {numbers}")
    return specifications


def formatted_rows(entries):
    return [["规约栏目", "办理内容"], *entries]


def specification_tables(specification, make_table, width, available_height):
    from reportlab.lib import colors
    from reportlab.platypus import Table, TableStyle

    table = make_table(formatted_rows(specification["rows"]), width, 1)
    if not isinstance(table, Table):
        raise TypeError("Expected a structured case table")
    fragments = []
    closing_rule = TableStyle([("LINEBELOW", (0, -1), (-1, -1), 1, colors.HexColor("#171717"))])
    while True:
        _, height = table.wrap(width, available_height)
        if height <= available_height:
            table.setStyle(closing_rule)
            fragments.append(table)
            return fragments
        pieces = table.split(width, available_height)
        if len(pieces) != 2:
            raise ValueError(f"Cannot split {specification['id']} at row boundary")
        pieces[0].setStyle(closing_rule)
        fragments.append(pieces[0])
        table = pieces[1]
