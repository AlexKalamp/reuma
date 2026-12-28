import { defineConfig } from "vitest/config";

export default defineConfig({
  base: "/reuma/",
  build: {
    rolldownOptions: {
      input: ["index.html", "el/index.html", "method/index.html", "el/method/index.html"],
    },
  },
  test: { environment: "jsdom" },
});
