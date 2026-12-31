"use client";

import type { FormEvent, ReactNode } from "react";
import { createContext, useContext, useEffect, useState } from "react";
import { deriveKey, fits, forgetKey, readFile, readLock, saveKey, savedKey } from "@/lib/vault";

const Key = createContext<CryptoKey | null>(null);

type State = "opening" | "locked" | "empty" | "unreachable" | CryptoKey;

/** Shows its children only once the right password has been given on this device. */
export function Vault({ children }: { children: ReactNode }) {
  const [state, setState] = useState<State>("opening");

  useEffect(() => {
    (async () => {
      const lock = await readLock();
      if (!lock) return setState("empty");
      const key = await savedKey();
      setState(key && (await fits(key, lock)) ? key : "locked");
    })().catch(() => setState("unreachable"));
  }, []);

  if (state === "opening") return <Message title="Opening…" />;
  if (state === "empty") return <Message title="No brief yet" text="The first one appears here after the first daily run." />;
  if (state === "unreachable") {
    return <Message title="Can't load the brief" text="Check your connection, then open this page again." />;
  }
  if (state === "locked") return <PasswordForm onOpen={setState} />;
  return <Key value={state}>{children}</Key>;
}

function PasswordForm({ onOpen }: { onOpen: (key: CryptoKey) => void }) {
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setProblem("");
    try {
      const lock = await readLock();
      const key = lock && (await deriveKey(password, lock));
      if (key && (await fits(key, lock))) {
        await saveKey(key);
        return onOpen(key);
      }
      setProblem("That password isn't right. Try again.");
    } catch {
      setProblem("The password couldn't be checked. Check your connection and try again.");
    }
    setBusy(false);
  }

  return (
    <header className="masthead">
      <h1>This brief is private</h1>
      <form className="unlock" onSubmit={submit}>
        <label htmlFor="password">Password</label>
        <input
          id="password"
          type="password"
          autoComplete="current-password"
          required
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          aria-describedby="problem"
        />
        <button disabled={busy}>{busy ? "Opening…" : "Open"}</button>
        <p id="problem" className="problem" role="alert">
          {problem}
        </p>
      </form>
      <p className="lede">This device stays unlocked after the first time.</p>
    </header>
  );
}

export function LockButton() {
  return (
    <button
      onClick={async () => {
        await forgetKey();
        location.reload();
      }}
    >
      Lock this device
    </button>
  );
}

/** One locked file: undefined while it loads, null if it can't be opened. */
export function usePrivate<T>(name: string | null): T | null | undefined {
  const key = useContext(Key);
  const [file, setFile] = useState<{ name: string; value: T | null }>();
  useEffect(() => {
    if (!key || !name) return;
    let current = true;
    readFile<T>(key, name)
      .catch(() => null)
      .then((value) => current && setFile({ name, value }));
    return () => {
      current = false;
    };
  }, [key, name]);
  return file && file.name === name ? file.value : undefined;
}

export function Message({ title, text }: { title: string; text?: string }) {
  return (
    <header className="masthead" aria-live="polite">
      <h1>{title}</h1>
      {text && <p className="lede">{text}</p>}
    </header>
  );
}

/** What to show in place of a file that isn't there yet, or can't be opened. */
export function Waiting({ failed }: { failed: boolean }) {
  return failed ? (
    <Message title="Can't load this page" text="Check your connection, then open it again." />
  ) : (
    <Message title="Opening…" />
  );
}
