"""Load and validate the Sony Matrix dataset.

Validation is deliberately strict: required keys, basic types, unique
slugs/ids, and referential integrity in both directions between systems
and chips. Any violation raises a named error from this module.
"""
import json
from pathlib import Path


class SchemaError(ValueError):
    """The dataset violates the Sony Matrix schema."""


class ReferentialIntegrityError(SchemaError):
    """A system/chip cross-reference does not resolve in both directions."""


SYSTEM_REQUIRED = ("slug", "name", "form_factor", "year", "cpu", "gpu",
                   "memory", "storage", "chips", "notes", "successor")
CPU_REQUIRED = ("name", "architecture", "cores", "clock_mhz", "notes")
GPU_REQUIRED = ("name", "architecture", "clock_mhz", "tflops", "notes")
MEMORY_REQUIRED = ("ram_mb", "ram_type", "notes")
STORAGE_REQUIRED = ("internal", "media", "notes")
CHIP_REQUIRED = ("id", "name", "kind", "designer", "systems",
                 "part_number", "process_nm", "architecture_family", "notes")


def default_data_path():
    """Return the path of the bundled dataset."""
    return Path(__file__).resolve().parent.parent / "data" / "matrix.json"


def _require(obj, keys, where):
    if not isinstance(obj, dict):
        raise SchemaError("%s must be an object" % where)
    for key in keys:
        if key not in obj:
            raise SchemaError("%s is missing required key %r" % (where, key))


def _is_int(value):
    # bool is a subclass of int in Python; a JSON true/false in a
    # hand-edited dataset must not pass an integer check.
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _check_nullable_number(value, where):
    if value is not None and not _is_number(value):
        raise SchemaError("%s must be a number or null" % where)


