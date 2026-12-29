# AGENTS.md

Guidance for AI coding agents, and for anyone new to the code, working in
h-transport-materials (HTM), a database of hydrogen transport properties
(diffusivity, solubility, permeability, recombination and dissociation
coefficients) with a Python library to query, convert and plot them.

## Rules

- Any change to published values needs the maintainer's go-ahead and must be
  listed (which records, by how much, why) in the commit and the pull request.
- Never force-push a branch with an open pull request: merge `main` into it
  instead of rebasing.
- A workflow that holds a write token never runs code from a pull request.
- Everything stays static: no server, no database engine. The compiled JSON is
  the single source for the dashboard and the Python interface.
- The plan of the move to the IAEA, task by task, is in
  `docs/roadmap/implementation-plan.md`.

## Philosophy

HTM exists to stop errors propagating from papers to users:

1. Store what the paper prints: values, units, form of the law.
2. Everything HTM does to the data is a named transformation with parameters,
   a rationale and an origin (`paper` or `htm`). HTM's own choices are listed
   next to the value (`htm_assumptions`).
3. Every record cites a source, ideally a DOI and a location in the paper.

When in doubt, flag it in the record (`curation.flags`) rather than guess.
Never invent a title, range, unit or value that is not in the source.

## Layout

```
h_transport_materials/          the library
  property.py, properties_group.py, material.py, plotting.py
  property_database/            legacy Python records (being replaced)
  records/                      the record format
    models.py                   pydantic schema (Record, Material, Source, ...)
    transforms.py               named transformations (registry)
    units.py                    unit parsing, normalised unit of each property
    schema.py                   JSON Schemas of the files in data/ and of the compiled JSON
    build.py                    YAML -> validated -> normalised JSON
    compat.py                   built records -> existing property objects
    loader.py                   reads the compiled JSON (no pydantic needed)
    sources.py, doi.py          source files from DOIs or BibTeX
    migrate.py                  one-off property_database -> YAML tool
    contribute.py               issue forms -> record files (the contribution bot)
    report.py                   record report (plots, checks) commented on PRs
    curate.py                   /verify (the curation bot), htm curate
    watch.py                    the literature watch (monthly digest of papers to look at)
    cli.py                      the `htm` command
data/
  records/<id>.yaml (+ .csv)    one record per source x property x isotope x material
  materials/<id>.yaml           material registry (composition, density, ...)
  sources/<key>.yaml            generated from DOIs, committed
  elements.yaml                 atomic weights used for molar masses
  migration/legacy.yaml         record id -> index in htm.legacy_database()
  migration/todo.md             properties still to transcribe (empty when done)
pages/build.py                  writes the data of the site (JSON files, schemas)
dashboard/                      the pages of the site: explorer, record pages, statistics, help (SvelteKit, TypeScript)
  src/routes/                   the pages
  src/lib/                      data loading, pure functions (laws, formats, colours), components
  src/lib/data/schema/          types generated from the JSON Schemas (npm run types)
  tests/unit, tests/browser     Vitest and Playwright
docs/                           documentation pages (Sphinx), published under docs/ of the site
docs/rfc/0001-data-records.md   design, findings and open points
docs/roadmap/                   roadmap and implementation plan of the move to the IAEA
example_records.ipynb           tour of the records
```

Record ids: `htm:<MAT>-<D|S|P|Kr|Kd>-<H|D|T>-<author><year>[-b]`, e.g.
`htm:W-D-H-frauenfelder1969`. The file name is the id without `htm:`. Ids are
permanent.

## How the pieces fit together

```
data/*.yaml, *.csv -> models.py (validate) -> build.py + transforms.py -> compiled JSON
compiled JSON -> loader.py -> compat.py -> htm.database -> htm.diffusivities, ...
compiled JSON -> pages/build.py -> htm-data.json, data/, records/<id>/record.json
              -> dashboard/ (reads them) -> explorer, record pages, statistics, help
```

- `build_record` parses the reported values into pint quantities, applies the
  record's `transformations` in order, then converts to the unit of
  `NORMALIZED_UNITS`. The built record is the YAML content plus `normalized`,
  `htm_assumptions` and `transformation_log`. Points are always fitted, and
  `normalized.selected` says which law is used. Derived records are built
  last, from the normalised values of their inputs.
