"""Verify navigation, figures, specifications, evidence and layout in the finished PDF."""
import argparse
import hashlib
import json
import re
from collections import Counter
from contextlib import closing
from itertools import groupby
from pathlib import Path
from unicodedata import normalize

import pypdfium2
from PIL import Image
from pypdf import PdfReader
from pypdf.generic import NameObject

from build_report import (
    CAPTION_NUMBER,
    ENGINEERING_INDEX,
    appendix_caption,
    figures,
    ordered_figures,
    report_pages,
    runs,
    section_level,
    split_pages,
    tables,
)
from case_specifications import GROUPS, read_cases
from model_assets import native_inventory


HERE = Path(__file__).resolve().parent
TARGET = HERE.parents[2] / "课程报告/课程报告_张加良_8210241102.pdf"
CHAPTERS = (
    "第一章　愿景、涉众分析与系统范围",
    "第二章　业务建模",
    "第三章　需求建模与用例规约",
    "第四章　领域分析",
    "第五章　系统架构与数据设计",
    "第六章　系统实现与全岗位交付验证",
)
FORMAL_ROLES = {"技术管理员", "独立复核店长", "独立复核财务", "独立审核医师"}
APPLICATION = "832cabfaf48c6a808cc2b50663eceb30bfc7e2a4"
LEGACY_APPLICATION = "e309b8effcc7268ce77fc2be82dbebd4a483ffca"
DOCUMENT_BASE = "fd60494dbd44502e13d58f428b597e739af49db2"
ALLOWED_CASE_ACRONYMS = {
    "SU", "SF", "PDF", "FDI", "A4", "TOTP", "MFA", "SHA", "CA", "QR", "SMS",
    "ID", "IP", "ADC", "CSV", "UTF", "MiB", "WCAG",
}
ALLOWED_CH1_TO_4_ASCII = ALLOWED_CASE_ACRONYMS | {
    "GRASP", "UML", "Problem", "Statement", "Craig", "Larman",
}
CASE_IMPL_LEAK_RE = re.compile(
    r"同事务|同一事务|统一事务|历史游标|审计游标|行锁|部分唯一约束|工人|"
    r"(?<![A-Za-z])(?:SQL|ORM|Django|PostgreSQL|HTTP|JSON|URL)(?![A-Za-z])",
    re.I,
)
ASCII_TOKEN_RE = re.compile(r"[A-Za-z][A-Za-z0-9_]*")
HEX_COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")


def insist(condition, message):
    if not condition:
        raise ValueError(message)


def read_json(path):
    return json.loads((HERE / path).read_text())


def bookmarks(items):
    for item in items:
        if isinstance(item, list):
            yield from bookmarks(item)
        else:
            yield item


