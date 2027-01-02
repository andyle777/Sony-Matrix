"""Command-line interface for Sony Matrix.

Usage:
    python -m sony_matrix show PS3
    python -m sony_matrix compare PS3 PS4-Pro
    python -m sony_matrix chip "Cell Broadband Engine"
    python -m sony_matrix coverage

System slugs: PS1, PS2, PS3, PS4, PS4-Pro, PS5, PS5-Pro, PSP, PS-Vita,
PSX, PS-TV, PS-Classic, PocketStation, PS-Portal, PS-VR, PS-VR2.
Full names (e.g. "PlayStation 3") are also accepted, case-insensitively.
"""
import argparse
import os
import sys

from .matrix import Matrix, UnknownChipError, UnknownSystemError
from .schema import SchemaError


def _silence_broken_pipe():
    """Point stdout at devnull so no later flush can re-raise EPIPE."""
    try:
        devnull = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull, sys.stdout.fileno())
    except OSError:
        pass


def _fmt(value):
    if value is None:
        return "(not recorded)"
    if isinstance(value, list):
        return ", ".join(str(v) for v in value) if value else "(none recorded)"
    return str(value)


def _show(matrix, args):
    system = matrix.get_system(args.system)
    print("%s (%s)" % (system["name"], system["slug"]))
    print("  Year:         %s" % _fmt(system["year"]))
    print("  Form factor:  %s" % _fmt(system["form_factor"]))
    cpu = system["cpu"]
    print("  CPU:          %s" % _fmt(cpu["name"]))
    print("    Architecture: %s" % _fmt(cpu["architecture"]))
    print("    Cores:        %s" % _fmt(cpu["cores"]))
    print("    Clock (MHz):  %s" % _fmt(cpu["clock_mhz"]))
    if cpu["notes"]:
        print("    Note: %s" % cpu["notes"])
    gpu = system["gpu"]
    print("  GPU:          %s" % _fmt(gpu["name"]))
    print("    Architecture: %s" % _fmt(gpu["architecture"]))
    print("    Clock (MHz):  %s" % _fmt(gpu["clock_mhz"]))
    print("    TFLOPS:       %s" % _fmt(gpu["tflops"]))
    if gpu["notes"]:
        print("    Note: %s" % gpu["notes"])
    mem = system["memory"]
    print("  RAM:          %s MB, %s" % (_fmt(mem["ram_mb"]), _fmt(mem["ram_type"])))
    if mem["notes"]:
        print("    Note: %s" % mem["notes"])
    storage = system["storage"]
    print("  Storage:      %s" % _fmt(storage["internal"]))
    print("  Media:        %s" % _fmt(storage["media"]))
    if storage["notes"]:
        print("    Note: %s" % storage["notes"])
    chips = matrix.chips_for_system(system["slug"])
    print("  Chips:        %s" % (", ".join(c["name"] for c in chips) if chips else "(none recorded)"))
    succ = system["successor"]
    if succ is not None:
        print("  Successor:    %s (%s)" % (matrix.get_system(succ)["name"], succ))
    else:
        print("  Successor:    (none)")
    if system["notes"]:
        print("  Notes: %s" % system["notes"])
    return 0


def _compare(matrix, args):
    sys_a = matrix.get_system(args.a)
    sys_b = matrix.get_system(args.b)
    rows = matrix.compare(sys_a["slug"], sys_b["slug"])
    print("%s vs %s" % (sys_a["name"], sys_b["name"]))
    for row in rows:
        print("  %s:" % row["attribute"])
        print("    %s: %s" % (sys_a["slug"], _fmt(row["a"])))
        if row["a"] is None and row["a_note"]:
            print("      note: %s" % row["a_note"])
        print("    %s: %s" % (sys_b["slug"], _fmt(row["b"])))
        if row["b"] is None and row["b_note"]:
            print("      note: %s" % row["b_note"])
    return 0


def _chip(matrix, args):
    chip = matrix.get_chip(args.chip)
    print("%s (%s)" % (chip["name"], chip["id"]))
    print("  Kind:         %s" % _fmt(chip["kind"]))
    print("  Designer:     %s" % _fmt(chip["designer"]))
    print("  Part number:  %s" % _fmt(chip["part_number"]))
    print("  Process (nm): %s" % _fmt(chip.get("process_nm")))
    print("  Family:       %s" % _fmt(chip.get("architecture_family")))
    systems = matrix.systems_with_chip(chip["id"])
    print("  Systems:      %s" % ", ".join(
        "%s (%s)" % (s["name"], s["slug"]) for s in systems))
    if chip["notes"]:
        print("  Notes: %s" % chip["notes"])
    return 0


def _coverage(matrix, args):
    report = matrix.coverage()
    if not report:
        print("No null attributes.")
        return 0
    print("Null / unrecorded attributes (%d):" % len(report))
    for entry in report:
        print("  %s - %s" % (entry["slug"], entry["attribute"]))
        if entry["note"]:
            print("    why: %s" % entry["note"])
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="sony_matrix",
                                     description="Query the Sony Matrix dataset.")
    sub = parser.add_subparsers(dest="command", required=True)
    p_show = sub.add_parser("show", help="show one system")
    p_show.add_argument("system")
    p_show.set_defaults(func=_show)
    p_cmp = sub.add_parser("compare", help="compare two systems")
    p_cmp.add_argument("a")
    p_cmp.add_argument("b")
    p_cmp.set_defaults(func=_compare)
    p_chip = sub.add_parser("chip", help="show a chip and its systems")
    p_chip.add_argument("chip")
    p_chip.set_defaults(func=_chip)
    p_cov = sub.add_parser("coverage", help="list null attributes and why")
    p_cov.set_defaults(func=_coverage)

    args = parser.parse_args(argv)
    try:
        matrix = Matrix.load()
    except SchemaError as exc:
        print("dataset error: %s" % exc, file=sys.stderr)
        return 2
    try:
        result = args.func(matrix, args)
        # Flush explicitly while a BrokenPipeError can still be
        # caught: if the reader closed the pipe early (`| head -3`),
        # the error otherwise surfaces only at interpreter shutdown,
        # as an "Exception ignored" traceback and exit code 120.
        sys.stdout.flush()
        return result
    except (UnknownSystemError, UnknownChipError) as exc:
        print("error: %s" % exc.args[0], file=sys.stderr)
        return 2
    except BrokenPipeError:
        _silence_broken_pipe()
        return 0


if __name__ == "__main__":
    sys.exit(main())
