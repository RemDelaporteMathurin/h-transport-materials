"""The record report posted on pull requests that touch ``data/``.

Compares two compiled databases (the PR's base and head) and writes, for each
record added or changed, a plot of it next to the other records of the same
material, its values as typed and as normalised,
and checks a reviewer should look at. The checks only warn: the build has
already rejected what is invalid.

Usage::

    htm report --base base.json --head head.json --out report.md --plots plots/
"""

import argparse
import json
import math
from pathlib import Path

from scipy import constants

from h_transport_materials.property import band_factors

MARKER = "<!-- htm-record-report -->"
K_B = constants.k / constants.e  # eV/K, same CODATA value as htm.k_B
MAX_PLOTS = 12
MAX_CHARS = 60000  # GitHub comments are limited to 65536 characters

LABELS = {
    ("diffusivity", None): "Diffusivity (m$^2$ s$^{-1}$)",
    ("solubility", "sieverts"): "Solubility (m$^{-3}$ Pa$^{-0.5}$)",
    ("solubility", "henry"): "Solubility (m$^{-3}$ Pa$^{-1}$)",
    ("permeability", "sieverts"): "Permeability (m$^{-1}$ s$^{-1}$ Pa$^{-0.5}$)",
    ("permeability", "henry"): "Permeability (m$^{-1}$ s$^{-1}$ Pa$^{-1}$)",
    ("recombination_coeff", None): "Recombination coefficient (m$^4$ s$^{-1}$)",
    ("dissociation_coeff", None): "Dissociation coefficient (m$^{-2}$ s$^{-1}$ Pa$^{-1}$)",
}
ISOTOPE_MARKERS = {"H": "o", "D": "s", "T": "^"}
# not compared: computed by the build from what is compared
DERIVED_KEYS = ("normalized", "htm_assumptions", "transformation_log", "derived")


def law(rec):
    """(pre_exp, act_energy in eV, range in K or None) of a built record"""
    n = rec["normalized"]
    if n["selected"] == "constant":
        T = n["temperature"]["value"]
        return n["value"]["value"], 0.0, (T, T)
    r = n.get("range")
    return n["pre_exp"]["value"], n["act_energy"]["value"], tuple(r["value"]) if r else None


def value(rec, T):
    A, E, _ = law(rec)
    return A * math.exp(-E / (K_B * T))


# transformations that turn a value into its inverse: the paper's unit is then
# not a scale of the plotted values
INVERTING = ("reciprocal", "sieverts_constant_to_solubility")


def paper_unit(rec):
    """(factor, label) to show a record's values as the paper prints them

    A value as printed is the normalised value divided by the factor. The label
    gives the unit as typed in the record and the transformations the factor
    undoes.

    For a law the factor is the normalised pre-exponential factor (or constant)
    over the printed one, so it includes the transformations that multiply the
    value by a constant (mole fraction to concentration, isotope scaling, ...).
    The points of the compiled database are normalised only, so for points it
    is the conversion of the unit of the y column, when the record has no
    transformation.

    Returns:
        tuple or None: None when the paper's unit is the normalised one, or
        when the values are not a constant multiple of the plotted ones
        (an inverse, a density that depends on temperature, a derived record)
    """
    rep, n = rec["reported"], rec["normalized"]
    log = [t["op"] for t in rec.get("transformation_log") or []]
    form = rep.get("form")
    if form in ("arrhenius", "log_linear", "constant") and not any(op in INVERTING for op in log):
        if form == "arrhenius":
            printed, unit = rep["pre_exp"]["value"], rep["pre_exp"]["unit"]
        elif form == "constant":
            printed, unit = rep["value"]["value"], rep["value"]["unit"]
        else:
            printed = math.exp(rep["intercept"] * (1.0 if rep["base"] == "e" else math.log(10)))
            unit = rep["y_unit"]
        normalised = n["value"]["value"] if form == "constant" else n["pre_exp"]["value"]
        factor = normalised / printed if printed else None
    elif form == "points" and not any(op != "assume_range" for op in log):
        from h_transport_materials.records.units import NORMALIZED_UNITS, quantity

        unit = rep["y"]["unit"]
        target = NORMALIZED_UNITS[(rec["property"], rec.get("law"))]
        try:
            factor = quantity(1.0, unit).m_as(target)
        except Exception:  # a unit that needs a density, an inverse, ...
            return None
    else:
        return None
    if not factor or factor < 0 or not math.isfinite(factor) or math.isclose(factor, 1.0, rel_tol=1e-9):
        return None
    scaling = [op for op in log if op != "assume_range"]
    return factor, f"As printed ({_unit_label(unit)})" + (f"\n(before {', '.join(scaling)})" if scaling else "")


