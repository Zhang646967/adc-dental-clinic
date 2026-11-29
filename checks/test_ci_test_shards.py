import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts import test_shards


class TestShardsContract(unittest.TestCase):
    def test_inventory_includes_each_new_module_and_counts_test_methods(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'test_sample.py').write_text(
                'class TestSample:\n'
                '    def test_first(self): pass\n'
                '    async def test_second(self): pass\n'
                '    def helper(self): pass\n',
                encoding='utf-8',
            )
            (root / 'fixture.py').write_text('', encoding='utf-8')
            self.assertEqual(test_shards.inventory(root), {'tests.test_sample': 2})
            (root / 'test_new.py').write_text('', encoding='utf-8')
            self.assertEqual(test_shards.inventory(root), {'tests.test_new': 0, 'tests.test_sample': 2})

    def test_django_discoverable_files_outside_flat_inventory_fail_the_gate(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'test_regular.py').touch()
            (root / 'testExtra.py').touch()
            (root / 'nested').mkdir()
            (root / 'nested' / 'test_nested.py').touch()
            with self.assertRaisesRegex(ValueError, 'nested/test_nested.py, testExtra.py'):
                test_shards.inventory(root)

    def test_partition_is_deterministic_and_balances_heavier_modules(self):
        modules = dict(zip('abcdefgh', [12, 8, 6, 4, 3, 2, 1, 1]))
        shards = test_shards.partition(modules, 4)
        self.assertEqual(shards, test_shards.partition(dict(reversed(list(modules.items()))), 4))
        self.assertEqual(sorted(sum(modules[name] for name in shard) for shard in shards), [8, 8, 9, 12])
        test_shards.verify_complete(modules, shards)

    def test_verifier_rejects_missing_duplicate_and_unexpected_modules(self):
        expected = {'a': 2, 'b': 3, 'c': 4}
        with self.assertRaisesRegex(ValueError, r"missing=\['b'\], unexpected=\['x'\], duplicates=\['a'\]"):
            test_shards.verify_complete(expected, [['a'], ['a', 'c', 'x']])

    def test_cli_partition_covers_all_repository_modules(self):
        script = Path(test_shards.__file__).resolve()
        modules = set(test_shards.inventory(test_shards.TESTS_DIR))
        with tempfile.TemporaryDirectory() as unrelated_cwd:
            base = [sys.executable, str(script), '--total', '4']

            def run(*args):
                return subprocess.run([*base, *args], cwd=unrelated_cwd, capture_output=True, text=True)

            report = run('--verify-complete')
            self.assertEqual(report.returncode, 0, report.stderr)
            self.assertIn(f'Verified {len(modules)} modules across 4 shards.', report.stdout)
            assigned = []
            for index in range(1, 5):
                shard = run('--shard', str(index))
                self.assertEqual(shard.returncode, 0, shard.stderr)
                labels = shard.stdout.splitlines()
                self.assertTrue(labels)
                self.assertEqual(labels, sorted(labels))
                assigned.extend(labels)
            self.assertEqual(len(assigned), len(set(assigned)))
            self.assertEqual(set(assigned), modules)
            self.assertNotEqual(run('--shard', '5').returncode, 0)
