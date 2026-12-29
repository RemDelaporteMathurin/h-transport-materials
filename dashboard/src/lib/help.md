<!--
The text of the help page. "# " starts a group and "## " a question, which
ends with its address on the page: {#mean} gives /help/#mean. Keep these
addresses: the explorer and other pages link to them.

Links: site:... is a file of the website (documentation, data). A test checks
that the documentation pages exist.
-->

# Reading the data

## What is a record? {#record}

A record is one property (a diffusivity, a solubility, a permeability, a recombination or a dissociation coefficient) of one hydrogen isotope in one material, from one source. It keeps the values as the paper prints them, the steps HTM applied, and the values that result, in the same units for every record.

Each record has a permanent identifier, such as `htm:W-D-H-frauenfelder1969`, and a page of its own. See [The record database](site:docs/user/records.html).

## Have the records been checked against their paper? {#checked}

A maintainer reviews each new record before it enters the database. Most of the current records come from an earlier version of HTM, however: they were converted automatically and have not yet been compared again with their paper.

What remains to be checked is listed under "Open questions" in each record. Before relying on a value, compare it with the paper: each record gives its reference.

## What is a deprecated record? {#deprecated}

A record that should not be used any more: its values are wrong, it is not the property it claims to be, it repeats another record, or a better one replaces it. The record says why, and which record to use instead when there is one.

It is not deleted, because its identifier may be cited: its page and its files stay at the same address. The explorer leaves it out unless you tick "Show deprecated", which appears beside the filters when the choices made include such records. The search lists it after the others, and the statistics do not count it.

To propose one, choose "Propose a change" on the record, then "Propose to deprecate it" in the form.

## Why do two papers disagree? {#disagree}

Measured values of the same property often differ by one or more orders of magnitude. Common reasons are the purity and microstructure of the sample, the state of its surface, hydrogen trapped at defects (mostly at low temperature), the method, and the temperature range.

HTM reports what each paper gives and does not choose between them. The record gives the method and the sample when they have been entered, which is still rare: the paper says more.

## What does "HTM's choice" mean? {#choices}

Some values need more than a unit conversion to be compared: a density to convert a concentration, a temperature range when the paper gives none, or a fit when it only gives data points. When the paper does not give what is needed, HTM chooses, and the record says what was chosen and why.

Steps marked "from the paper" use what the paper itself gives.

## Sieverts or Henry? {#laws}

The two laws describe how the amount of dissolved hydrogen depends on the pressure. In metals, hydrogen molecules split into atoms and the solubility follows Sieverts' law, with the square root of the pressure. In many molten salts, hydrogen stays molecular and follows Henry's law, in proportion to the pressure.

The units differ (Pa⁻⁰·⁵ or Pa⁻¹), so the values cannot be plotted together. Permeabilities are split in the same way.

## Where does the curve come from when the paper gives data points? {#fits}

HTM fits an Arrhenius law to the points. If the paper also gives its own fit, the record keeps both and the plot shows the paper's, unless the two differ by more than 10% over the measured range. A curator then chooses one and writes why in the record.

The points are drawn as circles, and the curve covers the temperature range of the source. See [Data points and fits](site:docs/user/records.html#data-points-and-fits).

## What do the error bars and the shaded bands mean? {#uncertainty}

- **Bars on the data points** come from the paper. Papers use them for different things (standard deviation, lowest and highest values, accuracy of the instruments) and often do not say which. The record gives what the paper says, so compare the bars of two papers with care.
- **The band around a curve** shows for one record at a time, the one that is open or pointed at. When HTM fitted the points, it is the 95% confidence band of the fit: where the line could be, given the scatter of the points. HTM gives it from four points at three temperatures. When the paper gives an uncertainty on its whole law, the band shows that instead.
- **Uncertainties on the pre-exponential factor and the energy** are written in the record and not drawn. The two depend on each other and papers do not say how much, so a band made from them would be far too wide.

A narrow band does not make a value reliable. It leaves out what all the points of an experiment share: the sample, its surface, the method. Papers often disagree by much more than their own error bars, which "Spread" shows.

See [Uncertainties](site:docs/user/records.html#uncertainties).

# Using the explorer

## How do I find a record? {#search}

Type in "Search the records", at the top of every page (the `/` key goes there). The search covers the whole database, whatever the filters: materials and their other names, authors, titles, journals, DOIs, identifiers, notes, open questions and the reasons HTM gives for its choices.

A record is listed when it holds every word, in any order. Capitals and accents do not matter, and the beginning of a word is enough: `perm` finds "permeation". Words of one or two letters, such as the symbol `W`, have to be complete. When the word is in the details of the record, the passage is shown.

Choosing a result opens the record in the explorer, among the others of its material. With the keyboard, the up and down arrows move through the results, Enter opens the one highlighted, and Escape closes the list.

## How do I share what I see? {#share}

Copy the address of the page: it holds the property, the materials, the other filters and the record that is open. Opening it gives the same view.

After a new release, the same address shows the new values.

## What is the difference between a release and main? {#main}

The database is released in versions named by year, such as 2026.2. The explorer shows the latest one. Records added or corrected since then are on the `main` branch of the repository and wait for the next release; "Show main" displays them, and marks those that differ.

`main` changes with each correction, so cite a release.

## What does the mean show? {#mean}

It is the geometric mean of the pre-exponential factors and the arithmetic mean of the energies of the records shown, as computed by the Python package. Every record has the same weight, whatever its method, its age or its temperature range.

The mean law is drawn from the lowest to the highest temperature of all the records, so it can run far from the curves where few of them have data. It is a summary of the selection and not a recommended value.

## What does the spread show? {#spread}

How much the records shown disagree. It is computed at each temperature T, from the lowest to the highest of their ranges:

1. Take the records whose temperature range contains T, and the value of each at T, from the law the record uses (the paper's, or HTM's fit of its points). No record is extrapolated, and a single value counts only at its own temperature.
2. With fewer than three records, there is no spread at T.
3. Take the natural logarithm of each value, then the mean *m* of these logarithms and their standard deviation *s* (sample standard deviation, divided by n − 1).
4. The geometric mean is e<sup>*m*</sup> and the factor is e<sup>*s*</sup>. The band goes from the geometric mean divided by the factor to the geometric mean multiplied by it.

Logarithms are used because the values often differ by orders of magnitude. A factor of 3 means a band from a third of the geometric mean to three times it.

For example, three records give 1 × 10⁻⁹, 4 × 10⁻⁹ and 1.6 × 10⁻⁸ m² s⁻¹ at 600 K. Their geometric mean is 4 × 10⁻⁹ m² s⁻¹ and the factor is 4: the band goes from 1 × 10⁻⁹ to 1.6 × 10⁻⁸ m² s⁻¹.

Every record counts once, whatever its method, its number of points or its uncertainty. The band jumps where the range of a record starts or ends, since the records counted change there. Pointing at the band gives the temperature, the number of records, the two ends and the factor. The Python package computes the same with [`PropertiesGroup.spread`](site:docs/user/groups.html#spread-of-a-group).

The mean law extrapolates every record and the spread extrapolates none, so the mean can run outside the spread. Records of different isotopes and methods count alike: use the filters to compare like with like.

## Can I compare my own data with the records? {#own}

Yes: "Add your data", under the plot, draws your points over the records. Paste a table or choose a file (CSV, TSV or text) of two columns, the temperature and the value; when there are more columns, choose which ones. Lines starting with `#` and a header are left out, and the dialog says how many lines it could not read. The separator can be a comma, a semicolon, a tab or spaces, and a decimal comma is read when the separator is not a comma.

Say the unit of each column: the temperature in K, °C or 1000/T, the value in the unit of the plot or another one offered (cm² s⁻¹, mol m⁻³ Pa⁻⁰·⁵, ...). The factors between units are those of the Python package. Points with a zero or negative value cannot be drawn on the logarithmic axis and are left out.

Each dataset has its own marker, in the colour of the text, and belongs to the property it was added for. Your data stays in this tab of the browser until it is closed: nothing is sent, and the address of the view does not hold it. "Download image" includes it.

"Sample data", above the table, fills it with a few invented points, to try the dialog: random values around the mean law of the records shown (as "Mean" draws it), at random temperatures in the middle 60% of their range (measured in 1/T, as on the plot), new at each click. Its first line says they are invented.

Tick "Arrhenius fit" to draw a fit of each dataset over the temperatures of its points; the label of the dataset gives the pre-exponential factor and the activation energy. It is the fit HTM makes of the points of a record: a least-squares straight line of ln(value) against 1/T, with every point weighted the same. A dataset with a single temperature has no fit.

## What do the statistics count? {#statistics}

The Statistics page counts the records of the latest release, or of `main` when it is chosen. A record is one property of one material for one isotope from one paper, so a paper often gives several records. The charts of properties, kinds of material and isotopes count records; those of publication years and journals count papers, each once.

The journal comes from the description of the paper's source. Reports, theses, and books and chapters are counted by kind, and the journals beyond the twelve with most papers are counted together.

The filters work as in the explorer and apply to every chart but the size of each version. To compare materials, choose them and split the papers by material: a paper that covers two of them counts once in each. The address keeps these choices, so a view can be shared.

The table of records per material and property shows where the database has data and where it has none: each row is a material of the kind chosen in its menu (or of all kinds), each column a property, or a property and an isotope with "Per property and isotope". A number opens those records in the explorer; an empty cell means that no record of that material and property is in the database yet. If you know a paper that would fill one, "Contribute a record" adds it. The table follows the filters, except the property.

## How do I download the data? {#download}

- The whole database: [htm-data.json](site:htm-data.json), the latest release.
- One record: "Download as JSON" on its page.
- The records the explorer shows: "Download these records", above the table. The JSON file has the format of the whole database, with only these records, their sources and materials, and the address of the view; the Python package reads it with `htm.load(path)` (with `include_deprecated=True` to keep the deprecated records). The CSV file has one row per record, with its law in SI units, for a spreadsheet; the data points of the records are only in the JSON file.
- The plot: "Download image", above it, saves it as a PNG file, as it is shown (zoom included).
- In Python: each record gives the lines that load it, under "In Python": with the package (`pip install h-transport-materials`), with the standard library alone, or as the parameters of [FESTIM 2](https://festim.readthedocs.io). The tab chosen stays for the next record.

The addresses of all the releases are in [Downloading the database](site:docs/user/data_access.html).

# Taking part

## How do I report an error? {#error}

Open the record and choose "Propose a change". The form is already filled in with the record: correct what is wrong and say where the right value is in the paper. To report a doubt without giving a value, choose "Only flag it for a verifier" in the form. If the record should not be used at all, choose "Propose to deprecate it".

A GitHub account is needed. See [Contributing to HTM](site:docs/dev/contributing.html).

## How do I add a paper? {#add}

Choose "Contribute a record" at the top of the page: a wizard asks, step by step, for the paper's DOI, what it measures and its values, as the paper prints them (HTM does the conversions). It shows the paper's title, found at Crossref, the records HTM already has from it, and a preview of your values over the records HTM has of the same property and material: a value a factor of 1000 away from the others usually means a unit to check.

If the material is not in the list, choose "Not in this list" and describe it: its name, its kind, and its chemical formula or composition. It is added to HTM together with your record. For other values of the same paper, "Another record from this paper" on the last step keeps the paper and the material.

Some units need more than a conversion factor, and the wizard then asks for it: the temperature and pressure of a volume of gas, as in cm³(STP), since papers do not all mean the same by STP or NTP; the density of the material for a value per gram; its density and molar mass for an atomic fraction, as in at.%, appm or H/M. HTM's own density and composition are used when it has them and you leave the field empty.

If the paper only shows the points in a figure, choose "Data points", then "Read them from a figure". Paste a screenshot of the figure, click two places on each axis and give their values, then click the points and, if there are any, the ends of their error bars. The figure stays in your browser. For a figure with many points, a dedicated tool such as [WebPlotDigitizer](https://automeris.io/WebPlotDigitizer) is faster.

At the end, the wizard opens the new-record form on GitHub with everything filled in; submitting it needs a GitHub account. An automated program turns the form into a proposed record, with a plot against the existing ones, and a maintainer reviews it. "Add a missing paper" in the explorer, "Add a record from this paper" on a record, and an empty cell of the table of records per material and property on the Statistics page open the wizard with what they already know.

The record appears on the website at the next release of the database.

## How do I cite HTM? {#cite}

Cite the [DOI of the project](https://doi.org/10.5281/zenodo.7888448) with the version of the database, which is at the bottom of each page. Please also cite the paper each value comes from.

The records are published under the [Creative Commons Attribution 4.0](https://creativecommons.org/licenses/by/4.0/) licence.
