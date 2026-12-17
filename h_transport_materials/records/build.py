"""Builds the compiled database from the YAML records.

Usage::

    python -m h_transport_materials.records.build --out dist/htm-data.json

Each record goes through: schema validation, unit parsing, the record's
transformations (in order), selection of the Arrhenius parameters, and
conversion to normalised SI units. Nothing in the YAML is modified.
"""

import argparse
import dataclasses
import json
from pathlib import Path

import numpy as np
import pint
import yaml

import h_transport_materials as htm

from . import transforms
from .models import ID_PATTERN, SCHEMA_VERSION, ElementTable, Material, Record, Source
from .doi import normalize_doi
from .units import ENERGY_UNIT, NORMALIZED_UNITS, quantity, ureg

DATA_DIR = Path(__file__).resolve().parents[2] / "data"

# largest relative difference allowed between an author fit and the fit of
# the points over the measured range before a curator has to choose
FIT_TOLERANCE = 0.10


class BuildError(Exception):
    pass


def _load_yaml(path):
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def load(data_dir=DATA_DIR):
    """Loads and validates the element table, materials, sources and records.

    Returns:
        tuple: (elements, materials, sources, records) where records is a
            list of (Record, Path) tuples
    """
    data_dir = Path(data_dir)
    elements = ElementTable(**_load_yaml(data_dir / "elements.yaml"))
    materials = {}
    for path in sorted((data_dir / "materials").glob("*.yaml")):
        m = Material(**_load_yaml(path))
        materials[m.id] = m
    sources = {}
    for path in sorted((data_dir / "sources").glob("*.yaml")):
        s = Source(**_load_yaml(path))
        if path.stem != s.key:
            raise BuildError(f"{path.name}: file name must be the source key {s.key}")
        sources[s.key] = s

    dois = {normalize_doi(s.doi): k for k, s in sources.items() if s.doi}
    for m in materials.values():
        try:
            for composition in (m.composition, m.formula_units):
                if composition:
                    transforms.molar_mass(composition, elements)
        except ValueError as e:
            raise BuildError(f"material {m.id}: {e}") from e
        ref = m.density.source if m.density else None
        if ref and (normalize_doi(ref.doi) not in dois if ref.doi else ref.key not in sources):
            raise BuildError(
                f"material {m.id}: density source {ref.doi or ref.key} has no source file"
            )

    records, seen = [], set()
    for path in sorted((data_dir / "records").glob("*.yaml")):
        try:
            r = Record(**_load_yaml(path))
        except Exception as e:
            raise BuildError(f"{path.name}: {e}") from e
        if r.id in seen:
            raise BuildError(f"duplicate id {r.id}")
        seen.add(r.id)
        if path.stem != r.id.removeprefix("htm:"):
            raise BuildError(f"{path.name}: file name must match id {r.id}")
        if r.material not in materials:
            raise BuildError(f"{r.id}: unknown material {r.material!r}")
        r.source.key = _resolve_source(r, sources)
        if not r.id.split(":")[1].startswith(materials[r.material].code + "-"):
            raise BuildError(
                f"{r.id}: id must start with material code {materials[r.material].code}"
            )
        records.append((r, path))
    return elements, materials, sources, records


def _resolve_source(record, sources):
    """Returns the key of the source a record cites (by DOI or key)"""
    if record.source.doi is not None:
        doi = normalize_doi(record.source.doi)
        keys = [k for k, s in sources.items() if s.doi and normalize_doi(s.doi) == doi]
        if not keys:
            raise BuildError(
                f"{record.id}: no source file for DOI {doi}."
                f" Run: htm source add {doi}"
            )
        key = keys[0]
    else:
        key = record.source.key
        if key not in sources:
            raise BuildError(f"{record.id}: unknown source {key!r}")
    if ID_PATTERN.match(record.id)["source"] != key:
        raise BuildError(f"{record.id}: id does not match source key {key}")
    return key


def _read_points(reported, folder):
    data = np.genfromtxt(folder / reported.file, delimiter=",", ndmin=2)
    columns = data[:, [reported.x.column, reported.y.column]]
    if not np.isfinite(columns).all(axis=1).any():
        raise BuildError(f"{reported.file}: no row with two numbers")

    def physical(axis):
        col = data[:, axis.column]
        if axis.scale == "ln":
            col = np.exp(col)
        elif axis.scale == "log10":
            col = 10**col
        # Quantity() rather than multiplication: works with offset units (degC)
        return ureg.Quantity(col / axis.factor, ureg.Unit(axis.unit))

    x, y = physical(reported.x), physical(reported.y)
    ends = _read_errors(reported, data, physical, y)
    if reported.x.quantity == "inverse_temperature":
        T = 1 / x
    elif reported.x.quantity == "temperature":
        T = x
    else:
        raise BuildError("x axis must be temperature or inverse_temperature")
    return T.to(ureg.K), y, data, ends


