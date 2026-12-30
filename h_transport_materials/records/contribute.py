"""Turns GitHub issue forms into records: the contribution bot.

Two issue forms are generated from this module (``htm contribute form``):

- ``new-record.yml`` adds a record from a DOI and the values as printed;
- ``change-record.yml`` corrects an existing record, or flags it for a
  verifier.

``.github/workflows/contribute.yml`` runs ``htm contribute from-issue`` on
each new or edited issue. The issue body is parsed as text (nothing in it is
executed), the record files are written, and the whole database must still
build. Problems are reported back as sentences for the contributor, which
the workflow posts on the issue.
"""

import copy
import datetime
import difflib
import json
import re
import shutil
import tempfile
import textwrap
import typing
import unicodedata
import urllib.error
from dataclasses import dataclass, field
from pathlib import Path

import yaml
from pydantic import ValidationError

from . import build, sources, transforms, units
from .doi import strip_doi
from .models import PROPERTY_CODES, Material, Method, Record

MARKER = "<!-- htm-contribution-bot -->"
MAX_BODY = 64 * 1024
MAX_POINTS = 1000

PROPERTIES = {
    "Diffusivity": "diffusivity",
    "Solubility": "solubility",
    "Permeability": "permeability",
    "Recombination coefficient": "recombination_coeff",
    "Dissociation coefficient": "dissociation_coeff",
}
LAWS = {
    "Sieverts' law (pressure^0.5)": "sieverts",
    "Henry's law (pressure)": "henry",
    "Not applicable (diffusivity and surface coefficients)": None,
}
FORMS = {
    "An Arrhenius law (pre-exponential factor and activation energy)": "arrhenius",
    "Data points": "points",
    "Data points and the authors' Arrhenius fit of them": "points_and_fit",
}
X_AXES = {
    "T (K)": {"quantity": "temperature", "unit": "K", "factor": 1.0},
    "T (°C)": {"quantity": "temperature", "unit": "degC", "factor": 1.0},
    "1000/T (1/K)": {"quantity": "inverse_temperature", "unit": "1/K", "factor": 1000.0},
    "10000/T (1/K)": {"quantity": "inverse_temperature", "unit": "1/K", "factor": 10000.0},
    "1/T (1/K)": {"quantity": "inverse_temperature", "unit": "1/K", "factor": 1.0},
}
Y_SCALES = {"the value": "linear", "ln(value)": "ln", "log10(value)": "log10"}
T_UNITS = {"K": "K", "°C": "degC"}
FIT_CHOICES = {
    "Let HTM decide: the authors' fit unless it is more than 10% away from the points": None,
    "Use the authors' fit": "author_fit",
    "Use HTM's fit of the points": "htm_refit",
}
ERROR_BARS = {
    "the length of the bar (plus or minus)": "plus_minus",
    "where the bar ends (bottom then top)": "positions",
}
# id -> option of the form
MEANINGS = {
    "the paper does not say": "not_stated",
    "standard deviation": "std",
    "standard error": "std_error",
    "95% confidence interval": "ci95",
    "lowest and highest values": "min_max",
    "accuracy of the instruments": "instrument",
}
# What the volume of a gas is measured at. HTM takes the first when the paper does not say
GAS_REFERENCES = {
    "0 °C and 1 atm": {"T_ref": "273.15 K", "pressure": "atm"},
    "0 °C and 1 bar": {"T_ref": "273.15 K", "pressure": "bar"},
    "20 °C and 1 atm": {"T_ref": "293.15 K", "pressure": "atm"},
    "25 °C and 1 atm": {"T_ref": "298.15 K", "pressure": "atm"},
    "the paper does not say": None,
}
DEFAULT_GAS_REFERENCE = next(iter(GAS_REFERENCES))
CHANGE_KINDS = {
    "Change the values": "change",
    "Only flag it for a verifier": "flag",
    "Propose to deprecate it": "deprecate",
}
METHODS = list(typing.get_args(Method))
OTHER_MATERIAL = "not in this list (describe it below)"
_FORMER_OTHER_MATERIAL = "other (describe it in the notes)"  # issues opened before this form
# Kinds of new materials: their families, which set the group of the dashboard
# (material_group in pages/build.py), and the chemical formula they take. An
# alloy takes none: "Fe22Cr5Al" is usually in wt.%, not a count of atoms.
MATERIAL_KINDS = {
    "pure metal": {"families": ["metal", "pure metal"], "formula": "element"},
    "steel": {"families": ["steel", "alloy", "metal"], "formula": None},
    "other alloy": {"families": ["alloy", "metal"], "formula": None},
    "liquid metal": {"families": ["liquid metal"], "formula": "element"},
    "molten salt": {"families": ["molten salt"], "formula": "compound"},
    "ceramic or compound": {"families": ["ceramic", "compound"], "formula": "compound"},
    "carbon material": {"families": ["carbon"], "formula": "element"},
    "other element (boron or silicon)": {"families": ["non-metal"], "formula": "element"},
}
# Names shown for the materials whose registry name is only an identifier. The
# others are shown with their name, with a capital and without underscores
MATERIAL_NAMES = {
    "316l_steel": "316L steel", "304_steel": "304 steel", "series_300_steel": "300-series steel",
    "rafm_steel": "RAFM steel", "eurofer_97": "EUROFER97", "ods_eurofer": "ODS-EUROFER", "lipb": "Pb-17Li",
    "li50pb50": "Li50Pb50",
    "glidcop_al25": "GlidCop Al25",
    "flibe": "FLiBe", "flinak": "FLiNaK", "cucrzr": "CuCrZr", "pdag": "PdAg", "v4cr4ti": "V-4Cr-4Ti",
    "tzm": "TZM", "sic": "SiC", "apmt": "Kanthal APMT", "fe22cr5al": "Fe-22Cr-5Al", "60pd40cu": "Pd-40Cu",
    "pd52cu": "Pd-52Cu", "hastelloy_x": "Hastelloy X", "hastelloy_n": "Hastelloy N",
    "inconel_600": "Inconel 600", "inconel_625": "Inconel 625", "inconel_750": "Inconel 750",
    "nimonic_80a": "Nimonic 80A", "incoloy_800": "Incoloy 800", "t35y": "T35Y", "t54y": "T54Y",
    "oxidized_1605": "1605 (oxidised)", "thermacore": "Thermacore", "thermacore_oxidized": "Thermacore (oxidised)",
    "din_1_4914": "1.4914 steel",
    "prime_candidate_alloy": "Prime Candidate Alloy",
    "303_steel": "303 steel", "cold_drawn_steel": "Cold-drawn steel",
}
EMPTY = ("", "_No response_", "None")

_UNSET = object()


class ContributionError(Exception):
    """Problems for the contributor (or a maintainer) to fix in the issue"""

    def __init__(self, problems, maintainer=False):
        self.problems = [problems] if isinstance(problems, str) else list(problems)
        self.maintainer = maintainer
        super().__init__("; ".join(self.problems))

    def markdown(self):
        lines = "\n".join(f"- {p}" for p in self.problems)
        if self.maintainer:
            return (
                "This needs a maintainer: the form cannot express it.\n\n"
                f"{lines}\n\nA maintainer will pick it up. You do not need to do anything."
            )
        return (
            f"I could not turn this issue into a record yet:\n\n{lines}\n\nEdit the issue to fix it and I will try"
            " again. The form is not shown again when editing: for each field with a fixed list of answers, the"
            " list is in a note above the answer, in the text of the issue."
        )


@dataclass
class Contribution:
    kind: str  # "new" or "change"
    record_id: str
    title: str
    summary: str
    files: dict = field(default_factory=dict)  # path relative to the data folder -> text
    warnings: list = field(default_factory=list)

    def write(self, data_dir=build.DATA_DIR):
        for rel, text in self.files.items():
            path = Path(data_dir) / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(text)


# --- the issue forms -----------------------------------------------------------


def _attrs(label, description=None, placeholder=None):
    a = {"label": label}
    if description:
        a["description"] = description
    if placeholder:
        a["placeholder"] = placeholder
    return a


def _markdown(text):
    return {"type": "markdown", "attributes": {"value": text}}


def _input(id, label, description=None, placeholder=None, required=False):
    return {
        "type": "input",
        "id": id,
        "attributes": _attrs(label, description, placeholder),
        "validations": {"required": required},
    }


def _textarea(id, label, description=None, placeholder=None, render=None, required=False):
    item = {"type": "textarea", "id": id, "attributes": _attrs(label, description, placeholder)}
    if render:
        item["attributes"]["render"] = render
    item["validations"] = {"required": required}
    return item


def _dropdown(id, label, options, description=None, required=False, default=None):
    item = {"type": "dropdown", "id": id, "attributes": _attrs(label, description)}
    item["attributes"]["options"] = list(options)
    if default is not None:
        item["attributes"]["default"] = default
    item["validations"] = {"required": required}
    return item


def _value_fields():
    return [
        _markdown(
            "**Arrhenius law.** For an Arrhenius law, or for the authors' fit of their points:"
            " value = pre-exponential factor × exp(−E / k<sub>B</sub>T). Type the numbers and"
            " units exactly as printed: HTM converts them, and keeps what you typed."
        ),
        _input("pre_exp", "Pre-exponential factor", placeholder="4.1e-3"),
        _input(
            "pre_exp_unit",
            "Unit of the pre-exponential factor",
            "As printed, e.g. cm^2/s, mol/m^3/Pa^0.5, mol m^-1 s^-1 Pa^-0.5, m^4/s",
            "cm^2/s",
        ),
        _input("act_energy", "Activation energy", placeholder="0.39"),
        _input(
            "act_energy_unit",
            "Unit of the activation energy",
            "eV, kJ/mol, kcal/mol, or K when the paper gives E/k_B",
            "eV",
        ),
        _input(
            "pre_exp_pm",
            "± on the pre-exponential factor",
            "Only if the paper gives one. Write the number after the ±, in the unit of the factor:"
            " for 1.2e-3 ± 0.3e-3, write 0.3e-3. A percentage takes the % sign: for 1.2e-3 ± 25%, write 25%.",
            "0.3e-3 or 25%",
        ),
        _input(
            "act_energy_pm",
            "± on the activation energy",
            "Only if the paper gives one. Write the number after the ±, in the unit of the energy:"
            " for 0.39 ± 0.02 eV, write 0.02. A percentage takes the % sign: for 0.39 eV ± 5%, write 5%.",
            "0.02 or 5%",
        ),
        _input("t_min", "Lowest temperature of the range", "Only if the paper gives it", "1100"),
        _input("t_max", "Highest temperature of the range", placeholder="2400"),
        _dropdown("t_unit", "Unit of the temperature range", T_UNITS),
        _markdown(
            "**Data points.** As read from a table or a figure (e.g. with"
            " [WebPlotDigitizer](https://automeris.io/WebPlotDigitizer)), before any conversion."
        ),
        _textarea(
            "points",
            "Data points",
            "Two columns, x then y, one row per point. Separate them with a comma, a semicolon, a tab or spaces."
            " If the paper gives error bars, add them in a third column, or in a third and a fourth: - where"
            " a point has none.",
            "1.05, 3.2e-9\n1.10, 2.1e-9",
            render="csv",
        ),
        _dropdown("x_axis", "x column", X_AXES),
        _dropdown("y_scale", "y column", Y_SCALES),
        _input("y_unit", "Unit of y", "Unit of the value itself, also when the column is its logarithm", "m^2/s"),
        _dropdown(
            "error_bars",
            "Error bar columns",
            ERROR_BARS,
            "Only with error bars. A length is in the unit of y. The ends of a bar are read like the y column",
        ),
        _dropdown(
            "meaning",
            "What the uncertainties are",
            MEANINGS,
            "Needed with error bars or a ± above. If the paper uses several kinds, say which in the notes",
        ),
        _input("digitised_from", "Points read from", placeholder="Fig. 5"),
        _dropdown(
            "fit_choice",
            "If the points and the authors' fit disagree",
            FIT_CHOICES,
            "Only for data points with the authors' fit",
        ),
        _input("fit_note", "Why that fit", "Needed if you chose a fit above", "the fit in Table 2 uses all the runs"),
    ]


