import { defineConfig } from "astro/config";

// Static output only. This demo is never deployed from this branch.
export default defineConfig({
  output: "static",
  trailingSlash: "never",
  server: {
    host: "127.0.0.1",
    port: 4321,
  },
});
