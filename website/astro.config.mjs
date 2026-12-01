// The site is served from GitHub Pages at https://adam-yung.github.io/TermTube, so every URL sits under /TermTube.
import tailwindcss from "@tailwindcss/vite";
import { defineConfig } from "astro/config";

export default defineConfig({
  site: "https://adam-yung.github.io",
  base: "/TermTube",
  vite: { plugins: [tailwindcss()] },
});