def _material_fields():
    """Describes a material that HTM does not have: only in the form of a new record"""
    return [
        _markdown(
            f"**A material that is not in the list.** Choose *{OTHER_MATERIAL}* above and fill in the five fields"
            " below: the bot adds the material together with the record. Leave them empty for a material of the list."
        ),
        _input("material_name", "Name of the new material", "As the paper calls it", "Erbium oxide"),
        _dropdown("material_kind", "Kind of material", MATERIAL_KINDS),
        _input(
            "material_formula",
            "Chemical formula",
            "Of an element or a compound. Leave it empty for an alloy or a mixture, and describe it below",
            "Er2O3",
        ),
        _input(
            "material_description",
            "Description of the material",
            "Needed without a formula: the composition as printed, saying wt.% or at.%, and how it is made",
            "Fe-8.7Cr-1.0W-0.1Ta (wt.%), normalised and tempered",
        ),
        _input(
            "material_code",
            "Short code of the material",
            "Optional. Letters and digits: it starts the identifiers of the records, which are permanent. Empty: from"
            " the formula or the name",
            "CNA9",
        ),
    ]


def _conversion_fields():
    """What some units need to be converted: only in the form of a new record"""
    return [
        _markdown(
            "**Units that need more.** Leave these empty, unless the unit above counts the hydrogen as a volume of"
            " gas, as in cm^3(STP) or torr L, as an atomic fraction, as in at.%, appm or H/M, or gives it per gram"
            " of material."
        ),
        _dropdown(
            "gas_reference",
            "Temperature and pressure of the gas volume",
            GAS_REFERENCES,
            "Only for a volume of gas. What the paper means by STP or NTP: papers do not all mean the same",
        ),
        _input(
            "density",
            "Density of the material",
            "Only for an atomic fraction or a value per gram, with its unit. Empty: the density HTM has, if any",
            "8.9 g/cm^3",
        ),
        _input(
            "molar_mass",
            "Molar mass of the material",
            "Only for an atomic fraction: the mean mass per mole of atoms, with its unit. Empty: from the composition"
            " HTM has, if any",
            "58.69 g/mol",
        ),
        _input(
            "conversion_source",
            "Where the density and molar mass come from",
            "Needed if you gave one: a place in the paper, or another reference",
            "Table 1 of the paper",
        ),
    ]


def new_record_form(material_ids):
    """The issue form that adds a record"""
    return {
        "name": "New record",
        "description": "Add a property from a paper to HTM. A bot turns the issue into a pull request.",
        "title": "New record: ",
        "labels": ["new-record"],
        "body": [
            _markdown(
                "Thanks for adding to HTM! Fill in what the paper gives. A bot reads this issue,"
                " writes the record and opens a pull request with a plot of your record next to"
                " the ones already in HTM. If something is missing it says so here: edit the issue"
                " and it tries again."
            ),
            _input("doi", "DOI", "The paper the values come from", "10.1116/1.1492699", True),
            _input("location", "Where in the paper", "Table, equation or figure", "Table 2"),
            _dropdown("property", "Property", PROPERTIES, required=True),
            _dropdown(
                "law",
                "Law",
                LAWS,
                "Solubility and permeability scale with pressure^0.5 (Sieverts) or with pressure (Henry)",
                required=True,
            ),
            _dropdown("material", "Material", sorted(material_ids) + [OTHER_MATERIAL], required=True),
            *_material_fields(),
            _dropdown("isotope", "Isotope", ["H", "D", "T"], required=True),
            _dropdown("method", "Method", METHODS, required=True, default=METHODS.index("unknown")),
            _dropdown("form", "What the paper gives", FORMS, required=True),
            *_value_fields(),
            *_conversion_fields(),
            _input("sample_form", "Sample", placeholder="polycrystalline foil, 0.1 mm thick"),
            _input("sample_purity", "Purity", placeholder="99.95%"),
            _input("sample_surface", "Surface", placeholder="electropolished"),
            _textarea(
                "notes",
                "Notes",
                "Anything a verifier should know.",
            ),
            _input("orcid", "Your ORCID", "Optional, to credit you in the record", "0000-0002-1825-0097"),
            {
                "type": "checkboxes",
                "id": "checks",
                "attributes": {
                    "label": "Checks",
                    "options": [
                        {"label": "I typed the values and units as printed in the paper", "required": True},
                        {"label": "I checked that this record is not in HTM yet"},
                    ],
                },
            },
        ],
    }


def wizard_record_form(material_ids):
    """The new-record form as the website's wizard fills it: GitHub fills text
    fields from the address of the form but not dropdowns, so each dropdown is
    a text field here, with the same id and label. The bot reads the issue as
    one of the new-record form: answers are found by their label, and a typed
    option is matched whatever its case and spacing (match_option)."""
    form = new_record_form(material_ids)
    body = [
        _markdown(
            "This form is filled in by the wizard of the HTM website (*Contribute a record*). Check it against"
            " the paper, tick the two checks at the bottom, then create the issue. To start from scratch, use"
            " the *New record* form instead."
        )
    ]
    for item in form["body"]:
        if "id" not in item:
            continue
        if item["type"] == "dropdown":
            a = item["attributes"]
            field = _input(item["id"], a["label"], a.get("description"), required=item["validations"]["required"])
            body.append(field)
        else:
            body.append(item)
    return {
        **form,
        "name": "New record, from the website",
        "description": "Opened by the wizard of the HTM website, filled in. To start from scratch, use New record.",
        "body": body,
    }


def change_record_form():
    """The issue form that changes or flags a record"""
    return {
        "name": "Change a record",
        "description": "Correct a record, or flag it for a verifier. A bot turns the issue into a pull request.",
        "title": "Change: ",
        "labels": ["change-record"],
        "body": [
            _markdown(
                "Fill in only what is wrong: **an empty field keeps the current value**. Coming from the"
                " [explorer](https://iaea-nds.github.io/h-transport-materials/), *Current values*"
                " shows what HTM holds now. A wrong material, isotope or property needs a new record: say so"
                " under *What is wrong* and choose *Only flag it*. A record that should not be used at all"
                " (wrong, not the property it claims, a duplicate, replaced by another one) can be deprecated:"
                " it keeps its page, and leaves the default view of the explorer and of the Python package."
            ),
            _input("record", "Record", "The record id", "htm:W-D-H-frauenfelder1969", True),
            # GitHub does not prefill dropdowns from the address: the default is what the explorer asks for
            _dropdown("kind", "What to do", CHANGE_KINDS, required=True, default=0),
            _textarea(
                "current",
                "Current values",
                "For reference, as stored in the record. Editing this box changes nothing: use the fields below.",
                render="yaml",
            ),
            _textarea("reason", "What is wrong, and where in the paper", required=True),
            _input(
                "replaced_by",
                "Record to use instead",
                "Only to deprecate a record, when another one replaces it",
                "htm:W-D-H-frauenfelder1969",
            ),
            _input("location", "Where in the paper", "Table, equation or figure", "Table 2"),
            _dropdown("law", "Law", LAWS),
            _dropdown("method", "Method", METHODS),
            *_value_fields(),
            _input("orcid", "Your ORCID", "Optional, to credit you in the record", "0000-0002-1825-0097"),
        ],
    }


FORM_FILES = {"new-record.yml": "new", "wizard-record.yml": "wizard", "change-record.yml": "change"}
_HEADER = (
    "# Generated by `htm contribute form` from h_transport_materials/records/contribute.py.\n"
    "# Edit that module, not this file: a test checks that the two agree.\n"
)


def form_yaml(kind, data_dir=build.DATA_DIR):
    forms = {"new": new_record_form, "wizard": wizard_record_form}
    form = forms[kind](_materials(data_dir)) if kind in forms else change_record_form()
    return _HEADER + yaml.safe_dump(form, sort_keys=False, allow_unicode=True, width=1000)


# --- parsing the issue -------------------------------------------------------------


def parse_issue_body(body, form):
    """Field id -> text (None when empty) of an issue opened with an issue form.

    GitHub writes each field as ``### <label>`` followed by the answer.
    """
    if len(body.encode("utf-8")) > MAX_BODY:
        raise ContributionError("The issue is longer than 64 KB. Split the data points over several issues.")
    labels = {item["attributes"]["label"]: item["id"] for item in form["body"] if item.get("id")}
    parts = re.split(r"^###[ \t]+(.+?)[ \t]*$", body.replace("\r\n", "\n"), flags=re.M)
    fields = {}
    for label, text in zip(parts[1::2], parts[2::2]):
        fid = labels.get(label)
        if fid is not None and fid not in fields:
            fields[fid] = _clean(text)
    return fields


def render_issue_body(form, fields):
    """The issue body GitHub would write for these answers (for tests and previews)"""
    out = []
    for item in form["body"]:
        if not item.get("id"):
            continue
        value = fields.get(item["id"])
        if value is None:
            value = "_No response_"
        elif item["attributes"].get("render"):
            value = f"```{item['attributes']['render']}\n{value}\n```"
        out.append(f"### {item['attributes']['label']}\n\n{value}\n")
    return "\n".join(out)


