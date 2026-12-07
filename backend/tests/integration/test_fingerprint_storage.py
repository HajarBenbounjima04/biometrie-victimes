import numpy as np

from app.biometrics.fingerprint import (
    FingerprintTemplate,
    deserialize_template,
    serialize_template,
)
from app.biometrics.fingerprint.template import TEMPLATE_VERSION
from app.storage.crypto import EncryptedBlob, decrypt_template, encrypt_template


def test_fingerprint_template_roundtrips_through_storage_encryption():
    rng = np.random.default_rng(42)
    template = FingerprintTemplate(
        version=TEMPLATE_VERSION,
        keypoints_xy=rng.uniform(0, 256, (12, 2)).astype(np.float32),
        descriptors=rng.random((12, 128), dtype=np.float32),
        width=256,
        height=256,
    )
    aad = b"fingerprint-test|fingerprint|1"

    serialized = serialize_template(template)
    assert isinstance(serialized, bytes)

    encrypted = encrypt_template(serialized, aad)
    assert isinstance(encrypted, EncryptedBlob)
    restored_bytes = decrypt_template(encrypted, aad)
    restored = deserialize_template(restored_bytes)

    assert restored.version == template.version
    assert (restored.width, restored.height) == (template.width, template.height)
    assert np.array_equal(restored.keypoints_xy, template.keypoints_xy)
    assert np.array_equal(restored.descriptors, template.descriptors)
