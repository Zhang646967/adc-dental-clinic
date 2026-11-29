import json
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from unittest import TestCase


ROOT = Path(__file__).resolve().parents[1]
COMPOSE = (ROOT / 'compose.verify.yaml').read_text(encoding='utf-8')
IGNORE = (ROOT / '.dockerignore').read_text(encoding='utf-8')
REVIEW_ROOTS = {
    '.agents', '.specify', 'checks', 'clients', 'docs', 'evidence_v09a4',
    'history', 'specs', 'tests', '课程报告',
}


class VerifyDockerContextTests(TestCase):
    def test_verify_source_allowlist_matches_production_exclusions(self):
        contexts = dict(re.findall(r'^        (\w+): \./([^\n]+)$', COMPOSE, re.M))
        mounts = dict(re.findall(r'--mount=type=bind,from=(\w+),target=/verification/([^,]+),ro', COMPOSE))
        self.assertEqual(contexts, mounts)
        self.assertEqual(set(contexts.values()), REVIEW_ROOTS)
        self.assertTrue({name + '/' for name in REVIEW_ROOTS} <= set(IGNORE.splitlines()))
        self.assertTrue({'*.docx', '*.drawio'} <= set(IGNORE.splitlines()))
        self.assertIn('dockerfile_inline: |', COMPOSE)
        self.assertNotIn('Dockerfile.production', COMPOSE)
        self.assertEqual(re.findall(r'^      - (\./[^\n]+:/[^\n]+)$', COMPOSE, re.M),
                         ['./evidence/verification:/evidence'])

    def test_all_release_paths_have_a_verification_context(self):
        manifest = json.loads((ROOT / 'UPDATE_MANIFEST.json').read_text(encoding='utf-8'))
        for name in manifest['files']:
            path = PurePosixPath(name)
            with self.subTest(path=name):
                if path.suffix in ('.docx', '.drawio'):
                    self.assertIn(path.parts[0], REVIEW_ROOTS)
                self.assertTrue((ROOT / path).is_file())

    def test_verification_overlay_keeps_artifacts_and_filters_private_files(self):
        script = COMPOSE.split("<<'PY'\n", 1)[1].split('\n        PY', 1)[0]
        script = '\n'.join(line[8:] for line in script.splitlines())
        public = ['checks/test_example.py', 'tests/test_example.py',
                  'clients/wechat/miniprogram/app.json', 'docs/schema_manifest.json',
                  'docs/model.drawio', 'history/report.docx', '课程报告/report.pdf']
        private = ['checks/.env.local', 'tests/id.pem', 'clients/node_modules/private.json',
                   'docs/.rc/credentials.txt', 'history/archive.tar.age', '课程报告/scratch.log']
        with TemporaryDirectory() as tmp:
            source = Path(tmp) / 'source'
            target = Path(tmp) / 'app'
            target.mkdir()
            (target / '.dockerignore').write_text(IGNORE, encoding='utf-8')
            for relative in public + private:
                path = source / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.touch()
            subprocess.run([sys.executable, '-', str(source), str(target)], input=script,
                           text=True, check=True, capture_output=True)
            self.assertTrue(all((target / name).is_file() for name in public))
            self.assertFalse(any((target / name).exists() for name in private))