_COMMENT = re.compile(r"<!--.*?-->", flags=re.S)
_HINT_START = "<!-- Options"
_HINT = re.compile(re.escape(_HINT_START) + r".*?-->[ \t]*\n*", flags=re.S)
_HEADING = re.compile(r"^(###[ \t]+.+?[ \t]*)$", flags=re.M)


def _hint(item):
    """The note listing the options of a dropdown, invisible on the rendered issue"""
    options = item["attributes"]["options"]
    required = item.get("validations", {}).get("required")
    how = "type one of these" + ("" if required else ", or _No response_ to leave it empty")
    if len(options) > 12:
        listed = textwrap.fill(", ".join(options), width=100, break_long_words=False, break_on_hyphens=False)
    else:
        listed = "\n".join(options)
    return f"{_HINT_START}: {how} (this note is not part of the answer)\n{listed}\n-->"


def annotate_issue_body(body, form):
    """The issue body with the options of each dropdown in a comment above its answer.

    GitHub shows an issue form only when the issue is opened: whoever edits the
    issue afterwards gets plain text. HTML comments do not show on the issue,
    only in the text being edited. Applying this twice changes nothing more.
    """
    dropdowns = {i["attributes"]["label"]: i for i in form["body"] if i.get("type") == "dropdown"}
    parts = _HEADING.split(body.replace("\r\n", "\n"))
    seen = set()  # like parse_issue_body, only the first field of a label counts
    for n in range(1, len(parts), 2):
        label = parts[n][3:].strip()
        if label in seen:
            continue
        seen.add(label)
        if label in dropdowns:
            text = _HINT.sub("", parts[n + 1])
            trailing = text[len(text.rstrip()):]
            parts[n + 1] = f"\n\n{_hint(dropdowns[label])}\n\n{text.strip()}{trailing}"
    return "".join(parts)


def _clean(text):
    text = _COMMENT.sub("", text).strip()
    fenced = re.fullmatch(r"```[\w-]*\n(.*?)\n?```", text, flags=re.S)
    if fenced:
        text = fenced.group(1).strip()
    return None if text in EMPTY else text


_SUPERSCRIPT_RUN = re.compile("[⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺]+(?:[·.][⁰¹²³⁴⁵⁶⁷⁸⁹]+)?")
_SUPERSCRIPTS = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺·", "0123456789-+.")


def _plain(text):
    """Typographic minus signs and superscripts as plain text: 10⁻³ -> 10^-3"""
    text = text.strip().translate(dict.fromkeys(map(ord, "−–‒"), "-"))
    return _SUPERSCRIPT_RUN.sub(lambda m: "^" + m.group(0).translate(_SUPERSCRIPTS), text)


def parse_number(text):
    """'4.1e-3', '4.1 × 10^-3', '4.1x10⁻³' or '4,1e-3' -> float (ValueError otherwise)"""
    s = re.sub(r"\s+", "", _plain(text))
    m = re.fullmatch(r"([-+]?\d*[.,]?\d+)(?:[x×·*]10\^?([-+]?\d+)|[eE]([-+]?\d+))?", s)
    if not m:
        raise ValueError(text)
    mantissa = m.group(1).replace(",", ".")
    exponent = m.group(2) or m.group(3)
    return float(f"{mantissa}e{exponent}" if exponent else mantissa)


def parse_unit(text):
    """A unit as typed -> (unit string pint reads, as printed or None). ValueError if unreadable"""
    printed = text.strip()
    s = _plain(printed).replace("·", "*").replace("⋅", "*").replace("°C", "degC").replace("ºC", "degC")
    s = re.sub(r"(?:cm\^?3|cc)\s*\(?STP\)?", "ccSTP", s, flags=re.I)
    s = re.sub(r"(?:√|\bsqrt)\s*(?:\(\s*([A-Za-z]+)\s*\)|([A-Za-z]+))", lambda m: f"{m.group(1) or m.group(2)}^0.5", s)
    s = re.sub(r"(?<=[A-Za-z\d])\.(?=[A-Za-z])", "*", s)  # m2.s-1
    s = re.sub(r"(?<=[A-Za-z])(-?\d+(?:[./]\d+)?)(?![\w.])", r"^\1", s)  # cm2, s-1, Pa0.5
    s = re.sub(r"\^(?:\((-?)1/2\)|(-?)1/2)", lambda m: f"^{m.group(1) or m.group(2) or ''}0.5", s)
    units.unit(s)
    return s, (printed if printed != s else None)


def per_particle(unit, target):
    """A unit that counts without saying what, read as counting particles:
    eV for eV/particle, m^4/s for m^4/s/particle, m^-3 Pa^-0.5 for
    particle/m^3/Pa^0.5. Other units, and E / k_B in K, are returned as they are.

    Args:
        unit (str): a unit pint reads (from parse_unit)
        target (pint.Unit): the unit of the database for the quantity
    """
    q = units.quantity(1, unit)
    if q.is_compatible_with(target) or q.check("[temperature]"):
        return unit
    for power in (-1, 1, -2, 2):
        if (q * units.ureg.particle**power).is_compatible_with(target):
            return f"{unit}{'/' if power < 0 else '*'}particle" + ("^2" if abs(power) == 2 else "")
    return unit


# A volume of gas: cm^3(STP), m3 STP, L (NTP), or with N for normal, Nm^3
_VOLUME = r"(?:[dcm]?m\^?3|cc|[mM][lL]|[lL])"
_GAS_VOLUME = re.compile(
    rf"(?<![A-Za-z])(?:({_VOLUME})\s*(?:\(\s*(?i:STP|NTP)\s*\)|(?i:STP|NTP)(?![A-Za-z]))|N(c?m\^?3|[mM]?[lL])(?![A-Za-z]))\s*"
)
# An atomic fraction, and the name pint has for it
_FRACTIONS = [
    (re.compile(r"\bat(?:om(?:ic)?)?\.?\s*(?:%|percent\b)", re.I), "percent"),
    (re.compile(r"\bappm\b|\bat(?:om(?:ic)?)?\.?\s*ppm\b", re.I), "ppm"),
    (re.compile(r"\bat(?:om(?:ic)?)?\.?\s*fr(?:action\b|ac\b\.?|\b\.?)", re.I), "atfr"),
    (re.compile(r"(?<![A-Za-z])(?:[HDT]/M(?:e|etal)?|\[[HDT]\]/\[M(?:e|etal)?\])(?![A-Za-z])"), "atfr"),
]
_MASS_FRACTION = re.compile(r"\bw(?:eigh)?t\.?\s*(?:%|ppm)|\bwppm\b|\bmass\s*(?:%|ppm)", re.I)
_BARE_FRACTION = re.compile(r"%|\bpp[mb]\b", re.I)


class UnitProblem(ValueError):
    """A unit that is read, but cannot be converted as it is: the message is for the contributor"""

    def __init__(self, message, maintainer=False):
        super().__init__(message)
        self.maintainer = maintainer


def read_unit(text, target, pressure="atm"):
    """A unit of a value as typed, and what its conversion needs besides the unit

    Args:
        text (str): the unit as typed
        target (pint.Unit): the unit of the database for the value
        pressure (str): the pressure volumes of gas are measured at (GAS_REFERENCES)

    Returns:
        tuple: the unit pint reads, the unit as printed or None, and a tuple of
            needs, in the order of the transformations: "gas" (a volume of gas,
            its amount being pressure x volume), "mass" (per unit mass of
            material), "fraction" (atomic fraction)
    """
    printed = text.strip()
    s = _plain(printed)
    if _MASS_FRACTION.search(s):
        raise UnitProblem(
            f"`{printed}` is a fraction of the mass, which the form cannot convert: a maintainer has to write this record.",
            maintainer=True,
        )
    fraction = False
    for pattern, name in _FRACTIONS:
        s, n = pattern.subn(name + " ", s)
        fraction = fraction or n > 0
    if not fraction and _BARE_FRACTION.search(s):
        raise UnitProblem(f"`{printed}` does not say a fraction of what. For an atomic fraction, write at.% or appm.")
    s = _GAS_VOLUME.sub(lambda m: f"{pressure}*{m.group(1) or m.group(2)} ", s).strip()
    s = re.sub(r"\s+", " ", re.sub(r"\s+(?=[/*^)]|$)", "", s))
    unit, _ = parse_unit(s)
    unit = per_particle(unit, target)
    u = units.ureg
    q = units.quantity(1, unit)
    gas, density, molar_mass = u.J / u.mol, u.g / u.cm**3, u.g / u.mol

    def gives(factor):
        return (q * factor).is_compatible_with(target)

    needs = ()
    if not q.is_compatible_with(target):
        if gives(1 / gas):
            needs = ("gas",)
        elif gives(1 * density):
            needs = ("mass",)
        elif gives(density / gas):
            needs = ("gas", "mass")
        elif gives(density / molar_mass) and fraction:
            needs = ("fraction",)
        elif gives(density / molar_mass) or gives(density**2 / molar_mass):
            raise UnitProblem(
                f"`{printed}` does not say how the hydrogen is counted. For a volume of gas, write cm^3(STP) or"
                " m^3(STP); for an atomic fraction, write at.fr., at.% or appm."
            )
    return unit, (printed if printed != unit else None), needs


def parse_quantity(text, unit):
    """'8.9 g/cm³' -> '8.9 g/cm^3', a quantity compatible with unit (ValueError otherwise)"""
    m = re.fullmatch(r"([-+]?[\d.,]+(?:\s*[x×·*]\s*10\^?[-+]?\d+|[eE][-+]?\d+)?)\s*([A-Za-z].*)", _plain(text))
    if not m:
        raise ValueError(text)
    value, typed = parse_number(m.group(1)), parse_unit(m.group(2))[0]
    if value <= 0 or not units.quantity(value, typed).is_compatible_with(unit):
        raise ValueError(text)
    return f"{value!r} {typed}"


def parse_points(text):
    """Rows of numbers -> list of (x, y) tuples, or of (x, y, error bars...) with
    None for a missing bar. Raises ContributionError

    Every row has as many columns as the first one: a decimal comma, which
    would split a number in two, does not go unnoticed.
    """
    rows, problems, width = [], [], None
    for n, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        cells = [c for c in re.split(r"[,;\t ]+", line) if c]
        try:
            if not 2 <= len(cells) <= 4 or len(cells) != (width or len(cells)):
                raise ValueError
            rows.append(
                tuple(None if k > 1 and c in ("-", "–", "−") else parse_number(c) for k, c in enumerate(cells))
            )
            width = len(cells)
        except ValueError:
            if not rows and re.search(r"[A-DF-Za-df-z]", line):
                continue  # a header, e.g. "1000/T, log10 D" (letters other than e/E)
            expected = {None: "two numbers", 2: "two numbers"}.get(width, f"{width} numbers (- for no error bar)")
            problems.append(f"**Data points**, line {n}: expected {expected}, found `{line}`.")
    if problems:
        raise ContributionError(problems[:10])
    if len(rows) < 2:
        raise ContributionError("**Data points**: give at least two rows.")
    if len(rows) > MAX_POINTS:
        raise ContributionError(f"**Data points**: at most {MAX_POINTS} rows per record.")
    return rows


