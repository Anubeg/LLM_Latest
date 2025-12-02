# Configuration file for the Sphinx documentation builder.
#
# For the full list of built-in configuration values, see the documentation:
# https://www.sphinx-doc.org/en/master/usage/configuration.html

# -- Path Setup --------------------------------------------------------------
import os
import sys
from unittest.mock import MagicMock

# The critical line: Add the path to your project's root directory to sys.path
# This assumes the docs directory is at my-project/docs/source, so '..' goes up to 'docs', 
# and '..' goes up again to 'my-project' (the root).
sys.path.insert(0, os.path.abspath('../..'))


# -- Mock Imports (for Autodoc) ----------------------------------------------
# Sphinx tries to import all modules documented with autodoc. 
# If external libraries aren't installed (e.g., on the documentation server), 
# mocking them prevents import errors.

class Mock(MagicMock):
    @classmethod
    def __getattr__(cls, name):
        return MagicMock()
    
    def __lt__(self, other):
        return False
        
    def __gt__(self, other):
        return False
    
    def __le__(self, other):
        return False
        
    def __ge__(self, other):
        return False
    
    def __sub__(self, other):
        return MagicMock()

# List of modules that are part of your project but may not be installed/needed 
# for the documentation build environment.
MOCK_MODULES = ['streamlit', 'pytest', 'celery'] 
sys.modules.update((mod_name, Mock()) for mod_name in MOCK_MODULES)


# -- Project information -----------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#project-information

project = 'NDF-WEB-CRAWLER-LLM-API'
copyright = '2025, Mandish Vaidya'
author = 'Mandish Vaidya'
release = '0.2.0'


# -- General configuration ---------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#general-configuration

extensions = [
    # Core Extensions for Python Projects
    'sphinx.ext.autodoc', 	    # Pull documentation from docstrings
    'sphinx.ext.napoleon', 	    # Support for Google and NumPy style docstrings
    'sphinx.ext.viewcode', 	    # Add "View Source" links to code objects
    'sphinx.ext.intersphinx',   # Link to documentation of external projects
    'sphinx.ext.todo', 	 	    # Support for todo notes in documentation
    'sphinx.ext.autosectionlabel',
]

templates_path = ['_templates']

# Ensure build artifacts and hidden files are ignored
exclude_patterns = ['_build', 'Thumbs.db', '.DS_Store']

# Quality Control: Setting to True issues warnings for all missing references (broken internal links).
nitpicky = True

# Ignore unresolved class refs and exceptions for known external objects that nitpicky flags.
nitpick_ignore = [
    ('py:class', 'ConfigDict'),
    ('py:class', 'playwright.async_api.Page'),
    ('py:class', 'playwright.async_api.Browser'),
    ('py:class', 'playwright.async_api.Locator'),
    ('py:exc', 'HTTPException'), 
    ('py:exc', 'ValidationError'), 
]

# Suppress known harmless warnings
suppress_warnings = [
    "autodoc.mocked_object", 	 # suppress "mocked object" info
    "ref.class", 	 	 	 	 # suppress missing external class refs
]

# TODO extension settings: If True, todo notes are included in the output.
todo_include_todos = True 


# -- Autodoc and Napoleon Configuration --------------------------------------
# These settings control how docstrings are interpreted and displayed.

# Autodoc: Default options for all autodoc directives
autodoc_default_options = {
    'members': True,
    'undoc-members': True,
    'show-inheritance': True,
}

# Autodoc: Prevent the full module name from being prepended to every object name
add_module_names = False

# Autodoc: Incorporate type hints from the function signature into the description.
autodoc_typehints = 'description'

# Autodoc: Manually mock imports for packages that your code uses but shouldn't 
# be strictly required for the documentation build.
autodoc_mock_imports = ["streamlit", "psycopg2", "psycopg", "ui", "fastapi", "playwright", 'celery']

# Napoleon: Enable support for Google-style docstrings (common standard)
napoleon_google_docstring = True
# napoleon_numpy_docstring = True # Uncomment if you use NumPy-style docstrings

# autosectionlabel
autosectionlabel_prefix_document = True


# -- Intersphinx Configuration -----------------------------------------------
# This allows linking directly to other project documentation.

intersphinx_mapping = {
    'python': ('https://docs.python.org/3/', None),
    'fastapi': ('https://fastapi.tiangolo.com/', None),
    'pydantic': ('https://docs.pydantic.dev/latest/', None),
}


# -- Options for HTML output -------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#options-for-html-output

# Use a modern, responsive theme
html_theme = 'furo' 

# Path for custom CSS, JavaScript, and images
html_static_path = ['_static']

# html_logo = '_static/logo.svg'
# html_favicon = '_static/favicon.ico'

# Optional: Customizations for the Furo theme 
# html_theme_options = {
# 	"light_logo": "logo-light.svg",
# 	"dark_logo": "logo-dark.svg",
# 	"sidebar_hide_name": True,
# }