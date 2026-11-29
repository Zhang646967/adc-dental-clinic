"""Partition the Django test modules without importing them or starting PostgreSQL."""

import argparse
import ast
from collections import Counter
from pathlib import Path


TESTS_DIR = Path(__file__).resolve().parents[1] / 'tests'


def inventory(directory):
    paths = set(directory.glob('test_*.py'))
    outside_inventory = sorted(
        path.relative_to(directory) for path in directory.rglob('test*.py') if path not in paths
    )
    if outside_inventory:
        names = ', '.join(path.as_posix() for path in outside_inventory)
        raise ValueError(f'Test files outside the flat test_*.py inventory: {names}')
    modules = {}
    for path in sorted(paths):
        source = ast.parse(path.read_bytes(), filename=str(path))
        modules[f'tests.{path.stem}'] = sum(
            isinstance(method, (ast.FunctionDef, ast.AsyncFunctionDef))
            and method.name.startswith('test_')
            for node in source.body if isinstance(node, ast.ClassDef)
            for method in node.body
        )
    if not modules:
        raise ValueError(f'No test modules found in {directory}')
    return modules


def partition(modules, total):
    shards = [[] for _ in range(total)]
    weights = [0] * total
    for module in sorted(modules, key=lambda name: (-modules[name], name)):
        slot = min(range(total), key=lambda index: (weights[index], len(shards[index]), index))
        shards[slot].append(module)
        weights[slot] += max(1, modules[module])
    return [sorted(shard) for shard in shards]


def verify_complete(modules, shards):
    assigned = Counter(module for shard in shards for module in shard)
    missing = sorted(set(modules) - assigned.keys())
    unexpected = sorted(assigned.keys() - set(modules))
    duplicates = sorted(module for module, count in assigned.items() if count > 1)
    if missing or unexpected or duplicates:
        raise ValueError(f'Incomplete partition: missing={missing}, unexpected={unexpected}, duplicates={duplicates}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--shard', type=int, help='print Django test labels for this one-based shard')
    mode.add_argument('--verify-complete', action='store_true', help='verify module coverage and report shard sizes')
    parser.add_argument('--total', type=int, default=4, help='number of shards, default 4')
    args = parser.parse_args()
    if args.total < 1 or (args.shard is not None and not 1 <= args.shard <= args.total):
        parser.error('require --total >= 1 and 1 <= --shard <= --total')

    try:
        modules = inventory(TESTS_DIR)
        shards = partition(modules, args.total)
        verify_complete(modules, shards)
    except ValueError as error:
        parser.exit(1, f'{error}\n')
    if args.verify_complete:
        print(f'Verified {len(modules)} modules across {args.total} shards.')
        for index, shard in enumerate(shards, 1):
            count = sum(modules[module] for module in shard)
            print(f'Shard {index}: {len(shard)} modules, {count} test methods (AST estimate)')
    else:
        labels = shards[args.shard - 1]
        if not labels:
            parser.exit(1, f'Shard {args.shard} has no test modules.\n')
        print('\n'.join(labels))


if __name__ == '__main__':
    main()
