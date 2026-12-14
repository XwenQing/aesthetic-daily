"""Check the seven GitHub catalogues against the exhibition shown on Pages."""
import json
import re
import struct
import unittest
from pathlib import Path

GALLERY = Path(__file__).resolve().parents[1] / "docs" / "exhibition"


class ExhibitionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        script = (GALLERY / "catalog.js").read_text(encoding="utf-8")
        cls.catalogue = json.loads(script.split("=", 1)[1].strip().rstrip(";"))

    def test_four_full_size_images(self):
        files = self.catalogue["files"]
        self.assertEqual(len(set(files)), 4)
        self.assertEqual(sorted(files), sorted(p.name for p in (GALLERY / "images").glob("*.png")))
        for filename in files:
            with (GALLERY / "images" / filename).open("rb") as image:
                header = image.read(24)
            self.assertEqual(header[:8], b"\x89PNG\r\n\x1a\n")
            self.assertEqual(struct.unpack(">II", header[16:24]), (3376, 1440))

    def test_all_languages_match_the_github_catalogues(self):
        translations = self.catalogue["translations"]
        self.assertEqual(set(translations), {"zh", "en", "ja", "ko", "fr", "es", "de"})
        for code, copy in translations.items():
            with self.subTest(code=code):
                path = GALLERY / ("README.md" if code == "zh" else code + ".md")
                doc = path.read_text(encoding="utf-8")
                self.assertEqual(copy["ui"].keys(), translations["zh"]["ui"].keys())
                self.assertTrue(all(copy["ui"].values()))
                self.assertIn(copy["title"], doc)
                self.assertIn(copy["intro"], doc)
                self.assertEqual(len(copy["works"]), 4)
                for i, (title, text, alt) in enumerate(copy["works"]):
                    file = self.catalogue["files"][i]
                    self.assertIn(f"## {i+1:02d}　{title}", doc)
                    self.assertIn(f"![{alt}](images/{file})", doc)
                    self.assertIn(text, doc)
                    self.assertIn(f"?lang={code}&work={i+1})", doc)
                for link in re.findall(r"\]\(([^)]+)\)", doc):
                    if not link.startswith("https://"):
                        self.assertTrue((GALLERY / link).is_file(), link)
