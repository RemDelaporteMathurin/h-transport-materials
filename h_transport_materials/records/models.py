"""Pydantic models for HTM data records, materials and sources.

A record stores a property exactly as published (``reported``) plus the
ordered list of ``transformations`` HTM applies to it. Normalised SI values
are never stored in the YAML: they are computed by the build.
"""

import datetime
import re
from typing import Annotated, Literal, Union

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

# Version of the record format, stamped in the compiled JSON. Semantic
# versioning, read from the side of someone whose code reads that JSON or
# whose record files validated before:
#   major: their code or files can break (a field removed, renamed or given
#          another meaning or unit; a value no longer accepted)
#   minor: additions they can ignore (a new optional field, a new status,
#          method or transformation)
#   patch: nothing structural (descriptions, clearer errors, a check that
#          only rejects files that were already wrong)
# Before 1.0.0 a breaking change bumps the minor number instead.
# Adding or correcting records never changes it: that is the database version.
# 0.2.0: a record must have a curation block
# 0.3.0: a record is a draft or verified; a problem is an open flag of the record
# 0.4.0: uncertainties say what they mean (`meaning` is required, and `std` and
#        `range` are no longer a `kind`); error bars on data points
SCHEMA_VERSION = "0.4.0"

PropertyName = Literal[
    "diffusivity",
    "solubility",
    "permeability",
    "recombination_coeff",
    "dissociation_coeff",
]

PROPERTY_CODES = {
    "diffusivity": "D",
    "solubility": "S",
    "permeability": "P",
    "recombination_coeff": "Kr",
    "dissociation_coeff": "Kd",
}

Isotope = Literal["H", "D", "T"]

Method = Literal[
    "gas-absorption",
    "gas-permeation",
    "time-lag",
    "isovolumetric-desorption",
    "tds",
    "ion-implantation",
    "electrochemical",
    "isotope-extrapolation",
    "dft",
    "md",
    "review",
    "unknown",
]

TransformationOp = Literal[
    "gas_volume_to_amount",
    "sieverts_constant_to_solubility",
    "mole_fraction_to_concentration",
    "mass_to_volume_basis",
    "concentration_ratio_to_solubility",
    "concentration_to_solubility",
    "reciprocal",
    "isotope_scaling",
    "assume_range",
]

ID_PATTERN = re.compile(
    r"^htm:(?P<material>[A-Za-z0-9]+)-(?P<property>D|S|P|Kr|Kd)-(?P<isotope>H|D|T)"
    r"-(?P<source>[a-z]+[0-9]{4}[a-z]?)(?P<suffix>-[a-z])?$"
)
SOURCE_KEY_PATTERN = r"^[a-z]+[0-9]{4}[a-z]?$"


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Quantity(_Strict):
    """A value with a unit string parseable by pint (with HTM's extra units)."""

    value: float
    unit: str
    unit_as_printed: str | None = Field(
        None, description="Unit exactly as typeset in the paper, when it differs"
    )


Meaning = Literal["std", "std_error", "ci95", "min_max", "instrument", "not_stated"]
_MEANING = Field(
    description="what the paper says the uncertainty is: a standard deviation, a standard error,"
    " a 95% confidence interval, the lowest and highest values, the accuracy of the instruments,"
    " or not_stated. HTM never converts one into another"
)


class Uncertainty(_Strict):
    """An uncertainty as printed, e.g. the 0.2 of "2.7 +/- 0.2"

    - ``absolute``: value +/- this, in ``unit``
    - ``relative``: a fraction of the value, or a percentage with unit ``percent``
    - ``factor``: the value is known within this factor (from value / f to value x f)
    """

    value: float = Field(gt=0)
    unit: str = "dimensionless"
    kind: Literal["absolute", "relative", "factor"] = "absolute"
    meaning: Meaning = _MEANING
    note: str | None = None

    @model_validator(mode="after")
    def size(self):
        if self.kind == "factor" and (self.value < 1 or self.unit != "dimensionless"):
            raise ValueError("an uncertainty factor is a number of at least 1, without unit")
        if self.kind == "relative" and self.unit not in ("dimensionless", "percent"):
            raise ValueError("a relative uncertainty is in percent or dimensionless")
        return self


class Range(_Strict):
    value: tuple[float, float]
    unit: str = "K"

    @field_validator("value")
    @classmethod
    def increasing(cls, v):
        if not v[0] < v[1]:
            raise ValueError(f"range must be strictly increasing, got {v}")
        return v