def points_csv(rows):
    # plain floats: numpy 2 scalars would write np.float64(...)
    return "".join(",".join("" if v is None else repr(float(v)) for v in row) + "\n" for row in rows)


# --- shared helpers ----------------------------------------------------------------


def _materials(data_dir):
    out = {}
    for path in sorted((Path(data_dir) / "materials").glob("*.yaml")):
        with open(path, encoding="utf-8") as f:
            m = Material(**yaml.safe_load(f))
        out[m.id] = m
    return out


def material_name(material_id, name=None):
    """The name shown for a material, e.g. EUROFER97 for eurofer_97"""
    plain = (name or material_id).replace("_", " ")
    return MATERIAL_NAMES.get(material_id, plain[:1].upper() + plain[1:])


def material_names(material):
    """What a material can be called: its name first, then its id, code, aliases..."""
    names = [material_name(material.id, material.name), material.name, material.id, material.code, *material.aliases]
    return list(dict.fromkeys(names))


def _name_key(name):
    """A name without case, spaces and punctuation: EUROFER-97 and eurofer_97 are the same"""
    return "".join(c for c in unicodedata.normalize("NFKC", name).casefold() if c.isalnum())


def find_material(name, materials):
    """The material of HTM with this name, whatever its case and punctuation, or None"""
    key = _name_key(name)
    return next((m for m in materials.values() if key in map(_name_key, material_names(m))), None)


def _similar_materials(name, materials):
    """Ids of the materials whose name looks like this one"""
    keys = {_name_key(n): m.id for m in materials.values() for n in material_names(m) if len(_name_key(n)) > 2}
    return list(dict.fromkeys(keys[k] for k in difflib.get_close_matches(_name_key(name), keys, n=3, cutoff=0.8)))


def _formula(text, takes, weights):
    """(formula, composition in at.%) of a new material. ValueError, with the reason, if it is not usable

    Args:
        text (str): the formula as typed
        takes (str): "element" or "compound"
        weights (dict): the elements HTM has an atomic weight of
    """
    formula = re.sub(r"\s+", "", unicodedata.normalize("NFKC", text))
    try:
        counts = transforms.parse_formula(formula)
        total = sum(counts.values())
        if min(counts.values()) <= 0:
            raise ValueError
    except ValueError:
        raise ValueError(f"cannot read `{text}`. Write it like Er2O3, without brackets") from None
    unknown = [element for element in counts if element not in weights]
    if unknown:
        raise ValueError(f"`{unknown[0]}` in `{text}` is not an element HTM has an atomic weight of")
    if takes == "element" and formula not in counts:
        raise ValueError(f"`{text}` is not the symbol of one element. If it is a mixture, describe it instead")
    return formula, {element: round(100 * n / total, 8) for element, n in counts.items()}


def _material_code(name, formula):
    """The code of a new material: its formula, else its name in one word"""
    if formula and formula.isalnum():
        return formula
    words = re.findall(r"[A-Za-z0-9]+", unicodedata.normalize("NFKD", name))
    return "".join(w[0].upper() + w[1:] for w in words)


def _dump(content):
    return yaml.safe_dump(content, sort_keys=False, allow_unicode=True, width=100)


def _who(author, orcid):
    if orcid:
        m = re.search(r"(\d{4}-\d{4}-\d{4}-\d{3}[\dX])", orcid)
        if m:
            return f"https://orcid.org/{m.group(1)}"
    return f"github:{author}" if author else None


def _oneline(text):
    return re.sub(r"\s+", " ", text).strip()


def _norm(text):
    text = str(text).replace("\u2019", "'").replace("\u00ba", "\u00b0")
    return re.sub(r"\s+", " ", text).strip("` ").casefold()


def match_option(value, options, prefix=True):
    """The option meant by what was typed in an edited issue, or None.

    In this order: the option whatever the case and the spacing, the value HTM
    stores for it (``sieverts``), the only option starting with what was typed.
    """
    typed = _norm(value)
    same = [o for o in options if _norm(o) == typed]
    if not same and isinstance(options, dict):
        same = [o for o, stored in options.items() if isinstance(stored, str) and _norm(stored) == typed]
    if not same and prefix and len(typed) >= 3:
        same = [o for o in options if _norm(o).startswith(typed)]
    return same[0] if len(same) == 1 else None


def _one_of(options, value=None):
    options = list(options)
    if len(options) <= 8:
        return "Type one of: " + ", ".join(f"`{o}`" for o in options) + "."
    close = difflib.get_close_matches(value, options, n=3) if value else []
    return (f"Did you mean {', '.join(f'`{c}`' for c in close)}? " if close else "") + (
        "The options are listed above the answer when you edit the issue."
    )


PLUS_MINUS = {
    "pre_exp": "± on the pre-exponential factor",
    "act_energy": "± on the activation energy",
}


