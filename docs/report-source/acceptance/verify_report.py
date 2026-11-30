"""Read the finished PDF, its outline, editable sheets and case catalogue."""
import argparse
import csv
import hashlib
import json
import re
from unicodedata import normalize
from pathlib import Path
from xml.etree import ElementTree

import pypdfium2
from PIL import Image, ImageChops
from pypdf import PdfReader

from build_report import ENGINEERING_INDEX, diagram_pages, figures, report_pages, runs, section_level
from case_specifications import GROUPS, read_cases
from model_assets import native_inventory


HERE = Path(__file__).resolve().parent
TARGET = HERE.parents[2] / "课程报告/课程报告_张加良_8210241102.pdf"


def insist(condition, message):
    if not condition:
        raise ValueError(message)


def bookmarks(items):
    for item in items:
        if isinstance(item, list):
            yield from bookmarks(item)
        else:
            yield item


def verify_appointment_readability(reader, pages, observed, engineering):
    run = observed["appointment_readability"]
    section = next(item for item in bookmarks(reader.outline) if item.title.startswith("5.6　"))
    text = "".join(pages[reader.get_destination_page_number(section)].split())
    rows = run["confirm_page_sizes"]
    positions = {(row["width"], row["setting"]) for row in rows}
    insist(len(rows) == 9 and positions == {(w, s) for w in (375, 390, 430) for s in (16, 19, 26)},
           "Width and font observations are incomplete or duplicated")
    for width in (375, 390, 430):
        sizes = sorted((row for row in rows if row["width"] == width), key=lambda row: row["setting"])
        printed = str(width) + "".join(f'{row["title_px"]}/{row["time_px"]}' for row in sizes)
        insist(printed in text, f"The printed sizes at width {width} differ from the observation")
        for field in ("title_px", "time_px"):
            insist(sizes[0][field] < sizes[1][field] < sizes[2][field], "Expected successive increase in " + field)
    for fact in ["更改预约时间（改期）", "表5-6", "只读",
                 "11月30日09:00", "12月1日10:30", "北京时间"]:
        insist(fact in text, "Missing rescheduling observation: " + fact)
    readonly = run["read_only_copy"]
    effects = run["business_effects"]
    for label in [readonly["home_action"], readonly["row_action"],
                  f'{effects["unchanged_tables"]}张业务表', f'{effects["visit_count"]}笔预约',
                  f'{effects["receipt_count"]}份回执', "未提交改期"]:
        insist(label in text, "Observed access or data effect missing from section 5.6: " + label)
    insist(readonly["read_only"] and not readonly["change_or_cancel_visible"] and
           effects["business_writes"] == effects["reschedule_confirmations"] == 0,
           "Read-only and preview observations must agree with the operator's report")
    phone = observed["iphone_evidence"]
    insist(phone["preview_commit"] != run["application_commit"] and phone["preview_commit"][:12] in engineering
           and run["application_commit"][:12] in engineering,
           "The historical device result must be identifiable separately from the current version")


