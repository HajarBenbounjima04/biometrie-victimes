// frontend/src/crypto/keys.test.js
import { afterEach, describe, expect, it, vi } from "vitest";
import { deleteKeyPair, loadKeyPair, saveKeyPair } from "./idb.js";
import { exportPublicKeySpkiB64, generateOperatorKeyPair } from "./keys.js";

function createFakeIndexedDB() {
  const store = new Map();

  function makeReq(executor) {
    const req = { result: undefined, error: null, onsuccess: null, onerror: null };
    queueMicrotask(() => {
      try {
        req.result = executor();
        req.onsuccess?.();
      } catch (err) {
        req.error = err;
        req.onerror?.();
      }
    });
    return req;
  }

  return {
    open() {
      const db = {
        objectStoreNames: { contains: () => true },
        createObjectStore: () => {},
        close: () => {},
        transaction() {
          const tx = { oncomplete: null, onerror: null };
          return {
            objectStore() {
              return {
                put: (val) =>
                  makeReq(() => {
                    store.set(val.operatorId, val);
                    queueMicrotask(() => tx.oncomplete?.());
                    return val.operatorId;
                  }),
                get: (key) =>
                  makeReq(() => {
                    const found = store.get(key);
                    queueMicrotask(() => tx.oncomplete?.());
                    return found;
                  }),
                delete: (key) =>
                  makeReq(() => {
                    store.delete(key);
                    queueMicrotask(() => tx.oncomplete?.());
                  }),
              };
            },
          };
        },
      };
      return makeReq(() => db);
    },
  };
}

describe("WebCrypto keys & IndexedDB storage", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("generates a non-extractable ECDSA P-256 keypair and exports SPKI public key", async () => {
    const keyPair = await generateOperatorKeyPair();

    expect(keyPair.privateKey.extractable).toBe(false);
    expect(keyPair.publicKey.extractable).toBe(true);
    expect(keyPair.privateKey.algorithm.name).toBe("ECDSA");
    expect(keyPair.privateKey.algorithm.namedCurve).toBe("P-256");

    await expect(
      globalThis.crypto.subtle.exportKey("pkcs8", keyPair.privateKey)
    ).rejects.toThrow();

    const spkiB64 = await exportPublicKeySpkiB64(keyPair.publicKey);
    expect(typeof spkiB64).toBe("string");
    expect(spkiB64.length).toBeGreaterThan(40);
    expect(() => atob(spkiB64)).not.toThrow();
  });

  it("stores, loads, and deletes CryptoKeyPair in IndexedDB by operatorId", async () => {
    vi.stubGlobal("indexedDB", createFakeIndexedDB());
    const keyPair = await generateOperatorKeyPair();

    await saveKeyPair("op-42", keyPair);
    const loaded = await loadKeyPair("op-42");
    expect(loaded).toBe(keyPair);

    await deleteKeyPair("op-42");
    expect(await loadKeyPair("op-42")).toBeNull();
  });
});
