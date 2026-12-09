import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from src.manifest import main


class ManifestCliTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def run_main(self, argv):
        stdout = io.StringIO()
        stderr = io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = main(argv)
        return code, stdout.getvalue(), stderr.getvalue()

    def test_build_then_verify(self) -> None:
        (self.root / 'data.txt').write_text('payload', encoding='utf-8')
        manifest = self.root / 'manifest.txt'
        code, out, err = self.run_main(['build', str(self.root), '--out', str(manifest)])
        self.assertEqual(code, 0)
        self.assertIn('wrote 1 entries', out)
        self.assertEqual(err, '')
        code, out, err = self.run_main(['verify', str(self.root), str(manifest)])
        self.assertEqual(code, 0)
        self.assertIn('manifest verified', out)

    def test_tamper_returns_one(self) -> None:
        target = self.root / 'data.txt'
        target.write_text('payload', encoding='utf-8')
        manifest = self.root / 'manifest.txt'
        self.run_main(['build', str(self.root), '--out', str(manifest)])
        target.write_text('changed', encoding='utf-8')
        code, out, err = self.run_main(['verify', str(self.root), str(manifest)])
        self.assertEqual(code, 1)
        self.assertIn('mismatch: data.txt', err)

    def test_bad_directory_returns_two(self) -> None:
        missing = self.root / 'missing'
        code, out, err = self.run_main(['build', str(missing)])
        self.assertEqual(code, 2)
        self.assertIn('not a directory', err)
