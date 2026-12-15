# First release from `main`: checklist and release notes

Task 1.8 of the [implementation plan](implementation-plan.md). Decided by Rémi on 15 December 2026: the database release is `2026.1` (tag `data-2026.1`) and the package release is `1.0.0` (tag `v1.0.0`).

Both releases were published on 15 December 2026, and every item below was checked. It was the first real run of the two release workflows; keep this file as the model for the next release until the maintainer guide (task 4.1) replaces it.

## Checklist

The order matters: the package release bundles the latest database release and refuses to build without one.

- [x] `main` is green: CI, the documentation build and the Pages deployment.
- [x] On GitHub, draft a release with the new tag `data-2026.1` on `main`, titled "Database 2026.1", with the notes below. Publish it.
- [x] The "Database release" workflow succeeds and the release shows `htm-data-2026.1.json` and `htm-schema-2026.1.zip`.
- [x] Download `htm-data-2026.1.json` and check `data_version` is `2026.1` and `schema_version` is `0.2.0`.
- [x] Draft a release with the new tag `v1.0.0` on `main`, titled "1.0.0", with the notes below. Publish it.
- [x] The "Upload Python Package" workflow succeeds: its log says "bundling database release data-2026.1", and the release shows `database.json` and `htm-data-2026.1.json`.
- [x] In a fresh environment: `pip install h-transport-materials==1.0.0`, then `python -c "import h_transport_materials as htm; print(htm.__version__, htm.database_version, len(htm.database))"` prints `1.0.0 2026.1 482`.
- [x] Tick task 1.8 in the implementation plan, and update the README: the sentence saying the PyPI release still ships the former database no longer holds.

If the second job of the package workflow fails at `pip install`, PyPI had not listed the new version yet: run the failed job again.

The README used to link `releases/latest/download/database.json`, which follows the latest release and breaks when that is a database release. It now links the JSON of a named database release instead; task 2.1 adds fixed addresses on the website.

## Notes for the database release `data-2026.1`

> **HTM database 2026.1**
>
> First versioned release of the HTM database: 482 records (208 diffusivity, 137 solubility, 94 permeability, 25 recombination, 18 dissociation) for 50 materials, from 168 sources. 134 records carry digitised data points.
>
> The database is attached as one JSON file, `htm-data-2026.1.json`, with its JSON Schemas (`htm-schema-2026.1.zip`). Record format: 0.2.0.
>
> Every record is a draft, except one that is disputed (`htm:LiPb-D-H-fauvet1988`): none has been verified against its source yet. Each record keeps the values as its paper prints them, cites its source, and lists every conversion HTM applies.
>
> Compared with the database shipped in the package 0.18.4:
>
> - 473 records replace the 473 properties of 0.18.4, with the same values except those listed below.
> - 9 records are new: `htm:C-D-D-dolan2021`, `htm:SS316L-D-H-alberghi2023`, and seven Li-Pb solubilities from Alberghi 2023 (`htm:LiPb-S-H-alberghi2023-a` to `-d`, `htm:LiPb-S-D-alberghi2023-a` to `-c`).
>
> Values that differ from 0.18.4:
>
> - `htm:Fe-D-H-addach2005`: 1.5e4 to 1.7e4 times larger. The fit printed in the paper (1.02e-6 cm2/s, 19.6 kJ/mol) is probably in m2/s; the record now fits the points of Table 2 of the paper (issue #320).
> - `htm:LiPb-S-H-candido2022` and `htm:LiPb-S-H-candido2022-b`: about 1.5 % different. They are converted with the molar mass of the Pb-15.7Li sample instead of Pb-17Li, and are single values at 573 K instead of a 572 to 574 K range.
> - `htm:LiPb-D-H-fauvet1988` and `htm:LiPb-S-H-fauvet1988`: single values at 450 °C instead of a 722 to 724 K range. Values unchanged.
> - `htm:Li50Pb50-S-H-schumacher1990`: about 1 % different. The authors' fit is used instead of a fit of the digitised points.
> - `htm:Li-S-H-veleckis1974`, `htm:Li-S-H-smith1979`, `htm:Li-S-D-smith1979`, `htm:Li-S-T-smith1979`: up to 0.02 % different. The cited densities are used instead of values derived from them.
> - `htm:Pd-S-H-favreau1954`, `htm:Pd-S-T-favreau1954`: up to 0.001 % different, for the same reason.
> - `htm:FLiBe-S-H-field1967`, `htm:FLiBe-S-D-field1967`: up to 0.0001 % different. The molar mass of FLiBe comes from the table of atomic weights.

## Notes for the package release `v1.0.0`

> **h-transport-materials 1.0.0**
>
> `htm.database` is now built from the record database. This release ships database 2026.1 (see the release `data-2026.1` for its content and for the values that differ from 0.18.4).
>
> Compatibility with scripts written for 0.18 is not guaranteed. Filtering, values with units and plotting (`htm.diffusivities.filter(...)`, `.value(T)`, `htm.plotting.plot`) work as before.
>
> New:
>
> - `htm.get("htm:W-D-H-frauenfelder1969")` returns one property by its permanent record identifier.
> - Each property carries its record: `.record_id`, and `.record` with the values as printed, the conversions applied and the curation status.
> - `htm.database_version` gives the database release shipped with the package (`"2026.1"`).
> - `htm.load(path)` and `htm.get(id, path)` read another compiled database file, for example one attached to a database release.
> - A command line tool, `htm`: build the database, add a source from its DOI, verify or dispute a record. It needs the new `build` extra: `pip install h-transport-materials[build]`.
>
> Changed:
>
> - `htm.database` holds 482 properties (473 in 0.18.4). A few values differ: they are listed in the release `data-2026.1`.
> - The former database, defined in Python modules, is no longer behind `htm.database`. It is still in the package, as `htm.legacy_database()`, or behind `htm.database` when the environment variable `HTM_LEGACY_DATABASE=1` is set. It will be removed in a later release.
> - Package versions and database versions are now separate: the package follows semantic versioning (`v1.0.0`), the database is versioned by date (`2026.1`).
>
> Contributing a record no longer needs Python or git: the forms on the repository and the buttons on the [dashboard](https://remdelaportemathurin.github.io/h-transport-materials/) open a pull request.