def _unit_label(unit):
    """A unit string as the axis labels write units: mol m$^{-3}$ Pa$^{-0.5}$"""
    from h_transport_materials.records.units import ureg

    try:
        powers = list(ureg.Unit(unit)._units.items())
    except Exception:
        return unit
    if not powers:
        return unit
    # the positive powers first, in the order typed
    powers = [p for p in powers if p[1] > 0] + [p for p in powers if p[1] < 0]
    return " ".join(ureg.get_symbol(name) + ("" if power == 1 else f"$^{{{power:g}}}$") for name, power in powers)


def mid_temperature(*recs):
    for rec in recs:
        r = law(rec)[2]
        if r:
            return 0.5 * (r[0] + r[1])
    return 600.0


def _given(content):
    """Stored content without its null fields: a field added to the format is
    null in every record compiled since, and missing from the earlier ones"""
    if isinstance(content, dict):
        return {k: _given(v) for k, v in content.items() if v is not None}
    if isinstance(content, list):
        return [_given(v) for v in content]
    return content


def _close(a, b):
    """Equality of computed values but for rounding, which depends on the version of numpy"""
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_close(a[k], b[k]) for k in a)
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(_close(x, y) for x, y in zip(a, b))
    if isinstance(a, float) and isinstance(b, float):
        return math.isclose(a, b, rel_tol=1e-9)
    return a == b


def _same(a, b):
    """Whether two versions of a record store the same content and give the same values"""
    stored = lambda r: _given({k: v for k, v in r.items() if k not in DERIVED_KEYS})  # noqa: E731
    # the error bars can change in the CSV alone, without changing the law
    errors = lambda r: (r["normalized"].get("points") or {}).get("y_error")  # noqa: E731
    return stored(a) == stored(b) and _close(law(a), law(b)) and _close(errors(a), errors(b))


def diff(base, head):
    """Records added, changed and removed between two compiled databases

    Returns:
        dict: ``added`` (head records), ``changed`` ((base, head) pairs) and
            ``removed`` (base records)
    """
    before = {r["id"]: r for r in base["records"]}
    after = {r["id"]: r for r in head["records"]}
    return {
        "added": [r for i, r in after.items() if i not in before],
        "changed": [
            (before[i], r)
            for i, r in after.items()
            if i in before and not _same(before[i], r)
        ],
        "removed": [r for i, r in before.items() if i not in after],
    }


def _same_kind(a, b):
    return a["property"] == b["property"] and a.get("law") == b.get("law")


def same_material(rec, db):
    """The other records of the same material, property and law (all isotopes)"""
    return [
        r for r in db["records"] if r["id"] != rec["id"] and r["material"] == rec["material"] and _same_kind(r, rec)
    ]


def _source_label(rec, sources):
    s = sources.get(_source_key(rec, sources))
    if not s:
        return rec["id"]
    people = s.get("authors") or s.get("editors") or [{"family": "?"}]
    return f"{people[0]['family']} {s['year']}"


