.. _dashboard:

The database explorer
=====================

The `database explorer <https://iaea-nds.github.io/h-transport-materials/>`_
is a website to browse, plot and download the records.

The *Help* page of the website answers the most frequent questions.

Choosing what to look at
------------------------

The filters are above the plot:

Property
    Diffusivity, solubility, permeability, recombination or dissociation
    coefficient. Solubilities and permeabilities are split by law (Sieverts
    or Henry), since the two have different units.

Isotope
    H, D and T. Several can be on at once.

Materials
    One menu per family. The number next to each material is the number of
    records that match the other filters. With no material ticked, all are
    shown.

Publication year
    The first and the last year, both included. Either can be left empty.

Show deprecated
    Adds the records that should not be used any more (see :doc:`records`). It
    appears when the other choices include such records.

The plot shows each record over the temperature range of its source, with the
experimental points where the record has some. The horizontal axis can be the
temperature or 1000/T. The line style gives the isotope, and *Colour by*
chooses what the colours mean: the material, the isotope, the first author, the
publication year or the method.

*Mean* adds the mean law of the records shown, computed as in the Python
package. It is a summary of the selection and not a recommended value.

*Spread* shades one geometric standard deviation around the geometric mean of
the records that cover each temperature, where there are at least three.

The points carry the error bars of the paper, where the record has them. The
record that is open or pointed at also shows its uncertainty band, if it has
one. See :doc:`records` for what they mean.

The table under the plot lists the same records.

Pointing at a curve or a point gives its source and value; clicking it opens the
record. Dragging a box on the plot zooms into it, and a double click (or *Show
everything*) goes back. *Download image* saves the plot as a PNG file. When the
selection changes, the records that stay move with the axes and the others fade
in or out; the plot does not move when the system asks for reduced motion.

Searching
---------

*Search the records*, at the top of every page, looks in the whole database,
whatever the filters: materials and their other names, authors, titles,
journals, DOIs, identifiers, notes, open questions and the reasons given for
HTM's choices. A record is listed when it holds every word. Choosing a result
opens the record in the explorer.

The search is made in the database shown: the latest release, or ``main`` after
*Show main*.

Your own data
-------------

*Add your data*, under the plot, draws a reader's points over the records: a
table of temperatures and values, pasted or read from a file (CSV, TSV, text).
The dialog asks for the unit of each column (K, °C or 1000/T; the unit of the
plot or another one, converted with the factors of the Python package) and
says how many lines it left out. The data stays in the browser tab: it is not
sent, nor written in the address of the view.

*Sample data* fills the table with invented points, for a demonstration:
random values around the mean law of the records shown, at random
temperatures in the middle 60% of their range (in 1/T). *Arrhenius fit* draws a fit of each dataset and
gives its pre-exponential factor and activation energy: the same fit as HTM's
fit of a record's points, a least-squares line of ln(value) against 1/T with
equal weights.

Downloading the records shown
-----------------------------

*Download these records*, above the table, saves the records the explorer
shows, with every filter applied:

* as JSON: the format of the whole database (``htm-data.json``) with only these
  records, their sources and their materials, and a ``selection`` entry giving
  the address of the view and the database version. ``htm.load(path)`` reads
  it;
* as CSV: one row per record (identifier, material, isotope, source, DOI, the
  law in SI units, its temperature range, the form the paper gives and the
  address of the record page). Lines starting with ``#`` say where the records
  come from. The data points are only in the JSON file.

One record
----------

Click a curve or a row of the table to open a record. The panel shows what the
paper prints next to the normalised values, the steps HTM applied, HTM's own
choices and the open questions. From there:

* the DOI leads to the paper;
* *Record page* opens the permanent page of the record, which can be cited or
  linked, and offers the record as a JSON file;
* *In Python* gives the lines that load the record, in three tabs: with the
  package (``htm.get``), with the standard library alone (reading the JSON of
  the website), and as the parameters of FESTIM 2. For recombination and
  dissociation coefficients, check in the source whether the coefficient gives
  the flux of atoms or of molecules: FESTIM counts the flux of atoms as twice
  the reaction rate. A permeability is not a parameter of FESTIM, which takes a
  diffusivity and a solubility;
* *Propose a change* opens a form to correct the record (see
  :ref:`contributing`).

Released database and main branch
---------------------------------

The explorer shows the latest database release, and says which one at
the top of the page. Records added or corrected since that release are on the
``main`` branch of the repository and wait for the next release. The explorer
marks the records that differ, and *Show main* switches the whole page to the
state of ``main``.

The state of ``main`` changes with every correction. Citations should refer to
a release.

Links that reproduce a view
---------------------------

