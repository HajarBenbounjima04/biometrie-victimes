from dataclasses import FrozenInstanceError

import pytest

from app.biometrics.fingerprint import FingerprintTemplate, Minutia


def test_fingerprint_template_is_frozen_and_keeps_its_fields():
    minutia = Minutia(x=10, y=20, angle=1.5, kind="Termination")
    template = FingerprintTemplate(
        version=1,
        minutiae=(minutia,),
        width=256,
        height=256,
    )

    assert template.minutiae == (minutia,)
    assert (template.width, template.height) == (256, 256)
    with pytest.raises(FrozenInstanceError):
        setattr(template, "version", 2)
