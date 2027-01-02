# Sony Matrix

A structured, queryable knowledge matrix of Sony PlayStation hardware:
systems × attributes, cross-referenced by the named chips inside them.

Ask questions like:

- *Which systems used this chip?*
- *Compare PS3 vs PS4 Pro across every attribute.*
- *Which systems share this CPU family?* (via the chip index and the
  per-system CPU records)

Data-first, pure Python 3.11+, standard library only. No dependencies.

## Status

**v0.4** — sixteen systems, sixteen named chips, a validating
loader, a query engine, a CLI, and a test suite. The dataset is
deliberately conservative: see the accuracy policy below.

## Systems

PS1, PS2, PS3, PS4, PS4 Pro, PS5, PS5 Pro, PSP, PS Vita, PSX (the
2003 Japan-only DVR/console hybrid), PlayStation TV, PlayStation
Classic, the PocketStation peripheral, the PlayStation Portal
(v0.3), and the PlayStation VR and PlayStation VR2 headsets (v0.4)
— each with year, CPU (name / architecture / cores / clock), GPU,
RAM (amount in MB / type), storage and media, its recorded chips,
and (from v0.4) a `successor` link to the next system in its line
where one exists.

## Example queries

```sh
python -m sony_matrix show PS3
python -m sony_matrix compare PS3 PS4-Pro
python -m sony_matrix compare PSX PS2
python -m sony_matrix chip "Cell Broadband Engine"
python -m sony_matrix chip "Allegrex"
python -m sony_matrix coverage
```

Slugs are `PS1`, `PS2`, `PS3`, `PS4`, `PS4-Pro`, `PS5`, `PS5-Pro`,
`PSP`, `PS-Vita`, `PSX`, `PS-TV`, `PS-Classic`, `PocketStation`,
`PS-Portal`, `PS-VR`, `PS-VR2`.
Full names (e.g. `"PlayStation 3"`) are also accepted,
case-insensitively.

Or from Python:

```python
from sony_matrix.matrix import Matrix

m = Matrix.load()
m.get_system("PS3")
m.compare("PS3", "PS4-Pro")            # attribute-by-attribute rows
m.systems_with_chip("Emotion Engine")  # -> [PS2, PSX]
m.chip_index()                         # every chip -> its systems
m.coverage()                           # every null field, and why
```

## Data provenance and accuracy policy

- **Facts only.** The dataset (`data/matrix.json`) contains
  well-established public hardware facts (launch years, processor
  names and clocks, memory sizes and types, media formats), written
  by hand. It contains no scraped text and no copyrighted material.
- **Variants:** where a figure has variants (model revisions, later
  SKUs), the canonical *launch* figure is recorded and the variants
  are described in that field's `notes`.
- **Uncertain = null + note.** A field whose value cannot be stated
  confidently is `null`, and the neighbouring `notes` field says why.
  Nothing is guessed to fill a cell.
- **No invented part numbers.** Chip part numbers (CXD-series and
  similar) are recorded only when they are source-grade facts the
  maintainer can stand behind. Through v0.4 **no** part numbers are
  recorded — every chip's `part_number` is `null` with a note — rather
  than risk publishing a wrong one. The test suite enforces this.
- **Corrections welcome.** A wrong fact is a bug; a missing fact with
  a source is a welcome addition. Keep the null + note discipline.

## Layout

```
data/matrix.json     the dataset (systems, chips, attributes)
sony_matrix/
  schema.py          load + validate (required keys, types,
                     referential integrity both directions)
  matrix.py          query engine: get_system, compare,
                     systems_with_chip, chip_index, coverage
  cli.py             show / compare / chip / coverage commands
  __main__.py        python -m sony_matrix entry point
tests/               stdlib unittest suite
DESIGN.md            schema design and extension rules
```

## Tests

```sh
python -m unittest discover -s tests -v
```

## License

MIT — see `LICENSE`. Dataset facts are public hardware facts; the
compilation and code are under the MIT license.
