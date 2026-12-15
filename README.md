# H-transport-materials
[![DOI](https://zenodo.org/badge/488195123.svg)](https://zenodo.org/badge/latestdoi/488195123)
![CI](https://github.com/RemDelaporteMathurin/h-transport-materials/actions/workflows/ci.yml/badge.svg)
[![codecov](https://codecov.io/github/RemDelaporteMathurin/h-transport-materials/branch/main/graph/badge.svg?token=zroa7Y8If6)](https://codecov.io/github/RemDelaporteMathurin/h-transport-materials)

H-transport-materials (HTM) is an open database of hydrogen transport properties of materials: diffusivity, solubility, permeability, and recombination and dissociation coefficients, for H, D and T.

HTM exists to stop errors propagating from papers to users. Each record keeps the values as the paper prints them, cites its source, and lists every conversion HTM applies. Each record also has a status (draft, verified or disputed) that says whether someone has checked it against the paper.

HTM has three components, all in this repository:

| Component | What it is | Where |
| --- | --- | --- |
| The database | One file per record, compiled into a single JSON file with a published schema | [`data/`](https://github.com/RemDelaporteMathurin/h-transport-materials/tree/main/data), [`htm-data.json`](https://remdelaportemathurin.github.io/h-transport-materials/data/latest/htm-data.json) |
| The interactive dashboard | A website to explore, plot, filter and download the records | [remdelaportemathurin.github.io/h-transport-materials](https://remdelaportemathurin.github.io/h-transport-materials/) |
| The Python interface | The `h_transport_materials` package, to query, convert and plot the properties in scripts | [PyPI](https://pypi.org/project/h-transport-materials/) |

The dashboard and the Python interface read the same compiled JSON file, so they show the same values.

# The database

The records are YAML files in [`data/records`](https://github.com/RemDelaporteMathurin/h-transport-materials/tree/main/data/records), one per source, property, isotope and material. Materials and sources have their own folders. A record has a permanent identifier such as `htm:W-D-H-frauenfelder1969`.

- The database is released in versions named by date, such as `2026.1`. The website shows the latest one.
- The whole database as one JSON file: [latest release](https://remdelaportemathurin.github.io/h-transport-materials/data/latest/htm-data.json), or a given release, for example [2026.1](https://remdelaportemathurin.github.io/h-transport-materials/data/2026.1/htm-data.json). The [list of releases](https://remdelaportemathurin.github.io/h-transport-materials/data/versions.json) is a JSON file too.
- One record as JSON, with its source and material: `records/<id>/record.json`, for example [W-D-H-frauenfelder1969](https://remdelaportemathurin.github.io/h-transport-materials/records/W-D-H-frauenfelder1969/record.json). Each record page has a download link.
- The records as they are on `main`, not released yet: [development build](https://remdelaportemathurin.github.io/h-transport-materials/data/dev/htm-data.json).
- JSON Schemas: [whole database](https://remdelaportemathurin.github.io/h-transport-materials/schema/database.schema.json), [one record file](https://remdelaportemathurin.github.io/h-transport-materials/schema/record-file.schema.json), and the [record files of `data/`](https://remdelaportemathurin.github.io/h-transport-materials/schema/record.schema.json).

All the addresses are listed in the [documentation](https://h-transport-materials.readthedocs.io/en/latest/user/data_access.html).

The design of the record format is described in [docs/rfc/0001-data-records.md](https://github.com/RemDelaporteMathurin/h-transport-materials/blob/main/docs/rfc/0001-data-records.md).

# The interactive dashboard

The [dashboard](https://remdelaportemathurin.github.io/h-transport-materials/) needs nothing installed. It plots properties across materials and isotopes, shows the experimental points behind a fitted law where they were digitised, and has one page per record with its source and status. It shows the latest database release, and is rebuilt after each merge and each release.

# The Python interface

```
pip install h-transport-materials
```

```python
import h_transport_materials as htm

# filter the properties
diffusivities = htm.diffusivities.filter(material="tungsten", isotope="H")

# one record by its identifier
D = htm.get("htm:W-D-H-frauenfelder1969")
print(D.value(900 * htm.ureg.K))

htm.plotting.plot(diffusivities)
```

Each package release ships one release of the database: `htm.database_version` says which (`2026.1` for the package 1.0.0).

To work on the records themselves, install from a clone of this repository; the database is then compiled from `data/`:

```
git clone https://github.com/RemDelaporteMathurin/h-transport-materials
cd h-transport-materials
pip install -e ".[build]"
```

The [documentation](https://h-transport-materials.readthedocs.io/en/latest/) covers installation, the user guide and the API. It was written for the former database and is being updated; [example_records.ipynb](https://github.com/RemDelaporteMathurin/h-transport-materials/blob/main/example_records.ipynb) gives a tour of the records.

# Contribute

No software and no knowledge of git are needed: a web form becomes a pull request, and a report with plots and checks is posted on it.

- [Propose a new record](https://github.com/RemDelaporteMathurin/h-transport-materials/issues/new?template=new-record.yml)
- [Propose a change to a record](https://github.com/RemDelaporteMathurin/h-transport-materials/issues/new?template=change-record.yml)

The dashboard has buttons that open the same forms, prefilled from what you are viewing.

A record starts as a draft. Someone with write access who did not contribute it checks it against the paper, then verifies or disputes it with a comment on the pull request.

Spotted a bug, or have a suggestion? Open an [issue](https://github.com/RemDelaporteMathurin/h-transport-materials/issues/new/choose).

# Roadmap

In 2027 the repository moves to the IAEA-NDS organisation. The plan is in [docs/roadmap](https://github.com/RemDelaporteMathurin/h-transport-materials/blob/main/docs/roadmap/roadmap.md).

# Citing h-transport-materials

If you have used h-transport-materials, please consider acknowledging it by citing the [DOI](https://doi.org/10.5281/zenodo.7888448)

Or the following bibtex

```bibtex
@misc{delaporte-mathurin_remdelaportemathurinh-transport-materials_2023,
	title = {{RemDelaporteMathurin}/h-transport-materials: {Test} release 2},
	shorttitle = {{RemDelaporteMathurin}/h-transport-materials},
	url = {https://zenodo.org/record/7888448},
	abstract = {Full Changelog: https://github.com/RemDelaporteMathurin/h-transport-materials/compare/v0.12.7-alpha...v0.12.7-beta},
	urldate = {2023-05-08},
	publisher = {Zenodo},
	author = {Delaporte-Mathurin, Rémi and Fuerst, Thomas and Dark, James},
	month = may,
	year = {2023},
	doi = {10.5281/zenodo.7888448},
}
```

When you use a value, please also cite the paper it comes from: each record gives its DOI.