The address of the page follows the choices made, so it can be copied at any
time to share a view. For example, the diffusivity of deuterium and tritium in
tungsten and 316L steel::

    https://iaea-nds.github.io/h-transport-materials/?property=diffusivity&material=tungsten,316l_steel&isotope=D,T

The parameters can be combined in any order. One that is absent keeps its
default value.

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Parameter
     - Values
   * - ``property``
     - ``diffusivity`` (default), ``solubility``, ``permeability``,
       ``recombination_coeff`` or ``dissociation_coeff``
   * - ``law``
     - ``sieverts`` (default) or ``henry``, for solubilities and
       permeabilities
   * - ``material``
     - Identifiers of materials, separated by commas. All by default
   * - ``isotope``
     - ``H``, ``D``, ``T``, separated by commas. All by default
   * - ``year``
     - Publication year: ``1969``, ``1960-2000``, ``1990-`` (from 1990) or
       ``-1990`` (up to 1990)
   * - ``colour``
     - ``material`` (default), ``isotope``, ``author``, ``year`` or ``method``
   * - ``x``
     - ``T`` for the temperature on the horizontal axis. 1000/T by default
   * - ``points``
     - ``no`` hides the data points
   * - ``mean``
     - ``yes`` shows the mean
   * - ``spread``
     - ``yes`` shows the spread
   * - ``deprecated``
     - ``yes`` shows the deprecated records too
   * - ``db``
     - ``main`` shows the state of the ``main`` branch

Ending the address with ``#`` and the identifier of a record opens that record,
for example ``#htm:W-D-H-frauenfelder1969``.

An address without any parameter shows the choices of the last visit, which the
browser keeps.

The page of one record is at ``records/`` followed by its identifier without
``htm:``, for example ``records/W-D-H-frauenfelder1969/``.

Statistics
----------

The *Statistics* page counts what the database holds: records, materials,
papers and records with data points; records per property, per kind of
material and per isotope; papers per publication year (or decade) and per
journal; the records of each material and property, as a table; and the size
of the database at each release.

It has the same filters as the explorer, except that the property can be left
open, and they apply to every chart but the size per release. *Split the
papers by* draws one series per material, isotope or property in the charts of
years and journals: choose two materials and split by material to compare
them. A paper that covers several of them counts once in each.

The charts of years and journals count papers, each once; the others count
records. Reports, theses, and books and chapters are counted by kind rather
than by title.

*Records per material and property* is a table with one row per material of
the kind chosen in its menu (or of every kind), and one column per property, or per property and isotope. A
cell gives the number of records, shaded by steps (1, 2 to 3, 4 to 7, 8 to 15,
16 or more), and opens them in the explorer; an empty cell is a material and
property the database has no record of. The filters apply to it, except the
property.

Its address follows the same rules as that of the explorer, for example the
papers per decade on tritium in tungsten and nickel::

    https://iaea-nds.github.io/h-transport-materials/statistics/?material=tungsten,nickel&isotope=T&by=decade&split=material

It reads ``property`` (all by default), ``material``, ``isotope``, ``year`` and
``db`` as above, and also:

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Parameter
     - Values
   * - ``by``
     - ``decade`` counts the papers per decade rather than per year
   * - ``split``
     - ``material``, ``isotope`` or ``property``: one series of each in the
       charts of papers. Without any material chosen, the eight with most
       records in the whole database, and the others together. A series is
       kept while the other filters change, even when it counts nothing
   * - ``coverage``
     - ``isotope``: a column per property and isotope in the table of records
       per material and property, rather than per property

*Show these records in the explorer* opens the explorer on the same records
when one property is chosen.

Downloading
-----------

The whole database, each release of it and each record are JSON files at
fixed addresses: see :doc:`data_access`.

Adding or correcting a record
-----------------------------

*Contribute a record*, at the top of the page, opens a wizard for a new
record (``contribute/``): the paper (its DOI, looked up at Crossref from the
reader's browser, and the records HTM already has from it), what it measures,
its values as printed, with a preview over the records of the same property
and material, then the sample and notes. Points can be read from a screenshot
of a figure, which stays in the browser. When the unit is a volume of gas, an
atomic fraction or a value per gram of material, the wizard asks for what its
conversion needs (see :ref:`units_that_need_more`). It ends by opening the new-record
issue form on GitHub, filled in. *Add a missing paper* in the explorer, *Add a
record from this paper* on a record and the empty cells of the table of
records per material and property open it with what they know, through these
parameters of its address:

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Parameter
     - Values
   * - ``doi``
     - the DOI of the paper
   * - ``property``, ``law``, ``material``, ``isotope``
     - as in the explorer, one value each
   * - ``method``
     - a method of the form, e.g. ``tds``

What is typed stays in the browser tab until the form is opened. *Propose a
change*, on an open record, opens the form to correct that record. Both
require a GitHub account: see :ref:`contributing`.
