// Runs before every frontend test.
import "@testing-library/jest-dom/vitest";
import { cleanup, configure } from "@testing-library/react";
import { afterEach } from "vitest";

// Pages are lazy-loaded, which can take longer than the default 1 s on a busy machine (e.g. CI).
configure({ asyncUtilTimeout: 5000 });

// Removes the rendered page after each test, so tests never see each other's elements.
afterEach(() => cleanup());

// jsdom has no ResizeObserver; Recharts' ResponsiveContainer needs one.
globalThis.ResizeObserver = class {
  observe() {}
  unobserve() {}
  disconnect() {}
};

// jsdom does not implement scrolling; the app scrolls to the top on page change.
window.scrollTo = () => {};
