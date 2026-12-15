Downloading the database
========================

The database can be used without Python. The website serves it as JSON files
at fixed addresses, under
``https://remdelaportemathurin.github.io/h-transport-materials/`` (this
address will change when the website moves to the IAEA).

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - Address
     - Content
   * - ``htm-data.json``
     - The database the website shows: the latest release.
   * - ``data/latest/htm-data.json``
     - The latest database release.
   * - ``data/<version>/htm-data.json``
     - One database release, for example ``data/2026.1/htm-data.json``. The
       file is the one attached to the release ``data-<version>`` on GitHub,
       unchanged.
   * - ``data/versions.json``
     - The list of releases, oldest first, and which one is the latest.
   * - ``data/dev/htm-data.json``
     - The records as they are on the ``main`` branch, not released yet. Do
       not cite it: it changes with every merge.
   * - ``records/<id>/record.json``
     - One record with its source and its material, for example
       ``records/W-D-H-frauenfelder1969/record.json`` for the record
       ``htm:W-D-H-frauenfelder1969``. It comes from the database the website
       shows.
   * - ``schema/database.schema.json``
     - JSON Schema of the whole database.
   * - ``schema/record-file.schema.json``
     - JSON Schema of a ``record.json`` file.

To cite or archive what you used, prefer a versioned address
(``data/2026.1/...``): the other addresses follow the latest release.

In a script:

.. code-block:: python

    import json
    import urllib.request

    site = "https://remdelaportemathurin.github.io/h-transport-materials/"
    with urllib.request.urlopen(site + "records/W-D-H-frauenfelder1969/record.json") as f:
        doc = json.load(f)

    print(doc["data_version"])                 # the database release
    print(doc["record"]["reported"])           # the values as printed in the paper
    print(doc["record"]["normalized"])         # the values in SI units
    print(doc["source"]["doi"])

The Python package reads the same files: ``htm.load(path)`` and
``htm.get(record_id, path)`` take a downloaded ``htm-data.json``.

.. note::

    The file of release 2026.1 writes missing data points as ``NaN``, which
    strict JSON readers (a web browser, for example) refuse. Python's ``json``
    module reads it. Later releases, and every ``record.json`` file, are
    strict JSON.
