# Sony Matrix — Design

## Why a matrix

PlayStation hardware knowledge usually lives as prose: one article per
console, specs in whatever order that author chose. That makes the
interesting questions — *compare these two systems on everything*,
*which systems used this chip*, *which attributes do we actually not
know* — manual cross-referencing exercises.

Sony Matrix stores the same facts as a matrix instead:

- **Rows:** systems (PS1 … PS5 Pro, PSP, PS Vita, PSX, PS TV,
  PS Classic, PocketStation).
- **Columns:** a fixed attribute schema (year, CPU name/architecture/
  cores/clock, GPU name/architecture/clock/TFLOPS, RAM amount/type,
  internal storage, media).
- **Cross-reference:** a separate chips table. Each chip lists the
  systems it appears in; each system lists its chip ids. The loader
  enforces that the two directions agree, so "which systems used this
  chip" is a lookup, not a search through prose.

## Schema

Dataset root (`data/matrix.json`):

```json
{
  "schema_version": "0.2.0",
  "dataset_name": "Sony Matrix",
  "provenance": "...",
  "systems": [ ... ],
  "chips": [ ... ]
}
```

System object:

| field | type | notes |
|---|---|---|
| `slug` | string | stable id: `PS1`, `PS4-Pro`, `PS-Vita`, … |
| `name` | string | full product name |
| `form_factor` | string | `home console` / `handheld` / `peripheral` (v0.2) |
| `year` | int | launch year (first launch, Japan where applicable) |
| `cpu` | object | `name`, `architecture`, `cores`, `clock_mhz`, `notes` |
| `gpu` | object | `name`, `architecture`, `clock_mhz`, `tflops`, `notes` |
| `memory` | object | `ram_mb` (number, **megabytes**, main pool), `ram_type`, `notes` |
| `storage` | object | `internal`, `media`, `notes` |
| `chips` | list of chip ids | must resolve, and be listed back |
| `notes` | string | system-level notes, incl. reasons for an empty chips list |

Chip object: `id`, `name`, `kind`, `designer`, `systems` (list of
slugs), `part_number`, `notes`.

Units are fixed by the schema: clocks in MHz, RAM in MB, TFLOPS as a
plain number. Split memory pools (e.g. PS3's 256 MB XDR + 256 MB
GDDR3) record the combined total in `ram_mb` and the split — the
architecturally important fact — in `notes`. Secondary pools added
for system tasks (PS4 Pro's 1 GB DDR3, PS5 Pro's 2 GB DDR5) are noted,
not added to `ram_mb`.

## Null discipline

A cell is `null` for exactly three reasons, and the neighbouring
`notes` field must say which:

1. **Not applicable** — e.g. PS1 internal storage (there is none).
2. **No canonical figure exists** — e.g. PS1 GPU TFLOPS; Sony never
   published a single canonical PS5 Pro GPU clock/TFLOPS pair.
3. **Not source-verified to this dataset's standard** — e.g. every
   chip `part_number` in v0.1.

A heterogeneous design that a single number would misrepresent (the
Cell's PPE + SPEs in a `cores` field) is also null, with the real
breakdown in `notes`. The `coverage` query exists to audit exactly
this: it lists every null in the dataset with its reason, and the
test suite requires every coverage entry to carry a non-empty note.

## Extension rules

1. **No part number without a source-grade fact.** A CXD-series or
   SoC part designation enters the dataset only when the contributor
   can stand behind it. Codename associations follow the same rule —
   if an association cannot be stood behind, the system's `chips`
   list stays empty with a note (see PS4 Pro in v0.1).
2. **Launch figure canonical; variants in notes.** One number per
   cell. Model revisions and later SKUs are described in `notes`,
   never silently substituted.
3. **Facts only.** No scraped or copied descriptive text. Short
   factual statements written for this dataset.
4. **Referential integrity is enforced, not hoped for.** Adding a
   chip to a system without listing the system on the chip (or vice
   versa) fails validation.
5. **New attributes go through the schema.** Add the key to every
   system (null + note where unknown), to `schema.py`'s required
   keys, to `COMPARE_ATTRIBUTES` if it should be comparable, and to
   the tests.

## v0.2 changes

- **Systems added:** PSX, PlayStation TV, PlayStation Classic,
  PocketStation (13 total).
- **Chips added:** Allegrex, Media Engine, PowerVR SGX543MP4+,
  Tempest Engine, Kraken, I/O Processor (IOP) (14 total). The
  Tempest Engine and Kraken are listed for PS5 only: the PS5 Pro's
  attribution of the same named units was not separately
  source-verified, and the dataset records the caution rather than
  the assumption.
- **Schema extension (minimal):** the `form_factor` vocabulary gains
  `peripheral` so the PocketStation — a memory-card-format
  PlayStation accessory, not a console or handheld — is typed
  honestly instead of being forced into a console category. No keys
  were added or renamed; `schema.py` is unchanged (form_factor was
  already a free string), and `schema_version` moved to `0.2.0` to
  mark the vocabulary change. A device with no GPU at all (the
  PocketStation) records every GPU field as null with the reason in
  the GPU `notes`, per the existing null discipline.

## Non-goals (v0.1)

No prices, no sales figures, no per-SKU model database, no images,
no scraping pipeline. The matrix is a hand-checked core that other
tools can build on.
