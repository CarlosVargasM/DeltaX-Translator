import ast
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
import tkinter as tk

class ImportTest(unittest.TestCase):
    def test_import(self):
        root = tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        original = tk.Text(root)
        original.insert("1.0", "previous")
        report = Mock()
        dialog = Mock()
        tree = ast.parse(Path(__file__).with_name("main.py").read_text(encoding="utf-8"))
        fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "import_text")
        engine = Mock()
        scope = dict(original=original, report=report, filedialog=dialog, written_engine=engine)
        exec(compile(ast.Module(body=[fn], type_ignores=[]), "main.py", "exec"), scope)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "speech.txt"
            value = "Buenos d\u00edas.\nGracias por su atenci\u00f3n."
            path.write_text(value, encoding="utf-8")
            dialog.askopenfilename.return_value = str(path)
            scope["import_text"]()
            self.assertEqual(original.get("1.0", "end-1c"), value)
            report.assert_not_called()
            engine.reset_context.assert_called_once_with()
            dialog.askopenfilename.return_value = ""
            scope["import_text"]()
            self.assertEqual(original.get("1.0", "end-1c"), value)
            path.write_bytes(b"\xff")
            dialog.askopenfilename.return_value = str(path)
            scope["import_text"]()
            self.assertIsInstance(report.call_args.args[0], UnicodeDecodeError)
            self.assertEqual(original.get("1.0", "end-1c"), value)

if __name__ == "__main__":
    unittest.main()