def legal_fk_edges(views, snapshot):
    """Match the selected columns and both ordered ends of every printed ER relationship."""
    edge_counts = {
        "7": 11, "9": 7, "e-reception": 5, "e-resource": 6, "e-access": 6, "e-continuity": 5,
        "e-finance": 7, "e-advance": 6, "e-medication": 7, "e-nursing": 6, "e-archive": 7,
        "e-management": 6, "e-module-activation": 6, "e-mfa": 2, "e-pdf-leases": 2,
        "e-stock-availability": 1,
    }
    insist(views.keys() == edge_counts.keys() and snapshot["postgres_version"] == "17.8",
           "Expected all physical views from PostgreSQL 17.8")
    columns = {(row["table"], row["column"]): row for row in snapshot["columns"]}
    constraints = {(row["table"], row["name"]): row for row in snapshot["constraints"]}
    insist(len(columns) == len(snapshot["columns"]) and len(constraints) == len(snapshot["constraints"])
           and sum(row["kind"] == "f" for row in constraints.values()) == 578,
           "Catalog snapshot misses constrained fields or exact constraint names")
    checked = 0
    for key, view in views.items():
        tables = view["tables"]
        insist(tables.keys() == view["column_details"].keys(), f"{key}: table set differs from catalog")
        for table, selected in tables.items():
            expected = [columns[table, column] for column in selected]
            insist(len(selected) == len(set(selected)) and view["column_details"][table] == expected,
                   f"{key}: {table} columns, types or nullability differ")
        for field, kind in (("primary_keys", "p"), ("unique_keys", "u")):
            expected = [(row["table"], row["name"], row["columns"]) for row in constraints.values()
                        if row["kind"] == kind and row["table"] in tables
                        and set(row["columns"]) <= set(tables[row["table"]])]
            observed = [(row["table"], row["name"], row["columns"]) for row in view[field]]
            insist(sorted(observed) == sorted(expected), f"{key}: incorrect {field}")
            if kind == "p":
                insist({row[0] for row in observed} == tables.keys(), f"{key}: missing displayed primary key")
        refs = [(row["table"], row["name"]) for row in view["foreign_keys"]]
        details = view["edge_details"]
        insist(len(refs) == len(set(refs)) == edge_counts[key] and
               refs == [(row["table"], row["name"]) for row in details],
               f"{key}: a printed FK is missing, duplicated or assigned to the wrong table")
        for ref, detail in zip(refs, details):
            actual = constraints[ref]
            source, target = actual["table"], actual["target"]
            expected = dict(actual, child_columns_nullable=[columns[source, column]["null"]
                                                            for column in actual["columns"]])
            insist(actual["kind"] == "f" and expected == detail
                   and set(actual["columns"]) <= set(tables[source])
                   and set(actual["target_columns"]) <= set(tables[target]),
                   f"{key}: {ref[1]} has incorrect endpoints, column order or nullability")
            checked += 1
    visit_edges = {(tuple(row["columns"]), row["target"], tuple(row["child_columns_nullable"]))
                   for row in views["7"]["edge_details"] if row["table"] == "adc_visit"}
    for column, table in (("clinic_id", "adc_clinic"), ("dentist_id", "adc_dentist"),
                          ("availability_slot_id", "adc_availability_slot")):
        insist(((column,), table, (False,)) in visit_edges, f"7: missing required {column} relationship")
    insist(any(row["columns"] == ["current_record_version_id", "visit_id"]
               and row["target_columns"] == ["id", "visit_id"]
               for row in views["e-finance"]["edge_details"] if row["name"] == "invoice_same_visit_fk"),
           "e-finance: the same-visit invoice composite foreign key is missing")
    return checked


def compact_label(text):
    return re.sub(r"\s", "", normalize("NFKC", text))


def rendered_text(path):
    pages = []
    with pypdfium2.PdfDocument(path) as document:
        for number, page in enumerate(document, 1):
            with closing(page):
                with closing(page.get_textpage()) as text:
                    content = text.get_text_bounded()
                    width, height = page.get_size()
                    insist(len(compact_label(content)) > 44, f"Page {number}: empty or isolated text")
                    for index in range(text.count_rects()):
                        x1, y1, x2, y2 = text.get_rect(index)
                        insist(-.5 <= x1 <= x2 <= width + .5 and -.5 <= y1 <= y2 <= height + .5,
                               f"Page {number}: text leaves the crop box")
                    pages.append(content)
    return pages


def pdf_operations(page):
    """Ignore local resource names. A merged vector keeps every drawing operator and value."""
    def operands(values):
        return tuple("/resource" if isinstance(value, NameObject) else
                     operands(value) if isinstance(value, list) else value for value in values)

    return [(op, operands(values)) for values, op in page.get_contents().operations]


def contains_vector(page, asset, key):
    expected = pdf_operations(asset)
    observed = pdf_operations(page)
    insist(expected and any(observed[i:i + len(expected)] == expected
                            for i in range(len(observed) - len(expected) + 1)
                            if observed[i] == expected[0]),
           f"{key}: full vector drawing operations missing from report")


