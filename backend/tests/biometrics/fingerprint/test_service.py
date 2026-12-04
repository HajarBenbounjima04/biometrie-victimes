import inspect
from collections.abc import Callable

import pytest

from app.biometrics.fingerprint import (
    compare,
    compare_many,
    deserialize_template,
    extract_template,
    serialize_template,
)


@pytest.mark.parametrize(
    ("function", "args"),
    [
        (extract_template, (b"",)),
        (compare, (None, None)),
        (compare_many, (None, [])),
        (serialize_template, (None,)),
        (deserialize_template, (b"",)),
    ],
)
def test_public_service_functions_are_importable_stubs(
    function: Callable[..., object], args: tuple[object, ...]
):
    with pytest.raises(NotImplementedError):
        function(*args)


def test_public_service_signatures_match_the_contract():
    assert tuple(inspect.signature(extract_template).parameters) == ("image",)
    assert tuple(inspect.signature(compare).parameters) == ("a", "b")
    assert tuple(inspect.signature(compare_many).parameters) == ("probe", "refs")
    assert tuple(inspect.signature(serialize_template).parameters) == ("t",)
    assert tuple(inspect.signature(deserialize_template).parameters) == ("data",)
