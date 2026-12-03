import '@testing-library/jest-dom';
import { cleanup } from '@testing-library/react';
import { afterEach } from 'vitest';

if (typeof window !== 'undefined') {
  if (!window.ResizeObserver) {
    window.ResizeObserver = class ResizeObserver {
      observe() {}
      unobserve() {}
      disconnect() {}
    };
  }

  // Node 25+ exposes a global `localStorage` getter that is undefined without --localstorage-file.
  // Ensure a standard in-memory Storage implementation is available for jsdom tests.
  const hasWorkingStorage = (() => {
    try {
      return typeof window.localStorage !== 'undefined' && typeof window.localStorage.getItem === 'function';
    } catch {
      return false;
    }
  })();

  if (!hasWorkingStorage) {
    let store = {};
    const memoryStorage = {
      getItem: (key) => (Object.prototype.hasOwnProperty.call(store, key) ? store[key] : null),
      setItem: (key, value) => {
        store[String(key)] = String(value);
      },
      removeItem: (key) => {
        delete store[String(key)];
      },
      clear: () => {
        store = {};
      },
      key: (index) => Object.keys(store)[index] ?? null,
      get length() {
        return Object.keys(store).length;
      },
    };
    Object.defineProperty(window, 'localStorage', { value: memoryStorage, configurable: true, writable: true });
    Object.defineProperty(globalThis, 'localStorage', { value: memoryStorage, configurable: true, writable: true });
  }
}

afterEach(() => {
  cleanup();
  localStorage.clear();
});