def verify_patient_navigation(reader, pages, navigation, engineering):
    def section_text(number):
        prefix = {"1.2": "第一章", "5.1": "第五章"}.get(number, number + "　")
        section = next(item for item in bookmarks(reader.outline) if item.title.startswith(prefix))
        return "".join(pages[reader.get_destination_page_number(section)].split())

    patient = section_text("5.1")
    settings = section_text("5.6")
    review = navigation["reschedule"]
    version = review["application_commit"][:12]
    insist(version in engineering, "Updated version missing from the engineering index")
    for label in ["更改预约时间", "查看改期详情", "同日", "换日"]:
        insist(label in patient, "Current appointment journey missing: " + label)
    standard = next(row for row in review["comparison_height_css_px"]
                    if (row["width"], row["font"]) == (390, 16))
    insist(f'由{standard["before"]}缩至{standard["after"]}逻辑像素' in settings, "Observed heights differ")
    cases = review["cases_390_16"]
    sources = {row["source"] for row in cases}
    insist(len(sources) == 2 and len(cases) == 4 and
           all({row["single_date_heading"] for row in cases if row["source"] == source} == {True, False}
               for source in sources), "Both date comparisons required for each retained appointment")
    insist(review["disclosure_and_return_checked"] and review["new_confirmations"] == 0
           and review["tables_unchanged"] == 33, "Preview and return observations are inconsistent")

    nearby = navigation["nearby"]
    first, second = (point["rows"] for point in nearby["first_two"])
    insist([r["id"] for r in first] == [r["id"] for r in reversed(second)] and
           all(rows[0]["metres"] < rows[1]["metres"] for rows in (first, second)),
           "The nearest two branches must reverse order between the two controlled positions")
    for rows in first, second:
        insist(f'约{rows[0]["metres"]}米' in settings and rows[0]["name"].split(" · ")[-1] in settings,
               "The first branch and its displayed distance are missing")
    for label in ["微信工具分别指定两个位置", nearby["without_coordinates"]["label"], "拒绝定位", "手选城市"]:
        insist(label in settings, "Nearby branch observations missing: " + label)

    public = nearby["https_directory"]
    signed = public["published_branches_with_wgs84"]
    total = signed + public["branches_without_coordinates"]
    entrance = section_text("1.2")
    insist(f"可匿名查到{total}家门店，其中{signed}家有坐标" in entrance and
           nearby["application_commit"][:12] in engineering and public["http_status"] == 200
           and public["certificate_verified"] and not public["physical_device_location_observed"],
           "Public directory scope does not match the printed evidence")
    for clinic in nearby["manual_cities"]:
        insist(clinic["button_accessible_name_has_city_and_address"] and
               clinic["city"] + clinic["district"] in entrance, "Same-name branch is not distinguishable")


def verify_screens(reader, pages, expected, body_start):
    text = (HERE / "正文.md").read_text()
    refs = re.findall(r"^@screen ([\w-]+) \| (图 [^\n]+)$", text, re.M)
    insist({name + ".png" for name, _ in refs} == expected.keys() and len(refs) == 6,
           "Each of the six captured views needs a source and caption")
    matched = []
    locations = {key: body_start + number - 1
                 for key, _, number in figures(report_pages(), include_screens=True)}
    for name, caption in refs:
        filename = name + ".png"
        asset = HERE / "screens" / filename
        insist(hashlib.sha256(asset.read_bytes()).hexdigest() == expected[filename],
               f"Screen image changed since acceptance: {filename}")
        where = locations[name]
        insist(compact_label(pages[where]).count(compact_label(caption)) == 1,
               f"Caption missing or duplicated on its body page: {caption}")
        with Image.open(asset) as source:
            pixels = source.convert("RGB")
        images = [item.image.convert("RGB") for item in reader.pages[where].images]
        insist(any(im.size == pixels.size and ImageChops.difference(im, pixels).getbbox() is None for im in images),
               f"Printed pixels differ from captured view: {filename}")
        matched.append(where + 1)
    insist(sum(len(page.images) for page in reader.pages) == len(matched), "Unexpected screen in report")
    return matched


def verify_legacy_fk_edges(diagrams):
    snapshot = json.loads((HERE.parents[1] / "database/schema_snapshot.json").read_text())
    fk = {}
    unique = set()
    for row in snapshot["constraints"]:
        definition = row["definition"]
        if row["kind"] == "f":
            match = re.match(r"FOREIGN KEY \((\w+)\) REFERENCES (\w+)\(id\)", definition)
            if match:
                column, target = match.groups()
                fk[row["table"], column] = target
        elif row["kind"] == "u":
            match = re.fullmatch(r"UNIQUE \((\w+)\)", definition)
            if match:
                unique.add((row["table"], match[1]))
    columns = {(row["table"], row["column"]): row["null"] for row in snapshot["columns"]}
    count = 0
    for diagram in diagrams:
        if not diagram.attrib["id"].startswith("e-"):
            continue
        cells = diagram.findall("mxGraphModel/root/mxCell")
        vertices = {cell.attrib["id"]: cell.attrib.get("value", "") for cell in cells}
        links = [cell for cell in cells if cell.get("edge") == "1"]
        insist(links, f"{diagram.attrib['id']} is missing foreign-key connectors")
        for i, link in enumerate(links):
            source, column = link.attrib["id"].removeprefix("fk-").split("-")
            key = source, column
            insist(link.get("source") == source and link.get("target") == fk[key],
                   f"Foreign key incorrectly drawn: {source}.{column}")
            expect = ["0..1" if key in unique else "0..*", "0..1" if columns[key] else "1"]
            observed = [vertices[f"card-{2 * i + side}"] for side in (0, 1)]
            insist(observed == expect, f"Incorrect physical cardinality: {source}.{column}")
            count += 1
    return count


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


