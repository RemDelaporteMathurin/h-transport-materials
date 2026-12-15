.. _records:

The record database
===================

HTM's database is a set of *records*. A record is one property (a diffusivity,
a solubility, a permeability, a recombination or a dissociation coefficient)
of one hydrogen isotope in one material, from one source. Each record keeps
three things apart:

* what the paper prints: values, units and the form of the law;
* the transformations applied by HTM: unit conversions, fits and assumptions;
* the normalised values that result, in SI units.

The records are plain text files in the `data folder
<https://github.com/IAEA-NDS/h-transport-materials/tree/main/data>`_ of the
repository. They are compiled into one JSON file per database release, which
the Python package ships and the `website
<https://iaea-nds.github.io/h-transport-materials/>`_ shows.

Versions
--------

The database and the package have separate versions. The database is
versioned by date (``2026.1``, ``2026.2``); the package by semantic versioning
(``1.0.0``). A package release ships the latest database release:

.. testcode::

    import h_transport_materials as htm

    print(htm.__version__)        # the package, for example 1.0.1
    print(htm.database_version)   # the database it ships, for example 2026.2

.. testoutput::
    :hide:
    :options: +ELLIPSIS

    ...

Cite the database version in your work: the values of a record can be
corrected from one release to the next.

Record identifiers
------------------

Every record has a permanent identifier, such as
``htm:W-D-H-frauenfelder1969``: the material, the property (``D``, ``S``,
``P``, ``Kr`` or ``Kd``), the isotope, then the first author and the year. A
second record of the same kind from the same paper ends with ``-b``.

:func:`htm.get() <h_transport_materials.get>` returns the property of a
record:

.. testcode::

    import h_transport_materials as htm

    D = htm.get("htm:W-D-H-frauenfelder1969")

    print(D.record_id)
    print(D.value(900 * htm.ureg.K).to("m^2/s"))

.. testoutput::
    :options: +ELLIPSIS

    htm:W-D-H-frauenfelder1969
    ...

It is an ordinary property object: everything in :doc:`defining_property`,
:doc:`groups` and :doc:`plotting` applies to it. Properties found by filtering
``htm.database`` carry their identifier too, in ``record_id``.

What a record holds
-------------------

The whole record is in the ``record`` attribute, as a dictionary.

.. testcode::

    S = htm.get("htm:W-S-H-frauenfelder1969")
    record = S.record

    for key in ("reported", "transformations", "normalized", "htm_assumptions", "source", "curation"):
        print(key, key in record)

.. testoutput::

    reported True
    transformations True
    normalized True
    htm_assumptions True
    source True
    curation True

``reported``
    The values as they appear in the paper, in the paper's units.

``transformations``
    What HTM did to get from ``reported`` to ``normalized``, in order. Each
    step has a name (``op``), its parameters, a rationale and an ``origin``:
    ``paper`` when the paper itself gives the step, ``htm`` when it is HTM's
    choice.

``normalized``
    The values HTM computes, in SI units. These are the values the property
    object uses.

``htm_assumptions``
    The steps of ``origin: htm``, listed separately: for example a temperature
    range assumed by HTM when the paper gives none.

``source``
    The reference: a DOI where there is one, and the place in the paper
    (table, figure, equation) when a curator has filled it in.

``curation``
    The status of the record and its open questions (see below).

.. testcode::

    print(record["reported"]["pre_exp"])
    for step in record["transformations"]:
        print(step["op"], "-", step["origin"])
    print(record["normalized"]["pre_exp"])

.. testoutput::
    :hide:
    :options: +ELLIPSIS

    ...

Status of a record
------------------

The status of a record indicates how far it has been checked:

``draft``
    Entered, and not yet checked against the paper by a second person. Most
    records are drafts.

``verified``
    Someone other than the contributor compared it with the paper. The
    verification is recorded with who did it, when, and what was checked.

``disputed``
    Someone found a problem that is not settled, described in the flags of the
    record.

.. testcode::

    D = htm.get("htm:W-D-H-frauenfelder1969")

    print(D.record["curation"]["status"])
    for flag in D.record["curation"].get("flags", []):
        print("open question:", flag)

.. testoutput::
    :hide:
    :options: +ELLIPSIS

    ...

To keep only the records of some statuses, test the status of each property.
:class:`PropertiesGroup() <h_transport_materials.properties_group.PropertiesGroup>`
accepts any iterable of properties:

.. testcode::

    tungsten = htm.diffusivities.filter(material="tungsten")

    checked = htm.PropertiesGroup(
        prop for prop in tungsten if prop.record["curation"]["status"] == "verified"
    )
    not_disputed = htm.PropertiesGroup(
        prop for prop in tungsten if prop.record["curation"]["status"] != "disputed"
    )

Data points and fits
--------------------

When a paper gives data points, the record keeps them as they were read from
the figure or the table, and HTM fits an Arrhenius law to them. When the paper
also gives its own fit, the record keeps both. The authors' fit is used unless
the two disagree by more than 10% over the measured range; a curator then
chooses one and writes why in the record.

.. testcode::

    S = htm.get("htm:Li50Pb50-S-H-schumacher1990")
    normalized = S.record["normalized"]

    temperatures = normalized["points"]["T"]["value"]   # in K
    values = normalized["points"]["y"]["value"]         # in SI units

    print(sorted(key for key in normalized if key.endswith("fit")))
    print(normalized["selected"])            # the fit the property uses
    print(normalized["fit_discrepancy"])     # how far apart the two fits are

.. testoutput::
    :options: +ELLIPSIS

    ['author_fit', 'htm_refit']
    ...

The points are also in ``S.data_T`` and ``S.data_y``, as for any property
defined from experimental data.

Derived properties
------------------

A few properties are not published as such: HTM computes them from other
records, for example a recombination coefficient from a dissociation
coefficient and a solubility. Their ``reported`` block names the records they
come from, and the reason.

.. testcode::

    derived = [
        prop.record_id for prop in htm.database
        if prop.record["reported"]["form"] == "derived"
    ]

Reading another database release
--------------------------------

:func:`htm.load() <h_transport_materials.load>` and :func:`htm.get()
<h_transport_materials.get>` accept the path of a compiled database file, so
that a script can keep using the release it was written with, whatever
package is installed. The files of all releases are listed in
:doc:`data_access`.

.. code-block:: python

    import urllib.request

    import h_transport_materials as htm

    url = "https://iaea-nds.github.io/h-transport-materials/data/2026.2/htm-data.json"
    urllib.request.urlretrieve(url, "htm-data-2026.2.json")

    database = htm.load("htm-data-2026.2.json")
    D = htm.get("htm:W-D-H-frauenfelder1969", "htm-data-2026.2.json")

Without Python, the same files can be read by any program: see
:doc:`data_access`.
