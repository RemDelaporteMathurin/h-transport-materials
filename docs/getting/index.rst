Getting Started
===============

HTM consists of a database of hydrogen transport properties taken from the
literature, a `website <https://iaea-nds.github.io/h-transport-materials/>`_
to explore it, and a Python package to use it in scripts.

Online
------

The `database explorer <https://iaea-nds.github.io/h-transport-materials/>`_
plots and filters the records in the browser: see :ref:`dashboard`. The
database can also be downloaded as JSON files: see :doc:`../user/data_access`.

Installation
------------

After `getting python <https://www.python.org/downloads/>`_, run:

.. code:: console

    pip install h-transport-materials

To install a specific version of the package:

.. code-block:: console

    pip install h-transport-materials==1.0.1

The package ships a release of the database. To see which one:

.. code-block:: python

    import h_transport_materials as htm

    print(htm.__version__, htm.database_version)

To work on the records or on the code, install from a clone of the repository
instead. The database is then built from the files in ``data/``, and
``htm.database_version`` is ``dev``:

.. code-block:: console

    git clone https://github.com/IAEA-NDS/h-transport-materials
    cd h-transport-materials
    pip install -e ".[build]"

Your first HTM script
---------------------

To make sure that everything works, try running:

.. plot::
   :include-source: true

    import matplotlib.pyplot as plt

    import h_transport_materials as htm

    tungsten_permeabilities = htm.permeabilities.filter(material=htm.TUNGSTEN)
    htm.plotting.plot(tungsten_permeabilities)
    plt.yscale("log")

Each of these properties is a record of the database, with its source, what
the paper prints and its status:

.. testcode::

    import h_transport_materials as htm

    D = htm.get("htm:W-D-H-frauenfelder1969")

    print(D.author, D.year)
    print(D.record["curation"]["status"])

.. testoutput::
    :hide:
    :options: +ELLIPSIS

    ...

Where to go next
----------------

* :ref:`records`: what a record holds, statuses, database versions.
* :doc:`../user/groups`: filtering the database and computing mean properties.
* :doc:`../user/plotting` and the :ref:`examples`.
* :ref:`contributing`: how to add or correct a record.
