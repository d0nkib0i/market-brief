// Opens the files that brief/vault.py locks. Everything happens in this browser:
// the password is never sent anywhere.

const DATA = `${process.env.NEXT_PUBLIC_BASE_PATH}/data/`;

// GitHub Pages lets browsers keep a file for 10 minutes. After a password
// change, an old lock would refuse the new password, so always ask for the latest.
const LATEST: RequestInit = { cache: "no-cache" };

interface Lock {
  salt: string;
  iterations: number;
  check: string; // a known word, locked with the right key
}

/** null means that no brief has been made yet. */
export async function readLock(): Promise<Lock | null> {
  const response = await fetch(`${DATA}lock.json`, LATEST);
  if (response.status === 404) return null;
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return response.json();
}

export async function deriveKey(password: string, lock: Lock): Promise<CryptoKey> {
  const text = new TextEncoder().encode(password.trim().normalize("NFC"));
  const base = await crypto.subtle.importKey("raw", text, "PBKDF2", false, ["deriveKey"]);
  return crypto.subtle.deriveKey(
    { name: "PBKDF2", hash: "SHA-256", salt: bytes(lock.salt), iterations: lock.iterations },
    base,
    { name: "AES-GCM", length: 256 },
    false, // the key can be used on this device but not read or copied
    ["decrypt"],
  );
}

export async function fits(key: CryptoKey, lock: Lock): Promise<boolean> {
  return decrypt(key, bytes(lock.check)).then(
    () => true,
    () => false,
  );
}

export async function readFile<T>(key: CryptoKey, name: string): Promise<T> {
  const response = await fetch(`${DATA}${name}.enc`, LATEST);
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  const plain = await decrypt(key, new Uint8Array(await response.arrayBuffer()));
  return JSON.parse(new TextDecoder().decode(plain));
}

function decrypt(key: CryptoKey, data: Uint8Array<ArrayBuffer>): Promise<ArrayBuffer> {
  return crypto.subtle.decrypt({ name: "AES-GCM", iv: data.slice(0, 12) }, key, data.slice(12));
}

function bytes(base64: string): Uint8Array<ArrayBuffer> {
  return Uint8Array.from(atob(base64), (c) => c.charCodeAt(0));
}

// The key is remembered on this device, so the password is only typed once.

export const savedKey = () => store<CryptoKey | undefined>("readonly", (s) => s.get("key")).catch(() => undefined);
export const saveKey = (key: CryptoKey) => store("readwrite", (s) => s.put(key, "key")).catch(() => {});
export const forgetKey = () => store("readwrite", (s) => s.delete("key")).catch(() => {});

function store<T>(mode: IDBTransactionMode, action: (s: IDBObjectStore) => IDBRequest): Promise<T> {
  return new Promise((resolve, reject) => {
    const opening = indexedDB.open("market-brief", 1);
    opening.onupgradeneeded = () => opening.result.createObjectStore("keys");
    opening.onerror = () => reject(opening.error);
    opening.onsuccess = () => {
      const request = action(opening.result.transaction("keys", mode).objectStore("keys"));
      request.onsuccess = () => resolve(request.result);
      request.onerror = () => reject(request.error);
    };
  });
}
