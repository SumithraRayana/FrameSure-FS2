/// <reference types="vitest/config" />
import react from "@vitejs/plugin-react";
import { defineConfig, loadEnv } from "vite";

// In development the browser talks to Vite (port 5173) and Vite forwards
// /api/* to the FastAPI server, removing the /api prefix. In Docker, nginx
// does exactly the same job (see frontend/nginx.conf).
export default defineConfig(({ mode }) => {
  const apiTarget = loadEnv(mode, ".", "VITE_").VITE_API_PROXY_TARGET ?? "http://localhost:8000";
  const proxy = {
    "/api": { target: apiTarget, changeOrigin: true, rewrite: (path: string) => path.replace(/^\/api/, "") },
  };
  return {
    plugins: [react()],
    server: { port: 5173, proxy },
    preview: { port: 4173, proxy },      // `npm run preview` serves the production build the same way
    test: {
      environment: "jsdom",
      globals: true,
      setupFiles: ["./src/test/setup.ts"],
      css: false,
    },
  };
});
