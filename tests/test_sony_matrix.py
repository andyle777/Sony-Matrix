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
        self.assertEqual(len(self.data["systems"]), 13)
        slugs = set(self.matrix.slugs())
        for expected in ("PS1", "PS2", "PS3", "PS4", "PS4-Pro",
                         "PS5", "PS5-Pro", "PSP", "PS-Vita",
                         "PSX", "PS-TV", "PS-Classic", "PocketStation"):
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
        # v0.2: the PSX is also Emotion Engine based.
        self.assertEqual([s["slug"] for s in systems], ["PS2", "PSX"])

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

    # -- v0.2 additions ---------------------------------------------------

    def test_v02_counts(self):
        self.assertEqual(len(self.data["systems"]), 13)
        self.assertEqual(len(self.data["chips"]), 14)

    def test_systems_with_chip_allegrex(self):
        systems = self.matrix.systems_with_chip("Allegrex")
        self.assertEqual([s["slug"] for s in systems], ["PSP"])

    def test_systems_with_chip_media_engine(self):
        systems = self.matrix.systems_with_chip("media-engine")
        self.assertEqual([s["slug"] for s in systems], ["PSP"])

    def test_systems_with_chip_powervr(self):
        systems = self.matrix.systems_with_chip("PowerVR SGX543MP4+")
        self.assertEqual([s["slug"] for s in systems], ["PS-Vita", "PS-TV"])

    def test_systems_with_chip_tempest_engine(self):
        # As curated for v0.2: PS5 only; the Pro attribution was not
        # separately source-verified, so it is deliberately not listed.
        systems = self.matrix.systems_with_chip("Tempest Engine")
        self.assertEqual([s["slug"] for s in systems], ["PS5"])

    def test_systems_with_chip_kraken(self):
        systems = self.matrix.systems_with_chip("kraken")
        self.assertEqual([s["slug"] for s in systems], ["PS5"])

    def test_systems_with_chip_io_processor(self):
        systems = self.matrix.systems_with_chip("I/O Processor (IOP)")
        self.assertEqual([s["slug"] for s in systems], ["PS2"])
        # The IOP is its own chip, not merged into the R3000A entry.
        r3000a = self.matrix.get_chip("mips-r3000a")
        self.assertEqual(r3000a["systems"], ["PS1"])

    def test_compare_psx_ps2(self):
        rows = self.matrix.compare("PSX", "PS2")
        by_attr = {r["attribute"]: r for r in rows}
        self.assertEqual(by_attr["Year"]["a"], 2003)
        self.assertEqual(by_attr["Year"]["b"], 2000)
        self.assertEqual(by_attr["RAM (MB)"]["a"], 32)
        self.assertEqual(by_attr["RAM (MB)"]["b"], 32)
        chips_row = by_attr["Chips"]
        self.assertIn("Emotion Engine", chips_row["a"])
        self.assertIn("Emotion Engine", chips_row["b"])

    def test_pocketstation_retrievable(self):
        by_slug = self.matrix.get_system("PocketStation")
        self.assertEqual(by_slug["name"], "PocketStation")
        by_name = self.matrix.get_system("PocketStation")
        self.assertEqual(by_name["slug"], "PocketStation")
        self.assertEqual(by_slug["form_factor"], "peripheral")
        self.assertEqual(by_slug["year"], 1999)
        # GPU name is null (no GPU) and must surface with its note.
        rows = self.matrix.compare("PocketStation", "PS1")
        gpu = [r for r in rows if r["attribute"] == "GPU"][0]
        self.assertIsNone(gpu["a"])
        self.assertTrue(gpu["a_note"])

    def test_ps_classic_and_ps_tv_present(self):
        classic = self.matrix.get_system("PS-Classic")
        self.assertEqual(classic["year"], 2018)
        self.assertEqual(classic["memory"]["ram_mb"], 1024)
        tv = self.matrix.get_system("PlayStation TV")
        self.assertEqual(tv["slug"], "PS-TV")
        self.assertEqual(tv["memory"]["ram_mb"], 512)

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