def _source_key(rec, sources):
    ref = rec["source"]
    if ref.get("key"):
        return ref["key"]
    doi = (ref.get("doi") or "").lower()
    return next((k for k, s in sources.items() if (s.get("doi") or "").lower() == doi), None)


def plot_record(rec, db, path, before=None):
    """Plots a record against the other records of the same material

    Args:
        rec (dict): the built record
        db (dict): the compiled database it belongs to
        path (Path): the PNG to write
        before (dict, optional): the record before a change, drawn dashed
    """
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    from matplotlib.transforms import offset_copy

    sources = {s["key"]: s for s in db["sources"]}
    same = same_material(rec, db)
    fig, ax = plt.subplots(figsize=(7.5, 4.8), dpi=110)

    def T_span(r):
        T_range = law(r)[2]
        return T_range or (300.0, 1200.0)

    # the window: this record and the others of its material
    spans = [T_span(r) for r in [rec, *same] + ([before] if before else [])]
    lo, hi = min(s[0] for s in spans), max(s[1] for s in spans)
    lo, hi = (lo - 50, hi + 50) if lo == hi else (lo, hi)

    def draw(r, **kwargs):
        A, E, T_range = law(r)
        if T_range and T_range[0] == T_range[1]:
            ax.plot([1000 / T_range[0]], [A], ls="none", marker=ISOTOPE_MARKERS[r["isotope"]], **kwargs)
            return
        T = np.linspace(*T_span(r), 60)
        ax.plot(1000 / T, A * np.exp(-E / (K_B * T)), ls=kwargs.pop("ls", "-" if T_range else ":"), **kwargs)

    colours = plt.get_cmap("tab10").colors
    for i, r in enumerate(sorted(same, key=lambda r: r["id"])):
        if len(same) <= 10:
            draw(r, color=colours[i], lw=1.3, zorder=2, label=f"{_source_label(r, sources)} ({r['isotope']})")
        else:
            draw(r, color=colours[0], lw=1.0, alpha=0.6, zorder=2, label=None if i else f"other {rec['material']} records")
    if before is not None:
        draw(before, color="black", lw=1.5, ls="--", zorder=3, label="before this PR")
    draw(rec, color="black", lw=2.8, zorder=4, label=f"{_source_label(rec, sources)} ({rec['isotope']}), this PR")
    A, E, T_range = law(rec)
    if T_range and T_range[0] < T_range[1]:
        T = np.linspace(*T_range, 60)
        band = band_factors(rec["normalized"], T)
        if band:
            curve = A * np.exp(-E / (K_B * T))
            ax.fill_between(1000 / T, curve * band[0], curve * band[1], color="black", alpha=0.12, lw=0, zorder=1)
    pts = rec["normalized"].get("points")
    if pts:
        T, y = np.array(pts["T"]["value"]), np.array(pts["y"]["value"])
        ok = np.isfinite(T) & np.isfinite(y)
        ax.scatter(1000 / T[ok], y[ok], color="black", s=14, zorder=5, marker=ISOTOPE_MARKERS[rec["isotope"]])
        bars = pts.get("y_error")
        if bars:
            # None (no bar on that side) becomes nan, then a length of zero
            low, high = (np.array(bars[end], dtype=float) for end in ("low", "high"))
            sizes = np.nan_to_num([y - low, high - y])[:, ok]
            ax.errorbar(1000 / T[ok], y[ok], yerr=sizes, fmt="none", ecolor="black", lw=1, capsize=2, zorder=5)

    ax.set_yscale("log")
    ax.set_xlabel("1000 / T (K$^{-1}$)")
    ax.set_ylabel(LABELS[(rec["property"], rec.get("law"))])
    paper = paper_unit(rec)
    if paper:
        factor, label = paper
        right = ax.secondary_yaxis("right", functions=(lambda y: y / factor, lambda y: y * factor))
        right.set_ylabel(label, fontsize=8)
    x0, x1 = 1000 / hi, 1000 / lo
    pad = 0.04 * (x1 - x0)
    ax.set_xlim(x0 - pad, x1 + pad)
    top = ax.twiny()
    top.set_xlim(ax.get_xlim())
    ticks = []
    for T in (200, 250, 300, 400, 500, 600, 700, 800, 1000, 1200, 1500, 2000, 2500, 3000, 4000):
        # at least 8% of the axis apart, so the labels do not overlap
        if lo <= T <= hi and (not ticks or 1000 / ticks[-1] - 1000 / T >= 0.08 * (x1 - x0)):
            ticks.append(T)
    top.set_xticks([1000 / T for T in ticks], [str(T) for T in ticks])
    top.set_xlabel("T (K)", fontsize=9)
    ax.set_title(
        f"{rec['id']}\n{len(same)} other {rec['material']} records with this property (all isotopes)",
        fontsize=8,
        loc="left",
    )
    ax.grid(True, which="major", alpha=0.3)
    # past the axis in the paper's unit, when there is one: its width in
    # pixels does not change when tight_layout resizes the axes
    pad = 0.0
    if paper:
        fig.canvas.draw()
        pad = right.get_tightbbox(fig.canvas.get_renderer()).x1 - ax.get_window_extent().x1
    anchor = offset_copy(ax.transAxes, fig=fig, x=pad, units="dots")
    ax.legend(fontsize=7, loc="center left", bbox_to_anchor=(1.01, 0.5), bbox_transform=anchor, frameon=False)
    fig.tight_layout()
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path)
    plt.close(fig)
    return path


