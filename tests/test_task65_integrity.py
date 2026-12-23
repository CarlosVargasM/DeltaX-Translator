import hashlib
import tempfile
import unittest
from pathlib import Path
from translator.local_models import inspect_models, require_files

class Integrity(unittest.TestCase):
    def test_integrity(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"model.bin"
            original=b"model-data"*200000
            expected=hashlib.sha256(original).hexdigest()
            manifest={"model":["model.bin"]}
            checks={"model.bin":expected}
            for label,data,available,missing,corrupt in [
                ("valid",original,True,[],[]),
                ("modified",b"x"+original[1:],False,[],["model.bin"]),
                ("truncated",original[:100],False,[],["model.bin"]),
                ("empty",b"",False,["model.bin"],[]),
                ("missing",None,False,["model.bin"],[])]:
                with self.subTest(label=label):
                    if data is None: p.unlink()
                    else: p.write_bytes(data)
                    self.assertEqual(inspect_models(d,manifest,checks)["model"],dict(available=available,missing=missing,corrupt=corrupt))
                    print("PASS",label)
    def test_loader_guard(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"model.bin"
            p.write_bytes(b"valid")
            checks={str(p):hashlib.sha256(b"valid").hexdigest()}
            require_files([p], checks)
            p.write_bytes(b"invalid")
            with self.assertRaises(ValueError):
                require_files([p], checks)
            p.write_bytes(b"")
            with self.assertRaises(ValueError):
                require_files([p])
            print("PASS loader guard")
if __name__=="__main__": unittest.main()
