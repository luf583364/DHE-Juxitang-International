"""Use explicit module parsing: Node auto-detection is not a reliable syntax gate."""
from pathlib import Path
import shutil
import subprocess
import unittest


class JavaScriptSyntaxTests(unittest.TestCase):
    def test_every_shipped_script_parses_as_a_module(self):
        node = shutil.which('node')
        if node is None and Path('E:/node/node.exe').is_file():
            node = 'E:/node/node.exe'
        if node is None:
            self.skipTest('Node is required for the separate JavaScript syntax gate.')
        root = Path(__file__).resolve().parent.parent
        for file in (root / 'static').rglob('*.js'):
            with self.subTest(script=str(file.relative_to(root))):
                result = subprocess.run([node, '--input-type=module', '--check'],
                    input=file.read_text(encoding='utf-8'), text=True, encoding='utf-8', capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr)