- `import h_transport_materials` builds `htm.database`. In a source checkout
  the loader compiles `data/` into `h_transport_materials/_data/htm-data.json`
  (ignored by git) and compiles it again when a file of `data/` is newer. So
  an invalid record makes the import itself fail, and with it every `htm`
  command. `HTM_LEGACY_DATABASE=1` skips the records.
- Only the modification times of the files in `data/` are compared: after
  deleting or renaming a record, or changing `build.py`, `transforms.py` or
  `models.py`, delete `h_transport_materials/_data/htm-data.json` to have it
  compiled again.
- A new transformation goes in `REGISTRY` (`transforms.py`) and in
  `TransformationOp` (`models.py`); a test checks that they match.
- The loader must work without pydantic and pyyaml, which wheels do not
  require: do not import `build.py` or `models.py` at the top of `loader.py`
  or `compat.py`.
- `compat.py` matches each source to `references.bib` by DOI, then by title and
  year, so that `author` and `year` filters give the same results as with the
  legacy database. Sources added since do not need an entry there.
- `property.record` holds the full built record and `property.record_id` its id.

## Commands

```bash
pip install -e ".[tests,plotly,build]"

pytest                                   # whole suite (about 2 min)
pytest tests/test_records.py -k equivalence

htm build --out dist/htm-data.json       # compile data/ (also: python -m h_transport_materials.records.build)
htm schema --out dist/schema             # JSON Schemas
htm source add <DOI>                     # create data/sources/<key>.yaml from doi.org
htm source sync                          # add every DOI cited by a record or material
htm source from-bib refs.bib             # sources without a DOI
htm migrate                              # rerun the migration (idempotent)
htm contribute form                      # regenerate .github/ISSUE_TEMPLATE/{new,change}-record.yml
htm contribute from-issue issue.json --dry-run   # what the bot does with an issue (REST API JSON)
htm report --base a.json --head b.json --plots plots/   # the record report posted on PRs
htm curate verify <id> --by <who> --note "..."   # verify a record (also: check, from-comment)
htm watch run --since 2026-11-01 --until 2026-11-30   # papers of a period that may hold a record (reads Crossref)
htm watch check --missed                 # how many papers HTM cites the watch rule would catch (no network)

flake8 h_transport_materials/records --max-line-length=127

python pages/build.py --out _site        # the data of the website, from data/ (no --releases: development build)

# the pages of the website, from dashboard/ (Node 24 or later). The line above must have written _site/
npm ci
npm run dev                              # http://localhost:5173/
npm run check                            # types
npm test                                 # unit tests; one file: npx vitest run tests/unit/pure.test.ts
npm run build                            # builds it and copies it to _site/
npm run serve                            # the built site: http://localhost:4173/h-transport-materials/
npm run test:browser                     # on the built site (once: npx playwright install chromium)
npm run types                            # after a change of records/models.py

# the documentation, in a Python 3.11 environment with docs/requirements.txt and ".[build]"
sphinx-build -b html docs build/html
sphinx-build -b doctest docs build/doctest   # runs the code blocks of the docs
```

CI tests Python 3.11 with pint 0.24.4 and Python 3.14 with the latest pint,
and builds a wheel to check it ships the compiled JSON and reads it without
pydantic or pyyaml. It also fails on syntax errors and undefined names anywhere
in the repository (`flake8 . --select=E9,F63,F7,F82`; style warnings do not
fail it) and on unused variables in `property_database/` (vulture).

## The dashboard

The website is made in two steps: `pages/build.py` writes the data files, then
`npm run build` in `dashboard/` adds the pages, written with Svelte (task 2.2 of
the implementation plan).

- Python is the only producer of data: the dashboard never computes a value
  the build could give it. What it needs and the database does not hold (labels,
  units, material groups, the difference with `main`) goes in
  `dashboard_data` of `pages/build.py`.
- Everything is served from the site itself: no font, script or data from
  another address. One exception (decided on 18 December 2026): the
  contribution wizard asks Crossref (`api.crossref.org`) for the title and
  authors of the DOI a contributor types, from the reader's browser.
- By default colour means the material and line style the isotope. A material
  keeps its colour while others are added or removed; past eight materials they
  are grey.
- Links to files the dashboard does not build (`docs/`, JSON files) use
  `siteFile()` and `rel="external"`.