def verify_models(reader, pages, start, sections, inventory):
    from verify_stage1 import verify_assets, verify_traces, verify_use_case_roles

    placements = list(figures(sections))
    insist(len(placements) == len(inventory) == 69 and {k for k, _, _ in placements} == set(inventory),
           "Expected exactly 69 approved native vector placements")
    approved_text = verify_assets(inventory)
    verify_traces(inventory, approved_text)
    verify_use_case_roles(inventory)
    overview_roles = {role for goal in inventory["3"]["goals"] for role in goal["actors"]}
    insist(FORMAL_ROLES <= overview_roles, "Use-case overview lost the approved roles")
    for key, caption, page in placements:
        entry = inventory[key]
        insist(caption == f'图 {entry["planned_figure"]}　{entry["title"]}', f"{key}: wrong approved number/title")
        report_page = reader.pages[start + page - 1]
        source_page = PdfReader(HERE / "figures" / f"{key}.pdf").pages[0]
        insist(not report_page.images and not source_page.images, f"{key}: architecture drawing was rasterized")
        contains_vector(report_page, source_page, key)
        normalized = compact_label(pages[start + page - 1])
        insist(compact_label(caption) in normalized, f"{key}: missing printed caption")
    schema = read_json("astah/pg17.8-schema.json")
    views = read_json("astah/er-views.json")
    insist(set(views) == {key for key, meta in inventory.items() if meta["kind"] == "physical-er"},
           "Physical figure set differs from the database relationship views")
    for key, view in views.items():
        insist(view["number"] == inventory[key]["planned_figure"]
               and view["title"] == f'图 {inventory[key]["planned_figure"]}　{inventory[key]["title"]}',
               f"{key}: er-views.json figure number/title drifted from models.json")
    count = legal_fk_edges(views, schema)
    insist(count == 90, "The PostgreSQL 17.8 figure scope must retain all 90 foreign keys")
    return count


def verify_screens(reader, pages, start, sections):
    expected = read_json("screens/rb-public-evidence.json")
    refs = [item for item in figures(sections, include_screens=True) if item[0].startswith("rb-")]
    insist({name + ".png" for name, _, _ in refs} == expected.keys() and len(refs) == len(expected) and len(refs) >= 14,
           f"Expected all {len(expected)} indexed public acceptance views, got {len(refs)}")
    matched = []
    for name, caption, page in refs:
        filename = name + ".png"
        record = expected[filename]
        asset = HERE / "screens" / filename
        insist(record.get("application_commit") == APPLICATION and
               hashlib.sha256(asset.read_bytes()).hexdigest() == record["sha256"],
               f"{filename}: acceptance commit or PNG hash mismatch")
        with Image.open(asset) as source:
            pixels = source.convert("RGB")
        checksum = hashlib.sha256(pixels.tobytes()).hexdigest()
        insist(list(pixels.size) == record["pixels"] and checksum == record["rgb_sha256"],
               f"{filename}: source RGB pixels differ")
        page_index = start + page - 1
        insist(compact_label(pages[page_index]).count(compact_label(caption)) == 1,
               f"{filename}: screen caption missing/duplicated")
        for item in reader.pages[page_index].images:
            embedded = item.image.convert("RGB")
            if embedded.size == pixels.size and hashlib.sha256(embedded.tobytes()).hexdigest() == checksum:
                break
        else:
            raise ValueError(f"{filename}: embedded image differs pixel-for-pixel from the accepted crop")
        matched.append(page_index + 1)
    insist(sum(len(page.images) for page in reader.pages) == len(matched), "Unexpected raster image in the report")
    return matched


def verify_no_implementation_leaks(sections):
    """Enforce zero code/DB/enum/worker leaks across Chapters 1-4 and all 177 specifications."""
    ch1_to_4_lines = []
    chapter = 0
    for page in sections:
        for kind, value in runs(page):
            if kind == "h1":
                if value.startswith("第"):
                    chapter += 1
                else:
                    chapter = 99
            if 1 <= chapter <= 4:
                if kind in {"p", "h2", "h3", "caption"}:
                    ch1_to_4_lines.append(value)
                elif kind == "table":
                    for row in value:
                        ch1_to_4_lines.extend(row)
    ch1_to_4_text = "\n".join(ch1_to_4_lines)
    insist(not re.search(r"\b(?:SQL|HTTP|Django|PostgreSQL|ORM|JSON|URL)\b|\badc_\w+", ch1_to_4_text, re.I),
           "Implementation vocabulary entered Chapters 1-4")
    bad_ch_tokens = sorted({
        tok for tok in ASCII_TOKEN_RE.findall(ch1_to_4_text)
        if len(tok) >= 2 and tok not in ALLOWED_CH1_TO_4_ASCII
    })
    insist(not bad_ch_tokens, f"Unexpected code/ASCII identifier leaked into Chapters 1-4: {bad_ch_tokens[:10]}")

    specs = read_cases(HERE.parent / "REPORT.md", HERE / "用例目录.json")
    for case in specs:
        for field_name, content in case["rows"]:
            bad_ascii = [
                tok for tok in ASCII_TOKEN_RE.findall(content)
                if len(tok) >= 2 and tok not in ALLOWED_CASE_ACRONYMS
            ]
            insist(not bad_ascii, f"{case['id']} ({field_name}): code/enum/DB identifier leaked: {bad_ascii}")
            bad_impl = CASE_IMPL_LEAK_RE.findall(content)
            insist(not bad_impl, f"{case['id']} ({field_name}): implementation/worker term leaked: {bad_impl}")
    for field_name in ("涉众及其利益", "前置条件", "成功保证", "最小保证"):
        seen = {}
        for case in specs[:-1]:
            val = dict(case["rows"])[field_name]
            insist(val not in seen,
                   f"Template copy-paste duplicate in {field_name}: {seen.get(val)} == {case['id']}")
            seen[val] = case["id"]


