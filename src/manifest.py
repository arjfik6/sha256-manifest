'''Build and verify SHA-256 manifests for directory transfers.'''

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path
from typing import Iterable, List, Optional, Sequence, Tuple

CHUNK_SIZE = 1024 * 1024
DEFAULT_MANIFEST = 'manifest.txt'


class ManifestError(Exception):
    '''Raised when a manifest or directory cannot be processed.'''


def sha256_file(path: Path) -> str:
    '''Return the lowercase SHA-256 hex digest for a file.'''
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        for chunk in iter(lambda: handle.read(CHUNK_SIZE), b''):
            digest.update(chunk)
    return digest.hexdigest()


def iter_files(root: Path, skip: set[Path]) -> Iterable[Path]:
    '''Yield regular files below root in deterministic path order.'''
    for path in sorted(root.rglob('*')):
        if path.is_file() and path.resolve() not in skip:
            yield path


def build_manifest(root: Path, out: Path) -> List[Tuple[str, str]]:
    '''Return digest and relative path pairs for files below root.'''
    root = root.resolve()
    if not root.is_dir():
        raise ManifestError(f'not a directory: {root}')
    out_path = out.resolve()
    entries: List[Tuple[str, str]] = []
    for path in iter_files(root, {out_path}):
        relative = path.relative_to(root).as_posix()
        entries.append((sha256_file(path), relative))
    entries.sort(key=lambda item: item[1])
    return entries


def render_manifest(entries: Sequence[Tuple[str, str]]) -> str:
    '''Render entries as digest and relative path lines.'''
    newline = chr(10)
    return ''.join(f'{digest}  {relative}{newline}' for digest, relative in entries)


def write_manifest(root: Path, out: Path) -> List[Tuple[str, str]]:
    '''Build a manifest and write it to out.'''
    entries = build_manifest(root, out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_manifest(entries), encoding='utf-8')
    return entries


def parse_manifest(text: str) -> List[Tuple[str, str]]:
    '''Parse manifest text and reject malformed or unsafe entries.'''
    entries: List[Tuple[str, str]] = []
    seen: set[str] = set()
    for line_number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        parts = line.split('  ', 1)
        if len(parts) != 2:
            raise ManifestError(f'line {line_number}: expected two spaces')
        digest, relative = parts
        if len(digest) != 64 or any(char not in '0123456789abcdef' for char in digest):
            raise ManifestError(f'line {line_number}: invalid digest')
        candidate = Path(relative)
        if not relative or candidate.is_absolute() or '..' in candidate.parts:
            raise ManifestError(f'line {line_number}: unsafe path')
        normalized = candidate.as_posix()
        if normalized in seen:
            raise ManifestError(f'line {line_number}: duplicate path')
        seen.add(normalized)
        entries.append((digest, normalized))
    return entries


def verify_manifest(root: Path, manifest_path: Path) -> List[str]:
    '''Return human-readable problems found while checking a manifest.'''
    root = root.resolve()
    manifest_path = manifest_path.resolve()
    if not root.is_dir():
        raise ManifestError(f'not a directory: {root}')
    entries = parse_manifest(manifest_path.read_text(encoding='utf-8'))
    problems: List[str] = []
    listed: set[Path] = set()
    for digest, relative in entries:
        target = root / relative
        listed.add(target.resolve())
        if not target.is_file():
            problems.append(f'missing: {relative}')
            continue
        if sha256_file(target) != digest:
            problems.append(f'mismatch: {relative}')
    for path in iter_files(root, {manifest_path}):
        if path.resolve() not in listed:
            problems.append(f'unlisted: {path.relative_to(root).as_posix()}')
    return problems


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    '''Parse command line arguments.'''
    parser = argparse.ArgumentParser(
        prog='manifest',
        description='Build or verify a SHA-256 manifest for a directory.',
    )
    subparsers = parser.add_subparsers(dest='command', required=True)
    build = subparsers.add_parser('build', help='write a manifest')
    build.add_argument('root', type=Path, help='directory to scan')
    build.add_argument('--out', type=Path, default=Path(DEFAULT_MANIFEST))
    verify = subparsers.add_parser('verify', help='check a manifest')
    verify.add_argument('root', type=Path, help='directory to check')
    verify.add_argument('manifest', type=Path, help='manifest file')
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    '''Run the command line interface and return an exit code.'''
    args = parse_args(argv)
    try:
        if args.command == 'build':
            entries = write_manifest(args.root, args.out)
            print(f'wrote {len(entries)} entries to {args.out}')
            return 0
        problems = verify_manifest(args.root, args.manifest)
        if problems:
            for problem in problems:
                print(problem, file=sys.stderr)
            return 1
        print('manifest verified')
        return 0
    except (OSError, ManifestError) as exc:
        print(f'error: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