def checks(rec, db, base=None):
    """Warnings a reviewer should look at"""
    out = []
    A, E, T_range = law(rec)
    if not (A > 0 and math.isfinite(A)):
        out.append(f"the pre-exponential factor is {A:g}")
    low = 0.0 if rec["property"] == "diffusivity" else -3.0
    if not low <= E <= 3.0:
        out.append(f"the activation energy, {E:.3g} eV, is outside the usual {low:g} to 3 eV")
    if T_range and not (0 < T_range[0] and T_range[1] <= 4000):
        out.append(f"the range {T_range[0]:g} to {T_range[1]:g} K is outside 0 to 4000 K")
    if T_range is None:
        out.append("no temperature range")

    same = same_material(rec, db)
    if same:
        T = mid_temperature(rec)
        others = sorted(value(r, T) for r in same)
        half = len(others) // 2
        median = others[half] if len(others) % 2 else 0.5 * (others[half - 1] + others[half])
        ratio = value(rec, T) / median if median > 0 else math.inf
        if not 0.1 <= ratio <= 10:
            out.append(
                f"at {T:.0f} K it is {ratio:.3g} times the median of the {len(same)} other"
                f" {rec['material']} records: check the units"
            )
    sources = {s["key"]: s for s in db["sources"]}
    key = _source_key(rec, sources)
    twins = [
        r["id"]
        for r in same
        if _source_key(r, sources) == key and r["isotope"] == rec["isotope"] and (base is None or r["id"] in base)
    ]
    if twins:
        out.append(f"the same paper already gives {', '.join(f'`{t}`' for t in twins)}: is it a duplicate?")
    fd = rec["normalized"].get("fit_discrepancy")
    if fd and fd["max_relative"] > 0.03:
        out.append(f"the authors' fit and the points differ by up to {fd['max_relative']:.1%}")
    return out


MEANINGS = {
    "std": "standard deviation",
    "std_error": "standard error",
    "ci95": "95% confidence interval",
    "min_max": "lowest and highest values",
    "instrument": "accuracy of the instruments",
    "not_stated": "meaning not stated in the paper",
}


