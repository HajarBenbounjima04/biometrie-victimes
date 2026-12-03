# backend/tests/biometrics/test_errors.py
import pytest

from app.biometrics.errors import (
    FACE_ACQUISITION_CODES,
    FACE_BLURRY,
    FACE_MODEL_UNAVAILABLE,
    FACE_TEMPLATE_INVALID,
    AcquisitionError,
    ModelUnavailableError,
    TemplateError,
)


def test_acquisition_error_carries_code_and_message():
    err = AcquisitionError(FACE_BLURRY, "sharpness 12.0 < 50.0")
    assert err.code == "FACE_BLURRY"
    assert err.message == "sharpness 12.0 < 50.0"
    assert str(err) == "FACE_BLURRY"  # le message technique n'apparaît pas dans str()


def test_message_is_optional():
    assert AcquisitionError(FACE_BLURRY).message == ""


def test_technical_errors_are_not_acquisition_errors():
    assert not issubclass(ModelUnavailableError, AcquisitionError)
    assert not issubclass(TemplateError, AcquisitionError)
    assert ModelUnavailableError("x").code == FACE_MODEL_UNAVAILABLE
    assert TemplateError("x").code == FACE_TEMPLATE_INVALID


def test_face_codes_are_the_ones_of_the_contract():
    assert FACE_ACQUISITION_CODES == {
        "FACE_DECODE_ERROR",
        "FACE_TOO_LARGE",
        "FACE_TOO_SMALL",
        "FACE_NONE",
        "FACE_MULTIPLE",
        "FACE_BLURRY",
        "FACE_LOW_CONFIDENCE",
    }


def test_errors_can_be_raised_and_caught():
    with pytest.raises(AcquisitionError) as exc:
        raise AcquisitionError("FACE_NONE")
    assert exc.value.code == "FACE_NONE"