def verify_business_trace(inventory):
    path = HERE / "astah/业务序列与系统用例核对.tsv"
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.reader(stream, delimiter="\t"))[1:]
    with (HERE / "astah/业务序列责任.tsv").open(encoding="utf-8", newline="") as stream:
        inbound = [(row[0], row[1], row[3], row[4]) for row in csv.reader(stream, delimiter="\t")
                   if len(row) == 6 and row[2] == "ADC口腔门诊信息系统" and row[5] == "call"]
    insist(len(rows) == 36 and [(key, actor, name, args) for key, actor, _, name, args, _ in rows] == inbound,
           "The business trace must cover every inbound message in order")
    for key, actor, role, name, _, keys in rows:
        insist(inventory[key]["kind"] == "business-sequence", f"{key} is not a business sequence")
        insist(actor == role or (key == "b-activation" and actor in {"申请店长", "复核店长"}
                                 and role == "诊所店长"), f"Unverified responsibility mapping for {actor}")
        matches = [candidate for candidate, row in inventory.items()
                   if row["kind"] == "system-use-case"
                   and any(goal["name"] == name and role in goal["actors"] for goal in row["goals"])]
        insist(set(keys.split(" / ")) == set(matches) and matches,
               f"{key}: {actor} lacks the matching system case {name}")


def verify_native_figures(reader, page_text, outline, inventory, locations):
    expected = {key for key, _, _ in locations}
    insist(expected == set(inventory) and len(inventory) == len(locations) >= 47,
           "Editable Astah diagrams must match the report placements by ID")
    verify_business_trace(inventory)
    first_chapter = next(item for item in outline if item.title.startswith("第一章"))
    beginning = reader.get_destination_page_number(first_chapter)
    for key, caption, page in locations:
        insist(inventory[key]["title"] == caption.split("　", 1)[1],
               f"{key}: figure title differs from the report caption")
        path = HERE / "figures" / f"{key}.pdf"
        source = PdfReader(path)
        insist(len(source.pages) == 1 and not source.pages[0].images,
               f"{key}: expected a single-page vector export")
        box = source.pages[0].cropbox
        width, height = float(box.width), float(box.height)
        insist((1.4 <= width / height <= 2.2) or (1 <= height / width <= 1.35),
               f"{key}: aspect ratio outside print specification {width / height:.3f}")
        with pypdfium2.PdfDocument(path) as drawing:
            text = drawing[0].get_textpage()
            informative = {compact_label(line) for line in text.get_text_bounded().splitlines()
                           if len(re.findall(r"[\u3400-\u9fff]", line)) >= 5}
            text.close()
        insist(len(informative) >= 3, f"{key}: fewer than three searchable Chinese labels")
        body_offset = beginning + page - 1
        page_result = compact_label(page_text[body_offset])
        insist(compact_label(caption) in page_result and not reader.pages[body_offset].images,
               f"{key}: numbered vector export is missing on its report page")
        insist(sum(label in page_result for label in informative) * 2 >= len(informative),
               f"{key}: vector content on the report page is different from its source")
    views = json.loads((HERE / "astah/er-views.json").read_text())
    snapshot = json.loads((HERE / "astah/pg17.8-schema.json").read_text())
    insist(set(views) == {key for key, row in inventory.items() if row["kind"] == "physical-er"},
           "The physical diagram inventory and the catalog verification scope differ")
    return len(inventory), legal_fk_edges(views, snapshot)


