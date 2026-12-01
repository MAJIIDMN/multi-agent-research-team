import pytest
from pydantic import BaseModel

from researchkit.core.registry import Registry, StageSpec


class _Params(BaseModel):
    size: int = 1


def _registry() -> Registry:
    reg: Registry = Registry("widget")

    @reg.register("small", params=_Params)
    def _small(params: _Params, **deps):
        return ("small", params.size, deps)

    return reg


def test_create_passes_validated_params_and_deps():
    reg = _registry()
    assert reg.create({"impl": "small", "size": 3}, ctx="c") == ("small", 3, {"ctx": "c"})


def test_create_accepts_stage_spec():
    assert _registry().create(StageSpec(impl="small"))[1] == 1


def test_unknown_param_is_rejected():
    with pytest.raises(ValueError, match="unknown params"):
        _registry().create({"impl": "small", "colour": "red"})


def test_unknown_impl_lists_available_names():
    with pytest.raises(KeyError, match="small"):
        _registry().create({"impl": "large"})


def test_duplicate_registration_fails():
    reg = _registry()
    with pytest.raises(ValueError, match="already registered"):
        reg.register("small")(lambda p: None)
