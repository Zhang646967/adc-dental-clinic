"""Verify declared update files without touching settings, credentials or database.
Checksums detect partial/corrupt copies, not publisher authenticity.
"""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]

# Production Python application and configuration packages whose tracked modules
# must all be declared in UPDATE_MANIFEST.json (prevents blind spots such as an
# imported module being omitted from the manifest).
MANAGED_PYTHON_DIRS = (
    'accounts',
    'adc_core',
    'assistants',
    'care',
    'clinical',
    'config',
    'coordination',
    'equipment',
    'finance',
    'guidance',
    'insurance',
    'notifications',
    'operations',
    'patients',
    'portal',
    'reception',
    'registry',
    'scheduling',
    'supplies',
    'workspaces',
)
MANAGED_ROOT_PYTHON_FILES = ('manage.py',)


def managed_python_files(root=ROOT):
    """Return sorted POSIX paths of all managed production .py files under root.

    Uses `git ls-files` inside a Git checkout so untracked local scratch files do
    not cause false positives while every tracked module is enforced; falls back
    to filesystem traversal in extracted source archives (without .git).
    """
    targets = [name for name in MANAGED_ROOT_PYTHON_FILES if (root / name).is_file()]
    targets += [d for d in MANAGED_PYTHON_DIRS if (root / d).is_dir()]
    if not targets:
        return []
    if (root / '.git').exists():
        try:
            proc = subprocess.run(
                ['git', '-C', str(root), 'ls-files', '-z', '--', *targets],
                capture_output=True,
                check=False,
            )
            if proc.returncode == 0:
                entries = [
                    item.decode('utf-8')
                    for item in proc.stdout.split(b'\x00')
                    if item
                ]
                return sorted(path for path in entries if path.endswith('.py'))
        except OSError:
            pass
    found = []
    for name in MANAGED_ROOT_PYTHON_FILES:
        if (root / name).is_file():
            found.append(name)
    for dirname in MANAGED_PYTHON_DIRS:
        base = root / dirname
        if not base.is_dir():
            continue
        for file_path in base.rglob('*.py'):
            rel = file_path.relative_to(root)
            if '__pycache__' in rel.parts:
                continue
            found.append(rel.as_posix())
    return sorted(found)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        '--archive',
        action='store_true',
        help='Also verify the complete checkout, including host-only historical evidence.',
    )
    args = parser.parse_args()
    manifest = json.loads((ROOT / 'UPDATE_MANIFEST.json').read_text(encoding='utf-8'))
    failures = []
    manifest_files = dict(manifest['files'])
    declared = dict(manifest_files)
    if args.archive:
        seen = set()
        for line in (ROOT / 'CHECKSUMS.sha256').read_text(encoding='utf-8').splitlines():
            expected, name = line.split('  ', 1)
            if name in seen or (name in declared and declared[name] != expected):
                failures.append('conflicting archive entry')
                continue
            seen.add(name)
            declared[name] = expected
    for name, expected in declared.items():
        rel = PurePosixPath(name)
        if rel.is_absolute() or '..' in rel.parts or not re.fullmatch('[0-9a-f]{64}', expected):
            failures.append('unsafe path')
            continue
        path = ROOT.joinpath(*rel.parts)
        if not path.is_file():
            failures.append(name + ': missing')
            continue
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            failures.append(name + ': differs')
    managed = managed_python_files(ROOT)
    for name in managed:
        if name not in manifest_files:
            failures.append(name + ': undeclared managed python file (missing from UPDATE_MANIFEST.json)')
    if failures:
        print('Update verification FAILED. Preserve local changes; do not force-overwrite them.')
        for name in failures:
            print(name)
        return 1
    print(f"Verified {len(manifest['files'])} declared files for {manifest['target']}.")
    print(
        f'Verified reverse completeness across {len(managed)} managed Python files '
        f'in {len(MANAGED_PYTHON_DIRS)} application directories.'
    )
    if args.archive:
        print(f'Verified {len(declared)} complete archive entries, including retained host-only evidence.')
    print('This is file-integrity verification only, not a Django/database test or digital signature.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
