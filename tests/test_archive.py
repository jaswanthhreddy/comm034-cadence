from unittest import TestCase
from io import BytesIO
from zipfile import ZipFile
from pathlib import Path
from infra.release import archive, RUNTIME


class Package(TestCase):
    def test_runtime(self):
        root = Path(__file__).resolve().parents[1]
        target = BytesIO()
        rev = archive(target)
        with ZipFile(target) as z:
            self.assertEqual(z.read("revision.txt").decode(), rev)
            self.assertEqual(set(z.namelist()), set(RUNTIME) | {"revision.txt"})
            self.assertFalse(any(n.startswith(("tests/", "infra/", ".")) for n in z.namelist()))
            for name in RUNTIME:
                self.assertEqual(z.read(name), (root/name).read_bytes())
        self.assertTrue((root/"infra/storage/main.tf").is_file())
