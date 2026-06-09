import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// 把 /api 与 /health 代理到后端，避免跨域；Tauri 打包时同样可用
export default defineConfig({
  plugins: [react()],
  server: {
    port: 4396,
    proxy: {
      "/api": "http://127.0.0.1:8000",
      "/health": "http://127.0.0.1:8000",
    },
  },
});
