import tempfile
import unittest
from pathlib import Path

from src.manifest import (
    ManifestError,
    build_manifest,
    parse_manifest,
    render_manifest,
    verify_manifest,
    write_manifest,
)


class ManifestBuildTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / 'b.txt').write_text('beta', encoding='utf-8')
        (self.root / 'a.txt').write_text('alpha', encoding='utf-8')
        (self.root / 'nested').mkdir()
        (self.root / 'nested' / 'c.txt').write_text('gamma', encoding='utf-8')

    def test_build_sorts_paths(self) -> None:
        entries = build_manifest(self.root, self.root / 'manifest.txt')
        self.assertEqual(
            [path for _, path in entries],
            ['a.txt', 'b.txt', 'nested/c.txt'],
        )

    def test_manifest_excludes_output_file(self) -> None:
        output = self.root / 'manifest.txt'
        output.write_text('old', encoding='utf-8')
        entries = build_manifest(self.root, output)
        self.assertNotIn('manifest.txt', [path for _, path in entries])

    def test_write_manifest_creates_parent(self) -> None:
        output = self.root / 'reports' / 'manifest.txt'
        entries = write_manifest(self.root, output)
        self.assertEqual(len(entries), 3)
        self.assertTrue(output.is_file())

    def test_render_round_trip(self) -> None:
        entries = build_manifest(self.root, self.root / 'manifest.txt')
        parsed = parse_manifest(render_manifest(entries))
        self.assertEqual(parsed, entries)


class ManifestVerifyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / 'data.bin').write_bytes(b'payload')
        self.manifest = self.root / 'manifest.txt'
        write_manifest(self.root, self.manifest)

    def test_clean_manifest(self) -> None:
        self.assertEqual(verify_manifest(self.root, self.manifest), [])

    def test_detects_mismatch(self) -> None:
        (self.root / 'data.bin').write_bytes(b'changed')
        self.assertEqual(
            verify_manifest(self.root, self.manifest),
            ['mismatch: data.bin'],
        )

    def test_detects_missing_file(self) -> None:
        (self.root / 'data.bin').unlink()
        self.assertEqual(
            verify_manifest(self.root, self.manifest),
            ['missing: data.bin'],
        )

    def test_detects_unlisted_file(self) -> None:
        (self.root / 'extra.txt').write_text('extra', encoding='utf-8')
        self.assertEqual(
            verify_manifest(self.root, self.manifest),
            ['unlisted: extra.txt'],
        )


class ManifestParseTests(unittest.TestCase):
    def test_rejects_short_digest(self) -> None:
        newline = chr(10)
        with self.assertRaises(ManifestError):
            parse_manifest(f'abc  file.txt{newline}')

    def test_rejects_absolute_path(self) -> None:
        digest = '0' * 64
        newline = chr(10)
        with self.assertRaises(ManifestError):
            parse_manifest(f'{digest}  /tmp/file.txt{newline}')

    def test_rejects_parent_path(self) -> None:
        digest = '0' * 64
        newline = chr(10)
        with self.assertRaises(ManifestError):
            parse_manifest(f'{digest}  ../file.txt{newline}')

    def test_rejects_duplicate_path(self) -> None:
        digest = '0' * 64
        newline = chr(10)
        text = f'{digest}  file.txt{newline}{digest}  file.txt{newline}'
        with self.assertRaises(ManifestError):
            parse_manifest(text)
