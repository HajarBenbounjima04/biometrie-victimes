// frontend/src/crypto/sign.test.js
import { describe, expect, it } from "vitest";
import { exportPublicKeySpkiB64, generateOperatorKeyPair } from "./keys.js";
import { buildChallengeMessage, signChallenge } from "./sign.js";

function fromBase64Url(b64url) {
  const base64 = b64url.replace(/-/g, "+").replace(/_/g, "/");
  const padded = base64.padEnd(base64.length + ((4 - (base64.length % 4)) % 4), "=");
  const binary = atob(padded);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i += 1) {
    bytes[i] = binary.charCodeAt(i);
  }
  return bytes;
}

describe("WebCrypto challenge signing (T12.F3 & T12.F5)", () => {
  it("produces a 64-byte r||s base64url signature verifiable with crypto.subtle.verify", async () => {
    const keyPair = await generateOperatorKeyPair();
    const spki = await exportPublicKeySpkiB64(keyPair.publicKey);
    expect(spki.length).toBeGreaterThan(40);

    const nonce = "nonce-abc-123";
    const timestamp = "1765329600";
    const method = "post";
    const path = "/subjects/SUBJ_001/revoke";

    const sigB64Url = await signChallenge(
      nonce,
      timestamp,
      method,
      path,
      keyPair.privateKey
    );

    expect(sigB64Url).not.toMatch(/[+/=]/);
    const rawSig = fromBase64Url(sigB64Url);
    expect(rawSig.length).toBe(64);

    const message = buildChallengeMessage(nonce, timestamp, method, path);
    expect(message).toBe("nonce-abc-123|1765329600|POST|/subjects/SUBJ_001/revoke");

    const isValid = await globalThis.crypto.subtle.verify(
      { name: "ECDSA", hash: "SHA-256" },
      keyPair.publicKey,
      rawSig,
      new TextEncoder().encode(message)
    );
    expect(isValid).toBe(true);
  });
});
