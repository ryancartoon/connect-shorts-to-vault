"""Smoke tests: package imports and version sanity.

If this file fails, the project is fundamentally broken.
"""

from __future__ import annotations


def test_package_imports() -> None:
    import connected_shorts

    assert connected_shorts.__version__
    assert isinstance(connected_shorts.__version__, str)


def test_cli_modules_importable() -> None:
    """Every entry point in pyproject.toml must be importable."""
    from connected_shorts.cli import doctor, ingest, reindex, write_note

    for mod in (doctor, ingest, reindex, write_note):
        assert hasattr(mod, "app"), f"{mod.__name__} must expose a Typer `app`"