class _Reader:
    """Reads form fields, collecting problems instead of stopping at the first"""

    def __init__(self, fields):
        self.fields = fields
        self.problems = []
        # unit field -> unit of the database, once the property is known
        self.targets = {}
        # a new record can be given transformations: unit field -> (needs, unit as typed)
        self.can_transform = False
        self.needs = {}
        self._gas_reference = _UNSET

    def text(self, fid, label, required=False):
        value = self.fields.get(fid)
        if value is None and required:
            self.problems.append(f"**{label}** is empty.")
        return value

    def choice(self, fid, label, options, required=False):
        """The mapped value of a dropdown, or _UNSET when not answered"""
        value = self.fields.get(fid)
        if value is None:
            if required:
                self.problems.append(f"**{label}** is empty. {_one_of(options)}")
            return _UNSET
        option = match_option(value, options)
        if option is None:
            self.problems.append(f"**{label}**: `{value}` is not one of the options. {_one_of(options, value)}")
            return _UNSET
        return options[option] if isinstance(options, dict) else option

    def number(self, fid, label, required=False):
        text = self.text(fid, label, required)
        if text is None:
            return None
        try:
            return parse_number(text)
        except ValueError:
            self.problems.append(f"**{label}**: cannot read `{text}` as a number. Write it like 4.1e-3 or 4.1 × 10^-3.")
            return None

    def unit(self, fid, label, required=False):
        """(unit, as printed) or None"""
        text = self.text(fid, label, required)
        if text is None:
            return None
        if fid in self.targets and fid != "act_energy_unit":
            try:
                found = self._value_unit(fid, text)
            except UnitProblem as e:
                if e.maintainer:
                    raise ContributionError(f"**{label}**: {e}", maintainer=True) from e
                self.problems.append(f"**{label}**: {e}")
                return None
            except ValueError:
                found = None  # said below
            if found:
                return found
        try:
            unit, printed = parse_unit(text)
        except ValueError:
            self.problems.append(
                f"**{label}**: cannot read the unit `{text}`. Write it like cm^2/s, mol/m^3/Pa^0.5 or kJ/mol."
            )
            return None
        if fid in self.targets:
            counted = per_particle(unit, self.targets[fid])
            if counted != unit:
                unit, printed = counted, text.strip()
        return unit, printed

    def _value_unit(self, fid, text):
        """(unit, as printed) of a value whose unit needs a transformation, or None when it needs none"""
        target = self.targets[fid]
        if not self.can_transform:
            try:  # cm^3(STP) alone is a unit of its own, with HTM's definition of STP
                if units.quantity(1, parse_unit(text)[0]).is_compatible_with(target):
                    return None
            except ValueError:
                pass
        unit, printed, needs = read_unit(text, target)
        if not needs:
            return None
        if not self.can_transform:
            raise ContributionError(
                f"The unit `{text.strip()}` needs a transformation of the values, which this form cannot add.",
                maintainer=True,
            )
        if "gas" in needs:
            unit, printed, needs = read_unit(text, target, self.gas_reference()[0]["pressure"])
        self.needs[fid] = (needs, text.strip())
        return unit, printed

    def gas_reference(self):
        """(temperature and pressure of the volumes of gas, their label, whether the paper gives them)"""
        if self._gas_reference is _UNSET:
            found = self.choice("gas_reference", "Temperature and pressure of the gas volume", GAS_REFERENCES)
            stated = found not in (_UNSET, None)
            reference = found if stated else GAS_REFERENCES[DEFAULT_GAS_REFERENCE]
            self._gas_reference = (reference, _label(GAS_REFERENCES, reference), stated)
        return self._gas_reference

    def material_property(self, fid, label, unit, example, known, why):
        """A property of the material as typed, or None when HTM has it"""
        text = self.text(fid, label)
        if text is None:
            if not known:
                self.problems.append(f"**{label}** is empty: {why}")
            return None
        try:
            return parse_quantity(text, unit)
        except ValueError:
            self.problems.append(f"**{label}**: cannot read `{text}`. Write it with its unit, like {example}.")
            return None

    def transformations(self, names, material, isotope):
        """The transformations the units of the values need

        Args:
            names (dict): unit field -> what a transformation calls its values (applies_to)
            material (Material): None if it is not known
            isotope (str): H, D or T
        """
        found = {name: self.needs[fid] for fid, name in names.items() if fid in self.needs}
        if not found or material is None:
            return []

        def step(need, op, params, origin, rationale):
            who = [name for name, (needs, _) in found.items() if need in needs]
            if not who:
                return []
            typed = " and ".join(dict.fromkeys(found[name][1] for name in who))
            out = {"op": op, "params": params, "origin": origin, "rationale": rationale.replace("{typed}", typed)}
            if len(who) < len(names):
                out["applies_to"] = who
            return [out]

        needed = {need for needs, _ in found.values() for need in needs}
        out = []
        if "gas" in needed:
            reference, label, stated = self.gas_reference()
            measured = f"measured at {label}" if stated else f"without its temperature and pressure: HTM takes {label}"
            out += step(
                "gas", "gas_volume_to_amount", {"T_ref": reference["T_ref"]}, "paper" if stated else "htm",
                f"The paper gives the hydrogen as a volume of gas ({{typed}}), {measured}. The ideal gas law gives"
                f" moles of {isotope}2 molecules.",
            )
        if needed & {"mass", "fraction"}:
            if "fraction" in needed and material.formula_units is not None:
                raise ContributionError(
                    f"An atomic fraction in `{material.id}` can be per atom or per formula unit: a maintainer has to"
                    " write its conversion.",
                    maintainer=True,
                )
            rho = material.density
            density = self.material_property(
                "density", "Density of the material", units.ureg.g / units.ureg.cm**3, "8.9 g/cm^3",
                rho is not None and rho.form == "constant",
                f"HTM has no density of `{material.id}`. The unit needs one."
                if rho is None
                else f"HTM's density of `{material.id}` depends on temperature. Give the one to use.",
            )
            molar_mass = None
            if "fraction" in needed:
                molar_mass = self.material_property(
                    "molar_mass", "Molar mass of the material", units.ureg.g / units.ureg.mol, "58.69 g/mol",
                    material.composition is not None,
                    f"HTM has no composition of `{material.id}` to compute it from. The unit needs it.",
                )
            source = None
            if density or molar_mass:
                source = self.text("conversion_source", "Where the density and molar mass come from", required=True)
            source = _oneline(source or "").rstrip(".")
            rho_text = f"a density of {density} ({source})" if density else "HTM's density of the material"
            with_density = {"density": density} if density else {}
            out += step(
                "mass", "mass_to_volume_basis", with_density, "htm",
                f"The paper gives a value per unit mass of the material ({{typed}}). Converted to a value per unit"
                f" volume with {rho_text}.",
            )
            mass_text = f"a molar mass of {molar_mass} ({source})" if molar_mass else "the molar mass of its composition"
            out += step(
                "fraction", "mole_fraction_to_concentration",
                {"per": "atom", **with_density, **({"molar_mass": molar_mass} if molar_mass else {})}, "htm",
                f"The paper gives an atomic fraction ({{typed}}): {isotope} atoms per atom of the material. Converted"
                f" to a concentration with {rho_text} and {mass_text}.",
            )
        return out

    def new_material(self, materials, weights):
        """The material described in the form, as the content of its file. None with problems

        The same answers always give the same file: pull requests that add the
        same material can be merged one after the other.
        """
        before = len(self.problems)
        name = _oneline(self.text("material_name", "Name of the new material", required=True) or "")
        kind = self.choice("material_kind", "Kind of material", MATERIAL_KINDS, required=True)
        formula = self.text("material_formula", "Chemical formula")
        description = self.text("material_description", "Description of the material")
        code = self.text("material_code", "Short code of the material")
        composition = None
        if kind is not _UNSET:
            if formula and not kind["formula"]:
                self.problems.append(
                    "**Chemical formula**: an alloy has none, since its composition can be in wt.% or at.%. Empty this"
                    " field and give the composition under **Description of the material**."
                )
            elif formula:
                try:
                    formula, composition = _formula(formula, kind["formula"], weights)
                except ValueError as e:
                    self.problems.append(f"**Chemical formula**: {e}.")
            elif kind is MATERIAL_KINDS["pure metal"]:
                self.problems.append("**Chemical formula** is empty: give the symbol of the metal, like Hf.")
            elif not description:
                self.problems.append("**Description of the material** is empty. It is needed without a chemical formula.")
        id = re.sub(r"[^a-z0-9]+", "_", unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower())
        id = id.strip("_")
        if name and (not id or len(name) > 60):
            self.problems.append("**Name of the new material**: give a name of at most 60 characters, with latin letters.")
        if code and not re.fullmatch(r"[A-Za-z0-9]{1,20}", code):
            self.problems.append(f"**Short code of the material**: `{code}` can only have letters and digits, at most 20.")
        if len(self.problems) > before:
            return None
        code = code or _material_code(name, formula)
        for m in materials.values():
            if m.code.casefold() == code.casefold() or m.id == id:
                self.problems.append(
                    f"**Short code of the material**: `{code}` is the code of `{m.id}`. If this is your material,"
                    f" type `{m.id}` under **Material**. If not, give another code."
                    if m.id != id
                    else f"**Name of the new material**: `{id}` is already a material of HTM. Give a more precise name."
                )
                return None
        out = {"id": id, "code": code, "name": name, "families": list(kind["families"])}
        if composition:
            if len(composition) == 1:
                out["symbol"] = next(iter(composition))
            out["composition"] = composition
            if kind["formula"] == "compound":
                out["formula_units"] = {formula: 100}
        if description:
            out["note"] = _oneline(description)
        return out

    def quantity(self, fid, label, required=False):
        """{value, unit[, unit_as_printed]} from the value and unit fields, or None"""
        value = self.number(fid, label, required)
        unit = self.unit(f"{fid}_unit", f"Unit of the {label.lower()}", required or value is not None)
        if value is None or unit is None:
            return None
        return _quantity(value, unit)

    def meaning(self):
        """What the uncertainties of the issue are: asked for only when there are some"""
        return self.choice("meaning", "What the uncertainties are", MEANINGS, required=True)

    def plus_minus(self, fid, label, unit):
        """The printed uncertainty of a quantity in this unit, or None"""
        text = self.text(f"{fid}_pm", label)
        if text is None:
            return None
        percent = text.rstrip().endswith("%")
        try:
            value = parse_number(re.sub(r"^\s*(±|\+/-|\+-)|%\s*$", "", text))
            if value <= 0:
                raise ValueError
        except ValueError:
            self.problems.append(f"**{label}**: cannot read `{text}`. Write a positive number, or a percentage like 10%.")
            return None
        out = {"value": value, "unit": "percent", "kind": "relative"} if percent else {"value": value, "unit": unit}
        meaning = self.meaning()
        return None if meaning is _UNSET else {**out, "meaning": meaning}

    def law_uncertainties(self, law):
        """Adds the printed uncertainties of the two parameters to a law"""
        for key, label in PLUS_MINUS.items():
            if law.get(key):
                found = self.plus_minus(key, label, law[key]["unit"])
                if found:
                    law[f"{key}_uncertainty"] = found

    def y_error(self, rows):
        """How to read the error bar columns of the points, or None without any"""
        columns = list(range(2, len(rows[0]))) if rows else []
        if not columns:
            return None
        given_as = self.choice("error_bars", "Error bar columns", ERROR_BARS, required=True)
        meaning = self.meaning()
        if given_as == "positions" and len(columns) == 1:
            self.problems.append("**Data points**: the ends of the bars take two columns after y: the bottom, then the top.")
        if _UNSET in (given_as, meaning):
            return None
        return {"columns": columns, "given_as": given_as, "meaning": meaning}

    def range(self):
        t_min, t_max = self.number("t_min", "Lowest temperature"), self.number("t_max", "Highest temperature")
        if t_min is None and t_max is None:
            return None
        if t_min is None or t_max is None:
            self.problems.append("**Temperature range**: give both the lowest and the highest temperature.")
            return None
        if not t_min < t_max:
            self.problems.append("**Temperature range**: the lowest temperature must be below the highest.")
            return None
        unit = self.choice("t_unit", "Unit of the temperature range", T_UNITS)
        return {"value": [t_min, t_max], "unit": "K" if unit is _UNSET else unit}

    def points(self):
        text = self.text("points", "Data points")
        if text is None:
            return None
        try:
            return parse_points(text)
        except ContributionError as e:
            self.problems.extend(e.problems)
            return None

    def axes(self):
        x = self.choice("x_axis", "x column", X_AXES)
        scale = self.choice("y_scale", "y column", Y_SCALES)
        y_unit = self.unit("y_unit", "Unit of y", required=True)
        x = X_AXES["T (K)"] if x is _UNSET else x
        y = {"column": 1, "quantity": "value", "unit": y_unit[0] if y_unit else "?"}
        if scale not in (_UNSET, "linear"):
            y["scale"] = scale
        return {"column": 0, **x}, y

    def check(self):
        if self.problems:
            raise ContributionError(self.problems)


def _quantity(value, unit):
    q = {"value": value, "unit": unit[0]}
    if unit[1]:
        q["unit_as_printed"] = unit[1]
    return q


def _validate(record):
    try:
        Record(**record)
    except ValidationError as e:
        raise ContributionError(
            [f"`{'.'.join(map(str, err['loc'])) or 'record'}`: {err['msg']}" for err in e.errors()]
        ) from e


def _check_build(data_dir, files):
    """Builds a copy of the data folder with the contribution in it"""
    with tempfile.TemporaryDirectory() as tmp:
        copy_dir = Path(tmp) / "data"
        shutil.copytree(data_dir, copy_dir)
        Contribution("", "", "", "", files).write(copy_dir)
        try:
            return build.build(copy_dir)
        except build.BuildError as e:
            message = str(e)
            if "author fit and the data points disagree" in message:
                message = (
                    message.split(". Set reported.selected")[0]
                    + ". Say which to use under **If the points and the authors' fit disagree**,"
                    " and why under **Why that fit**."
                )
            raise ContributionError(message) from e


def _fmt(q, printed=False):
    if q is None:
        return "not given"
    unit = (printed and q.get("unit_as_printed")) or q["unit"]
    if isinstance(q.get("value"), list):
        return f"{q['value'][0]:g} to {q['value'][1]:g} {unit}"
    return f"{q['value']:.4g} {unit}"


def _normalized_rows(built):
    n = built["normalized"]
    rows = []
    if "pre_exp" in n:
        rows += [("Pre-exponential factor", _fmt(n["pre_exp"])), ("Activation energy", f"{n['act_energy']['value']:.4g} eV")]
    for key, label in {"pre_exp": "Pre-exponential factor", "act_energy": "Activation energy"}.items():
        u = (n.get("uncertainty") or {}).get(key)
        if u:
            rows.append((f"{label}, uncertainty", f"{u['low']:.4g} to {u['high']:.4g} ({_label(MEANINGS, u['meaning'])})"))
    if n.get("range"):
        rows.append(("Range", _fmt(n["range"])))
    if "points" in n:
        fit = {"author_fit": "the authors' fit", "htm_refit": "HTM's fit of the points"}[n["selected"]]
        rows.append(("Data points", f"{len(n['points']['T']['value'])}, law from {fit}"))
        if "y_error" in n["points"]:
            rows.append(("Error bars", _label(MEANINGS, n["points"]["y_error"]["meaning"])))
    if "fit_discrepancy" in n:
        rows.append(("Fits differ by", f"{n['fit_discrepancy']['max_relative']:.1%} at most"))
    return rows


def _table(rows, header=("", "")):
    out = [f"| {header[0]} | {header[1]} |", "| --- | --- |"]
    out += [f"| {a} | {b} |" for a, b in rows]
    return "\n".join(out)


NEXT_STEPS = (
    "**What happens next.** The record report on the pull request plots this record next to"
    " the others. A maintainer reviews and merges it. The record stays a *draft* until"
    " someone else checks it against the paper and comments `/verify` on the pull request."
)


