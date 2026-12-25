// Registers jest-dom's matchers (toBeInTheDocument, toBeDisabled, ...) on
// Vitest's `expect`. Loaded via vite.config.ts `test.setupFiles`.
import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach, beforeEach } from "vitest";

// With `globals: false`, Testing Library does not auto-register cleanup, so
// unmount rendered trees between tests to avoid duplicate matches.
afterEach(() => cleanup());

// Node 25 ships an experimental global `localStorage` that shadows jsdom's and
// whose methods throw without a backing file. Install a simple in-memory
// Storage so the app's token helpers work under test.
class MemoryStorage implements Storage {
  private store = new Map<string, string>();
  get length(): number {
    return this.store.size;
  }
  clear(): void {
    this.store.clear();
  }
  getItem(key: string): string | null {
    return this.store.has(key) ? (this.store.get(key) as string) : null;
  }
  key(index: number): string | null {
    return Array.from(this.store.keys())[index] ?? null;
  }
  removeItem(key: string): void {
    this.store.delete(key);
  }
  setItem(key: string, value: string): void {
    this.store.set(key, String(value));
  }
}

Object.defineProperty(globalThis, "localStorage", {
  configurable: true,
  value: new MemoryStorage(),
});

beforeEach(() => localStorage.clear());
