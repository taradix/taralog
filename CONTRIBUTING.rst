How to contribute
=================

Thank you for thinking of contributing!


Reporting issues
----------------

Include the following information in your issue:

-   What you expected to happen.
-   What actually happened, with the full traceback if there was an
    error.
-   If possible, a `minimal reproducible example`_.
-   The versions you use, and whether the issue still happens on the
    latest code in ``main``.

.. _minimal reproducible example: https://stackoverflow.com/help/minimal-reproducible-example


Submitting patches
------------------

If there is no open issue for what you want to submit, open one for
discussion before working on a pull request.

Include the following in your patch:

-   Tests if your patch adds or changes code. Make sure they fail
    without your patch.
-   Updates to the relevant docs and docstrings.
-   An entry in ``CHANGES.rst``, in the same style as the other entries.

Code is linted with `Ruff`_, which ``make check`` runs.
Follow the conventions in ``STYLE_GUIDE.rst``.

.. _Ruff: https://docs.astral.sh/ruff/


Setup
-----

Install:

-   `Git`_
-   `uv`_, which installs the Python version in ``.python-version``
-   ``make``

Clone the repository and install the environment:

.. code-block:: text

    git clone https://github.com/taradix/taralog.git
    cd taralog
    make setup

.. _Git: https://git-scm.com/downloads
.. _uv: https://docs.astral.sh/uv/getting-started/installation/


Development
-----------

Create a branch, commit as you go, and open a pull request that links
the issue it fixes with ``fixes #123``:

.. code-block:: text

    git switch -c <branch> origin/main
    git push -u origin <branch>

Run the tests and the checks before pushing:

.. code-block:: text

    make test
    make check


Building the docs
-----------------

Build the docs in ``docs`` with `Sphinx`_:

.. code-block:: text

    make docs

Open ``build/html/index.html`` in your browser. When adding a module,
update the API docs:

.. code-block:: text

    uv run sphinx-apidoc --force --implicit-namespaces -o docs taralog

.. _Sphinx: https://www.sphinx-doc.org/en/master/