def _new_material_summary(material):
    rows = [("Name", material["name"]), ("Code", f"`{material['code']}`"), ("Families", ", ".join(material["families"]))]
    if "composition" in material:
        parts = ", ".join(f"{element} {percent:.4g}" for element, percent in material["composition"].items())
        rows.append(("Composition (at.%)", parts))
    if "note" in material:
        rows.append(("Description", material["note"].replace("|", "\\|")))
    return (
        f"**New material** `{material['id']}`, added with this record. Check it before merging: the code"
        f" `{material['code']}` starts the identifiers of its records, which are permanent.\n\n" + _table(rows)
    )


# --- a new record ------------------------------------------------------------------


def new_record(fields, data_dir=build.DATA_DIR, author=None, issue=None, fetch=sources.fetch_csl):
    """Builds the files of a new record from the fields of a new-record issue

    Returns:
        Contribution
    """
    data_dir = Path(data_dir)
    materials = _materials(data_dir)
    r = _Reader(fields)

    doi = r.text("doi", "DOI", required=True)
    if doi is not None and not re.fullmatch(r"10\.\d{4,9}/\S+", strip_doi(doi)):
        r.problems.append(f"**DOI**: `{doi}` does not look like a DOI (10.xxxx/...).")
        doi = None
    prop = r.choice("property", "Property", PROPERTIES, required=True)
    law = r.choice("law", "Law", LAWS, required=True)
    if prop in ("solubility", "permeability") and law is None:
        r.problems.append(f"**Law**: a {prop} follows Sieverts' or Henry's law.")
    if prop not in (_UNSET, "solubility", "permeability") and law not in (_UNSET, None):
        r.problems.append(f"**Law**: choose *Not applicable* for a {prop}.")
    material = r.text("material", "Material", required=True)
    isotope = r.choice("isotope", "Isotope", ["H", "D", "T"], required=True)
    method = r.choice("method", "Method", METHODS)
    form = r.choice("form", "What the paper gives", FORMS, required=True)
    if prop is not _UNSET and law is not _UNSET and (prop in ("solubility", "permeability")) == (law is not None):
        target = units.NORMALIZED_UNITS[(prop, law)]
        r.targets = {"pre_exp_unit": target, "y_unit": target, "act_energy_unit": units.ENERGY_UNIT}
        r.can_transform = True

    if material is not None:
        # typed by hand in an edited issue: the case and the spacing do not matter
        material = match_option(material, [*materials, OTHER_MATERIAL, _FORMER_OTHER_MATERIAL], prefix=False) or material
    added, warnings = None, []
    if material in (OTHER_MATERIAL, _FORMER_OTHER_MATERIAL):
        name = fields.get("material_name")
        known = find_material(name, materials) if name and _name_key(name) else None
        if known:
            material = known.id
            warnings.append(f"HTM has the material `{name}`: the record uses `{known.id}`, and no material is added.")
        else:
            with open(data_dir / "elements.yaml", encoding="utf-8") as f:
                added = r.new_material(materials, yaml.safe_load(f)["atomic_weights"])
            material = added["id"] if added else None
            if added:
                materials[material] = Material(**added)
                similar = _similar_materials(name, {k: m for k, m in materials.items() if k != material})
                if similar:
                    warnings.append(
                        f"The new material `{material}` has a name close to {', '.join(f'`{i}`' for i in similar)}."
                        " If it is the same, edit the issue and type that one under **Material**."
                    )
    elif material is not None and material not in materials:
        r.problems.append(f"**Material**: `{material}` is not in HTM. {_one_of(materials, material)}")

    reported, csv_text = None, None
    if form == "arrhenius":
        pre_exp = r.quantity("pre_exp", "Pre-exponential factor", required=True)
        act_energy = r.quantity("act_energy", "Activation energy", required=True)
        reported = {"form": "arrhenius", "pre_exp": pre_exp, "act_energy": act_energy}
        r.law_uncertainties(reported)
        T_range = r.range()
        if T_range:
            reported["range"] = T_range
    elif form in ("points", "points_and_fit"):
        rows = r.points()
        if rows is None and "points" not in fields:
            r.problems.append("**Data points** is empty.")
        x, y = r.axes()
        csv_text = points_csv(rows) if rows else None
        reported = {"form": "points", "file": None, "x": x, "y": y}
        y_error = r.y_error(rows)
        if y_error:
            reported["y_error"] = y_error
        digitised = r.text("digitised_from", "Points read from")
        if digitised:
            reported["digitised_from"] = digitised
        if form == "points_and_fit":
            fit = {
                "form": "arrhenius",
                "pre_exp": r.quantity("pre_exp", "Pre-exponential factor", required=True),
                "act_energy": r.quantity("act_energy", "Activation energy", required=True),
            }
            r.law_uncertainties(fit)
            T_range = r.range()
            if T_range:
                fit["range"] = T_range
            reported["author_fit"] = fit
            choice = r.choice("fit_choice", "If the points and the authors' fit disagree", FIT_CHOICES)
            if choice not in (_UNSET, None):
                reported["selected"] = choice
                reported["selection_note"] = r.text("fit_note", "Why that fit", required=True)
    names = {
        "arrhenius": {"pre_exp_unit": "reported"},
        "points": {"y_unit": "points"},
        "points_and_fit": {"pre_exp_unit": "author_fit", "y_unit": "points"},
    }
    transformations = []
    if r.needs:
        transformations = r.transformations(names[form], materials.get(material), isotope)
    r.check()

    try:
        source, fetched = sources.find_or_fetch(doi, data_dir / "sources", fetch=fetch)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise ContributionError(f"**DOI**: doi.org does not know `{doi}`. Check it for typos.") from e
        raise
    except ValueError as e:
        raise ContributionError(f"The metadata of `{doi}` cannot make a source file: {e}", maintainer=True) from e

    mat = materials[material]
    base = f"htm:{mat.code}-{PROPERTY_CODES[prop]}-{isotope}-{source.key}"
    taken = {"htm:" + p.stem for p in (data_dir / "records").glob("*.yaml")}
    record_id, suffix = base, ord("b")
    while record_id in taken:
        record_id, suffix = f"{base}-{chr(suffix)}", suffix + 1
    stem = record_id.removeprefix("htm:")

    record = {"id": record_id, "property": prop}
    if law:
        record["law"] = law
    record.update(material=material, isotope=isotope, method="unknown" if method is _UNSET else method)
    sample = {k: fields.get(f"sample_{k}") for k in ("form", "purity", "surface") if fields.get(f"sample_{k}")}
    if sample:
        record["sample"] = sample
    record["source"] = {"doi": strip_doi(doi)}
    location = fields.get("location")
    if location:
        record["source"]["location"] = location
    if reported["form"] == "points":
        reported["file"] = f"{stem}.csv"
    record["reported"] = reported
    if transformations:
        record["transformations"] = transformations
    if fields.get("notes"):
        record["note"] = fields["notes"]
    flags = [f"submitted through issue #{issue}: check the values, units and location against the paper"]
    if not location:
        flags.append("the location in the paper (table, equation or figure) is not given")
    gas = any(t["op"] == "gas_volume_to_amount" for t in transformations)
    if gas:
        flags.append(f"amount of gas: moles of {isotope}2 molecules; check whether HTM counts atoms (a factor 2)")
    if added:
        flags.append(f"new material `{material}`: check its name, families, composition and code (`{mat.code}`)")
    who = _who(author, fields.get("orcid"))
    record["curation"] = {"status": "draft", "contributed_by": [who] if who else [], "flags": flags}
    _validate(record)

    files = {f"materials/{material}.yaml": _dump(added)} if added else {}
    files[f"records/{stem}.yaml"] = _dump(record)
    if csv_text:
        files[f"records/{stem}.csv"] = csv_text
    if fetched:
        files[f"sources/{source.key}.yaml"] = sources.source_yaml(source)
    db = _check_build(data_dir, files)
    built = next(rec for rec in db["records"] if rec["id"] == record_id)

    same = [
        rec["id"]
        for rec in db["records"]
        if rec["id"] != record_id
        and rec["id"].startswith(f"htm:{mat.code}-{PROPERTY_CODES[prop]}-{isotope}-{source.key}")
    ]
    if same:
        warnings.append(
            f"HTM already has {', '.join(f'`{i}`' for i in same)} from this paper for this property,"
            " material and isotope. If it is the same value, close this issue."
        )
    if reported["form"] == "arrhenius" and "range" not in reported:
        warnings.append("No temperature range: the record cannot say where the law is valid.")
    if gas and not r.gas_reference()[2]:
        warnings.append(
            f"The volume of gas is taken at {DEFAULT_GAS_REFERENCE}, since the temperature and pressure are not given."
            " If the paper gives them, edit this issue."
        )
    if not location:
        warnings.append("Where in the paper is empty: a verifier will need to find the values.")

    authors = source.authors or source.editors
    first = authors[0].family + (" et al." if len(authors) > 1 else "")
    src = f"{first} ({source.year}), *{source.title}*" + (f", {source.journal}" if source.journal else "")
    src += f", [doi:{source.doi}](https://doi.org/{source.doi})" if source.doi else ""
    fit = reported.get("author_fit", {})
    typed = [
        ("Pre-exponential factor", _fmt(reported.get("pre_exp") or fit.get("pre_exp"), printed=True)),
        ("Activation energy", _fmt(reported.get("act_energy") or fit.get("act_energy"), printed=True)),
    ]
    for key, label in PLUS_MINUS.items():
        u = reported.get(f"{key}_uncertainty") or fit.get(f"{key}_uncertainty")
        typed.append((label, _fmt_uncertainty(u)))
    rng = reported.get("range") or reported.get("author_fit", {}).get("range")
    typed.append(("Range", _fmt(rng)))
    if csv_text:
        typed.append(("Data points", f"{len(csv_text.splitlines())} in `{stem}.csv`"))
        if reported.get("y_error"):
            typed.append(("Error bars", _fmt_error_bars(reported["y_error"])))
    summary = "\n\n".join(
        [
            f"**New record** `{record_id}`: {prop.replace('_', ' ')} of {isotope} in {material}.",
            *([_new_material_summary(added)] if added else []),
            f"**Source**: {src}" + (" (new source file, from doi.org: check the title and authors)" if fetched else ""),
            "**As typed**\n\n" + _table([r_ for r_ in typed if r_[1] != "not given" or r_[0] == "Range"]),
        ]
        + (["**Conversions**\n\n" + "\n".join(f"- {t['rationale']}" for t in transformations)] if transformations else [])
        + [
            "**Normalised by HTM**\n\n" + _table(_normalized_rows(built)),
        ]
        + (["**Warnings**\n\n" + "\n".join(f"- {w}" for w in warnings)] if warnings else [])
        + [NEXT_STEPS]
    )
    title = f"Add {record_id}" + (f" (issue #{issue})" if issue else "")
    return Contribution("new", record_id, title, summary, files, warnings)


