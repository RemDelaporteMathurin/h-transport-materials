H-transport-materials
=====================

.. div:: htm-hero

    .. div:: htm-lead

        HTM is a database of hydrogen isotope transport properties
        (diffusivity, solubility, permeability, recombination and
        dissociation coefficients) collected from the published literature.

    .. div:: htm-buttons

        .. button-link:: https://iaea-nds.github.io/h-transport-materials/
            :color: primary
            :shadow:

            Explore the database

        .. button-ref:: getting/index
            :ref-type: doc
            :color: primary
            :outline:

            Get started

        .. button-ref:: dev/contributing
            :ref-type: doc
            :color: primary
            :outline:

            Contribute a record

Components
----------

.. grid:: 1 1 3 3
    :gutter: 3
    :class-container: htm-cards

    .. grid-item-card:: :octicon:`graph;1.3em;sd-mr-2` The explorer
        :link: user/dashboard
        :link-type: doc

        A website to plot, filter and compare the records, including the
        experimental points where they are available.

    .. grid-item-card:: :octicon:`code;1.3em;sd-mr-2` The Python package
        :link: getting/index
        :link-type: doc

        Query the database from a script: filter it, convert units,
        compute mean properties and plot.

    .. grid-item-card:: :octicon:`database;1.3em;sd-mr-2` The data files
        :link: user/data_access
        :link-type: doc

        The database, its releases and its records are available as JSON
        files at fixed addresses, with a published schema.

Content of a record
-------------------

.. grid:: 1 1 3 3
    :gutter: 3
    :class-container: htm-points

    .. grid-item::

        **Reported values**

        The values, the units and the form of the law are stored as they
        appear in the source.

    .. grid-item::

        **Transformations**

        Unit conversions, fits and assumptions applied by HTM are listed
        with the record, each with its rationale.

    .. grid-item::

        **Curation status**

        A record is a draft, verified or disputed. Open questions about a
        record are listed with it.

See :doc:`user/records`.

Example
-------

.. plot::
   :include-source: true

    import matplotlib.pyplot as plt

    import h_transport_materials as htm

    diffusivities = htm.diffusivities.filter(material="tungsten", isotope="H")

    htm.plotting.plot(diffusivities)
    plt.yscale("log")
    plt.ylabel("Diffusivity (m$^2$/s)")

Documentation
-------------

.. grid:: 1 2 2 2
    :gutter: 3
    :class-container: htm-cards

    .. grid-item-card:: :octicon:`rocket;1.3em;sd-mr-2` Getting started
        :link: getting/index
        :link-type: doc

        Overview, installation and a first script.

    .. grid-item-card:: :octicon:`book;1.3em;sd-mr-2` User guide
        :link: user/index
        :link-type: doc

        The record database, the explorer, properties, groups and plots.

    .. grid-item-card:: :octicon:`list-unordered;1.3em;sd-mr-2` API reference
        :link: api/index
        :link-type: doc

        Classes and functions of the Python package.

    .. grid-item-card:: :octicon:`git-pull-request;1.3em;sd-mr-2` Contributing
        :link: dev/contributing
        :link-type: doc

        How to add or correct a record, and how to change the code.

Citing
------

To cite HTM, give the database version (``htm.database_version``) and the
`DOI <https://doi.org/10.5281/zenodo.7888448>`_ of the project. Each record
gives the reference of the paper it comes from.

.. toctree::
    :maxdepth: 2
    :hidden:
    :caption: For users

    Getting started <getting/index>
    User Guide <user/index>
    API Reference <api/index>

.. toctree::
    :maxdepth: 1
    :hidden:
    :caption: Contributing

    dev/contributing
    dev/documentation

.. toctree::
   :maxdepth: 1
   :hidden:
   :caption: Community

    Database explorer <https://iaea-nds.github.io/h-transport-materials/>
    GitHub repository <https://github.com/IAEA-NDS/h-transport-materials>