def _read_errors(reported, data, physical, y):
    """(low, high) ends of the error bars in the unit of y, nan where there is none"""
    errors = reported.y_error
    if errors is None:
        return None
    if max(errors.columns) >= data.shape[1]:
        raise BuildError(f"{reported.file}: no column {max(errors.columns)} for the error bars")
    if errors.given_as == "positions":
        low, high = (physical(reported.y.model_copy(update={"column": c})) for c in errors.columns)
    else:
        sizes = [
            physical(reported.y.model_copy(update={"column": c, "scale": "linear"}))
            for c in errors.columns
        ]
        if any((s.magnitude < 0).any() for s in sizes):
            raise BuildError(f"{reported.file}: the plus_minus columns hold lengths, which cannot be negative")
        low, high = y - sizes[0], y + sizes[-1]
    # comparisons with nan are false: a missing end is never outside
    outside = (low.magnitude > y.magnitude * (1 + 1e-9)) | (high.magnitude < y.magnitude * (1 - 1e-9))
    if outside.any():
        rows = ", ".join(str(i + 1) for i in np.flatnonzero(outside))
        raise BuildError(f"{reported.file}: the point is outside its own error bar, row {rows}")
    if not (np.isfinite(low.magnitude) | np.isfinite(high.magnitude)).any():
        raise BuildError(f"{reported.file}: the error bar columns are empty")
    return low, high


def _energy(q):
    """An activation energy, also when printed as a temperature (E / k_B in K)"""
    energy = quantity(q.value, q.unit)
    if energy.check("[temperature]"):
        return energy.to(ureg.K) * htm.k_B
    return energy


def _arrhenius_law(law):
    """(pre_exp, act_energy) of an arrhenius or log_linear law"""
    if law.form == "arrhenius":
        return quantity(law.pre_exp.value, law.pre_exp.unit), _energy(law.act_energy)
    ln_base = 1.0 if law.base == "e" else np.log(10)
    pre_exp = np.exp(law.intercept * ln_base) * ureg.Unit(law.y_unit)
    if law.act_energy is not None:
        return pre_exp, _energy(law.act_energy)
    slope = quantity(law.slope.value, law.slope.unit).to(ureg.K)
    return pre_exp, -slope * ln_base * htm.k_B


def _ends(value, uncertainty, parse=lambda q: quantity(q.value, q.unit)):
    """(low, high) of a quantity and its printed uncertainty"""
    if uncertainty.kind == "factor":
        return value / uncertainty.value, value * uncertainty.value
    if uncertainty.kind == "relative":
        delta = abs(value) * quantity(uncertainty.value, uncertainty.unit).m_as(ureg.dimensionless)
    else:
        delta = parse(uncertainty).to(value.units)
    return value - delta, value + delta


def _law_ends(law):
    """What a printed law is uncertain about: name -> (kind, low, high, uncertainty)

    The kind is "value" (pre-exponential factor or constant) or "energy".
    """
    out = {}
    if law.form == "constant":
        if u := law.uncertainty:
            out["value"] = ("value", *_ends(quantity(law.value.value, law.value.unit), u), u)
        return out
    pre_exp, act_energy = _arrhenius_law(law)
    if law.form == "log_linear":
        if u := law.intercept_uncertainty:
            ends = (i.m_as(ureg.dimensionless) for i in _ends(ureg.Quantity(law.intercept), u))
            low, high = (_arrhenius_law(law.model_copy(update={"intercept": i}))[0] for i in ends)
            out["pre_exp"] = ("value", low, high, u)
        if u := law.slope_uncertainty:
            ends = _ends(quantity(law.slope.value, law.slope.unit).to(ureg.K), u)
            ln_base = 1.0 if law.base == "e" else np.log(10)
            out["act_energy"] = ("energy", *(-s * ln_base * htm.k_B for s in ends), u)
    elif u := law.pre_exp_uncertainty:
        out["pre_exp"] = ("value", *_ends(pre_exp, u), u)
    if u := law.act_energy_uncertainty:
        out["act_energy"] = ("energy", *_ends(act_energy, u, _energy), u)
    if u := law.value_uncertainty:
        out["law"] = ("value", *_ends(pre_exp, u), u)
    return out


