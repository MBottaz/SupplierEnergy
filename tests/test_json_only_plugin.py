"""The Datasette JSON renderer exposes rows without response metadata."""

from __future__ import annotations

from typing import Any

import pytest

from deploy.datasette.plugins import json_only


class FakeArgs:
    def __init__(self, values: dict[str, list[str]]) -> None:
        self.values = values

    def get(self, key: str, default: Any = None) -> Any:
        values = self.values.get(key)
        return values[0] if values else default

    def getlist(self, key: str) -> list[str]:
        return self.values.get(key, [])

    def __contains__(self, key: str) -> bool:
        return key in self.values


def test_renderer_is_registered_for_json() -> None:
    renderer = json_only.register_output_renderer()

    assert renderer["extension"] == "json"
    assert renderer["render"] is json_only.render_json


def test_default_and_object_shapes_use_data_only_rows(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[Any] = []
    marker = object()

    def fake_renderer(args: Any, data: dict[str, Any], view_name: str) -> object:
        seen.append(args)
        return marker

    monkeypatch.setattr(json_only, "_datasette_json_renderer", fake_renderer)

    for shape in (None, "arrays", "objects"):
        values = {"_facet": ["tipo_offerta"]}
        if shape is not None:
            values["_shape"] = [shape]
        args = FakeArgs(values)

        assert json_only.render_json(args, {}, "table") is marker
        assert seen[-1].get("_shape") == "array"
        assert seen[-1].getlist("_facet") == ["tipo_offerta"]
        assert "_facet" in seen[-1]


def test_explicit_data_shapes_keep_their_behavior(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[Any] = []
    marker = object()

    def fake_renderer(args: Any, data: dict[str, Any], view_name: str) -> object:
        seen.append(args)
        return marker

    monkeypatch.setattr(json_only, "_datasette_json_renderer", fake_renderer)

    for shape in ("array", "object", "arrayfirst"):
        args = FakeArgs({"_shape": [shape]})

        assert json_only.render_json(args, {}, "table") is marker
        assert seen[-1] is args
