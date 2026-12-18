import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The backend defaults to port 8001 because port 8000 is often used by other tools.
// Override with BACKEND_URL if your backend runs elsewhere.
const backend = process.env.BACKEND_URL || "http://127.0.0.1:8001";

export default defineConfig({
  plugins: [react()],
  server: {
    host: "127.0.0.1",
    port: 5173,
    strictPort: true,
    proxy: {
      "/api": backend,
      "/media": backend,
    },
  },
});