# --- a change to a record ---------------------------------------------------------------


def _axis_label(axis):
    for label, spec in X_AXES.items():
        if (
            axis.get("quantity") == spec["quantity"]
            and float(axis.get("factor", 1.0)) == spec["factor"]
            and axis.get("scale", "linear") == "linear"
            and _same_unit(axis.get("unit"), spec["unit"])
        ):
            return label
    return None


def _same_unit(a, b):
    try:
        return a is not None and units.unit(a) == units.unit(b)
    except ValueError:
        return False


def _law_block(rep):
    """The Arrhenius law the form edits: the reported law, or the authors' fit of points"""
    if rep["form"] == "arrhenius":
        return rep
    if rep["form"] == "points" and (rep.get("author_fit") or {}).get("form", "arrhenius") == "arrhenius":
        return rep.get("author_fit")
    return None


def prefill_new(rec):
    """Field id -> text prefilling the new-record form from a record (same paper, same material)"""
    out = {
        "doi": rec["source"].get("doi"),
        "property": _label(PROPERTIES, rec["property"]),
        "law": _label(LAWS, rec.get("law")),
        "material": rec["material"],
        "isotope": rec["isotope"],
        "method": rec.get("method"),
    }
    return {k: v for k, v in out.items() if v is not None}


def prefill_change(rec):
    """Field id -> text prefilling the change-record form: the record id and, for
    reference, its current values.

    The value fields are left empty (empty keeps the current value): GitHub's
    form kept reverting edits to fields prefilled through the URL.
    """
    current = {"location": rec["source"].get("location"), "method": rec.get("method")}
    if rec.get("law"):
        current["law"] = rec["law"]
    current["reported"] = rec["reported"]

    def drop_empty(node):
        if isinstance(node, dict):
            return {k: drop_empty(v) for k, v in node.items() if v is not None}
        return node

    return {
        "record": rec["id"],
        "kind": "Change the values",
        "current": yaml.safe_dump(drop_empty(current), sort_keys=False, allow_unicode=True, width=100).strip(),
    }


def _label(options, value):
    return next((label for label, v in options.items() if v == value), None)


def _changed_quantity(r, block, key, label, changes):
    """Updates block[key] from the value and unit fields, if they differ"""
    old = block.get(key)
    value = r.number(key, label)
    unit_text = r.text(f"{key}_unit", f"Unit of the {label.lower()}")
    if value is None and unit_text is None:
        return
    if old is None and (value is None or unit_text is None):
        r.problems.append(f"**{label}**: give the value and its unit.")
        return
    new = dict(old or {})
    if value is not None:
        new["value"] = value
    if unit_text is not None and not (old and unit_text.strip() in (old["unit"], old.get("unit_as_printed"))):
        unit = r.unit(f"{key}_unit", f"Unit of the {label.lower()}")
        if unit is None:
            return
        new.pop("unit_as_printed", None)
        new.update(_quantity(new.get("value"), unit))
    if new != old:
        block[key] = new
        changes.append((label, _fmt(old), _fmt(new)))
        # the ± was printed in the same unit as the value
        u = block.get(f"{key}_uncertainty")
        if u and old and u["unit"] == old["unit"] != new["unit"]:
            before = _fmt_uncertainty(u)
            u["unit"] = new["unit"]
            changes.append((PLUS_MINUS[key], before, _fmt_uncertainty(u)))


def _fmt_uncertainty(u):
    if u is None:
        return "not given"
    size = {"relative": f"± {u['value']:g} {u.get('unit', '')}", "factor": f"within a factor {u['value']:g}"}.get(
        u.get("kind"), f"± {u['value']:g} {u['unit']}"
    )
    return f"{size} ({_label(MEANINGS, u['meaning'])})"


def _fmt_error_bars(y_error):
    if y_error is None:
        return "none"
    return f"{_label(ERROR_BARS, y_error['given_as'])}, {_label(MEANINGS, y_error['meaning'])}"


def _changed_uncertainties(r, block, changes):
    """Updates the printed uncertainties of the two parameters of a law"""
    for key, label in PLUS_MINUS.items():
        if not block.get(key):
            continue
        new, old = r.plus_minus(key, label, block[key]["unit"]), block.get(f"{key}_uncertainty")
        if new and new != old:
            block[f"{key}_uncertainty"] = new
            changes.append((label, _fmt_uncertainty(old), _fmt_uncertainty(new)))


def _gives_uncertainty(r, fields):
    """Whether the issue gives uncertainties, rather than only what those of the record are"""
    if any(fields.get(f"{key}_pm") for key in PLUS_MINUS):
        return True
    try:
        return bool(fields.get("points")) and len(parse_points(fields["points"])[0]) > 2
    except ContributionError:
        return True  # reported with the points


def _changed_meaning(r, rep, changes):
    """Changes what the uncertainties of the record are, when the issue gives no new one"""
    meaning = r.meaning()
    if meaning is _UNSET:
        return
    laws = [rep, rep.get("author_fit") or {}]
    found = [law[k] for law in laws for k in law if (k == "y_error" or k.endswith("uncertainty")) and law[k]]
    if not found:
        r.problems.append("**What the uncertainties are**: the record has none. Give the error bars or the ± as well.")
    for u in found:
        if u["meaning"] != meaning:
            changes.append(("What the uncertainties are", _label(MEANINGS, u["meaning"]), _label(MEANINGS, meaning)))
            u["meaning"] = meaning


def _existing_record(text, label, data_dir):
    """The id of a record of the data folder, from what was typed"""
    record_id = text.strip("` ")
    record_id = record_id if record_id.startswith("htm:") else "htm:" + record_id
    stem = record_id.removeprefix("htm:")
    stems = [p.stem for p in (Path(data_dir) / "records").glob("*.yaml")]
    if stem not in stems:
        close = difflib.get_close_matches(stem, stems, n=3)
        raise ContributionError(
            f"**{label}**: there is no record `{record_id}`."
            + (f" Did you mean {', '.join(f'`htm:{c}`' for c in close)}?" if close else "")
        )
    return record_id


def _deprecate(r, record_id, curation, reason, data_dir):
    """Marks a record as deprecated. Its status, flags and verifications stay"""
    if curation.get("deprecated"):
        raise ContributionError(f"`{record_id}` is already deprecated: {curation['deprecated']['reason']}")
    entry = {"reason": _oneline(reason), "date": datetime.date.today()}
    instead = r.text("replaced_by", "Record to use instead")
    if instead:
        entry["replaced_by"] = _existing_record(instead, "Record to use instead", data_dir)
        if entry["replaced_by"] == record_id:
            raise ContributionError("**Record to use instead**: a record cannot replace itself.")
        path = Path(data_dir) / "records" / f"{entry['replaced_by'].removeprefix('htm:')}.yaml"
        if (yaml.safe_load(path.read_text(encoding="utf-8")).get("curation") or {}).get("deprecated"):
            raise ContributionError(f"**Record to use instead**: `{entry['replaced_by']}` is deprecated too.")
    curation["deprecated"] = entry