- The address must not be hard-coded: the same build works in any folder.
- People share and cite the addresses of views (`src/lib/filters.ts`): keep
  reading the old parameters, and document new ones in
  `docs/user/dashboard.rst`.
- The text of the help page is `dashboard/src/lib/help.md`. A new feature of the
  dashboard adds its question there. Keep the `{#...}` addresses: pages link to
  them.
- The search (`src/lib/search.ts`) only looks in texts the record panel shows:
  add a new field of the records to both.
- A field added to the record format is missing from the releases shown by the
  site: read it as optional, and run the tests on a site built with
  `--releases`.
- Records are shown without their status (decided on 16 December 2026).

## Versions and releases

Three things are versioned, in one repository:

- The database, by date: `2027.1`, `2027.2`, `2028.1`. Tag `data-2027.1`.
  Publishing a GitHub release with such a tag runs `release-database.yml`,
  which compiles `data/` at the tag and attaches `htm-data-2027.1.json`.
- The package, by semantic versioning. Tag `v1.2.0`. Publishing a GitHub
  release with such a tag runs `python-publish.yml`, which uploads to PyPI.
  The package bundles the latest database release (the newest `data-*` tag,
  compiled from the `data/` of that tag) and gives it as
  `htm.database_version`. So follow each database release with a package
  release, or pip users keep the previous data.
- The record format, by semantic versioning: `SCHEMA_VERSION` in
  `records/models.py`, stamped in the JSON. The rule for bumping it is
  written next to it. Adding or correcting records never changes it.

The website shows the latest database release (decided on 15 December
2026). `pages.yml` downloads the JSON attached to every `data-*` release and
`pages/build.py --releases` serves them unchanged under `data/<version>/`;
`data/dev/htm-data.json` is the state of `main`. Records merged into `main`
appear on the website at the next database release; until then the explorer
tags the records that differ on `main` and can switch to it (`?db=main`,
loading `data/dev/htm-data.json`). The addresses are documented in
`docs/user/data_access.rst`.

The documentation pages are on the same website, under `docs/`: a job of
`pages.yml` builds `docs/` with Sphinx (Python 3.11, the pinned
`docs/requirements.txt`) at each merge into `main`. `doctest.yml` builds and
tests them on pull requests, and attaches the built pages to the run as a
zip, linked from the run summary. Read the Docs is no longer used (decided on
15 December 2026).

The compiled JSON must be strict JSON: no NaN (the build drops the nan,nan
padding rows of point files, and writing fails on NaN).

`setuptools_scm` only reads `v*` tags (`[tool.setuptools_scm.scm.git]` in
`pyproject.toml`); `tests/test_versioning.py` checks that a `data-*` tag does
not change the package version. In a source checkout `htm.database_version`
is `dev`.

## Adding or changing data

- Cite the source by DOI in the record; `htm source sync` creates the source
  file. Correct bad publisher metadata by editing the source file.
- Material properties (density, composition) go in `data/materials/`, not in
  records. Transformations look them up (`density_from`, `density_at`,
  `molar_mass_from`) or take explicit values the paper gives.
- Data points: a CSV next to the record, holding the values as digitised (e.g.
  1000/T and ln y), with axes saying how to read them. Do not convert first.
- A paper's own fit goes in `reported.author_fit`. The build compares it with a
  fit of the points; above 10% disagreement a curator must set
  `reported.selected` with a `selection_note`.
- Uncertainties (decided on 17 December 2026): error bars of points are columns
  of the CSV (`reported.y_error`), and laws take `pre_exp_uncertainty`,
  `act_energy_uncertainty` or, for the whole law, `value_uncertainty`. Say what
  they are (`meaning`, `not_stated` when the paper does not say): HTM never
  converts one kind into another, never makes a band from the uncertainties of
  the two parameters, and never weights a fit with error bars. The 95% band of
  HTM's own fits needs 4 points at 3 temperatures (`transforms.fit_statistics`).
- Properties computed from other records use `form: derived`.
- Every record needs a `curation` block, at least `status: draft`: the build
  rejects a record without one.
- After editing records, run the equivalence test. A record that intentionally
  differs from the legacy database must be listed in `EXPECTED_DIFFERENCES` in
  `tests/test_records.py` with the reason and the expected size.

## Contributions through issues