def verify_references(sections, inventory):
    body = "\n".join("\n".join(page) for page in sections)
    captions = {}
    chapter = 0
    seen_bibliography = False
    for page in sections:
        for kind, value in runs(page):
            if kind == "h1":
                if value == "参考文献":
                    insist(chapter == len(CHAPTERS), "Bibliography must appear immediately after chapter 6")
                    seen_bibliography = True
                    continue
                chapter += 1
                insist(value == CHAPTERS[chapter - 1], f"Wrong chapter {chapter}: {value}")
            if kind not in {"model", "screen", "screen_pair", "caption"}:
                continue
            items = [value] if kind == "caption" else ([value[1]] if kind in {"model", "screen"} else [v[1] for v in value])
            for label in items:
                match = CAPTION_NUMBER.match(label)
                insist(match and int(match[2]) == chapter, f"Invalid caption in chapter {chapter}: {label}")
                key = match[1], int(match[2]), int(match[3])
                insist(key not in captions, f"Duplicate caption number: {label}")
                captions[key] = label
    insist(seen_bibliography, "Top-level # 参考文献 heading is missing")
    expected_screens = len(read_json("screens/rb-public-evidence.json"))
    figure_counts = Counter(ch for kind, ch, _ in captions if kind == "图")
    insist(figure_counts == {2: 11, 3: 8, 4: 31, 5: 19, 6: expected_screens},
           f"Wrong figure count by chapter: {figure_counts}")
    for kind, ch in {(kind, ch) for kind, ch, _ in captions}:
        actual = [n for k, c, n in captions if k == kind and c == ch]
        insist(actual == list(range(1, len(actual) + 1)),
               f"{kind} {ch}: caption numbers must be consecutive in body order, got {actual}")
    for kind, ch, n in re.findall(r"([图表])\s+(\d+)-(\d+)(?!\d)", body):
        insist((kind, int(ch), int(n)) in captions, f"Unresolved body reference: {kind} {ch}-{n}")
    case_ids = {case["id"] for case in read_json("用例目录.json")}
    ids = set(re.findall(r"\b(?:SU-\d{2,3}|SF-01)\b", body))
    retired_ok = "SU-20" in ids and "原 SU-20 为历史退役空号" in body
    unresolved = ids - case_ids - ({"SU-20"} if retired_ok else set())
    insist(not unresolved, f"Unresolved system case references: {unresolved}")
    verify_no_implementation_leaks(sections)
    insist("图 2-11" in body and inventory["8"]["planned_figure"] == "2-11",
           "The examination report business sequence must remain in chapter 2")
    insist("图 5-19" in body and inventory["a-qr-state"]["planned_figure"] == "5-19",
           "The QR login state machine must reside in chapter 5 (图 5-19)")
    return len([1 for kind, _, _ in captions if kind == "表"])


def destination_index(reader, destination):
    target = destination[0].idnum
    return next(i for i, page in enumerate(reader.pages) if page.indirect_reference.idnum == target)


def links(reader, start, end, *, kind="/Dest"):
    return [annot.get_object()[kind] for page in reader.pages[start:end] for annot in page.get("/Annots", [])
            if kind in annot.get_object()]