def _fmt_uncertainty(u):
    """' ± 0.2 cm^2/s (standard deviation)', or nothing"""
    if not u:
        return ""
    unit = "" if u.get("unit", "dimensionless") == "dimensionless" else f" {u['unit']}"
    size = f"within a factor {u['value']:g}" if u.get("kind") == "factor" else f"± {u['value']:g}{unit}"
    relative = " of the value" if u.get("kind") == "relative" else ""
    return f" {size}{relative} ({MEANINGS.get(u.get('meaning'), MEANINGS['not_stated'])})"


def _fmt_reported(rec):
    rep = rec["reported"]
    value = lambda x: f"{x['value']:.4g} {x.get('unit_as_printed') or x['unit']}" if x else "not given"  # noqa: E731
    q = lambda x, u=None: value(x) + _fmt_uncertainty(u)  # noqa: E731
    rng = lambda x: f"{x['value'][0]:g} to {x['value'][1]:g} {x.get('unit', 'K')}" if x else "not given"  # noqa: E731
    if rep["form"] == "arrhenius":
        whole = rep.get("value_uncertainty")
        return (
            f"{q(rep['pre_exp'], rep.get('pre_exp_uncertainty'))},"
            f" {q(rep['act_energy'], rep.get('act_energy_uncertainty'))}, {rng(rep.get('range'))}"
            + (f"; the whole law{_fmt_uncertainty(whole)}" if whole else "")
        )
    if rep["form"] == "points":
        n = len(rec["normalized"]["points"]["T"]["value"])
        fit = rep.get("author_fit")
        fit_txt = ""
        if fit and fit["form"] == "arrhenius":
            fit_txt = (
                f"; authors' fit {q(fit.get('pre_exp'), fit.get('pre_exp_uncertainty'))},"
                f" {q(fit.get('act_energy'), fit.get('act_energy_uncertainty'))}"
            )
        bars = rep.get("y_error")
        bars_txt = f" with error bars ({MEANINGS[bars['meaning']]})" if bars else ""
        return f"{n} points from `{rep['file']}`{bars_txt}{fit_txt}"
    if rep["form"] == "constant":
        return f"{q(rep['value'], rep.get('uncertainty'))} at {q(rep['temperature'])}"
    return rep["form"]


UNITS = {
    ("diffusivity", None): "m²/s",
    ("solubility", "sieverts"): "m⁻³ Pa⁻⁰·⁵",
    ("solubility", "henry"): "m⁻³ Pa⁻¹",
    ("permeability", "sieverts"): "m⁻¹ s⁻¹ Pa⁻⁰·⁵",
    ("permeability", "henry"): "m⁻¹ s⁻¹ Pa⁻¹",
    ("recombination_coeff", None): "m⁴/s",
    ("dissociation_coeff", None): "m⁻² s⁻¹ Pa⁻¹",
}


def _fmt_normalized(rec):
    A, E, T_range = law(rec)
    r = f", {T_range[0]:g} to {T_range[1]:g} K" if T_range else ""
    return f"{A:.4g} {UNITS[(rec['property'], rec.get('law'))]}, {E:.4g} eV{r}"


def _paths(a, b, prefix=""):
    """Paths of the leaves that differ between two stored records"""
    if isinstance(a, dict) and isinstance(b, dict):
        out = []
        for k in list(a) + [k for k in b if k not in a]:
            out += _paths(a.get(k), b.get(k), f"{prefix}.{k}" if prefix else k)
        return out
    return [] if a == b else [(prefix, a, b)]


def _short(v):
    s = json.dumps(v, ensure_ascii=False) if not isinstance(v, str) else v
    return s if len(s) <= 80 else s[:77] + "..."


