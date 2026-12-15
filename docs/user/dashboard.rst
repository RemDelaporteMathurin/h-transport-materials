.. _dashboard:

The database explorer
=====================

The `database explorer <https://iaea-nds.github.io/h-transport-materials/>`_
is a website to browse, plot and download the records.

Choosing what to look at
------------------------

The panel on the left holds the filters:

Property
    Diffusivity, solubility, permeability, recombination or dissociation
    coefficient. Solubilities and permeabilities are split by law (Sieverts
    or Henry), since the two have different units.

Isotope
    H, D and T. Several can be on at once.

Status
    Draft, verified and disputed (see :ref:`records`). All are shown at the
    start; click a status to hide it.

Materials
    Grouped by family. The number next to each material is the number of
    records that match the other filters. With no material ticked, all are
    shown.

The plot shows each record over the temperature range of its source, with the
experimental points where the record has some. The horizontal axis can be the
temperature or 1000/T. The table under the plot lists the same records.

One record
----------

Click a curve or a row of the table to open the record sheet. It shows what
the paper prints next to the normalised values, the steps HTM applied, HTM's
own assumptions, the status and the open questions. From there:

* *Open the paper* follows the DOI;
* *Record page* opens the permanent page of the record, which can be cited or
  linked, and offers the record as a JSON file;
* the Python lines to get the same property with the package can be copied;
* *Propose a change* opens a form to correct the record (see
  :ref:`contributing`).

Released database and main branch
---------------------------------

The explorer shows the latest database release, and says which one in the
banner at the top. Records added or corrected since that release are on the
``main`` branch of the repository and wait for the next release. The explorer
marks the records that differ, and *Show main* switches the whole page to the
state of ``main``.

The state of ``main`` changes with every correction. Citations should refer to
a release.

Links that reproduce a view
---------------------------

Some choices are written in the address of the page, so that a link opens the
same view:

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - Address ends with
     - Opens
   * - ``#htm:W-D-H-frauenfelder1969``
     - The explorer on that record
   * - ``?status=verified``
     - Only verified records (several statuses: ``?status=verified,disputed``)
   * - ``?db=main``
     - The state of the ``main`` branch
   * - ``records/W-D-H-frauenfelder1969/``
     - The page of one record

Downloading
-----------

The whole database, each release of it and each record are JSON files at
fixed addresses: see :doc:`data_access`.

Adding or correcting a record
-----------------------------

*Contribute a record*, at the top of the page, opens a form for a new record,
filled in with the property and the material being looked at. *Propose a
change*, on a record sheet, opens the form to correct that record. Both
require a GitHub account: see :ref:`contributing`.
