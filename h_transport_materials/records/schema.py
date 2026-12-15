"""Exports JSON Schemas, for validation outside Python.

Two families:

- ``record``, ``material``, ``source``: the files under ``data/``, as a
  contributor writes them. Generated from the pydantic models.
- ``database``, ``record-file``: the compiled JSON, as a user downloads it
  (the whole database, or one record with its source and material). They
  state what a reader can rely on and allow additional fields.

Usage::

    python -m h_transport_materials.records.schema --out dist/schema
"""

import argparse
import json
from pathlib import Path

from .models import Curation, Material, Record, Source

MODELS = {"record": Record, "material": Material, "source": Source}


_PROPERTIES = ["diffusivity", "solubility", "permeability", "recombination_coeff", "dissociation_coeff"]
_STRING = {"type": "string", "minLength": 1}

_COMPILED_DEFS = {
    "record": {
        "description": "A record as written in data/records, plus what the build adds",
        "type": "object",
        "required": ["id", "property", "material", "isotope", "source", "reported", "normalized", "curation"],
        "properties": {
            "id": {"type": "string", "pattern": "^htm:"},
            "property": {"enum": _PROPERTIES},
            "material": {**_STRING, "description": "id of a material of the database"},
            "isotope": {"enum": ["H", "D", "T"]},
            "source": {"type": "object", "required": ["key"], "properties": {"key": _STRING}},
            "reported": {"type": "object", "description": "the values as the source prints them"},
            "transformations": {"type": "array", "description": "what HTM did to the reported values"},
            "htm_assumptions": {"type": "array", "description": "the transformations that are HTM's own choices"},
            "normalized": {
                "type": "object",
                "description": "the values in HTM's units, computed from reported and transformations",
                "required": ["selected"],
            },
            "curation": {
                "type": "object",
                "required": ["status"],
                "properties": {"status": {"enum": list(Curation.model_fields["status"].annotation.__args__)}},
            },
        },
    },
    "material": {"type": "object", "required": ["id"], "properties": {"id": _STRING}},
    "source": {"type": "object", "required": ["key"], "properties": {"key": _STRING}},
}
_VERSIONS = {
    "schema_version": {**_STRING, "description": "version of the record format"},
    "data_version": {**_STRING, "description": "database release, e.g. 2026.1, or a development label"},
}


def compiled_schemas():
    """Returns JSON Schemas of the compiled files: the database and one record"""
    draft = "https://json-schema.org/draft/2020-12/schema"
    return {
        "database": {
            "$schema": draft,
            "title": "HTM compiled database",
            "type": "object",
            "required": ["schema_version", "data_version", "materials", "sources", "records"],
            "properties": {
                **_VERSIONS,
                "materials": {"type": "array", "items": {"$ref": "#/$defs/material"}},
                "sources": {"type": "array", "items": {"$ref": "#/$defs/source"}},
                "records": {"type": "array", "items": {"$ref": "#/$defs/record"}},
            },
            "$defs": _COMPILED_DEFS,
        },
        "record-file": {
            "$schema": draft,
            "title": "One HTM record, with its source and its material",
            "type": "object",
            "required": ["schema_version", "data_version", "record", "source", "material"],
            "properties": {
                **_VERSIONS,
                "record": {"$ref": "#/$defs/record"},
                "source": {"$ref": "#/$defs/source"},
                "material": {"$ref": "#/$defs/material"},
            },
            "$defs": _COMPILED_DEFS,
        },
    }


def json_schemas():
    """Returns a dict name -> JSON Schema"""
    return {**{name: model.model_json_schema() for name, model in MODELS.items()}, **compiled_schemas()}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default=Path("dist/schema"), type=Path)
    args = parser.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    for name, schema in json_schemas().items():
        path = args.out / f"{name}.schema.json"
        path.write_text(json.dumps(schema, indent=1), encoding="utf-8")
        print(f"wrote {path}")


if __name__ == "__main__":
    main()