def _record_section(rec, db, base_db, plot_url, before=None):
    sources = {s["key"]: s for s in db["sources"]}
    key = _source_key(rec, sources)
    s = sources.get(key, {})
    people = s.get("authors") or s.get("editors") or []
    authors = ", ".join(p["family"] for p in people[:3]) + (" et al." if len(people) > 3 else "")
    new_source = key not in {x["key"] for x in base_db["sources"]}
    lines = [f"### {'Changed' if before else 'New'}: `{rec['id']}`", ""]
    if plot_url:
        lines += [f"![{rec['id']}]({plot_url})", ""]
    lines += [
        "| | |",
        "| --- | --- |",
        f"| Property | {rec['property'].replace('_', ' ')}{', ' + rec['law'] if rec.get('law') else ''},"
        f" {rec['isotope']} in {rec['material']} |",
        f"| Source | {authors} ({s.get('year', '?')}), *{s.get('title', '?')}*"
        f"{' (new source file: check it against the paper)' if new_source else ''} |",
        f"| Location | {rec['source'].get('location') or 'not given'} |",
        f"| As typed | {_fmt_reported(rec)} |",
        f"| Normalised | {_fmt_normalized(rec)} |",
        f"| Curation | {_fmt_curation(rec)} |",
    ]
    if before is not None:
        T = mid_temperature(rec, before)
        change = value(rec, T) / value(before, T) - 1
        lines.append(f"| Before | {_fmt_normalized(before)} |")
        lines.append(f"| Change at {T:.0f} K | {change:+.3g} ({change:+.1%}) |")
        stored = [(p, a, b) for p, a, b in _paths(
            {k: v for k, v in before.items() if k not in DERIVED_KEYS},
            {k: v for k, v in rec.items() if k not in DERIVED_KEYS},
        )]
        if stored:
            lines += ["", "<details><summary>Fields changed in the YAML</summary>", ""]
            lines += ["| Field | Before | After |", "| --- | --- | --- |"]
            lines += [f"| `{p}` | {_short(a)} | {_short(b)} |" for p, a, b in stored[:40]]
            lines += ["", "</details>"]
    warnings = checks(rec, db, base={r["id"] for r in base_db["records"]})
    if warnings:
        lines += ["", "**To check:**"] + [f"- {w}" for w in warnings]
    flags = (rec.get("curation") or {}).get("flags") or []
    if flags:
        lines += ["", "**Open flags** (a verifier resolves them against the paper):"] + [f"- {f}" for f in flags]
    return "\n".join(lines)


VERIFY_HELP = (
    "To verify, check the records against the paper, then comment (copy and edit):",
    "",
    "```",
    "/verify all",
    "What I checked (table, figure, equation) and how each flag was resolved.",
    "```",
    "",
    "Or one record: `/verify htm:<id>`."
    " Who can: people with write access who did not contribute the record or change it in this pull request"
    " (the maintainers listed in `.github/curation.yaml` may verify their own).",
)


def _values_changed(before, after):
    """True if a record changed other than in its curation"""
    keep = lambda r: _given({k: v for k, v in r.items() if k not in DERIVED_KEYS + ("curation",)})  # noqa: E731
    points = lambda r: r["normalized"].get("points")  # noqa: E731
    return keep(before) != keep(after) or law(before) != law(after) or points(before) != points(after)


def curation_section(base, head):
    """The table of the records a pull request adds or changes, with how to verify them"""
    d = diff(base, head)
    rows = []
    for before, rec in [(None, r) for r in d["added"]] + d["changed"]:
        cur = rec.get("curation") or {}
        status = cur.get("status", "draft")
        if before is not None and status == "verified" and _values_changed(before, rec):
            if len(cur.get("verifications") or []) <= len((before.get("curation") or {}).get("verifications") or []):
                status = "verified, **needs verifying again**: its values changed"
        rows.append(f"| `{rec['id']}` | {status} | {len(cur.get('flags') or [])} |")
    if not rows:
        return ""
    return "\n".join(
        ["### Curation", "", "| Record | Status | Open flags |", "| --- | --- | --- |", *rows, "", *VERIFY_HELP]
    )


