import io
import unittest
from contextlib import redirect_stdout

from sony_matrix import schema
from sony_matrix.cli import main as cli_main
from sony_matrix.matrix import Matrix


class DatasetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = schema.load()
        cls.matrix = Matrix(cls.data)

    def test_dataset_loads_and_validates(self):
        self.assertEqual(len(self.data["systems"]), 9)
        slugs = set(self.matrix.slugs())
        for expected in ("PS1", "PS2", "PS3", "PS4", "PS4-Pro",
                         "PS5", "PS5-Pro", "PSP", "PS-Vita"):
            self.assertIn(expected, slugs)

    def test_referential_integrity_holds(self):
        # schema.load already enforces it; assert it explicitly both ways.
        chips = {c["id"]: c for c in self.data["chips"]}
        for system in self.data["systems"]:
            for chip_id in system["chips"]:
                self.assertIn(system["slug"], chips[chip_id]["systems"])
        for chip in self.data["chips"]:
            for slug in chip["systems"]:
                system = self.matrix.get_system(slug)
                self.assertIn(chip["id"], system["chips"])

    def test_compare_returns_both_systems_for_shared_attributes(self):
        rows = self.matrix.compare("PS3", "PS4-Pro")
        by_attr = {r["attribute"]: r for r in rows}
        self.assertEqual(by_attr["Year"]["a"], 2006)
        self.assertEqual(by_attr["Year"]["b"], 2016)
        self.assertEqual(by_attr["RAM (MB)"]["a"], 512)
        self.assertEqual(by_attr["RAM (MB)"]["b"], 8192)
        for row in rows:
            self.assertIn("a", row)
            self.assertIn("b", row)

    def test_systems_with_chip_cell(self):
        systems = self.matrix.systems_with_chip("Cell Broadband Engine")
        self.assertEqual([s["slug"] for s in systems], ["PS3"])

    def test_systems_with_chip_emotion_engine(self):
        systems = self.matrix.systems_with_chip("emotion-engine")
        self.assertEqual([s["slug"] for s in systems], ["PS2"])

    def test_chip_index(self):
        index = self.matrix.chip_index()
        self.assertIn("cell-broadband-engine", index)
        self.assertIn("graphics-synthesizer", index)

    def test_null_attribute_handling(self):
        # PS3 CPU cores is null by design (heterogeneous PPE+SPE).
        rows = self.matrix.compare("PS3", "PS4")
        cores = [r for r in rows if r["attribute"] == "CPU cores"][0]
        self.assertIsNone(cores["a"])
        self.assertTrue(cores["a_note"])  # note surfaced, no crash
        coverage = self.matrix.coverage()
        self.assertTrue(any(e["slug"] == "PS3" and e["attribute"] == "CPU cores"
                            for e in coverage))
        # Every coverage entry must carry a reason.
        for entry in coverage:
            self.assertTrue(entry["note"])

    def test_no_part_numbers_recorded(self):
        # v0.1 policy: no chip part number unless source-verified.
        for chip in self.data["chips"]:
            self.assertIsNone(chip["part_number"])

    def test_cli_show_smoke(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = cli_main(["show", "PS3"])
        self.assertEqual(code, 0)
        out = buf.getvalue()
        self.assertIn("PlayStation 3", out)
        self.assertIn("Cell Broadband Engine", out)


if __name__ == "__main__":
    unittest.main()
