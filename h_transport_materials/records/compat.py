"""Converts built records into the existing htm property objects.

This is the compatibility layer: code using ``htm.diffusivities.filter(...)``
keeps working when the database is loaded from compiled records.
"""

import re

import numpy as np

import h_transport_materials as htm

from .doi import normalize_doi
from .units import ENERGY_UNIT, ureg

CLASSES = {
    "diffusivity": htm.Diffusivity,
    "solubility": htm.Solubility,
    "permeability": htm.Permeability,
    "recombination_coeff": htm.RecombinationCoeff,
    "dissociation_coeff": htm.DissociationCoeff,
}

LAWS = {"sieverts": "sievert", "henry": "henry", None: None}


def _quantity(d):
    return ureg.Quantity(d["value"], ureg.Unit(d["unit"]))


def _plain(text):
    """Lowercase text without BibTeX braces, dashes or extra spaces, for matching"""
    text = re.sub(r"[{}]", "", text or "").translate(_DASHES)
    return re.sub(r"\s+", " ", text).strip().lower()


_DASHES = dict.fromkeys(map(ord, "‐‑‒–—−"), "-")


def _legacy_bib_key(source):
    """Key of the matching references.bib entry, so author, year and bibdata
    work as today: by DOI, else by title and year. Falls back to the source key."""
    entries = htm.bib_database.entries
    if source.get("doi"):
        doi = normalize_doi(source["doi"])
        for key, entry in entries.items():
            if normalize_doi(entry.fields.get("doi", "")) == doi:
                return key
    title = _plain(source.get("title"))
    year = str(source.get("year"))
    for key, entry in entries.items():
        if (
            not entry.fields.get("doi")
            and _plain(entry.fields.get("title")) == title
            and str(entry.fields.get("year")) == year
        ):
            return key
    if title == "[title unknown]" and (source.get("authors") or source.get("editors")):
        # the bib entry has no title either: match first author and year
        family = _plain((source.get("authors") or source.get("editors"))[0]["family"])
        matches = [
            key
            for key, entry in entries.items()
            if not entry.fields.get("title")
            and str(entry.fields.get("year")) == year
            and entry.persons.get("author")
            and _plain(" ".join(entry.persons["author"][0].last_names)) == family
        ]
        if len(matches) == 1:
            return matches[0]
    return source["key"]


def to_property(built, materials, sources):
    """Builds an htm property object from a built record

    Args:
        built (dict): one entry of build()["records"]
        materials (dict): material id -> material dict
        sources (dict): source key -> source dict

    Returns:
        htm.ArrheniusProperty: the property, with the record id attached as
            ``prop.record_id`` and the full record as ``prop.record``
    """
    n = built["normalized"]
    if n["selected"] == "constant":
        T = _quantity(n["temperature"])
        pre_exp, act_energy, T_range = _quantity(n["value"]), 0 * ENERGY_UNIT, (T, T)
    else:
        pre_exp, act_energy = _quantity(n["pre_exp"]), _quantity(n["act_energy"])
        T_range = (
            tuple(ureg.Quantity(v, ureg.K) for v in n["range"]["value"])
            if n["range"]
            else None
        )

    source = sources[built["source"]["key"]]
    kwargs = dict(
        pre_exp=pre_exp,
        act_energy=act_energy,
        range=T_range,
        isotope=built["isotope"],
        source=_legacy_bib_key(source),
        note=built["note"],
    )
    cls = CLASSES[built["property"]]
    if built["property"] in ("solubility", "permeability"):
        kwargs["law"] = LAWS[built["law"]]
    if cls is htm.Solubility:
        kwargs["S_0"], kwargs["E_S"] = kwargs.pop("pre_exp"), kwargs.pop("act_energy")
    elif cls is htm.Diffusivity:
        kwargs["D_0"], kwargs["E_D"] = kwargs.pop("pre_exp"), kwargs.pop("act_energy")

    prop = cls(**kwargs)
    if "points" in n:
        # set after construction so the selected fit is kept, not refitted
        prop.data_T = _quantity(n["points"]["T"])
        prop.data_y = _quantity(n["points"]["y"])
        errors = n["points"].get("y_error")
        if errors:
            prop.data_y_low, prop.data_y_high = (
                # None (no bar on that side) becomes nan
                ureg.Quantity(np.array(errors[end], dtype=float), ureg.Unit(errors["unit"])).to(prop.units)
                for end in ("low", "high")
            )

    material = materials[built["material"]]
    legacy = material.get("htm_legacy")
    prop.material = getattr(htm, legacy) if legacy else htm.Material(material["name"])
    if prop.bibsource is None:
        # no references.bib entry: author and year from the source file
        people = source.get("authors") or source.get("editors")
        prop.author = people[0]["family"].lower()
        prop.year = source["year"]
    prop.record_id = built["id"]
    prop.record = built
    return prop


def to_properties_group(db):
    """Builds an htm.PropertiesGroup from a compiled database (dict)"""
    materials = {m["id"]: m for m in db["materials"]}
    sources = {s["key"]: s for s in db["sources"]}
    return htm.PropertiesGroup(
        to_property(r, materials, sources) for r in db["records"]
    )
