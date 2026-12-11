// frontend/scripts/generate_webcrypto_vector.mjs
/**
 * Génère un vecteur de test WebCrypto ECDSA P-256 (SPKI base64, message, signature r||s base64url)
 * à transmettre à M1 pour backend/tests/integration/test_webcrypto_vector.py (T12.6).
 */

import { exportPublicKeySpkiB64, generateOperatorKeyPair } from "../src/crypto/keys.js";
import { buildChallengeMessage, signChallenge } from "../src/crypto/sign.js";

const keyPair = await generateOperatorKeyPair();
const pubkeySpkiB64 = await exportPublicKeySpkiB64(keyPair.publicKey);

const nonce = "vector-nonce-0001";
const timestamp = String(Math.floor(Date.now() / 1000));
const method = "POST";
const path = "/subjects";

const message = buildChallengeMessage(nonce, timestamp, method, path);
const signatureB64Url = await signChallenge(
  nonce,
  timestamp,
  method,
  path,
  keyPair.privateKey
);

console.log(
  JSON.stringify(
    {
      pubkey_spki_b64: pubkeySpkiB64,
      message,
      signature_b64url: signatureB64Url,
    },
    null,
    2
  )
);
