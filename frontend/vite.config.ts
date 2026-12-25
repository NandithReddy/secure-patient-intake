import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      // Forward /api/* to the FastAPI service. With this proxy in place the
      // frontend needs no VITE_API_URL in development, and the browser makes
      // same-origin requests, so CORS never enters the picture.
      "/api": {
        // 127.0.0.1, not localhost: Node resolves "localhost" to IPv6 (::1)
        // first, but uvicorn binds IPv4, so the proxy would miss it in CI.
        // VITE_PROXY_TARGET overrides it (the Docker dev stack points it at the
        // backend service: http://backend:8000).
        target: process.env.VITE_PROXY_TARGET ?? "http://127.0.0.1:8000",
        changeOrigin: true,
      },
    },
  },
  build: {
    rollupOptions: {
      output: {
        // Recharts + framer-motion dominate the bundle. Splitting them keeps
        // the app chunk small enough to parse quickly on a cold load.
        manualChunks: {
          charts: ["recharts"],
          motion: ["framer-motion"],
        },
      },
    },
  },
  test: {
    environment: "jsdom",
    globals: false,
    setupFiles: ["./src/setupTests.ts"],
    css: false,
    include: ["src/**/*.{test,spec}.{ts,tsx}"],
  },
});