def verify_directory_order(name, entries, contents, start):
    """Check the printed page numbers as well as the actual destinations."""
    numbered = [(match[2], caption, target) for caption, target in entries
                if (match := CAPTION_NUMBER.match(caption))]
    rows = [compact_label(line) for line in contents.splitlines() if CAPTION_NUMBER.match(line)]
    insist(len(rows) == len(numbered), f"{name}: a numbered directory row is missing or duplicated")
    previous = {}
    for (chapter, caption, target), row in zip(numbered, rows):
        match = re.fullmatch(re.escape(compact_label(caption)) + r"·*(\d+)", row)
        insist(match, f"{name}: printed entry is missing or out of order: {caption}")
        page_number = int(match[1])
        insist(page_number >= previous.get(chapter, 0),
               f"{name}: page number goes back from {previous.get(chapter)} to {page_number} at {caption}")
        insist(page_number == target - start + 1, f"{name}: incorrect printed page number at {caption}")
        previous[chapter] = page_number


def verify_navigation(reader, pages, outline, sections, case_destinations, engineering_start):
    by_title = {d.title: reader.get_destination_page_number(d) for d in outline}
    start = by_title[CHAPTERS[0]]
    toc, figure_toc, table_toc = [by_title[title] for title in ("目录", "图目录", "表目录")]
    insist(figure_toc - toc == 1, f"Main TOC must fit on a single page without orphan continuation, got {figure_toc - toc} pages")
    marks = [item for item in bookmarks(reader.outline)
             if item.title in {title for page in sections for kind, title in runs(page)
                              if section_level(kind, title) is not None}]
    listed = marks + [item for item in outline if item.title.startswith("附录")]
    chapter_links = links(reader, toc, figure_toc)
    insist(chapter_links == [item.dest_array for item in listed], "A chapter entry fails to reach its bookmark")
    insist([item.title for item in marks] == [title for page in sections for kind, title in runs(page)
                                            if section_level(kind, title) is not None],
           "A section is missing or out of place in the outline")

    figure_links = links(reader, figure_toc, table_toc)
    figure_entries = [(caption, start + page - 1) for _, caption, page in ordered_figures(sections)]
    table_links = links(reader, table_toc, start)
    table_entries = [(caption, start + page - 1) for _, caption, page in tables(sections)]
    table_entries.extend((appendix_caption(case), page) for case, page in case_destinations)
    engineering = split_pages((HERE / "engineering_index.md").read_text())
    table_entries.extend((caption, engineering_start + page - 1) for _, caption, page in tables(engineering))

    for name, entries, targets, begin, end in (
        ("图目录", figure_entries, figure_links, figure_toc, table_toc),
        ("表目录", table_entries, table_links, table_toc, start),
    ):
        insist([destination_index(reader, target) for target in targets] == [page for _, page in entries],
               f"{name}: a link reaches the wrong page")
        directory = "\n".join(pages[begin:end])
        verify_directory_order(name, entries, directory, start)
        contents = compact_label(directory)
        for caption, page in entries:
            label = compact_label(caption)
            insist(label in contents and label in compact_label(pages[page]),
                   f"{name}: reference missing from its directory or target: {caption}")
    insist(all("·" in page for page in pages[toc:start]), "An index page is missing its dotted leaders")
    insist(all(sum("·" in line for line in page.splitlines()) >= 5 for page in pages[toc:start]),
           "An index continuation page has fewer than 5 entries (orphan directory page)")
    return len(chapter_links), len(figure_links), len(table_links)


