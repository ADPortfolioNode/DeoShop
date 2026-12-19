import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Ports come from start.sh (DEOSHOP_BE_PORT / DEOSHOP_FE_PORT), which
// bumps +1 while the default is taken. Defaults keep the old behaviour.
const bePort = Number(process.env.DEOSHOP_BE_PORT || 5009);
const fePort = Number(process.env.DEOSHOP_FE_PORT || 3009);
const beHost = process.env.DEOSHOP_BE_HOST || "127.0.0.1";

export default defineConfig({
  plugins: [react()],
  // host 0.0.0.0 (not just 127.0.0.1) so the phone link start.sh prints —
  // http://<lan-ip>:<frontend-port> on the same WiFi — actually opens.
  // The backend itself still binds 127.0.0.1 (native) / stays inside the
  // container network (Docker); the phone reaches it only through this
  // /api proxy, so anyone on the same WiFi can use the app.
  server: { host: "0.0.0.0", port: fePort, strictPort: true, proxy: { "/api": `http://${beHost}:${bePort}` } },
  preview: { host: "0.0.0.0", port: fePort, strictPort: true, proxy: { "/api": `http://${beHost}:${bePort}` } },
});