- New records start in the wizard of the dashboard (`/contribute/`,
  `dashboard/src/lib/wizard.ts`), which opens the issue form
  `wizard-record.yml` prefilled through the URL. GitHub prefills text fields
  but not dropdowns, so that form is `new-record.yml` with each dropdown
  turned into a text field (`contribute.wizard_record_form`): same ids, same
  labels, same `new-record` label, and the bot reads it as the new-record
  form. The
  wizard takes the fields, options and units of the form from
  `data/contribute.json` (`contribution` in `pages/build.py`): it never has
  its own copy of them. A unit it offers is converted for its preview with
  the factor the bot and the build give it; a test checks they agree.
  Its figure digitizer (`digitize.ts`, `Digitizer.svelte`) only fills the
  fields of the points: the image never leaves the browser and its
  calibration is not stored.
  "Propose a change" opens `change-record.yml`, prefilled through the URL
  (`contribute.prefill_change`). Its one prefilled dropdown, *What to do*,
  shows "Change the values" by default instead; a test checks that the two
  agree.
- The bot reads a unit that counts without saying what as counting particles
  (`contribute.per_particle`): `eV` is `eV/particle`, `m^4/s` is
  `m^4/s/particle`, `m^-3 Pa^-0.5` is `particle/m^3/Pa^0.5`. The unit typed
  is kept in `unit_as_printed`. A unit that needs a transformation
  (`contribute.read_unit`: a volume of gas, a value per unit mass, an atomic
  fraction) gets one from the bot in a new record; the change form leaves them
  to a maintainer. In a new record a volume of gas is stored as pressure x
  volume (`atm*cm^3/...`) with `gas_volume_to_amount`, at the temperature and
  pressure the contributor gives (`GAS_REFERENCES`), and not as `ccSTP` or
  `ccNTP`, whose definitions are HTM's (0 °C and 1 bar, 20 °C and 1 atm). The
  forms are generated from `contribute.py`: edit it,
  then run `htm contribute form`. A test fails if they drift, including when
  a material is added to `data/materials`.
- A material that HTM does not have (decided on 29 December 2026): the
  new-record form describes it and the bot writes `data/materials/<id>.yaml` in
  the pull request of the record (`_Reader.new_material`), with the regenerated
  `new-record.yml`. The file only depends on the answers, so that parallel pull
  requests for one new material agree: put nothing in it about the issue or
  its author. A name HTM has (`find_material`) is used instead. A formula gives
  the composition; that of an alloy stays as text in `note`.
- Families of a material: its kind sets them (`MATERIAL_KINDS`), and the
  dashboard groups materials by them (`material_group` in `pages/build.py`). A
  steel is `steel, alloy, metal`; more specific families can be added after.
  The website shows the `name` of a material, or its entry in
  `MATERIAL_NAMES` for the older ones named after their id.
- `.github/workflows/contribute.yml` (must be on `main`: issue events run from
  the default branch) runs `htm contribute from-issue` and opens a PR from
  `contrib/issue-<N>` into `main`. It uses a GitHub App token
  (`HTM_BOT_APP_ID`, `HTM_BOT_PRIVATE_KEY`) so CI runs on its PRs. Editing the
  issue adds a commit to the same PR.
- GitHub shows a form only when the issue is opened: an edited issue is plain
  text. So the bot rewrites the issue body once, adding the options of each
  dropdown as an HTML comment above its answer (`annotate_issue_body`; the
  comments only show while editing, and the parser drops them). The job skips
  the `edited` event of its own rewrite. Typed answers are matched whatever
  the case and spacing (`match_option`), and a wrong one is answered with the
  options.
- `.github/workflows/record-report.yml` comments on every PR touching `data/`;
  plots go to the orphan branch `bot-assets`. A PR from a fork only gets a
  read-only token: `record-report-publish.yml` (must be on `main`) posts its
  report, treating the uploaded files as untrusted.
- Deprecation (decided on 23 December 2026): a record that is wrong or
  superseded gets `curation.deprecated` (`reason`, `date`, optional
  `replaced_by`) and is never deleted. *Propose to deprecate it* in the change
  form makes the bot open a PR; merging it is the approval. Status, flags and
  verifications stay. `htm.database` leaves these records out;
  `htm.get` returns them with a warning and `htm.load(include_deprecated=True)`
  returns all. The compiled JSON holds them all, so code reading it directly
  must test the field. The build refuses a record in use that is computed from
  a deprecated one, and a replacement that is missing or deprecated.