def change_record(fields, data_dir=build.DATA_DIR, author=None, issue=None):
    """Builds the files of a change to a record from the fields of a change-record issue

    Returns:
        Contribution
    """
    data_dir = Path(data_dir)
    r = _Reader(fields)
    record_id = _existing_record(r.text("record", "Record", required=True) or "", "Record", data_dir)
    stem = record_id.removeprefix("htm:")
    path = data_dir / "records" / f"{stem}.yaml"
    kind = r.choice("kind", "What to do", CHANGE_KINDS, required=True)
    reason = r.text("reason", "What is wrong, and where in the paper", required=True)
    r.check()

    with open(path, encoding="utf-8") as f:
        content = yaml.safe_load(f)
    before = copy.deepcopy(content)
    curation = content.setdefault("curation", {})
    flags = curation.setdefault("flags", [])
    changes, files, values_changed = [], {}, False

    if fields.get("replaced_by") and kind != "deprecate":
        raise ContributionError(
            "**Record to use instead** is only for a record to deprecate: choose *Propose to deprecate it*"
            " under **What to do**, or empty the field."
        )
    if kind == "deprecate":
        _deprecate(r, record_id, curation, reason, data_dir)
        if not flags:
            del curation["flags"]
    elif kind == "flag":
        flags.append(f"issue #{issue}: {_oneline(reason)}")
    else:
        source = content["source"]
        location = r.text("location", "Where in the paper")
        if location is not None and location != source.get("location"):
            changes.append(("Where in the paper", source.get("location") or "not given", location))
            source["location"] = location
        method = r.choice("method", "Method", METHODS)
        if method is not _UNSET and method != content.get("method"):
            changes.append(("Method", content.get("method"), method))
            content["method"] = method
        law = r.choice("law", "Law", LAWS)
        if content["property"] in ("solubility", "permeability") and law not in (_UNSET, None, content.get("law")):
            changes.append(("Law", content.get("law"), law))
            content["law"] = law
            values_changed = True
        if not content.get("transformations"):
            # what the values are read as: without transformations, the unit of the database
            prop = content["property"]
            target = units.NORMALIZED_UNITS[(prop, content.get("law") if prop in ("solubility", "permeability") else None)]
            r.targets = {"pre_exp_unit": target, "y_unit": target, "act_energy_unit": units.ENERGY_UNIT}

        rep = content["reported"]
        n_before = len(changes)
        converted = False
        if rep["form"] != "points" and fields.get("points"):
            if rep["form"] != "arrhenius" or content.get("transformations"):
                raise ContributionError(
                    f"`{record_id}` cannot take data points from the form: it is a `{rep['form']}` record, or it"
                    " has transformations that must be told whether they apply to the points"
                    f" or to the fit. The change asked for: {_oneline(reason)}",
                    maintainer=True,
                )
            # the printed law becomes the authors' fit of the new points
            rows = r.points()
            x, y = r.axes()
            r.check()
            fit = {"form": "arrhenius", "pre_exp": rep["pre_exp"], "act_energy": rep["act_energy"]}
            for key in ("range", "pre_exp_uncertainty", "act_energy_uncertainty", "value_uncertainty"):
                if rep.get(key):
                    fit[key] = rep[key]
            rep = content["reported"] = {"form": "points", "file": f"{stem}.csv", "x": x, "y": y}
            y_error = r.y_error(rows)
            if y_error:
                rep["y_error"] = y_error
            digitised = r.text("digitised_from", "Points read from")
            if digitised:
                rep["digitised_from"] = digitised
            rep["author_fit"] = fit
            files[f"records/{stem}.csv"] = points_csv(rows)
            changes.append(("Data points", "none", f"{len(rows)} rows; the printed law becomes the authors' fit"))
            converted = True
        arrhenius_given = any(fields.get(k) for k in ("pre_exp", "act_energy", "t_min", "t_max"))
        block = _law_block(rep)
        if block is None and rep["form"] == "points" and "author_fit" not in rep and arrhenius_given:
            block = rep["author_fit"] = {"form": "arrhenius"}  # the paper also gives a fit
        if block is None and (arrhenius_given or (rep["form"] != "points" and fields.get("points"))):
            law_form = rep.get("author_fit", rep)["form"]
            raise ContributionError(
                f"`{record_id}` holds a `{law_form}` law, which the form cannot edit."
                f" The change asked for: {_oneline(reason)}",
                maintainer=True,
            )
        if block is not None:
            _changed_quantity(r, block, "pre_exp", "Pre-exponential factor", changes)
            _changed_quantity(r, block, "act_energy", "Activation energy", changes)
            _changed_uncertainties(r, block, changes)
            T_range = r.range()
            if T_range is not None and T_range != block.get("range"):
                changes.append(("Range", _fmt(block.get("range")), _fmt(T_range)))
                block["range"] = T_range
                kept = [t for t in content.get("transformations", []) if t["op"] != "assume_range"]
                if len(kept) != len(content.get("transformations", [])):
                    content["transformations"] = kept
                    changes.append(("HTM's assumed range", "used", "removed: the paper gives a range"))
        if rep["form"] == "points":
            rows = None if converted else r.points()
            if rows is not None:
                files[f"records/{rep['file']}"] = points_csv(rows)
                old_rows = (path.parent / rep["file"]).read_text(encoding="utf-8").strip().splitlines()
                changes.append(("Data points", f"{len(old_rows)} rows", f"{len(rows)} rows, replaced"))
                old_error, new_error = rep.pop("y_error", None), r.y_error(rows)
                if new_error:
                    rep["y_error"] = new_error
                if old_error or new_error:
                    changes.append(("Error bars", _fmt_error_bars(old_error), _fmt_error_bars(new_error)))
            x = r.choice("x_axis", "x column", X_AXES)
            if x is not _UNSET and x != {k: rep["x"].get(k, 1.0) for k in ("quantity", "unit", "factor")}:
                new_x = {"column": rep["x"].get("column", 0), **x}
                changes.append(("x column", _axis_label(rep["x"]) or str(rep["x"]), _label(X_AXES, x)))
                rep["x"] = new_x
            scale = r.choice("y_scale", "y column", Y_SCALES)
            if scale is not _UNSET and scale != rep["y"].get("scale", "linear"):
                changes.append(("y column", rep["y"].get("scale", "linear"), scale))
                rep["y"]["scale"] = scale
            y_unit = r.text("y_unit", "Unit of y")
            if y_unit is not None and y_unit != rep["y"]["unit"]:
                unit = r.unit("y_unit", "Unit of y")
                if unit:
                    changes.append(("Unit of y", rep["y"]["unit"], unit[0]))
                    rep["y"]["unit"] = unit[0]
            choice = r.choice("fit_choice", "If the points and the authors' fit disagree", FIT_CHOICES)
            if choice is not _UNSET and choice != rep.get("selected"):
                changes.append(("Fit used", rep.get("selected") or "HTM decides", choice or "HTM decides"))
                if choice is None:
                    rep.pop("selected", None)
                    rep.pop("selection_note", None)
                else:
                    rep["selected"] = choice
                    rep["selection_note"] = r.text("fit_note", "Why that fit", required=True)
        if fields.get("meaning") and not _gives_uncertainty(r, fields):
            _changed_meaning(r, rep, changes)
        values_changed = values_changed or len(changes) > n_before
        r.check()
        if not changes:
            raise ContributionError(
                "Nothing differs from the record. Change at least one field, or choose *Only flag it for a verifier*."
            )
        if curation.get("status") == "verified" and values_changed:
            flags.append(f"values changed through issue #{issue} after verification: verify again")
        flags.append(f"changed through issue #{issue} ({_oneline(reason)}): check against the paper")
    if curation.get("status") == "verified" and kind != "deprecate":
        # a verified record has no open flag (models.Curation): it goes back to draft
        curation["status"] = "draft"

    # contributed_by credits who made the record: not who proposes to stop using it
    who = _who(author, fields.get("orcid")) if kind != "deprecate" else None
    if who and who not in curation.setdefault("contributed_by", []):
        curation["contributed_by"].append(who)
    if content == before:
        raise ContributionError("Nothing to change in the record.")
    _validate(content)
    files[f"records/{stem}.yaml"] = _dump(content)
    try:
        db = _check_build(data_dir, files)
    except ContributionError as e:
        if kind == "deprecate":  # other records depend on this one: nothing the contributor can fix
            raise ContributionError(e.problems, maintainer=True) from e
        raise
    built = next(rec for rec in db["records"] if rec["id"] == record_id)

    what = {"flag": "Flag on", "change": "Change to", "deprecate": "Proposal to deprecate"}[kind]
    parts = [f"**{what}** `{record_id}`.", f"**Reason**: {_oneline(reason)}"]
    if kind == "deprecate":
        instead = curation["deprecated"].get("replaced_by")
        parts.append(f"**Record to use instead**: {f'`{instead}`' if instead else 'none given'}")
        parts.append(
            "Merging deprecates the record: it keeps its id, its page and its values, but leaves `htm.database`"
            " and the default view of the explorer."
        )
    if changes:
        parts.append(
            "\n".join(["| Field | Before | After |", "| --- | --- | --- |"] + [f"| {a} | {b} | {c} |" for a, b, c in changes])
        )
        parts.append("**Normalised by HTM, after the change**\n\n" + _table(_normalized_rows(built)))
    if values_changed and content["curation"].get("migrated_from"):
        parts.append(
            "This record came from the legacy database, so the equivalence test in"
            " `tests/test_records.py` will fail until a maintainer lists it in"
            " `EXPECTED_DIFFERENCES` with the reason and the size of the change."
        )
    parts.append(
        "The record report on the pull request gives the change in the normalised values."
        " A maintainer reviews and merges it."
    )
    verb = {"flag": "Flag", "change": "Change", "deprecate": "Deprecate"}[kind]
    title = f"{verb} {record_id}" + (f" (issue #{issue})" if issue else "")
    return Contribution("change", record_id, title, "\n\n".join(parts), files)


# --- from an issue, for the workflow --------------------------------------------------------


def from_issue(issue, data_dir=build.DATA_DIR, dry_run=False, fetch=sources.fetch_csl):
    """Handles one issue (as returned by the GitHub REST API)

    Returns:
        dict: the result the workflow acts on: ``ok``, and either ``title``,
            ``record_id``, ``files``, ``pr_body`` and ``comment``, or
            ``maintainer`` and ``comment`` explaining what to fix. ``body`` is
            the issue body to write back (the options of the dropdowns added
            as comments, see annotate_issue_body), or None when it has them
    """
    result = _from_issue(issue, data_dir, dry_run, fetch)
    body = (issue.get("body") or "").replace("\r\n", "\n")
    labels = {label["name"] for label in issue.get("labels", [])}
    form = change_record_form() if "change-record" in labels else new_record_form(_materials(data_dir))
    annotated = annotate_issue_body(body, form)
    result["body"] = annotated if annotated != body and len(annotated.encode("utf-8")) <= MAX_BODY else None
    return result


def _from_issue(issue, data_dir, dry_run, fetch):
    labels = {label["name"] for label in issue.get("labels", [])}
    kind = "change" if "change-record" in labels else "new"
    author = (issue.get("user") or {}).get("login")
    number = issue.get("number")
    try:
        if kind == "new":
            form = new_record_form(_materials(data_dir))
            fields = parse_issue_body(issue.get("body") or "", form)
            c = new_record(fields, data_dir, author=author, issue=number, fetch=fetch)
        else:
            fields = parse_issue_body(issue.get("body") or "", change_record_form())
            c = change_record(fields, data_dir, author=author, issue=number)
    except ContributionError as e:
        return {"ok": False, "kind": kind, "maintainer": e.maintainer, "comment": f"{MARKER}\n{e.markdown()}"}
    if not dry_run:
        c.write(data_dir)
    return {
        "ok": True,
        "kind": kind,
        "record_id": c.record_id,
        "title": c.title,
        "files": [str(Path("data") / rel).replace("\\", "/") for rel in c.files],
        "pr_body": "\n\n".join(
            [
                c.summary,
                _yaml_details(c.files),
                *([] if c.title.startswith("Deprecate ") else [VERIFY_HINT]),
                f"Closes #{number}.",
                f"Opened by the contribution bot from issue #{number}.",
            ]
        ),
        "comment": f"{MARKER}\nThanks! I turned this issue into a pull request: PR_URL\n\n{c.summary}",
    }


VERIFY_HINT = (
    "**To verify** (write access, and not the author of the issue): check the record against the paper,"
    " then comment `/verify all` followed by what you checked and how each flag was resolved."
    " The record report below lists the records and their flags."
)


def _yaml_details(files):
    shown = ("records/", "materials/")
    yamls = [(rel, text) for rel, text in files.items() if rel.startswith(shown) and rel.endswith(".yaml")]
    return "\n\n".join(
        f"<details><summary><code>data/{rel}</code></summary>\n\n```yaml\n{text}```\n\n</details>" for rel, text in yamls
    )


def main(argv=None):
    import argparse

    parser = argparse.ArgumentParser(prog="htm contribute", description="the contribution bot")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("from-issue", help="turn an issue (REST API JSON) into record files")
    p.add_argument("issue", type=Path, help="issue JSON, e.g. from `gh api repos/OWNER/REPO/issues/N`")
    p.add_argument("--result", type=Path, help="where to write the result JSON for the workflow")
    p.add_argument("--data", type=Path, default=build.DATA_DIR)
    p.add_argument("--dry-run", action="store_true", help="check only, write no record file")
    f = sub.add_parser("form", help="write the issue forms")
    f.add_argument("--out", type=Path, default=Path(".github/ISSUE_TEMPLATE"))
    f.add_argument("--data", type=Path, default=build.DATA_DIR)
    args = parser.parse_args(argv)

    if args.command == "form":
        for name, kind in FORM_FILES.items():
            with open(args.out / name, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(form_yaml(kind, args.data))
            print(f"wrote {args.out / name}")
        return
    with open(args.issue, encoding="utf-8") as fh:
        issue = json.load(fh)
    result = from_issue(issue, args.data, dry_run=args.dry_run)
    if args.result:
        with open(args.result, "w", encoding="utf-8") as fh:
            json.dump(result, fh, indent=1, ensure_ascii=False)
    print(result["comment"].removeprefix(MARKER).strip())
    if result["ok"] and not args.dry_run:
        print("\nfiles:", *result["files"], sep="\n  ")