def validate(data):
    """Validate a parsed dataset dict. Returns the dict unchanged."""
    if not isinstance(data, dict):
        raise SchemaError("dataset root must be an object")
    for key in ("schema_version", "systems", "chips"):
        if key not in data:
            raise SchemaError("dataset is missing required key %r" % key)
    if not isinstance(data["systems"], list) or not data["systems"]:
        raise SchemaError("systems must be a non-empty list")
    if not isinstance(data["chips"], list):
        raise SchemaError("chips must be a list")

    slugs = set()
    system_names = set()
    for system in data["systems"]:
        where = "system %r" % (system.get("slug") if isinstance(system, dict) else system)
        _require(system, SYSTEM_REQUIRED, where)
        slug = system["slug"]
        if not isinstance(slug, str) or not slug:
            raise SchemaError("%s: slug must be a non-empty string" % where)
        if slug in slugs:
            raise SchemaError("duplicate system slug %r" % slug)
        slugs.add(slug)
        # Systems are also addressable by name (Matrix.get_system), so
        # names must be strings and unique case-insensitively, or one
        # system would silently shadow another in name lookups.
        if not isinstance(system["name"], str) or not system["name"]:
            raise SchemaError("%s: name must be a non-empty string" % where)
        if system["name"].lower() in system_names:
            raise SchemaError("duplicate system name %r" % system["name"])
        system_names.add(system["name"].lower())
        if not _is_int(system["year"]):
            raise SchemaError("%s: year must be an integer" % where)
        _require(system["cpu"], CPU_REQUIRED, where + " cpu")
        _require(system["gpu"], GPU_REQUIRED, where + " gpu")
        _require(system["memory"], MEMORY_REQUIRED, where + " memory")
        _require(system["storage"], STORAGE_REQUIRED, where + " storage")
        _check_nullable_number(system["cpu"]["clock_mhz"], where + " cpu.clock_mhz")
        _check_nullable_number(system["gpu"]["clock_mhz"], where + " gpu.clock_mhz")
        _check_nullable_number(system["gpu"]["tflops"], where + " gpu.tflops")
        if system["cpu"]["cores"] is not None and not _is_int(system["cpu"]["cores"]):
            raise SchemaError("%s: cpu.cores must be an integer or null" % where)
        # ram_mb may be null (with the reason in memory.notes) where no
        # source-grade figure exists, e.g. the PlayStation Portal in v0.3.
        if system["memory"]["ram_mb"] is not None:
            if not _is_number(system["memory"]["ram_mb"]) or system["memory"]["ram_mb"] <= 0:
                raise SchemaError("%s: memory.ram_mb must be a positive number (megabytes) or null" % where)
        if not isinstance(system["chips"], list):
            raise SchemaError("%s: chips must be a list of chip ids" % where)

    chip_ids = set()
    chip_names = set()
    for chip in data["chips"]:
        where = "chip %r" % (chip.get("id") if isinstance(chip, dict) else chip)
        _require(chip, CHIP_REQUIRED, where)
        if not isinstance(chip["id"], str) or not chip["id"]:
            raise SchemaError("%s: id must be a non-empty string" % where)
        if chip["id"] in chip_ids:
            raise SchemaError("duplicate chip id %r" % chip["id"])
        chip_ids.add(chip["id"])
        # Chips are also addressable by name (Matrix.get_chip), so
        # names must be strings and unique case-insensitively, or one
        # chip would silently shadow another in name lookups.
        if not isinstance(chip["name"], str) or not chip["name"]:
            raise SchemaError("%s: name must be a non-empty string" % where)
        if chip["name"].lower() in chip_names:
            raise SchemaError("duplicate chip name %r" % chip["name"])
        chip_names.add(chip["name"].lower())
        if not isinstance(chip["systems"], list):
            raise SchemaError("%s: systems must be a list of system slugs" % where)
        _check_nullable_number(chip["process_nm"], where + " process_nm")
        if chip["architecture_family"] is not None and not isinstance(chip["architecture_family"], str):
            raise SchemaError("%s: architecture_family must be a string or null" % where)

    # Referential integrity, both directions.
    chips_by_id = {c["id"]: c for c in data["chips"]}
    systems_by_slug = {s["slug"]: s for s in data["systems"]}
    for system in data["systems"]:
        for chip_id in system["chips"]:
            if chip_id not in chips_by_id:
                raise ReferentialIntegrityError(
                    "system %r lists unknown chip %r" % (system["slug"], chip_id))
            if system["slug"] not in chips_by_id[chip_id]["systems"]:
                raise ReferentialIntegrityError(
                    "chip %r does not list system %r back" % (chip_id, system["slug"]))
    for chip in data["chips"]:
        for slug in chip["systems"]:
            if slug not in systems_by_slug:
                raise ReferentialIntegrityError(
                    "chip %r lists unknown system %r" % (chip["id"], slug))
            if chip["id"] not in systems_by_slug[slug]["chips"]:
                raise ReferentialIntegrityError(
                    "system %r does not list chip %r back" % (slug, chip["id"]))

    # Successor links (v0.4): null, or the slug of another system in the
    # dataset. A cycle is impossible to validate cheaply here beyond
    # self-reference, so self-links are rejected and the test suite
    # walks the main chains end to end.
    for system in data["systems"]:
        succ = system["successor"]
        if succ is None:
            continue
        if not isinstance(succ, str) or succ not in systems_by_slug:
            raise ReferentialIntegrityError(
                "system %r has unknown successor %r" % (system["slug"], succ))
        if succ == system["slug"]:
            raise ReferentialIntegrityError(
                "system %r is its own successor" % system["slug"])
    return data


def load(path=None):
    """Load and validate the dataset from *path* (default: bundled data)."""
    data_path = Path(path) if path is not None else default_data_path()
    try:
        text = data_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise SchemaError("cannot read dataset at %s: %s" % (data_path, exc)) from exc
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise SchemaError("dataset at %s is not valid JSON: %s" % (data_path, exc)) from exc
    return validate(data)
