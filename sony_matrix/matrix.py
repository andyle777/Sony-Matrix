"""Query engine over the Sony Matrix dataset."""
from .schema import load


def normalize_slug(value):
    """Normalize a user-supplied system name to a dataset slug.

    Accepts forms like ``PS3``, ``ps3``, ``PS4 Pro``, ``PS4-Pro`` and
    ``PlayStation 4 Pro`` (the long names are matched against system
    names as well as slugs by :meth:`Matrix.get_system`).
    """
    text = str(value).strip()
    text = text.replace("_", "-").replace(" ", "-")
    while "--" in text:
        text = text.replace("--", "-")
    return text


class UnknownSystemError(KeyError):
    """Raised when a system slug/name is not in the dataset."""


class UnknownChipError(KeyError):
    """Raised when a chip id/name is not in the dataset."""


# Attribute paths compared by compare(), in display order.
COMPARE_ATTRIBUTES = (
    ("Year", ("year",)),
    ("Form factor", ("form_factor",)),
    ("CPU", ("cpu", "name")),
    ("CPU architecture", ("cpu", "architecture")),
    ("CPU cores", ("cpu", "cores")),
    ("CPU clock (MHz)", ("cpu", "clock_mhz")),
    ("GPU", ("gpu", "name")),
    ("GPU architecture", ("gpu", "architecture")),
    ("GPU clock (MHz)", ("gpu", "clock_mhz")),
    ("GPU TFLOPS", ("gpu", "tflops")),
    ("RAM (MB)", ("memory", "ram_mb")),
    ("RAM type", ("memory", "ram_type")),
    ("Internal storage", ("storage", "internal")),
    ("Media", ("storage", "media")),
)


def _dig(obj, path):
    cur = obj
    for part in path:
        if not isinstance(cur, dict):
            return None
        cur = cur.get(part)
    return cur


def _note_for(system, path):
    """Return the sibling notes field explaining a null, if any."""
    if len(path) >= 2:
        section = system.get(path[0])
        if isinstance(section, dict):
            return section.get("notes")
    return system.get("notes")


class Matrix:
    """A loaded, validated Sony Matrix dataset."""

    def __init__(self, data):
        self.data = data
        self._systems = {s["slug"]: s for s in data["systems"]}
        self._chips = {c["id"]: c for c in data["chips"]}
        self._chip_by_name = {c["name"].lower(): c for c in data["chips"]}

    @classmethod
    def load(cls, path=None):
        return cls(load(path))

    # -- systems ---------------------------------------------------------
    def slugs(self):
        return list(self._systems)

    def get_system(self, slug):
        """Return a system by slug or by full name (case-insensitive)."""
        if slug in self._systems:
            return self._systems[slug]
        wanted = normalize_slug(slug)
        for known, system in self._systems.items():
            if normalize_slug(known).lower() == wanted.lower():
                return system
            if system["name"].lower() == str(slug).strip().lower():
                return system
            if normalize_slug(system["name"]).lower() == wanted.lower():
                return system
        raise UnknownSystemError("unknown system: %r (known: %s)"
                                 % (slug, ", ".join(sorted(self._systems))))

    # -- chips -----------------------------------------------------------
    def get_chip(self, chip):
        """Return a chip by id or by exact name (case-insensitive)."""
        if chip in self._chips:
            return self._chips[chip]
        found = self._chip_by_name.get(str(chip).strip().lower())
        if found is not None:
            return found
        raise UnknownChipError("unknown chip: %r (known: %s)"
                               % (chip, ", ".join(sorted(self._chips))))

    def chip_index(self):
        """Return {chip_id: chip} for every chip in the dataset."""
        return dict(self._chips)

    def systems_with_chip(self, chip):
        """Return the list of system dicts that use *chip* (id or name)."""
        entry = self.get_chip(chip)
        return [self._systems[slug] for slug in entry["systems"]]

    def chips_for_system(self, slug):
        system = self.get_system(slug)
        return [self._chips[chip_id] for chip_id in system["chips"]]

    def chips_with_family(self, family):
        """Return chips whose architecture_family matches *family*.

        Matching is case-insensitive and substring-based, so "Zen 2"
        matches a family recorded as "AMD RDNA 2 (GPU) / Zen 2 (CPU)".
        Chips with a null architecture_family never match.
        """
        wanted = str(family).strip().lower()
        if not wanted:
            return []
        return [chip for chip in self.data["chips"]
                if chip.get("architecture_family")
                and wanted in chip["architecture_family"].lower()]

    def systems_with_family(self, family):
        """Return the list of system dicts using a chip of *family*."""
        slugs = []
        for chip in self.chips_with_family(family):
            for slug in chip["systems"]:
                if slug not in slugs:
                    slugs.append(slug)
        return [self._systems[slug] for slug in slugs]

    # -- comparison ------------------------------------------------------
    def compare(self, a, b):
        """Attribute-by-attribute comparison of two systems.

        Returns a list of dicts: {attribute, a, b, a_note, b_note} where
        the notes explain a value when it is null.
        """
        sys_a = self.get_system(a)
        sys_b = self.get_system(b)
        rows = []
        for label, path in COMPARE_ATTRIBUTES:
            val_a = _dig(sys_a, path)
            val_b = _dig(sys_b, path)
            rows.append({
                "attribute": label,
                "a": val_a,
                "b": val_b,
                "a_note": _note_for(sys_a, path) if val_a is None else None,
                "b_note": _note_for(sys_b, path) if val_b is None else None,
            })
        rows.append({
            "attribute": "Chips",
            "a": [self._chips[c]["name"] for c in sys_a["chips"]],
            "b": [self._chips[c]["name"] for c in sys_b["chips"]],
            "a_note": sys_a["notes"] if not sys_a["chips"] else None,
            "b_note": sys_b["notes"] if not sys_b["chips"] else None,
        })
        return rows

    # -- coverage --------------------------------------------------------
    def coverage(self):
        """Report every null attribute, per system, with its reason.

        Returns a list of {slug, attribute, note} dicts.
        """
        report = []
        for system in self.data["systems"]:
            for label, path in COMPARE_ATTRIBUTES:
                if _dig(system, path) is None:
                    report.append({
                        "slug": system["slug"],
                        "attribute": label,
                        "note": _note_for(system, path),
                    })
            if not system["chips"]:
                report.append({
                    "slug": system["slug"],
                    "attribute": "Chips",
                    "note": system["notes"],
                })
        for chip in self.data["chips"]:
            if chip["part_number"] is None:
                report.append({
                    "slug": chip["id"],
                    "attribute": "Chip part number (%s)" % chip["name"],
                    "note": chip["notes"],
                })
            if chip.get("process_nm") is None:
                report.append({
                    "slug": chip["id"],
                    "attribute": "Chip process node (%s)" % chip["name"],
                    "note": chip["notes"],
                })
            if chip.get("architecture_family") is None:
                report.append({
                    "slug": chip["id"],
                    "attribute": "Chip architecture family (%s)" % chip["name"],
                    "note": chip["notes"],
                })
        return report
