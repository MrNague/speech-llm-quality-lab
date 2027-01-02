import { useSyncExternalStore } from "react";

// index.html sets the class before the first paint. This module changes it afterwards.
const root = document.documentElement;
const listeners = new Set();
const isDark = () => root.classList.contains("dark");

function subscribe(listener) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function toggleTheme() {
  root.classList.toggle("dark");
  try {
    localStorage.theme = isDark() ? "dark" : "light";
  } catch {
    // Storage is blocked: the choice lasts until the page is closed.
  }
  listeners.forEach((listener) => listener());
}

export const useDark = () => useSyncExternalStore(subscribe, isDark);