- Contributed records are not in `data/migration/legacy.yaml`; the
  equivalence test skips them. Changing a migrated record's values still
  needs an `EXPECTED_DIFFERENCES` entry.
- Verification: on a PR, someone with write access who did not contribute
  the record comments `/verify <id>` (or `/verify all`), then a note on what
  was checked. Open flags must be resolved: the note is required when there
  are any, and they move into the new `curation.verifications` entry.
  A problem raised on a record is an open flag, which the change form adds
  with *Only flag it for a verifier*; a verified record then goes back to
  draft.
  The maintainers listed under `verify_own` in `.github/curation.yaml` may
  verify their own contributions (decided on 16 December 2026): the note is
  then always required and a sentence saying so is added to it. The bot reads
  that file from the base branch, never from the pull request.
  `.github/workflows/curate.yml` (must be on `main`) handles the comment and
  commits to the PR branch; it never runs the PR's code. It pushes to a fork's
  branch only when the PR allows edits by maintainers, and otherwise asks the
  contributor to tick that box. A verified record whose values change must go back to draft or be
  verified again: the `curation` job in `ci.yml` (`htm curate check`) fails
  otherwise.

## Literature watch

- `.github/workflows/literature-watch.yml` runs on the 2nd of each month and
  opens one issue, labelled `literature-watch`, listing the papers registered
  at Crossref during the previous month that may hold a record. No candidate,
  no issue. It can be run by hand for another period, or as a dry run.
- It matches titles only (a hydrogen species and a transport property), in a
  few journals read in full and through title searches across all journals,
  with a stricter rule for the latter. The journals, searches and words are in
  `.github/literature-watch.yaml`; after changing them run `htm watch check`
  (a test fails below 70% of the papers HTM already cites).
- It never proposes a value and nobody has read the papers it lists: each line
  of the digest links to the new-record form with only the DOI filled in.
- Papers in `data/sources`, in an earlier digest, or under `ignore` in the
  configuration are left out.
- Why titles and Crossref: Crossref needs no key; publishers give few
  abstracts to open indexes (none for Journal of Nuclear Materials in 2025)
  and abstracts added noise where they exist; Google Scholar has no API and
  forbids automated queries.

## Gotchas

- pint 0.26 raises `OffsetUnitCalculusError` on `array * u.degC`. Use
  `u.Quantity(array, u.degC)`.
- numpy 2: `repr(np.float64(x))` is `np.float64(x)`. Convert to `float` before
  writing CSV files, or every value reads back as NaN.
- `references.bib` has errors: untitled entries, a wrong year (Begun, 2008 for
  a 1980 paper), free-text citations. Source files say `[title unknown]` with
  a note rather than inventing anything.
- Windows: pip installs of packages with deep paths (jedi, the HTM wheel
  itself) fail in a long temporary path. Use a short path for temporary
  environments and delete it after.
- `sed -i` with a line number is fragile after earlier edits shift lines;
  prefer the Edit tool or match on content.
- `htm.k_B`, `htm.Rg` and `htm.avogadro_nb` are CODATA values from
  `scipy.constants`. The records build uses them too, so equivalence holds.

## Repository and branches (December 2026)

- The repository is `IAEA-NDS/h-transport-materials` since 15 December 2026
  (transferred from `RemDelaporteMathurin`). The website is
  `https://iaea-nds.github.io/h-transport-materials/`. The bot's GitHub App
  (`htm-records-bot`) is installed on IAEA-NDS.
- `main`: builds `htm.database` from the records (PR #329, merged on
  15 December 2026). `htm.legacy_database()` and `HTM_LEGACY_DATABASE=1` give
  the old database. Installing from git does not work yet (the compiled JSON
  is only generated by the release workflow); use a clone with
  `pip install -e ".[build]"`. Released on 15 December 2026 as database
  2026.1 (`data-2026.1`) and package 1.0.0 (`v1.0.0`), then database 2026.2
  and package 1.0.1 the same day (2026.2 is the first file without NaN);
  0.18.4 was the last release built on the legacy Python database.
- The site deploys from `main` and the contribution bot opens its PRs into
  `main`.
- The feature branches of the overhaul are merged and deleted.
- `bot-assets`: orphan branch holding the record report's plots. It stays:
  `gh pr comment --attach` refuses the workflow token and the bot's App token
  (tested in PR #333, 15 December 2026).
