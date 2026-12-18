"""Verify the approved standalone UML sheets, independent of report pagination."""
import argparse
import csv
import json
import re
from collections import Counter
from hashlib import sha256
from pathlib import Path
from unicodedata import normalize
from zipfile import ZipFile

from pypdf import PdfReader

from verify_report import legal_fk_edges


HERE = Path(__file__).resolve().parent
ASTAH = HERE / 'astah'
SIGNED_HASH = 'd36b4d1ac3e8f55f333fbaba1c4a665bf6acfc98619b909123ab649470634a1d'
FIGURE_NUMBER = re.compile(r'图\s*\d+\s*[-‐‑‒–—−]\s*\d+')


def load(path):
    return json.loads(path.read_bytes())


def rows(name):
    with (ASTAH / name).open(encoding='utf-8', newline='') as stream:
        return list(csv.reader(stream, delimiter='\t'))


def compact(value):
    return re.sub(r'\s+', '', normalize('NFKC', value))


def verify_assets(inventory):
    captions = set()
    text = {}
    projects = set()
    for key, entry in inventory.items():
        project = ASTAH / entry['project']
        pdf = HERE / 'figures' / f'{key}.pdf'
        assert sha256(project.read_bytes()).hexdigest() == entry['project_sha256'], project
        assert sha256(pdf.read_bytes()).hexdigest() == entry['pdf_sha256'], pdf
        if project not in projects:
            with ZipFile(project) as bundle:
                assert any('EntityStore' in name for name in bundle.namelist()), project
            projects.add(project)
        doc = PdfReader(pdf)
        assert len(doc.pages) == 1 and not doc.pages[0].images, key
        raw_text = doc.pages[0].extract_text()
        numbered_title = FIGURE_NUMBER.search(normalize('NFKC', raw_text))
        assert numbered_title is None, f'{pdf.name}: hard-coded figure number {numbered_title[0]}'
        extracted = compact(raw_text)
        assert extracted and '\ufffd' not in extracted, key
        text[key] = extracted
        caption = entry['planned_figure']
        assert caption not in captions, caption
        captions.add(caption)
        if entry['kind'] in {'business-use-case', 'system-use-case'}:
            assert compact(raw_text.splitlines()[0]) == compact(f'uc {entry["native_diagram"]}'), key
            assert not re.match(r'^图\s*\d', entry['native_diagram']), key
            for goal in entry['goals']:
                assert compact(goal['name']) in extracted, (key, goal['name'])
                assert all(compact(actor) in extracted for actor in goal['actors']), key
        if entry['kind'] in {'business-sequence', 'analysis-sequence'}:
            assert extracted.startswith('sd'), key
        if entry['kind'] == 'state':
            assert extracted.startswith(compact(f'stm {entry["native_diagram"]}')), key
    expected = Counter({'business-use-case': 1, 'business-sequence': 10, 'system-use-case': 8,
                        'analysis-class': 11, 'analysis-sequence': 7, 'state': 14,
                        'dependency': 1, 'deployment': 1, 'physical-er': 16})
    assert Counter(entry['kind'] for entry in inventory.values()) == expected
    assert len(projects) == 7
    assert Counter(entry['planned_figure'].split('-')[0] for entry in inventory.values()) == {
        '2': 11, '3': 8, '4': 31, '5': 19,
    }
    return text


