// Vite build, dev-server and test settings.
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  // Enables React (JSX) support.
  plugins: [react()],

  server: {
    port: 5173,
    // In development, forwards /api calls to the FastAPI server on port 8000.
    // The browser then sees one origin, the same as in production behind Nginx.
    proxy: {
      "/api": "http://localhost:8000",
    },
  },

  // Vitest: runs the component tests in a simulated browser (jsdom).
  test: {
    environment: "jsdom",
    setupFiles: ["./src/test/setup.js"],
    css: false,
  },
});
