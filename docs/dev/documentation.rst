Building the documentation
==========================

In order to build the documentation in the ``docs`` directory, you will need to have the `Sphinx <https://www.sphinx-doc.org/en/master/>`_ Python package.
You will need several Sphinx extensions that can be installed directly with pip:

.. code-block::

    pip install -r docs/requirements.txt

Build as a webpage
------------------

To build the documentation as a html webpage (what appears at https://iaea-nds.github.io/h-transport-materials/docs/):

.. code::

    cd docs
    make.bat html

Test the documentation
----------------------

The code blocks and examples given in the documentation can be tested by running:

.. code::

    cd docs
    make.bat doctest

The documentation is also automatically tested as part of the CI.

Publication
-----------

The pages are published with the database explorer, on the same website: at each
merge into ``main``, the workflow ``.github/workflows/pages.yml`` builds them and
puts them in the ``docs`` folder of the site. There is one copy of the
documentation, the one of ``main``.

To see a change before it is merged, open the *Documentation Build* run of the
pull request: its summary links to a zip of the built pages, kept for 14 days.
Unzip it and open ``index.html``.

