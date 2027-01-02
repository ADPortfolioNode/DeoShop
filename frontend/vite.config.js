import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Ports come from start.sh (DEOSHOP_BE_PORT / DEOSHOP_FE_PORT), which
// bumps +1 while the default is taken. Defaults keep the old behaviour.
const bePort = Number(process.env.DEOSHOP_BE_PORT || 5009);
const fePort = Number(process.env.DEOSHOP_FE_PORT || 3009);
const beHost = process.env.DEOSHOP_BE_HOST || "127.0.0.1";

export default defineConfig({
  plugins: [react()],
  // Bind 0.0.0.0 so the WiFi share link (LAN IP) and the local
  // 127.0.0.1 link both answer. Never print the loopback NAME: it can
  // resolve to ::1 where another app answers (Media lesson).
  // no-store so a rebuild never serves a stale index shell on
  // the WiFi link (nginx.prod.conf does the same in Docker).
  server: { host: "0.0.0.0", port: fePort, strictPort: true, headers: { "Cache-Control": "no-store" }, proxy: { "/api": `http://${beHost}:${bePort}` } },
  preview: { host: "0.0.0.0", port: fePort, strictPort: true, headers: { "Cache-Control": "no-store" }, proxy: { "/api": `http://${beHost}:${bePort}` } },
});
