// frontend/src/crypto/idb.js
/**
 * Utilitaire IndexedDB sans dépendance pour stocker la paire CryptoKeyPair par opérateur.
 */

const DB_NAME = "biometrie-crypto";
const STORE_NAME = "operator_keys";
const DB_VERSION = 1;

function openDatabase() {
  return new Promise((resolve, reject) => {
    if (!globalThis.indexedDB) {
      reject(new Error("IndexedDB est indisponible dans ce navigateur."));
      return;
    }

    const request = globalThis.indexedDB.open(DB_NAME, DB_VERSION);

    request.onupgradeneeded = () => {
      const db = request.result;
      if (!db.objectStoreNames.contains(STORE_NAME)) {
        db.createObjectStore(STORE_NAME, { keyPath: "operatorId" });
      }
    };

    request.onsuccess = () => resolve(request.result);
    request.onerror = () =>
      reject(request.error || new Error("Impossible d'ouvrir IndexedDB."));
  });
}

export async function saveKeyPair(operatorId, keyPair) {
  const db = await openDatabase();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE_NAME, "readwrite");
    const store = tx.objectStore(STORE_NAME);
    const req = store.put({
      operatorId,
      keyPair,
      updatedAt: new Date().toISOString(),
    });
    req.onsuccess = () => resolve();
    req.onerror = () => reject(req.error || new Error("Échec d'écriture IndexedDB."));
    tx.oncomplete = () => db.close();
    tx.onerror = () => db.close();
  });
}

export async function loadKeyPair(operatorId) {
  const db = await openDatabase();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE_NAME, "readonly");
    const store = tx.objectStore(STORE_NAME);
    const req = store.get(operatorId);
    req.onsuccess = () => resolve(req.result?.keyPair ?? null);
    req.onerror = () => reject(req.error || new Error("Échec de lecture IndexedDB."));
    tx.oncomplete = () => db.close();
    tx.onerror = () => db.close();
  });
}

export async function deleteKeyPair(operatorId) {
  const db = await openDatabase();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE_NAME, "readwrite");
    const store = tx.objectStore(STORE_NAME);
    const req = store.delete(operatorId);
    req.onsuccess = () => resolve();
    req.onerror = () => reject(req.error || new Error("Échec de suppression IndexedDB."));
    tx.oncomplete = () => db.close();
    tx.onerror = () => db.close();
  });
}
