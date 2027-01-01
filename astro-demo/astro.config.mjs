import { defineConfig } from "astro/config";

// Static output only. This demo is never deployed from this branch.
// Clean URLs are the migrated routes. Old .html paths are checked separately.
export default defineConfig({
  output: "static",
  trailingSlash: "never",
  server: {
    host: "127.0.0.1",
    port: 4321,
  },
});