def verify_traces(inventory, text):
    cases = {case['id'] for case in load(HERE / '用例目录.json')}
    assert len(cases - {'SF-01'}) == 176 and 'SF-01' in cases
    inbound = [(r[0], r[1], r[3], r[4]) for r in rows('业务序列责任.tsv')
               if len(r) == 6 and r[2] == 'ADC口腔门诊信息系统' and r[5] == 'call']
    mapped = rows('业务序列与系统用例核对.tsv')[1:]
    assert len(inbound) == len(mapped) == 34
    assert inbound == [(key, sender, operation, args) for key, sender, _, operation, args, _, _ in mapped]
    for key, _, actor, operation, _, target, case in mapped:
        assert case in cases and inventory[target]['kind'] == 'system-use-case'
        matches = [g for g in inventory[target]['goals'] if g['name'] == operation and actor in g['actors']]
        assert len(matches) == 1, (key, actor, operation, target)
        assert compact(operation) in text[key] and compact(operation) in text[target], operation

    sequences = rows('分析序列责任.tsv')[1:]
    operations = rows('分析类操作.tsv')[1:]
    assert len(sequences) == 62 and len(operations) == 60
    assert {tuple(row[3:8]) for row in sequences} == {tuple(row[:5]) for row in operations}
    assert len({row[0] for row in sequences}) == 7
    class_text = [text[key] for key, entry in inventory.items() if entry['kind'] == 'analysis-class']
    for key, _, receiver, classifier, operation, _, _, kind, ids in sequences:
        assert kind in {'call', 'create'} and receiver.endswith(':' + classifier)
        assert all(case in cases for case in re.findall(r'SU-\d+', ids)), ids
        assert compact(operation) in text[key], (key, operation)
        assert any(compact(operation) in rendered for rendered in class_text), operation


def verify_use_case_roles(inventory):
    def actors(key):
        return {actor for goal in inventory[key]['goals'] for actor in goal['actors']}

    overview = actors('3')
    details = {key for key, entry in inventory.items() if entry['kind'] == 'system-use-case'} - {'3'}
    detailed_actors = set().union(*(actors(key) for key in details))
    assert overview - {'医疗代理人'} <= detailed_actors
    assert not (overview | detailed_actors) & {
        '患者本人', '预约代办', '医疗代理', '复核店长', '复核财务', '审方／发药药师', '临床护理',
    }
    for key, expected in {
        'b-ledger-use': {'独立复核财务'},
        'b-access-use': {'独立复核店长', '技术管理员'},
        'b-clinical-use': {'独立审核医师'},
    }.items():
        assert expected <= actors(key) & overview


def main(baseline_pdf=None):
    inventory = load(ASTAH / 'models.json')
    text = verify_assets(inventory)
    verify_traces(inventory, text)
    verify_use_case_roles(inventory)
    assert inventory['8']['planned_figure'] == '2-11'
    assert inventory['a-core-domain']['planned_figure'] == '4-1'
    assert inventory['a-qr-state']['planned_figure'] == '5-19'
    assert all(compact(term) in text['a-core-domain'] for term in (
        '患者', '门诊', '医师', '出诊时段', '就诊预约', '原约', '后继约', '资源占用', '接诊',
        '检查记录版本', '治疗方案', '处方', '结算单', '/待付余额', '资金凭据', '收款凭据', '退款凭据', '预收凭据',
    ))
    er_views = load(ASTAH / 'er-views.json')
    for key, view in er_views.items():
        assert view['number'] == inventory[key]['planned_figure'], (key, view['number'])
        assert view['title'] == f"图 {inventory[key]['planned_figure']}　{inventory[key]['title']}", (key, view['title'])
    foreign_keys = legal_fk_edges(er_views, load(ASTAH / 'pg17.8-schema.json'))
    assert foreign_keys == 90
    result = {
        'standalone_vector_models': len(inventory),
        'unnumbered_vector_models': len(text),
        'review_candidates': sum(entry['stage1_status'] == '审图候选' for entry in inventory.values()),
        'native_projects_with_entity_store': 7,
        'exact_business_message_matches': 34,
        'detailed_case_refs': len({row[-1] for row in rows('业务序列与系统用例核对.tsv')[1:]}),
        'analysis_command_messages': 62, 'typed_analysis_operations': 60,
        'state_machines': 14, 'physical_er': 16, 'postgres_17_8_foreign_keys': foreign_keys,
    }
    if baseline_pdf is not None:
        assert sha256(baseline_pdf.read_bytes()).hexdigest() == SIGNED_HASH
        assert len(PdfReader(baseline_pdf).pages) == 286
        result['historical_baseline_sha256'] = SIGNED_HASH
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--baseline-pdf', type=Path, help='Optionally verify the historical 286-page PDF')
    main(cli.parse_args().baseline_pdf)