def _inverted(record):
    """Whether the transformations turn the low end of a value into its high end"""
    ops = ("sieverts_constant_to_solubility", "reciprocal")
    return sum(t.op in ops for t in record.transformations) % 2 == 1


def _transformed(record, start, **values):
    """The state after the record's transformations, starting with other values

    An uncertainty goes through the same steps as the value: they are applied
    to its two ends.
    """
    state = dataclasses.replace(start, **values, derived={}, log=[])
    for t in record.transformations:
        transforms.apply(state, t)
    return state


def _check_invertible(record, ends):
    if _inverted(record) and any((np.asarray(e.magnitude) <= 0).any() for e in ends):
        raise BuildError(
            "an uncertainty reaches zero, so the inverse of the value has no upper limit."
            " Leave the uncertainty out and say so in the note"
        )


def _law_uncertainty(record, law, start, state, attributes, target):
    """Normalised uncertainties of a printed law

    Args:
        law: the reported law, or the authors' fit
        start (State): before the transformations
        state (State): after them
        attributes (tuple): names of the value and of the energy in the state

    Returns:
        dict: pre_exp, act_energy, value (of a constant) or law (factors on the
            value of the law at any temperature) -> low, high, unit, meaning.
            None when the paper gives no uncertainty
    """
    out = {}
    names = dict(zip(("value", "energy"), attributes))
    for name, (kind, low, high, uncertainty) in _law_ends(law).items():
        if kind == "value":
            _check_invertible(record, (low, high))
        attr = names[kind]
        ends = [getattr(_transformed(record, start, **{attr: e}), attr) for e in (low, high)]
        if name == "law":
            ends, unit = [e / getattr(state, attr) for e in ends], ureg.dimensionless
        else:
            unit = ENERGY_UNIT if kind == "energy" else target
        ends = sorted((_q(e, unit) for e in ends), key=lambda q: q["value"])
        out[name] = {
            "low": ends[0]["value"],
            "high": ends[1]["value"],
            "unit": ends[0]["unit"],
            "meaning": uncertainty.meaning,
        }
    return out or None


def _point_errors(record, start, ok, target):
    """Normalised error bars of the points kept (ok), None for a missing end"""
    if start.points_ends is None:
        return None
    _check_invertible(record, start.points_ends)
    ends = [_q(_transformed(record, start, points_y=e).points_y[ok], target) for e in start.points_ends]
    if _inverted(record):
        ends.reverse()
    low, high = ([v if np.isfinite(v) else None for v in end["value"]] for end in ends)
    return {"low": low, "high": high, "unit": ends[0]["unit"], "meaning": record.reported.y_error.meaning}


def _q(q, unit):
    """Serialises a pint quantity in the given unit"""
    q = q.to(unit)
    mag = q.magnitude
    mag = mag.tolist() if isinstance(mag, np.ndarray) else float(mag)
    return {"value": mag, "unit": str(q.units)}


def _range(r):
    if r is None:
        return None
    return {"value": [float(r[0].to(ureg.K).magnitude), float(r[1].to(ureg.K).magnitude)], "unit": "kelvin"}


def build_record(record, folder, materials, elements):
    """Builds the normalised values of one record

    Args:
        record (Record): the validated record
        folder (Path): folder holding the record (for data files)
        materials (dict): material id -> Material
        elements (ElementTable): atomic weights

    Returns:
        dict: the record as stored plus a "normalized" block
    """
    law = record.law if record.property in ("solubility", "permeability") else None
    if law is None and record.law is not None:
        raise BuildError(f"{record.id}: law is only for solubility and permeability")
    target = NORMALIZED_UNITS[(record.property, law)]
    try:
        state = _initial_state(record, folder, target)
    except Exception as e:
        raise BuildError(f"{record.id}: {e}") from e
    state.context = {"record": record, "materials": materials, "elements": elements}
    start = dataclasses.replace(state)

    for t in record.transformations:
        try:
            transforms.apply(state, t)
        except Exception as e:
            raise BuildError(f"{record.id}: transformation {t.op} failed: {e}") from e

    try:
        normalized = _normalize(record, start, state, target)
    except pint.DimensionalityError as e:
        raise BuildError(
            f"{record.id}: units are not compatible with a {record.property}"
            f" ({law or 'no law'}): {e}"
        ) from e
    except BuildError as e:
        raise BuildError(str(e) if record.id in str(e) else f"{record.id}: {e}") from e

    out = record.model_dump(mode="json")
    out["normalized"] = normalized
    out["htm_assumptions"] = [
        {"op": t.op, "rationale": t.rationale}
        for t in record.transformations
        if t.origin == "htm"
    ]
    if normalized["selected"] == "htm_refit":
        out["htm_assumptions"].append(
            {
                "op": "htm_refit",
                "rationale": record.reported.selection_note
                or "the paper gives no fit; HTM fits the points (unweighted, ln y against 1/T)",
            }
        )
    out["transformation_log"] = state.log
    if state.derived:
        out["derived"] = {k: _q(v, v.units) for k, v in state.derived.items()}
    return out


