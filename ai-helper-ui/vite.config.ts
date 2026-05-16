import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Dev server: /api → http://localhost:8000 (ai-service)
// SSE 호환 필수 — proxy_buffering off 와 동일한 의도.
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      "/api": {
        target: "http://localhost:8000",
        changeOrigin: true,
      },
    },
  },
});