def verify_figures(reader, page_text, outline):
    locations = list(figures(report_pages()))
    inventory = native_inventory()
    if inventory:
        return verify_native_figures(reader, page_text, outline, inventory, locations)
    diagrams = ElementTree.parse(HERE / "门诊模型.drawio").findall("diagram")
    def title(caption):
        return re.sub(r"^图 \d+-\d+　", "", caption)

    expected = {key: title(caption) for key, caption, _ in locations}
    by_id = {g.attrib["id"]: g for g in diagrams}
    insist({key: title(g.attrib["name"]) for key, g in by_id.items()} == expected
           and len(diagrams) == len(locations) == len(expected) >= 40,
           "The editable figure set and titles must match the report placements by ID")
    order = diagram_pages()
    beginning = reader.get_destination_page_number(next(d for d in outline if d.title.startswith("第一章")))
    with pypdfium2.PdfDocument(HERE / "门诊模型.pdf") as drawings:
        insist(len(drawings) == len(diagrams), "Vector PDF does not match editable sheets")
        for key, caption, page in locations:
            cells = by_id[key].findall("mxGraphModel/root/mxCell")
            nodes = [cell for cell in cells if cell.get("vertex") == "1"]
            arrows = [cell for cell in cells if cell.get("edge") == "1"]
            insist(len(nodes) >= 4 and arrows, f"{key} lacks editable shapes or connectors")
            body_offset = beginning + page - 1
            page_result = compact_label(page_text[body_offset])
            insist(compact_label(caption) in page_result and len(reader.pages[body_offset].images) == 0,
                   f"{key} is missing the numbered vector figure on its body page")
            source = drawings[order[key]].get_textpage()
            labels = {compact_label(line) for line in source.get_text_bounded().splitlines()}
            source.close()
            informative = {label for label in labels if len(label) >= 5}
            insist(len(informative) >= 3, f"{key} has too few searchable diagram labels")
            insist(sum(label in page_result for label in informative) * 2 >= len(informative),
                   f"{key} vector content does not match its body page")
    return len(diagrams), verify_legacy_fk_edges(diagrams)


def verify_captions(pages, body_start):
    expected = {"图": {}, "表": {}}
    sections = report_pages()
    for offset, lines in enumerate(sections):
        text = compact_label(pages[body_start + offset])
        for kind, label in runs(lines):
            caption = label[1] if kind in ("model", "screen") else label if kind == "caption" else ""
            if not caption:
                continue
            match = re.match(r"([图表]) (\d+)-(\d+)　", caption)
            insist(bool(match), f"Missing numbered caption: {caption}")
            counter = expected[match[1]]
            number = int(match[2]), int(match[3])
            insist(number not in counter and compact_label(caption) in text,
                   f"Duplicate or missing printed caption: {caption}")
            counter[number] = caption
    for kind, figures_by_number in expected.items():
        for chapter in {chapter for chapter, _ in figures_by_number}:
            numbers = sorted(number for ch, number in figures_by_number if ch == chapter)
            insist(numbers == list(range(1, len(numbers) + 1)), f"{kind} {chapter}: non-contiguous captions")
    for lines in sections:
        for kind, chapter, number in re.findall(r"([图表]) (\d+)-(\d+)", "\n".join(lines)):
            insist((int(chapter), int(number)) in expected[kind], f"Unresolved {kind} {chapter}-{number}")
    return len(expected["图"]), len(expected["表"])