def _initial_state(record, folder, target):
    """Parses the reported values into pint quantities"""
    state = transforms.State(target_unit=target)
    rep = record.reported
    if rep.form in ("arrhenius", "log_linear"):
        state.reported, state.act_energy = _arrhenius_law(rep)
        if rep.range is not None:
            state.range = tuple(quantity(v, rep.range.unit) for v in rep.range.value)
    elif rep.form == "constant":
        state.reported = quantity(rep.value.value, rep.value.unit)
        state.temperature = quantity(rep.temperature.value, rep.temperature.unit)
    else:
        state.points_T, state.points_y, state.points_raw, state.points_ends = _read_points(rep, folder)
        if rep.author_fit is not None:
            state.author_fit_pre_exp, state.author_fit_act_energy = _arrhenius_law(
                rep.author_fit
            )
    return state


def _normalize(record, start, state, target):
    rep = record.reported
    n = {}
    if rep.form in ("arrhenius", "log_linear"):
        n["selected"] = "reported"
        n["pre_exp"] = _q(state.reported, target)
        n["act_energy"] = _q(state.act_energy, ENERGY_UNIT)
        n["range"] = _range(state.range)
    elif rep.form == "constant":
        n["selected"] = "constant"
        n["value"] = _q(state.reported, target)
        n["temperature"] = _q(state.temperature, ureg.K)
    else:
        n.update(_select_fit(record, start, state, target))
        return n
    uncertainty = _law_uncertainty(record, rep, start, state, ("reported", "act_energy"), target)
    if uncertainty:
        n["uncertainty"] = uncertainty
    return n


def _law(fit, target):
    return {"pre_exp": _q(fit["pre_exp"], target), "act_energy": _q(fit["act_energy"], ENERGY_UNIT)}


def _statistics(s):
    """The statistics of a fit, as JSON"""
    return {
        "n": s["n"],
        "act_energy_std_error": _q(s["act_energy_std_error"], ENERGY_UNIT),
        **{k: float(s[k]) for k in ("ln_pre_exp_std_error", "correlation", "residual_std", "t95")},
    }


def _select_fit(record, start, state, target):
    """Fits the points, compares with the author fit and selects one of them"""
    rep = record.reported
    # some point files pad their columns with nan,nan rows: they are not data,
    # and NaN is not valid JSON, so they stay out of the compiled database
    ok = np.isfinite(state.points_T.magnitude) & np.isfinite(state.points_y.to(target).magnitude)
    n = {"points": {"T": _q(state.points_T[ok], ureg.K), "y": _q(state.points_y[ok], target)}}
    errors = _point_errors(record, start, ok, target)
    if errors:
        n["points"]["y_error"] = errors
    refit = transforms.fit_arrhenius(state.points_T, state.points_y, target)
    n["htm_refit"] = {**_law(refit, target), "rvalue": float(refit["rvalue"])}
    if refit["statistics"]:
        n["htm_refit"]["statistics"] = _statistics(refit["statistics"])
    selected = rep.selected

    if state.author_fit_pre_exp is None:
        selected = "htm_refit"
    else:
        author = {"pre_exp": state.author_fit_pre_exp, "act_energy": state.author_fit_act_energy}
        n["author_fit"] = _law(author, target)
        uncertainty = _law_uncertainty(
            record, rep.author_fit, start, state, ("author_fit_pre_exp", "author_fit_act_energy"), target
        )
        if uncertainty:
            n["author_fit"]["uncertainty"] = uncertainty
        diff, at_T = transforms.max_relative_difference(author, refit, refit["range"])
        n["fit_discrepancy"] = {"max_relative": diff, "at_T": _q(at_T, ureg.K)}
        if selected is None:
            if diff > FIT_TOLERANCE:
                raise BuildError(
                    f"{record.id}: the author fit and the data points disagree by"
                    f" {diff:.0%} at {at_T.m_as(ureg.K):.0f} K (tolerance"
                    f" {FIT_TOLERANCE:.0%}). Set reported.selected to author_fit or"
                    " htm_refit and explain why in reported.selection_note"
                )
            selected = "author_fit"

    n["selected"] = selected
    chosen = refit if selected == "htm_refit" else author
    n.update(_law(chosen, target))
    if selected == "author_fit" and "uncertainty" in n["author_fit"]:
        n["uncertainty"] = n["author_fit"]["uncertainty"]
    fit_range = rep.author_fit.range if selected == "author_fit" and rep.author_fit else None
    n["range"] = _range(
        tuple(quantity(v, fit_range.unit) for v in fit_range.value)
        if fit_range
        else state.range or refit["range"]
    )
    return n