class _LawUncertainty(_Strict):
    value_uncertainty: Uncertainty | None = Field(
        None, description="on the value given by the law, at any temperature, e.g. 'within 20%'"
    )

    @model_validator(mode="after")
    def not_absolute(self):
        if self.value_uncertainty is not None and self.value_uncertainty.kind == "absolute":
            raise ValueError("value_uncertainty must be relative or factor: the value of a law varies")
        return self


class ArrheniusFit(_LawUncertainty):
    """value = pre_exp * exp(-act_energy / (k_B T))"""

    form: Literal["arrhenius"]
    pre_exp: Quantity
    act_energy: Quantity
    range: Range | None = None
    location: str | None = None
    pre_exp_uncertainty: Uncertainty | None = None
    act_energy_uncertainty: Uncertainty | None = None


class LogLinear(_LawUncertainty):
    """A law printed in log form, as many papers do:

    log_base(value / y_unit) = intercept + slope / T
    or  log_base(value / y_unit) = intercept - act_energy / (R T ln(base))

    Give exactly one of ``slope`` (a temperature) or ``act_energy`` (the
    activation energy as printed, e.g. in kJ/mol).
    """

    form: Literal["log_linear"]
    base: Literal["e", "10"] = "e"
    intercept: float
    slope: Quantity | None = Field(None, description="in K")
    act_energy: Quantity | None = None
    y_unit: str
    range: Range | None = None
    location: str | None = None
    intercept_uncertainty: Uncertainty | None = None
    slope_uncertainty: Uncertainty | None = None
    act_energy_uncertainty: Uncertainty | None = None

    @model_validator(mode="after")
    def slope_or_energy(self):
        if (self.slope is None) == (self.act_energy is None):
            raise ValueError("log_linear needs exactly one of slope or act_energy")
        for name in ("slope", "act_energy"):
            if getattr(self, name) is None and getattr(self, f"{name}_uncertainty") is not None:
                raise ValueError(f"{name}_uncertainty given without {name}")
        return self


AuthorFit = Annotated[Union[ArrheniusFit, LogLinear], Field(discriminator="form")]


class Axis(_Strict):
    """Describes one column of a digitised CSV as plotted in the paper."""

    column: int
    quantity: Literal["temperature", "inverse_temperature", "value"]
    unit: str
    scale: Literal["linear", "ln", "log10"] = "linear"
    factor: float = Field(1.0, description="e.g. 1000 for a 1000/T axis")


class PointErrors(_Strict):
    """Error bars of the data points, in other columns of the same CSV

    - ``positions``: where the bar ends, as read on a figure. Two columns
      (bottom, top), read like the y column: in log10 if y is in log10.
    - ``plus_minus``: the length on each side, as printed in a table. One
      column, or two (minus, plus), in the unit of the value even if the y
      column holds logarithms, and divided by the same factor.

    An empty cell means no bar on that side of the point.
    """

    columns: list[int] = Field(min_length=1, max_length=2)
    given_as: Literal["positions", "plus_minus"]
    meaning: Meaning = _MEANING
    note: str | None = None

    @model_validator(mode="after")
    def two_positions(self):
        if self.given_as == "positions" and len(self.columns) != 2:
            raise ValueError("positions need two columns: the bottom and the top of the bars")
        return self


class ArrheniusReported(_LawUncertainty):
    form: Literal["arrhenius"]
    pre_exp: Quantity
    act_energy: Quantity
    range: Range | None = Field(
        None, description="Only if given in the paper. Use assume_range otherwise"
    )
    pre_exp_uncertainty: Uncertainty | None = None
    act_energy_uncertainty: Uncertainty | None = None


class ConstantReported(_Strict):
    """A single value at a single temperature."""

    form: Literal["constant"]
    value: Quantity
    temperature: Quantity
    uncertainty: Uncertainty | None = None