def verify(path):
    reader = PdfReader(path)
    with pypdfium2.PdfDocument(path) as document:
        pages = []
        for page in document:
            extracted = page.get_textpage()
            try:
                pages.append(extracted.get_text_bounded())
            finally:
                extracted.close()
                page.close()
    complete_text = "\n".join(pages)
    audit_text = "\n".join([complete_text, *(str(v) for v in reader.metadata.values()),
                           *(str(item.title) for item in bookmarks(reader.outline))])
    forbidden = re.search(r"WorkBuddy|Codex|ChatGPT|模拟|开发者|\bAI\b|SITE_(?:SOURCE|REPORT|COMMIT|TIME)", audit_text, re.I)
    insist(forbidden is None, "Editorial vocabulary appears in the finished report")
    outline = [d for d in reader.outline if isinstance(d, dict)]
    chapter_names = [d.title for d in outline if re.match(r"第[一二三四五六]章", d.title)]
    insist([title[:3] for title in chapter_names] == [f"第{rank}章" for rank in "一二三四五六"],
           "Six chapter bookmarks in order are required")
    abstract = reader.get_destination_page_number(next(d for d in outline if d.title == "摘要"))
    abstract_text = compact_label(pages[abstract])
    insist(all(term in abstract_text for term in ("关键词:口腔连锁门诊;", "Keywords:",
               "prescriptionreview", "nursingexecution", "Advance-paymentallocation",
               "examinationreport", "Securitygovernance", "Professionalclinicalinterfaces")),
           "The Chinese and English abstracts must expose the required keywords and scope")
    index_mark = next(d for d in outline if d.title == ENGINEERING_INDEX)
    engineering_start = reader.get_destination_page_number(index_mark)
    engineering = compact_label("".join(pages[engineering_start:]))
    body = compact_label("".join(pages[:engineering_start]))
    reference_mark = next(item for item in bookmarks(reader.outline) if item.title == "6.4　参考文献")
    reference_start = reader.get_destination_page_number(reference_mark)
    prose = "\n".join(pages[:reference_start])
    insist(not re.search(r"(?<![0-9a-fA-F])(?=[0-9a-f]*[a-f])[0-9a-f]{7,40}(?![0-9a-fA-F])", prose),
           "Raw version identifiers must appear only in the engineering index")
    insist(all(marker in body for marker in ("非功能性需求", "系统工程自动化与实测验证总表", "1,235", "442",
                                           "568", "0.513", "190.104", "参考文献")),
           "The required quality and validation results must be visible in the PDF")
    appendix = next(d for d in outline if d.title.startswith("附录"))
    appendix_start = reader.get_destination_page_number(appendix)
    references = "\n".join(pages[reference_start:appendix_start])
    insist([int(value) for value in re.findall(r"(?m)^\[(\d+)\]", references)] == list(range(1, 19)),
           "The 18 reference entries must appear in order")
    reference_links = [annot.get_object()["/A"]["/URI"] for page in reader.pages[reference_start:appendix_start]
                       for annot in page.get("/Annots", [])
                       if annot.get_object().get("/A", {}).get("/S") == "/URI"]
    bibliography = (HERE / "verification_additions.md").read_text().split("## 参考文献", 1)[1]
    external_sources = re.findall(r"https://[^\s]+", bibliography)
    insist(len(external_sources) == 17 and set(reference_links) == set(external_sources),
           "Every external reference must link to the recorded source")
    insist(all(url in compact_label(references) for url in external_sources),
           "The printed references must expose all source links")
    cases = json.loads((HERE / "用例目录.json").read_text())
    specifications = read_cases(HERE.parent / "REPORT.md", HERE / "用例目录.json")
    entries = [item for item in bookmarks(reader.outline)
               if re.match(r"^(?:SU-\d{2,3}|SF-01)\s", item.title)]
    ids = [item.title.split()[0] for item in entries]
    for group, title in GROUPS:
        heading = f"附录 {group}　{title}"
        at = next(index for index, item in enumerate(reader.outline)
                  if isinstance(item, dict) and item.title == heading)
        group_entries = reader.outline[at + 1]
        expected_ids = [case["id"] for case in specifications if case["group"] == group]
        insist(isinstance(group_entries, list)
               and [item.title.split()[0] for item in bookmarks(group_entries)] == expected_ids,
               f"Printed case hierarchy differs for {heading}")
    insist(ids == [case["id"] for case in specifications] and set(ids) == {case["id"] for case in cases},
           "Detailed use-case bookmarks missing, changed or duplicated")
    numbers = [reader.get_destination_page_number(item) for item in entries] + [engineering_start]
    insist(numbers[0] == appendix_start and all(a < b for a, b in zip(numbers, numbers[1:])),
           "Complete specifications must each start on their own identifiable page")
    for i, case in enumerate(specifications):
        text = "".join("".join(pages[numbers[i]:numbers[i + 1]]).split())
        for marker in [case["title"], *(name for name, _ in case["rows"])]:
            insist("".join(marker.split()) in text, f"{case['id']} lacks {marker}")
    model_count, physical_edges = verify_figures(reader, pages, outline)
    beginning = reader.get_destination_page_number(next(d for d in outline if d.title.startswith("第一章")))
    physical_page = beginning + next(page for key, _, page in figures(report_pages()) if key == "7") - 1
    insist(re.search(r"encounter_id\s*与\s+revision\b", pages[physical_page]),
           "Table 4-3 splits an English field name")
    figure_count, table_count = verify_captions(pages, beginning)
    observed = json.loads((HERE / "验收记录.json").read_text())
    verify_appointment_readability(reader, pages, observed, engineering)
    verify_patient_navigation(reader, pages, observed["patient_navigation"], engineering)
    site_run = json.loads((HERE / observed["site_report_chain"]).read_text())
    pictures = verify_screens(reader, pages, observed["screen_sha256"] | site_run["screenshots"], beginning)
    compact = "".join(complete_text.split())
    site_bookmarks = [item for item in bookmarks(reader.outline) if item.title.startswith(("5.8", "5.9"))]
    insist(len(site_bookmarks) == 2, "The report publication and follow-up sections need bookmarks")
    site_pages = "".join("".join(pages[reader.get_destination_page_number(item)].split()) for item in site_bookmarks)
    facts = [site_run["clinic"],
             site_run["original"]["number"], site_run["report"]["number"], site_run["followup"]["number"],
             site_run["followup"]["beijing"][:16].replace("T", " "), site_run["followup"]["end_beijing"][11:16],
             f"就诊#{site_run['original']['id']}",
             f"复诊#{site_run['followup']['id']}", f"第{site_run['report']['version']}版"]
    for fact in facts:
        insist("".join(fact.split()) in site_pages, f"Cross-role observation missing from final pages: {fact}")
    insist(site_run["runtime_identity"]["application_commit"][:12] in engineering
           and f"提醒#{site_run['report']['notice']}" in engineering,
           "Hosted workflow provenance missing from engineering index")
    read = site_run["read_observation"]
    insist([read["unread_after_" + key] for key in ("publication", "view", "explicit_read")] == [1, 1, 0],
           "Observed read transition differs from the patient result")
    insist(site_run["original"]["status"] == "CHECKED_IN" and site_run["followup"]["status"] == "SCHEDULED",
           "Observed visit status differs from the stated result")
    effects = site_run["data_effects"]
    insist(all(effects[k] == 1 for k in ("report_versions", "publication_notices", "followup_receipts"))
           and all(effects[k] == 0 for k in ("new_invoices", "new_payments", "new_treatments")),
           "Report observations differ from recorded data effects")
    server_run = json.loads((HERE / observed["server_report_chain"]).read_text())
    server_mark = next(item for item in bookmarks(reader.outline) if item.title.startswith("5.10"))
    server_page = "".join(pages[reader.get_destination_page_number(server_mark)].split())
    server_trip = server_run["patient_journey"]
    server_scope = server_run["server_scope"]
    server_roles = server_run["three_role_checks"]
    insist(server_run["source_commit"] == site_run["runtime_identity"]["application_commit"] and
           server_run["settings"] == "config.settings.production" and server_scope["private_internal_network"] and
           server_scope["new_database_in_tmpfs"] and not server_scope["public_teacher_entry_changed"] and
           not server_scope["public_https_path_exercised"], "The two installations or their stated scope differs")
    insist(all(flag is True for key, flag in server_roles.items() if key != "前台报告正文HTTP状态") and
           server_roles["前台报告正文HTTP状态"] == 403 and server_trip["status"] == "SCHEDULED",
           "Hosted role projections differ from the report")
    server_facts = ["香港服务器", server_trip["followup_visit"][-8:], server_trip["followup_start"][:16].replace("T", ""),
                    str(server_roles["前台报告正文HTTP状态"]), "公网入口仍为原版本"]
    insist(all(fact in server_page for fact in server_facts), "Hosted follow-up facts missing from section 5.10")
    insist(server_trip["source_visit"] != site_run["original"]["number"] and
           server_trip["followup_visit"][-8:] not in site_pages and site_run["followup"]["number"] not in server_page,
           "The two encounters have been mixed")
    scope = observed["integration"]
    insist(scope["application_commit"][:12] in engineering, "Accepted application version missing")
    for chain in (scope["copy_a"]["chain"], scope["copy_b"]["chain"], scope["read_only"]["existing_chain"]):
        label = "→".join(f"#{number}" for number in chain)
        insist(label in compact, "Missing observed appointment chain " + label)
    insist(len(observed["physical_foreign_keys"]) == observed["physical_fk_count_verified_in_figure_scope"],
           "Foreign-key evidence incomplete")
    toc_start = reader.get_destination_page_number(next(d for d in outline if d.title == "目录"))
    first_chapter = reader.get_destination_page_number(next(d for d in outline if d.title == chapter_names[0]))
    figure_toc = reader.get_destination_page_number(next(d for d in outline if d.title == "图目录"))
    links = [a.get_object() for page in reader.pages[toc_start:figure_toc] for a in page.get("/Annots", [])]
    sections = [value for page in report_pages() for kind, value in runs(page)
                if section_level(kind, value) is not None]
    section_titles = set(sections)
    section_marks = [item for item in bookmarks(reader.outline) if item.title in section_titles]
    insist([item.title for item in section_marks] == sections, "A report section is missing its bookmark")
    listed = section_marks + [item for item in outline if item.title.startswith("附录")]
    insist([a["/Dest"] for a in links] == [item.dest_array for item in listed],
            "A contents link does not reach its section bookmark")
    figure_links = [a.get_object() for page in reader.pages[figure_toc:first_chapter]
                    for a in page.get("/Annots", [])]
    insist(all("·" in text for text in pages[toc_start:first_chapter]),
           "One or more contents pages are missing their dotted leaders")
    expected_destinations = [reader.pages[first_chapter + page - 1].indirect_reference.idnum
                             for _, _, page in figures(report_pages(), include_screens=True)]
    insist([a["/Dest"][0].idnum for a in figure_links] == expected_destinations,
           "One or more figures cannot be opened directly from their contents entry")
    fonts = reader.pages[0]["/Resources"]["/Font"]
    embedded = [str(f.get_object().get("/BaseFont", "")) for f in fonts.values()
                if "/FontFile2" in (f.get_object().get("/FontDescriptor") or {})]
    chinese_fonts = {"Songti", "NotoSerif", "NotoSans"}
    embedded_cjk = sorted({font.split("+")[-1] for font in embedded
                           if any(name in font for name in chinese_fonts)})
    insist(embedded_cjk, "Report must contain embedded CJK glyphs")
    return {"sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "pages": len(pages),
            "chapters": len(chapter_names), "full_case_specifications": len(ids), "contents_links": len(links),
            "body_pages": appendix_start - first_chapter, "appendix_pages": len(pages) - appendix_start,
            "editable_vector_figures": model_count, "diagram_links": len(figure_links),
            "body_figures": figure_count, "body_tables": table_count,
            "snapshot_checked_foreign_keys": physical_edges, "screen_pages": sorted(set(pictures)), "verified_screen_images": len(pictures),
            "embedded_chinese_fonts": embedded_cjk}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", nargs="?", type=Path, default=TARGET)
    report = verify(parser.parse_args().pdf)
    print(json.dumps(report, ensure_ascii=False, indent=2))
