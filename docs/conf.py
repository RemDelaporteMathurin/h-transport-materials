import os
from importlib.metadata import version

# Configuration file for the Sphinx documentation builder.
#
# For the full list of built-in configuration values, see the documentation:
# https://www.sphinx-doc.org/en/master/usage/configuration.html

# -- Project information -----------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#project-information

project = "h-transport-materials"
copyright = "2023, Remi Delaporte-Mathurin"
author = "Remi Delaporte-Mathurin"

try:  # pragma: no cover
    version = version(project)
except Exception:  # pragma: no cover
    # we seem to have a local copy not installed without setuptools
    # so the reported version will be unknown
    version = "unknown"

release = version

# -- General configuration ---------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#general-configuration

extensions = [
    "sphinx.ext.autodoc",
    "sphinx.ext.autosummary",
    "sphinx.ext.autosectionlabel",
    "sphinx.ext.doctest",
    "sphinx.ext.intersphinx",
    "sphinx.ext.coverage",
    "sphinx.ext.napoleon",
    "sphinx.ext.viewcode",
    "sphinx_design",
    "matplotlib.sphinxext.plot_directive",
]

templates_path = ["_templates"]
exclude_patterns = ["_build", "Thumbs.db", ".DS_Store"]


# -- Options for HTML output -------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#options-for-html-output

html_theme = "sphinx_book_theme"
html_static_path = ["_static"]
html_css_files = ["style.css"]

html_theme_options = {
    "repository_url": "https://github.com/RemDelaporteMathurin/h-transport-materials",
    "use_repository_button": True,
    "use_edit_page_button": True,
    "repository_branch": "main",
    "path_to_docs": "./docs",
}

html_title = "H-transport-materials"

# The pages are published with the dashboard, by .github/workflows/pages.yml,
# under docs/ of the website. This address changes when the website moves to
# the IAEA (it is also in index.rst and user/data_access.rst).
site_url = "https://remdelaportemathurin.github.io/h-transport-materials/"
html_baseurl = site_url + "docs/"

# The documentation used to be on Read the Docs. A build made there sends
# every page to its new address (_templates/layout.html).
html_context = {
    "moved_to": html_baseurl if os.environ.get("READTHEDOCS") == "True" else None,
}