class PointsReported(_Strict):
    """Data points (usually digitised) plus the authors' own fit if they gave one.

    The build always fits the points (HTM refit) and, when there is an
    author fit, measures how far the two laws are apart over the measured
    range. The author fit is used unless ``selected`` says otherwise. If the
    two disagree beyond the tolerance, the build fails until a curator
    records a choice in ``selected`` and explains it in ``selection_note``:
    nothing tells us whether the points or the fit are wrong.
    """

    form: Literal["points"]
    file: str = Field(description="CSV next to the record, no header")
    x: Axis
    y: Axis
    y_error: PointErrors | None = None
    digitised_from: str | None = Field(None, description="e.g. 'Fig. 5'")
    wpd_project: str | None = None
    author_fit: AuthorFit | None = None
    selected: Literal["author_fit", "htm_refit"] | None = Field(
        None, description="default: author_fit if there is one, else htm_refit"
    )
    selection_note: str | None = Field(
        None, description="why, when selected is set explicitly"
    )

    @model_validator(mode="after")
    def selection(self):
        if self.selected is not None and not self.selection_note:
            raise ValueError("an explicit selected fit needs a selection_note")
        if self.selected == "author_fit" and self.author_fit is None:
            raise ValueError("selected is author_fit but there is no author_fit")
        return self


class DerivedFactor(_Strict):
    record: str = Field(description="id of an input record")
    power: float = 1.0


class DerivedReported(_Strict):
    """A law computed from other records, e.g. S = permeability / diffusivity.

    value = product of the input laws raised to their powers: the
    pre-exponential factors multiply and the activation energies add, each
    with its power. Nothing here is a published value, so the record says
    who derived it (``origin``) and why.
    """

    form: Literal["derived"]
    factors: list[DerivedFactor] = Field(min_length=2)
    range: Range | None = Field(None, description="default: overlap of the input ranges")
    range_from: str | None = Field(None, description="id of an input whose range is used")
    origin: Literal["paper", "htm"]
    rationale: str

    @model_validator(mode="after")
    def one_range(self):
        if self.range is not None and self.range_from is not None:
            raise ValueError("give range or range_from, not both")
        return self


Reported = Annotated[
    Union[ArrheniusReported, LogLinear, ConstantReported, PointsReported, DerivedReported],
    Field(discriminator="form"),
]


class Transformation(_Strict):
    op: TransformationOp
    params: dict[str, Union[str, float, int, list, dict]] = {}
    origin: Literal["paper", "htm"] = Field(
        description="'paper' if the paper states it, 'htm' if it is HTM's own choice"
    )
    rationale: str
    applies_to: list[Literal["reported", "points", "author_fit"]] | None = Field(
        None, description="which values a value transformation acts on (default: all)"
    )


class SourceRef(_Strict):
    """Cites a source by DOI (preferred) or, for sources without a DOI, by key"""

    doi: str | None = None
    key: str | None = Field(None, pattern=SOURCE_KEY_PATTERN)
    location: str | None = Field(None, description="e.g. 'Table 2', 'Eq. 5'")
    via: str | None = Field(None, description="DOI or key of a review, if not read in the original")

    @model_validator(mode="after")
    def doi_or_key(self):
        if (self.doi is None) == (self.key is None):
            raise ValueError("source needs exactly one of doi or key")
        return self


def _check_composition(composition):
    if composition is not None and abs(sum(composition.values()) - 100) > 1e-6:
        raise ValueError(f"composition must sum to 100 at.%, got {composition}")
    return composition


class Sample(_Strict):
    composition: dict[str, float] | None = Field(None, description="atomic %")
    formula_units: dict[str, float] | None = Field(
        None, description="mol % of formula units, e.g. {LiF: 66, BeF2: 34}"
    )
    form: str | None = None
    purity: str | None = None
    surface: str | None = None

    _composition = field_validator("composition", "formula_units")(_check_composition)


class Verification(_Strict):
    """One check of a record against its source, by someone who did not contribute it"""

    by: str = Field(description="https://orcid.org/... or github:<login>")
    date: datetime.date
    pr: int | None = Field(None, description="the pull request it was verified in")
    commit: str | None = Field(None, description="the commit the verifier looked at")
    note: str | None = Field(None, description="what was checked, and how the flags were resolved")
    resolved_flags: list[str] = Field([], description="the flags open when it was verified")


class Curation(_Strict):
    status: Literal["draft", "verified"] = "draft"
    contributed_by: list[str] = []
    verifications: list[Verification] = Field(
        [], description="oldest first; `htm curate verify` or `/verify` on a pull request adds one"
    )
    flags: list[str] = Field(
        [], description="open questions a verifier must resolve against the PDF"
    )
    errata: list[str] = []
    migrated_from: str | None = Field(
        None, description="file:line of the property_database entry it was migrated from"
    )

    @model_validator(mode="after")
    def _verified_means_checked(self):
        if self.status == "verified":
            if not self.verifications:
                raise ValueError("a verified record needs at least one entry in curation.verifications")
            if self.flags:
                raise ValueError("a verified record cannot have open flags: resolve them or set status to draft")
        return self


