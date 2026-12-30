.. _contributing:

Contributing to HTM
===================

Contributions can be new records, corrections to existing records, bug
reports, fixes and new features.

Records are added and corrected through web forms, which require a GitHub
account. Changes to the code require git and Python.

Add a record
------------

A record is one property of one isotope in one material, from one published
source (see :ref:`records`).

#. Choose *Contribute a record* on the :ref:`database explorer <dashboard>`:
   a wizard asks for the paper and its values step by step, shows them over
   the records HTM has, then opens the `new record form
   <https://github.com/IAEA-NDS/h-transport-materials/issues/new?template=new-record.yml>`_
   filled in. The form can also be filled in directly.

#. Fill in what the paper gives:

   * the DOI of the paper, and where the values are in it (table, figure,
     equation);
   * the property, the material and the isotope (see :ref:`new_material` if
     the material is not in the list);
   * either an Arrhenius law (pre-exponential factor, activation energy and
     their units), or data points, or both;
   * the temperature range, only if the paper states one;
   * where the paper gives them: the measurement method, and the sample, its
     purity and the state of its surface. They help to compare records;
   * optionally, your ORCID (see :ref:`credit`).

#. Submit. A bot reads the issue, usually within a minute or two, writes the
   record and opens a pull request. It replies on the issue with a link to
   the pull request and the values it understood. If something is missing or
   inconsistent, the reply says what: edit the issue, and the bot processes
   it again.

   GitHub shows the form only once. When you edit the issue you get its text,
   one heading per field with the answer below it. For the fields that had a
   list to choose from, the bot adds a note above the answer giving the
   possible answers; the note only shows while editing. Type the answer below
   the note, and leave the note in place.

#. On the pull request, a report shows the new record plotted against the
   records HTM already has for the same material and property. When the
   paper prints the values in another unit (mol instead of particles, cm
   instead of m, a pressure in bar...), the right-hand axis gives them in that
   unit, to compare with the paper's figures. A maintainer reviews it and
   merges it.

#. The record is then a ``draft`` on the ``main`` branch. It appears on the
   website at the next database release; until then the explorer shows it
   under *Show main*.

Rules for a record
^^^^^^^^^^^^^^^^^^

* **Enter the values as published**, in the units of the paper. HTM performs
  the conversions and records them.
* **Leave out what the paper does not give.** If the paper gives no temperature
  range, leave it empty. If a unit is ambiguous, say so in the notes.
* **One record per property, isotope and material.** A paper that gives a
  diffusivity and a solubility is two records: use *Add a record from this
  paper* on the first one, open in the explorer, for the second.
* **The source is published**, ideally with a DOI.
* **Check that the record is not in HTM yet.**

.. _new_material:

A material that is not in the list
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Choose *not in this list* in the material field and describe the material in
the fields that follow. The bot adds it together with the record, in the same
pull request.

* **Name**: as the paper calls it. If HTM has a material of this name, whatever
  the case and the punctuation, the record uses it.
* **Kind**: pure metal, steel, other alloy, liquid metal, molten salt, ceramic
  or compound, carbon material, or other element (boron or silicon). It sets the
  group of the material on the website.
* **Chemical formula**: of an element (``Hf``, ``B``) or a compound (``Er2O3``).
  HTM computes the composition from it. An alloy has none, because its
  composition can be in wt.% or at.%.
* **Description**: needed without a formula. Give the composition as printed,
  saying whether it is in wt.% or at.%, and how the material is made.
* **Short code**: optional, letters and digits. It starts the identifiers of
  the records of this material, such as ``Er2O3`` in
  ``htm:Er2O3-P-D-author2026``. It comes from the formula or the name if you
  leave it empty. Identifiers are permanent, so a maintainer checks the code
  before merging.

For several records of the same new material, there is no need to wait for the
first pull request to be merged: give the same description each time. In the
wizard, *Another record from this paper* keeps it.

For maintainers: two pull requests that add different materials can conflict in
``.github/ISSUE_TEMPLATE/new-record.yml``, which lists all the materials. Merge
``main`` into the second one, run ``htm contribute form`` and commit the
result. The bot does not add a density to the material: add it to the file in
``data/materials``, with its source, if you have one.

Data points
^^^^^^^^^^^

Points read from a figure are pasted in the form as two columns, x then y,
one row per point. Keep them as they are on the figure: if the figure plots
ln(value) against 1000/T, paste those numbers and say so with the *x column*
and *y column* choices. HTM converts them.

If the paper gives error bars, add them after x and y, and choose what the
columns are and what the paper says the bars mean (*the paper does not say* is a
valid answer):

* From a figure, the bottom and the top of each bar, read on the y axis like the
  points: ``1.29, 3.8e-12, 3.5e-12, 4.2e-12``
* From a table that prints "3.8 ± 0.3", the length of the bar, in the unit of y:
  ``1.29, 3.8e-12, 0.3e-12``. Two columns, minus then plus, if they differ.

Write ``-`` where a point has no bar. The error bars are shown with the points
and do not change the fit.

To read the points of a figure, use *Read them from a figure* in the wizard:
paste a screenshot, click two places on each axis and give their values, then
click the points and the ends of their error bars. The figure stays in the
browser: say which one it is in *Points read from*. For a figure with many
points or a curve, use `WebPlotDigitizer
<https://automeris.io/WebPlotDigitizer>`_ and export them as CSV.