def verify_appendix(reader, pages, appendix_start, engineering_start, outline):
    specs = read_cases(HERE.parent / "REPORT.md", HERE / "用例目录.json")
    entries = [item for item in bookmarks(reader.outline) if re.match(r"^(?:SU-\d{2,3}|SF-01)\s", item.title)]
    insist([item.title.split()[0] for item in entries] == [case["id"] for case in specs],
           "Appendix case bookmarks are missing or out of order")
    for group, title in GROUPS:
        heading = f"附录 {group}　{title}"
        index = next(i for i, d in enumerate(reader.outline) if getattr(d, "title", "") == heading)
        children = reader.outline[index + 1]
        insist([d.title.split()[0] for d in bookmarks(children)] ==
               [case["id"] for case in specs if case["group"] == group], f"{heading}: wrong case hierarchy")
    starts = [reader.get_destination_page_number(item) for item in entries]
    limits = starts[1:] + [engineering_start]
    insist(starts[0] == appendix_start and all(a < b for a, b in zip(starts, limits)),
           "Each appendix specification must start on a separate page")
    insist("SU-20" in compact_label(pages[appendix_start]) and "退役空号" in compact_label(pages[appendix_start]),
           "Appendix A first page must explicitly note retired empty slot SU-20")
    for i, (case, first, last) in enumerate(zip(specs, starts, limits)):
        case_text = compact_label("".join(pages[first:last]))
        required = [case["title"], *[name for name, _ in case["rows"]]]
        for name, value in case["rows"]:
            if name in {"执行者与触发", "主成功场景", "扩展与异常分支"}:
                required.extend(value.splitlines())
        for marker in required:
            insist(compact_label(marker) in case_text, f"{case['id']}: missing printed field or branch: {marker[:45]}")
        if last - first > 1:
            for page in range(first + 1, last):
                retained = compact_label(pages[page])
                insist(f"{case['id']}{case['title']}(续)" in retained and "规约栏目" in retained and
                       len(retained) >= 160, f"{case['id']}: orphaned continuation at page {page + 1}")
        insist(reader.get_destination_page_number(entries[i]) == first, f"{case['id']}: stale bookmark")
    return list(zip(specs, starts))


def verify_operational_evidence(pages, body_start, appendix_start, engineering_start):
    body = compact_label("".join(pages[body_start:appendix_start]))
    engineering = compact_label("".join(pages[engineering_start:]))
    for fact in (APPLICATION, LEGACY_APPLICATION, DOCUMENT_BASE, "46420108375", "46420108650", "46920002511", "46920001964", "2027年1月31日", "提醒#"):
        insist(fact in engineering, f"Missing engineering evidence: {fact}")
    for fact in ("832cabfa", "1,239", "1,242", "1,251", "2,636", "2,644", "569", "750", "638", "42项", "12个", "31", "200%", "2027年1月31日", "Ctrl+K", "参考文献"):
        insist(fact in body, f"Missing validation scope in body: {fact}")
    for width, row in groupby(
            sorted(read_json("验收记录.json")["appointment_readability"]["confirm_page_sizes"],
                   key=lambda item: (item["width"], item["setting"])), key=lambda item: item["width"]):
        sizes = list(row)
        printed = str(width) + "".join(f'{item["title_px"]}/{item["time_px"]}' for item in sizes)
        insist(printed in body, f"Historical viewport measurement differs at {width}px")
    source = read_json("验收记录.json")
    prior_screens = source["screen_sha256"] | read_json(source["site_report_chain"])["screenshots"]
    for name, expected in prior_screens.items():
        insist(hashlib.sha256((HERE / "screens" / name).read_bytes()).hexdigest() == expected,
               f"Historical screen evidence changed: {name}")


def verify_bibliography(reader, pages, outline, body_start, appendix_start):
    top_items = [d for d in outline if not isinstance(d, list)]
    mark = next((d for d in top_items if d.title == "参考文献"), None)
    insist(mark is not None, "参考文献 must be a top-level chapter bookmark")
    first = reader.get_destination_page_number(mark)
    for page_index in range(first, appendix_start):
        top_line = pages[page_index].splitlines()[0] if pages[page_index].splitlines() else ""
        insist("参考文献" in top_line and "第六章" not in top_line,
               f"Bibliography page {page_index + 1} has wrong header: {top_line!r}")
    observed = "\n".join(pages[first:appendix_start])
    insist([int(i) for i in re.findall(r"(?m)^\[(\d+)\]", observed)] == list(range(1, 19)),
           "The 18 references must remain in order")
    insist("LARMAN" in observed and "Applying UML and Patterns" in observed,
           "Bibliography must include Craig Larman's Applying UML and Patterns for GRASP")
    insist("随本报告交付" not in observed, "Self-citation must be removed from bibliography")
    body_text = "\n".join(pages[body_start:first])
    cited = set()
    for group in re.findall(r"\[(\d+(?:\s*[,，\-–—]\s*\d+)*)\]", body_text):
        for part in re.split(r"\s*[,，]\s*", group):
            if re.search(r"[\-–—]", part):
                a, b = re.split(r"\s*[\-–—]\s*", part)
                cited.update(range(int(a), int(b) + 1))
            else:
                cited.add(int(part))
    insist(cited == set(range(1, 19)),
           f"Every reference [1]..[18] must be cited in chapters 1-6; missing={sorted(set(range(1, 19)) - cited)}, extra={sorted(cited - set(range(1, 19)))}")
    refs = (HERE / "verification_additions.md").read_text().split("## 参考文献", 1)[1]
    urls = re.findall(r"https://[^\s]+", refs)
    annotations = links(reader, first, appendix_start, kind="/A")
    targets = {entry["/URI"] for entry in annotations if entry.get("/S") == "/URI"}
    insist(set(urls) == targets and all(url in compact_label(observed) for url in urls),
           "An external reference is missing its readable URL or hyperlink")


