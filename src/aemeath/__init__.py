"""Aemeath desktop pet — package entry point.

This thin shim exists so that `pip install -e .` produces a usable
`aemeath` console script. The setuptools `where = ["src"]` config makes
the `src/` directory the package root for editable installs; without
this shim, no top-level package would be importable from the
auto-generated `.pth` file (which points at `src/`, not at the project
root).

Re-exports the `run` callable from `aemeath.main` so the entry point
`aemeath = "aemeath:run"` can locate it.

SPDX-License-Identifier: GPL-3.0-or-later
"""
from aemeath.main import run

__all__ = ["run"]
