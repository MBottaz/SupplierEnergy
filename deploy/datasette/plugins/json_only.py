"""Expose Datasette JSON responses as data rows, without response metadata."""

from __future__ import annotations

import importlib
from collections.abc import Callable
from typing import Any


def _hookimpl(function: Callable[..., Any]) -> Callable[..., Any]:
    """Apply Datasette's marker when available, including in local tests."""
    try:
        datasette = importlib.import_module("datasette")
    except ModuleNotFoundError:
        return function
    datasette.hookimpl(function)
    return function


class _DataOnlyArgs:
    """Delegate query arguments while selecting Datasette's row-object shape."""

    def __init__(self, args: Any) -> None:
        self._args = args

    def get(self, key: str, default: Any = None) -> Any:
        if key == "_shape":
            return "array"
        return self._args.get(key, default)

    def getlist(self, key: str) -> list[str]:
        return list(self._args.getlist(key))

    def __contains__(self, key: str) -> bool:
        return key in self._args


def _datasette_json_renderer(args: Any, data: dict[str, Any], view_name: str) -> Any:
    # Import lazily so the plugin's argument handling can be tested without the
    # Datasette package installed in the development environment.
    renderer = importlib.import_module("datasette.renderer")
    return renderer.json_renderer(args, data, view_name)


def render_json(args: Any, data: dict[str, Any], view_name: str) -> Any:
    """Return row objects instead of Datasette's metadata-rich default object."""
    if args.get("_shape", "arrays") in ("arrays", "objects"):
        args = _DataOnlyArgs(args)
    return _datasette_json_renderer(args, data, view_name)


@_hookimpl
def register_output_renderer() -> dict[str, Any]:
    return {"extension": "json", "render": render_json}