def _fmt_curation(rec):
    cur = rec.get("curation") or {}
    parts = [f"**{cur.get('status', 'draft')}**"]
    if cur.get("contributed_by"):
        parts.append("contributed by " + ", ".join(cur["contributed_by"]))
    for v in cur.get("verifications") or []:
        parts.append(f"verified by {v['by']} on {v['date']}" + (f" (#{v['pr']})" if v.get("pr") else ""))
    return "; ".join(parts)


def report_markdown(base, head, plot_urls=None):
    """The report comment

    Args:
        plot_urls (dict, optional): record id -> URL of its plot
    """
    d = diff(base, head)
    plot_urls = plot_urls or {}
    parts = [MARKER, "## Record report", ""]
    n_a, n_c, n_r = len(d["added"]), len(d["changed"]), len(d["removed"])
    if not (n_a or n_c or n_r):
        parts.append("No record is added, changed or removed.")
        return "\n".join(parts)
    parts.append(f"{n_a} added, {n_c} changed, {n_r} removed.")
    value_changes = []
    for b, h in d["changed"]:
        T = mid_temperature(h, b)
        change = value(h, T) / value(b, T) - 1
        if law(b) != law(h):
            value_changes.append(f"| `{h['id']}` | {change:+.3g} at {T:.0f} K | {_fmt_normalized(b)} | {_fmt_normalized(h)} |")
    if value_changes:
        parts += [
            "",
            "**Changes to normalised values** (to list in the commit and the PR):",
            "",
            "| Record | Relative change | Before | After |",
            "| --- | --- | --- | --- |",
            *value_changes,
        ]
    curation = curation_section(base, head)
    if curation:
        parts += ["", curation]
    for rec in d["added"]:
        parts += ["", _record_section(rec, head, base, plot_urls.get(rec["id"]))]
    for b, h in d["changed"]:
        parts += ["", _record_section(h, head, base, plot_urls.get(h["id"]), before=b)]
    if d["removed"]:
        parts += ["", "### Removed", ""]
        parts += [f"- `{r['id']}`: record ids are permanent, is this intended?" for r in d["removed"]]
    parts += [
        "",
        "<sub>Plots: this record in black, the other records of the same material and property in colour"
        " (all isotopes); dotted where the paper gives no range. Shaded: the 95% band of HTM's fit, or the"
        " uncertainty the paper gives on its law. The checks only warn.</sub>",
    ]
    text = "\n".join(parts)
    if len(text) > MAX_CHARS:
        text = text[: MAX_CHARS - 200] + "\n\n... (truncated: see the job summary for the full report)"
    return text


def write_plots(base, head, folder):
    """Plots added and changed records. Returns record id -> PNG file name"""
    d = diff(base, head)
    todo = [(r, None) for r in d["added"]] + [(h, b) for b, h in d["changed"] if law(b) != law(h)]
    out = {}
    for rec, before in todo[:MAX_PLOTS]:
        name = rec["id"].removeprefix("htm:") + ".png"
        plot_record(rec, head, Path(folder) / name, before=before)
        out[rec["id"]] = name
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(prog="htm report", description=__doc__.splitlines()[0])
    parser.add_argument("--base", type=Path, required=True, help="compiled database of the PR's base")
    parser.add_argument("--head", type=Path, required=True, help="compiled database of the PR")
    parser.add_argument("--out", type=Path, default=Path("report.md"))
    parser.add_argument("--plots", type=Path, help="folder for the plots (none if omitted)")
    parser.add_argument("--plot-url", help="URL of the plots folder, to embed them in the report")
    args = parser.parse_args(argv)

    with open(args.base, encoding="utf-8") as f:
        base = json.load(f)
    with open(args.head, encoding="utf-8") as f:
        head = json.load(f)
    names = write_plots(base, head, args.plots) if args.plots else {}
    urls = {i: f"{args.plot_url.rstrip('/')}/{n}" for i, n in names.items()} if args.plot_url else {}
    text = report_markdown(base, head, urls)
    args.out.write_text(text + "\n", encoding="utf-8")
    print(f"report written to {args.out}: {len(names)} plots")