def verify(path):
    reader = PdfReader(path)
    insist(reader.metadata.author == "张加良" and reader.metadata.creator == "中南大学商学院",
           "The course author and institution must be preserved")
    pages = rendered_text(path)
    audit = "".join(pages) + "".join(item.title for item in bookmarks(reader.outline))
    insist(not re.search(r"WorkBuddy|Codex|ChatGPT|SITE_(?:SOURCE|REPORT|COMMIT|TIME)", audit, re.I),
           "Internal editorial vocabulary appeared in the report")
    outline = [item for item in reader.outline if not isinstance(item, list)]
    top_chapters = [item for item in outline if re.match(r"第[一二三四五六]章", item.title)]
    insist([item.title for item in top_chapters] == list(CHAPTERS), "The six required chapters must be in order")
    body_start = reader.get_destination_page_number(top_chapters[0])
    appendix_start = reader.get_destination_page_number(next(d for d in outline if d.title.startswith("附录 A")))
    engineering_start = reader.get_destination_page_number(next(d for d in outline if d.title == ENGINEERING_INDEX))
    sections = report_pages()
    insist(appendix_start == body_start + len(sections), "Chapter page numbering differs from laid-out body")
    inventory = native_inventory()
    body_table_count = verify_references(sections, inventory)
    foreign_keys = verify_models(reader, pages, body_start, sections, inventory)
    screen_pages = verify_screens(reader, pages, body_start, sections)
    case_destinations = verify_appendix(reader, pages, appendix_start, engineering_start, outline)
    chapter_links, figure_links, table_links = verify_navigation(
        reader, pages, outline, sections, case_destinations, engineering_start,
    )
    verify_operational_evidence(pages, body_start, appendix_start, engineering_start)
    verify_bibliography(reader, pages, reader.outline, body_start, appendix_start)
    fonts = reader.pages[0]["/Resources"]["/Font"]
    embedded = [str(font.get_object().get("/BaseFont", "")) for font in fonts.values()
                if "/FontFile2" in (font.get_object().get("/FontDescriptor") or {})]
    cjk_fonts = sorted({font.split("+")[-1] for font in embedded
                        if any(name in font for name in ("Songti", "NotoSerif", "NotoSans"))})
    insist(cjk_fonts and "信管T2401" in compact_label(pages[0]), "Cover identification or CJK fonts missing")
    return {
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "pages": len(pages), "chapters": len(CHAPTERS), "body_pages": len(sections),
        "appendix_pages": len(pages) - appendix_start, "contents_links": chapter_links,
        "diagram_links": figure_links, "table_links": table_links, "body_tables": body_table_count,
        "editable_vector_figures": len(inventory), "physical_er": 16, "snapshot_checked_foreign_keys": foreign_keys,
        "unnumbered_vector_figures": len(inventory),
        "system_case_specifications": len(case_destinations) - 1, "shared_validation_specifications": 1,
        "verified_screen_images": len(screen_pages), "screen_pages": sorted(set(screen_pages)),
        "embedded_chinese_fonts": cjk_fonts,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", nargs="?", type=Path, default=TARGET)
    print(json.dumps(verify(parser.parse_args().pdf), ensure_ascii=False, indent=2))
