"""The plugin registry."""

from __future__ import annotations

import pytest
from pydantic import BaseModel

from assay.core.registry import Registry, chunkers, embedders, loaders, retrievers


class _Cfg(BaseModel):
    x: int = 1


class _Impl:
    pass


def test_register_get_and_names():
    reg: Registry[_Impl] = Registry("widget")
    reg.register("a", _Impl, _Cfg, description="first")
    spec = reg.get("a")
    assert spec.name == "a"
    assert spec.cls is _Impl
    assert spec.description == "first"
    assert reg.names() == ["a"]
    assert "a" in reg
    assert len(reg) == 1


def test_duplicate_registration_raises():
    reg: Registry[_Impl] = Registry("widget")
    reg.register("a", _Impl, _Cfg)
    with pytest.raises(ValueError):
        reg.register("a", _Impl, _Cfg)


def test_unknown_name_raises_keyerror_with_available():
    reg: Registry[_Impl] = Registry("widget")
    reg.register("a", _Impl, _Cfg)
    with pytest.raises(KeyError):
        reg.get("missing")


def test_spec_json_schema_is_a_dict():
    reg: Registry[_Impl] = Registry("widget")
    reg.register("a", _Impl, _Cfg)
    schema = reg.get("a").json_schema()
    assert isinstance(schema, dict)
    assert "properties" in schema


def test_builtin_loaders_are_registered():
    assert "text" in loaders
    assert "markdown" in loaders


def test_other_core_registries_exist():
    # They may be empty until later milestones, but the plugin architecture is in place.
    for reg in (chunkers, embedders, retrievers):
        assert isinstance(reg.names(), list)