class Record(_Strict):
    id: str
    property: PropertyName
    law: Literal["sieverts", "henry"] | None = None
    material: str
    isotope: Isotope
    method: Method
    sample: Sample = Sample()
    source: SourceRef
    reported: Reported
    transformations: list[Transformation] = []
    note: str | None = None
    curation: Curation = Field(description="required, even if only `status: draft`")

    @field_validator("id")
    @classmethod
    def id_format(cls, v):
        if not ID_PATTERN.match(v):
            raise ValueError(
                f"id {v!r} must look like htm:<MAT>-<D|S|P|Kr|Kd>-<H|D|T>-<author><year>[-a]"
            )
        return v

    @model_validator(mode="after")
    def consistent(self):
        m = ID_PATTERN.match(self.id)
        if m["property"] != PROPERTY_CODES[self.property]:
            raise ValueError(f"id {self.id} does not match property {self.property}")
        if m["isotope"] != self.isotope:
            raise ValueError(f"id {self.id} does not match isotope {self.isotope}")
        if self.source.key is not None and m["source"] != self.source.key:
            raise ValueError(f"id {self.id} does not match source {self.source.key}")
        if self.property in ("solubility", "permeability") and self.law is None:
            raise ValueError(f"{self.property} records need a law (sieverts or henry)")
        ops = [t.op for t in self.transformations]
        if "assume_range" in ops and getattr(self.reported, "range", None) is not None:
            raise ValueError("assume_range is not allowed when the paper gives a range")
        if self.reported.form == "derived" and self.transformations:
            raise ValueError("a derived record cannot have transformations")
        return self


class Density(_Strict):
    """Mass density, constant or linear in temperature (rho = a + b T)"""

    form: Literal["constant", "linear"]
    value: float | None = None
    a: float | None = None
    b: float | None = None
    unit: str = "kg/m^3"
    T_unit: str = "K"
    range: Range | None = None
    source: SourceRef | None = None
    url: str | None = Field(None, description="for values taken from a web page")
    note: str | None = None
    flags: list[str] = []

    @model_validator(mode="after")
    def coefficients(self):
        if self.form == "constant" and self.value is None:
            raise ValueError("a constant density needs value")
        if self.form == "linear" and (self.a is None or self.b is None):
            raise ValueError("a linear density needs a and b")
        if self.source is None and self.url is None and not self.flags:
            raise ValueError("a density needs a source, a url, or a flag saying one is missing")
        return self


class Material(_Strict):
    id: str
    code: str = Field(description="short code used in record ids, e.g. W")
    name: str
    families: list[str] = []
    symbol: str | None = None
    composition: dict[str, float] | None = Field(None, description="atomic %")
    formula_units: dict[str, float] | None = Field(
        None, description="mol % of formula units, for compounds and salts"
    )
    density: Density | None = None
    aliases: list[str] = []
    htm_legacy: str | None = Field(
        None, description="name of the htm material object used by the current API"
    )
    note: str | None = None

    _composition = field_validator("composition", "formula_units")(_check_composition)


class ElementTable(_Strict):
    """Atomic weights used to compute molar masses from compositions"""

    unit: str = "g/mol"
    source: str
    atomic_weights: dict[str, float]


class Person(_Strict):
    family: str
    given: str | None = None
    orcid: str | None = None


class Source(_Strict):
    """Generated from a DOI or a BibTeX entry by records.sources, then reviewed"""

    key: str = Field(pattern=SOURCE_KEY_PATTERN)
    type: Literal["article", "report", "thesis", "book", "chapter", "conference", "other"]
    title: str
    authors: list[Person] = []
    editors: list[Person] = Field([], description="for edited books, when there are no authors")
    year: int
    journal: str | None = None
    volume: str | None = None
    issue: str | None = None
    pages: str | None = None
    doi: str | None = None
    url: str | None = None
    open_access_url: str | None = None
    note: str | None = Field(None, description="e.g. original not found, cited by another source")

    @model_validator(mode="after")
    def has_people(self):
        if not self.authors and not self.editors:
            raise ValueError("a source needs authors or editors")
        return self
