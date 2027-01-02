import copy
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
        self.assertEqual(len(self.data["systems"]), 16)
        slugs = set(self.matrix.slugs())
        for expected in ("PS1", "PS2", "PS3", "PS4", "PS4-Pro",
                         "PS5", "PS5-Pro", "PSP", "PS-Vita",
                         "PSX", "PS-TV", "PS-Classic", "PocketStation",
                         "PS-Portal", "PS-VR", "PS-VR2"):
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
        # v0.2 baseline was 13 systems / 14 chips; v0.3 and v0.4
        # supersede it (see test_v03_counts / test_v04_counts). Kept
        # as the historical marker, updated to the current counts so
        # the suite stays green.
        self.assertEqual(len(self.data["systems"]), 16)
        self.assertEqual(len(self.data["chips"]), 16)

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
        # v0.3 (M2): Sony's official PS5 Pro product page lists Tempest
        # 3D AudioTech, source-verifying the Pro attribution.
        systems = self.matrix.systems_with_chip("Tempest Engine")
        self.assertEqual([s["slug"] for s in systems], ["PS5", "PS5-Pro"])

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

    # -- v0.3 additions ---------------------------------------------------

    def test_v03_counts(self):
        # v0.3 baseline was 14 systems / 16 chips; v0.4 supersedes it
        # (see test_v04_counts). Historical marker, counts updated.
        self.assertEqual(len(self.data["systems"]), 16)
        self.assertEqual(len(self.data["chips"]), 16)

    def test_neo_chip_for_ps4_pro(self):
        # M1: Neo SoC entry; PS4-Pro chips list no longer empty.
        neo = self.matrix.get_chip("neo")
        self.assertEqual(neo["name"], "Neo")
        self.assertEqual(neo["kind"], "SoC (codename)")
        self.assertEqual(neo["designer"], "AMD for Sony Interactive Entertainment")
        self.assertEqual(neo["systems"], ["PS4-Pro"])
        self.assertIsNone(neo["part_number"])
        systems = self.matrix.systems_with_chip("neo")
        self.assertEqual([s["slug"] for s in systems], ["PS4-Pro"])
        self.assertEqual(self.matrix.get_system("PS4-Pro")["chips"], ["neo"])

    def test_tempest_engine_in_ps5_pro_chip_list(self):
        # M2, system side of the cross-reference.
        self.assertIn("tempest-engine",
                      self.matrix.get_system("PS5-Pro")["chips"])
        # M5 is HOLD: Kraken must stay PS5 only.
        self.assertEqual(self.matrix.get_chip("kraken")["systems"], ["PS5"])

    def test_ps5_pro_tflops(self):
        # M3: 16.7 TFLOPS from Sony's official PS5 Pro specifications;
        # GPU clock stays null with a reason.
        gpu = self.matrix.get_system("PS5-Pro")["gpu"]
        self.assertEqual(gpu["tflops"], 16.7)
        self.assertIsNone(gpu["clock_mhz"])
        self.assertIn("16.7", gpu["notes"])

    def test_mediatek_chip_for_ps_classic(self):
        # M4: MT8167A entry; PS-Classic chips list no longer empty.
        chip = self.matrix.get_chip("mediatek-mt8167a")
        self.assertEqual(chip["name"], "MediaTek MT8167A")
        self.assertEqual(chip["kind"], "SoC")
        self.assertEqual(chip["designer"], "MediaTek")
        self.assertEqual(chip["systems"], ["PS-Classic"])
        self.assertIsNone(chip["part_number"])
        self.assertEqual(self.matrix.get_system("PS-Classic")["chips"],
                         ["mediatek-mt8167a"])

    def test_playstation_portal_row(self):
        # M6: source-grade facts only; chip identification labelled
        # teardown-grade and UNCONFIRMED; gaps null with reasons.
        portal = self.matrix.get_system("PS-Portal")
        self.assertEqual(portal["name"], "PlayStation Portal")
        self.assertEqual(portal["year"], 2023)
        self.assertEqual(portal["form_factor"], "handheld")
        self.assertIn("UNCONFIRMED", portal["cpu"]["name"])
        self.assertIn("teardown-grade", portal["cpu"]["name"])
        self.assertIsNone(portal["cpu"]["clock_mhz"])
        self.assertTrue(portal["cpu"]["notes"])
        self.assertIsNone(portal["memory"]["ram_mb"])
        self.assertTrue(portal["memory"]["notes"])
        self.assertIn("Remote Play", portal["notes"])
        self.assertIn("8-inch 1080p", portal["notes"])
        self.assertEqual(portal["chips"], [])
        coverage = self.matrix.coverage()
        portal_entries = [e for e in coverage if e["slug"] == "PS-Portal"]
        self.assertTrue(portal_entries)
        for entry in portal_entries:
            self.assertTrue(entry["note"])

    def test_process_nm_on_every_chip(self):
        # M7: key present on every chip; sourced values only.
        expected = {
            "emotion-engine": 250,
            "cell-broadband-engine": 90,
            "rsx-reality-synthesizer": 90,
            "liverpool": 28,
            "oberon": 7,
            "allegrex": 90,
        }
        for chip in self.data["chips"]:
            self.assertIn("process_nm", chip)
            if chip["id"] in expected:
                self.assertEqual(chip["process_nm"], expected[chip["id"]],
                                 chip["id"])
            else:
                self.assertIsNone(chip["process_nm"], chip["id"])
                self.assertTrue(chip["notes"])  # reason in notes
        # Viola explicitly stays null (teardown-grade reporting only).
        self.assertIsNone(self.matrix.get_chip("viola")["process_nm"])

    def test_architecture_family_on_every_chip(self):
        # M8: key present on every chip; sourced families only.
        for chip in self.data["chips"]:
            self.assertIn("architecture_family", chip)
            if chip["architecture_family"] is None:
                self.assertTrue(chip["notes"])  # reason in notes
        self.assertIn("GCN 2", self.matrix.get_chip("liverpool")["architecture_family"])
        self.assertIn("Polaris", self.matrix.get_chip("neo")["architecture_family"])
        self.assertIn("RDNA 2", self.matrix.get_chip("oberon")["architecture_family"])
        self.assertEqual(self.matrix.get_chip("powervr-sgx543mp4plus")["architecture_family"],
                         "PowerVR SGX")

    def test_family_queries(self):
        # M8: family is queryable, at chip and system level.
        mips = self.matrix.chips_with_family("MIPS")
        self.assertEqual({c["id"] for c in mips},
                         {"mips-r3000a", "allegrex", "io-processor"})
        zen2 = self.matrix.chips_with_family("Zen 2")
        self.assertEqual({c["id"] for c in zen2}, {"oberon", "viola"})
        self.assertEqual({s["slug"] for s in self.matrix.systems_with_family("Zen 2")},
                         {"PS5", "PS5-Pro"})
        self.assertEqual({s["slug"] for s in self.matrix.systems_with_family("PowerVR SGX")},
                         {"PS-Vita", "PS-TV"})
        self.assertEqual({s["slug"] for s in self.matrix.systems_with_family("GCN 4")},
                         {"PS4-Pro"})
        # Null families never match.
        self.assertEqual(self.matrix.chips_with_family("No Such Family"), [])

    def test_new_chip_nulls_in_coverage(self):
        coverage = self.matrix.coverage()
        attrs = {(e["slug"], e["attribute"]) for e in coverage}
        # New chips add policy part-number nulls; unsourced process /
        # family nulls are audited by coverage too.
        self.assertIn(("neo", "Chip part number (Neo)"), attrs)
        self.assertIn(("mediatek-mt8167a", "Chip process node (MediaTek MT8167A)"), attrs)
        self.assertIn(("viola", "Chip process node (Viola)"), attrs)
        # Filled values must not appear as coverage nulls.
        self.assertNotIn(("PS5-Pro", "GPU TFLOPS"), attrs)
        self.assertNotIn(("PS4-Pro", "Chips"), attrs)
        self.assertNotIn(("PS-Classic", "Chips"), attrs)

    def test_cli_show_smoke(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = cli_main(["show", "PS3"])
        self.assertEqual(code, 0)
        out = buf.getvalue()
        self.assertIn("PlayStation 3", out)
        self.assertIn("Cell Broadband Engine", out)

    # -- v0.4 additions (WS7, 1 Jan 2027) ---------------------------------

    def test_v04_counts(self):
        self.assertEqual(len(self.data["systems"]), 16)
        self.assertEqual(len(self.data["chips"]), 16)
        self.assertEqual(self.data["schema_version"], "0.4.0")

    def test_vr_rows_present_and_null_disciplined(self):
        # M9: the VR line joins as peripherals; every null carries its
        # reason in the neighbouring notes (enforced suite-wide by the
        # coverage test) and no chip is named by inference.
        vr = self.matrix.get_system("PS-VR")
        self.assertEqual(vr["year"], 2016)
        self.assertEqual(vr["form_factor"], "peripheral")
        self.assertEqual(vr["chips"], [])
        vr2 = self.matrix.get_system("PS-VR2")
        self.assertEqual(vr2["year"], 2023)
        self.assertEqual(vr2["form_factor"], "peripheral")
        self.assertEqual(vr2["chips"], [])
        self.assertIsNone(vr2["cpu"]["name"])

    def test_successor_chains(self):
        # M10: mainline chain walks PS1 -> ... -> PS5-Pro and ends;
        # handheld chain PSP -> PS-Vita; VR chain PS-VR -> PS-VR2.
        by_slug = {s["slug"]: s for s in self.data["systems"]}
        chain, cur = [], "PS1"
        while cur is not None:
            chain.append(cur)
            cur = by_slug[cur]["successor"]
        self.assertEqual(chain, ["PS1", "PS2", "PS3", "PS4", "PS4-Pro",
                                 "PS5", "PS5-Pro"])
        self.assertEqual(by_slug["PSP"]["successor"], "PS-Vita")
        self.assertIsNone(by_slug["PS-Vita"]["successor"])
        self.assertEqual(by_slug["PS-VR"]["successor"], "PS-VR2")
        self.assertIsNone(by_slug["PS-VR2"]["successor"])
        for s in self.data["systems"]:
            self.assertNotEqual(s["successor"], s["slug"])


class PatchPassTests(unittest.TestCase):
    """Regression tests for the 2 Jan 2027 patch pass."""

    @classmethod
    def setUpClass(cls):
        cls.data = schema.load()
        cls.matrix = Matrix(cls.data)

    def test_package_version_matches_dataset(self):
        import sony_matrix
        self.assertEqual(sony_matrix.__version__,
                         self.data["schema_version"])

    def test_schema_rejects_boolean_numbers(self):
        # bool is a subclass of int; JSON true/false must not pass
        # the integer/number checks in a hand-edited dataset.
        for mutate in (
                lambda d: d["systems"][0].update(year=True),
                lambda d: d["systems"][0]["cpu"].update(cores=False),
                lambda d: d["systems"][0]["cpu"].update(clock_mhz=True),
                lambda d: d["systems"][0]["memory"].update(ram_mb=True),
                lambda d: d["chips"][0].update(process_nm=False)):
            data = copy.deepcopy(self.data)
            mutate(data)
            with self.assertRaises(schema.SchemaError):
                schema.validate(data)

    def test_schema_rejects_duplicate_chip_name(self):
        data = copy.deepcopy(self.data)
        dupe = copy.deepcopy(data["chips"][0])
        dupe["id"] = "duplicate-name-chip"
        dupe["systems"] = []
        data["chips"].append(dupe)
        with self.assertRaises(schema.SchemaError):
            schema.validate(data)

    def test_schema_rejects_duplicate_system_name(self):
        data = copy.deepcopy(self.data)
        data["systems"][1]["name"] = data["systems"][0]["name"]
        with self.assertRaises(schema.SchemaError):
            schema.validate(data)

    def test_schema_rejects_nonstring_chip_id(self):
        data = copy.deepcopy(self.data)
        data["chips"][0]["id"] = ["not", "a", "string"]
        with self.assertRaises(schema.SchemaError):
            schema.validate(data)

    def test_family_query_empty_matches_nothing(self):
        self.assertEqual(self.matrix.chips_with_family(""), [])
        self.assertEqual(self.matrix.chips_with_family("   "), [])
        self.assertEqual(self.matrix.systems_with_family(""), [])

    def test_cli_show_includes_successor(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = cli_main(["show", "PS1"])
        self.assertEqual(code, 0)
        self.assertIn("Successor:    PlayStation 2 (PS2)", buf.getvalue())
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = cli_main(["show", "PS5-Pro"])
        self.assertEqual(code, 0)
        self.assertIn("Successor:    (none)", buf.getvalue())

    def test_cli_broken_pipe_exits_quietly(self):
        # `coverage | head` closes the pipe early; the CLI must exit 0
        # without a BrokenPipeError traceback.
        import subprocess
        import sys
        from pathlib import Path
        root = Path(__file__).resolve().parent.parent
        proc = subprocess.Popen(
            [sys.executable, "-m", "sony_matrix", "coverage"],
            cwd=str(root), stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True)
        proc.stdout.readline()
        proc.stdout.close()
        stderr = proc.stderr.read()
        code = proc.wait()
        self.assertEqual(code, 0)
        self.assertNotIn("BrokenPipeError", stderr)


if __name__ == "__main__":
    unittest.main()