def build(data_dir=DATA_DIR, data_version="dev"):
    """Builds all records

    Returns:
        dict: the compiled database
    """
    elements, materials, sources, records = load(data_dir)
    return {
        "schema_version": SCHEMA_VERSION,
        "data_version": data_version,
        "htm_version": htm.__version__,
        "elements": elements.model_dump(mode="json"),
        "materials": [m.model_dump(mode="json") for m in materials.values()],
        "sources": [s.model_dump(mode="json") for s in sources.values()],
        "records": build_all(records, materials, elements),
    }


def build_all(records, materials, elements):
    """Builds every record, derived ones after the records they use

    Args:
        records (list): (Record, Path) tuples

    Returns:
        list: built records, in the order given
    """
    built, pending = {}, []
    ids = {r.id for r, _ in records}
    for r, path in records:
        if r.reported.form == "derived":
            pending.append(r)
        else:
            built[r.id] = build_record(r, path.parent, materials, elements)
    for r in pending:
        unknown = [d for d in _inputs(r) if d not in ids]
        if unknown:
            raise BuildError(f"{r.id}: unknown input records {unknown}")
    while pending:
        ready = [r for r in pending if all(d in built for d in _inputs(r))]
        if not ready:
            raise BuildError(f"circular derived records: {sorted(r.id for r in pending)}")
        for r in ready:
            built[r.id] = build_derived(r, built)
            pending.remove(r)
    return [built[r.id] for r, _ in records]


def _inputs(record):
    rep = record.reported
    return [f.record for f in rep.factors] + ([rep.range_from] if rep.range_from else [])


def build_derived(record, built):
    """Builds a record derived from other (already built) records"""
    rep = record.reported
    law = record.law if record.property in ("solubility", "permeability") else None
    target = NORMALIZED_UNITS[(record.property, law)]

    pre_exp, act_energy, ranges = 1, 0 * ENERGY_UNIT, []
    for factor in rep.factors:
        n = built[factor.record]["normalized"]
        if "pre_exp" not in n:
            raise BuildError(f"{record.id}: input {factor.record} is not an Arrhenius law")
        pre_exp = pre_exp * quantity(n["pre_exp"]["value"], n["pre_exp"]["unit"]) ** factor.power
        act_energy = act_energy + factor.power * quantity(
            n["act_energy"]["value"], n["act_energy"]["unit"]
        )
        ranges.append(n["range"])

    if rep.range is not None:
        T_range = tuple(quantity(v, rep.range.unit) for v in rep.range.value)
    elif rep.range_from is not None:
        r = built[rep.range_from]["normalized"]["range"]
        T_range = tuple(quantity(v, r["unit"]) for v in r["value"]) if r else None
    elif all(ranges):
        low = max(r["value"][0] for r in ranges)
        high = min(r["value"][1] for r in ranges)
        if low >= high:
            raise BuildError(f"{record.id}: the input ranges do not overlap")
        T_range = (quantity(low, "K"), quantity(high, "K"))
    else:
        T_range = None

    try:
        normalized = {
            "selected": "derived",
            "pre_exp": _q(pre_exp, target),
            "act_energy": _q(act_energy, ENERGY_UNIT),
            "range": _range(T_range),
        }
    except pint.DimensionalityError as e:
        raise BuildError(
            f"{record.id}: the inputs do not combine into a {record.property}: {e}"
        ) from e

    out = record.model_dump(mode="json")
    out["normalized"] = normalized
    out["htm_assumptions"] = (
        [{"op": "derived", "rationale": rep.rationale}] if rep.origin == "htm" else []
    )
    out["transformation_log"] = []
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data", default=DATA_DIR, type=Path)
    parser.add_argument("--out", default=Path("dist/htm-data.json"), type=Path)
    parser.add_argument("--data-version", default="dev")
    args = parser.parse_args(argv)

    db = build(args.data, args.data_version)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(db, f, indent=1, ensure_ascii=False, allow_nan=False)
    print(f"{len(db['records'])} records written to {args.out}")


if __name__ == "__main__":
    main()
