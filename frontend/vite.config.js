// Vite build and dev-server settings.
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
});