When the paper gives both points and its own fit, give both. HTM fits the
points as well and compares: the authors' fit is used unless the two differ by
more than 10% over the measured range, in which case a curator chooses and
writes why.

Correct a record
----------------

Open the record in the explorer: *Propose a change* opens the `change
form
<https://github.com/IAEA-NDS/h-transport-materials/issues/new?template=change-record.yml>`_
with the record and its current values. Fill in only what is wrong (an empty
field keeps the current value) and say where in the paper the right value is.
To report a doubt without proposing a value, choose *Only flag it for a
verifier*. When the record should not be used at all, choose *Propose to
deprecate it*, and give the record that replaces it if there is one.

The bot opens a pull request as for a new record, and the report shows by how
much the normalised values change.

.. _units_that_need_more:

Units that need more than a factor
----------------------------------

Some papers count the hydrogen in a way that a unit alone does not convert.
Type the unit as printed: the bot recognises these cases, and writes the
conversion in the record as a transformation, with its reason.

.. list-table::
   :header-rows: 1

   * - The paper gives
     - Units, for example
     - Also needed
   * - a volume of gas
     - ``cm^3(STP)/cm^3/atm^0.5``, ``m^3(STP)/m/s/Pa^0.5``, ``torr L/cm/s/torr^0.5``
     - the temperature and pressure of the gas
   * - an atomic fraction
     - ``at.fr./Pa^0.5``, ``at.%/atm^0.5``, ``appm/Pa^0.5``, ``H/M/Pa^0.5``
     - the density and the molar mass of the material
   * - a value per unit mass of material
     - ``mol/g/Pa^0.5``, ``cm^3(STP)/g/atm^0.5``
     - the density of the material

* **Temperature and pressure of the gas.** Papers do not all mean the same by
  STP or NTP (0 °C or 20 °C, 1 atm or 1 bar). If the paper does not say, choose
  *the paper does not say*: HTM takes 0 °C and 1 atm, and lists it among its
  assumptions.
* **Density and molar mass.** Leave them empty to use the density and the
  composition HTM has of the material. If HTM has none, or if the paper gives
  its own, type them with their units, and say where they come from.

A volume of gas gives an amount of H\ :sub:`2` (D\ :sub:`2`, T\ :sub:`2`)
molecules: the record gets an open question for the curators, to check whether
atoms or molecules are meant. Mass fractions (``wt%``, ``wppm``) and atomic
fractions in salts and compounds, which can be per atom or per formula unit,
are left to a maintainer.

.. _credit:

Credit and licence
------------------

The record lists its contributors: your ORCID if you give one in the form,
your GitHub user name otherwise. The same applies to corrections.

The records are published under the `Creative Commons Attribution 4.0
<https://creativecommons.org/licenses/by/4.0/>`_ licence, and the code under
the MIT licence. Submitting a record or a correction means publishing it under
these terms.

Papers waiting for a record
---------------------------

Each month, an automated search lists recently published papers whose title
suggests a hydrogen transport property. The lists are the issues labelled
`literature-watch
<https://github.com/IAEA-NDS/h-transport-materials/issues?q=label%3Aliterature-watch>`_.
Each line has a link that opens the new record form for that paper. The papers
have not been read by anyone: some hold no value for HTM.

How records are checked
-----------------------

A record starts as a ``draft``. It becomes ``verified`` when a curator, who is
not the contributor of the record, compares it with the paper and records
what was checked. Curators are the people with write access to the
repository. A verified record whose values change must be verified again.

Anyone can check a record against its paper. If the record is wrong, propose
the correction with the change form. If something is unclear, use the same
form with *Only flag it for a verifier*: the question is added to the record
as an open question for the curators.

Report a bug or suggest a feature
---------------------------------

`Open an issue <https://github.com/IAEA-NDS/h-transport-materials/issues/new/choose>`_.
For a bug, give a short script that reproduces it. For a feature, describe
what you need before writing code, so that the approach can be discussed.

Change the code
---------------

This part needs git, Python and pip.

#. Fork the repository, then clone your fork and create a branch::

    git clone https://github.com/your_username/h-transport-materials
    cd h-transport-materials
    git checkout -b newbranch

#. Install your copy with the tools to build the database and run the tests::

    pip install -e ".[tests,plotly,build]"

#. Make your changes, with a test that proves the fix or the feature works.
   See :ref:`testing`. Changes to the documentation follow the same steps:
   see :doc:`documentation`.

#. Push and `open a pull request
   <https://github.com/IAEA-NDS/h-transport-materials/compare>`_. The test
   suite runs automatically.

#. A maintainer reviews the pull request. To update it, commit to your
   branch.

The records can also be edited as files, in ``data/records``, for changes the
forms do not cover. ``AGENTS.md``, at the root of the repository, describes
the layout, the commands and the rules.

.. _testing:

Testing your code
-----------------

The test suite is in the ``tests`` folder. To run it::

    pytest

It takes about two minutes. To run one file::

    pytest tests/test_records.py

Check the style of the code with flake8 before opening the pull request::

    flake8 h_transport_materials/records --max-line-length=127

The examples of this documentation are tested too: see
:doc:`documentation`.
