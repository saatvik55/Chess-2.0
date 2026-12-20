import type { Config } from "tailwindcss";

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        obsidian: "#0A0C10",
        slatePanel: "#131720",
        ivory: "#E8E2D5",
        slateIndigo: "#3B4256",
        gold: "#E5C07B",
        goldBright: "#F7D56E",
        famTime: "#22D3EE",
        famSpace: "#34D399",
        famVision: "#A78BFA",
        famBluff: "#FB7185",
      },
      fontFamily: {
        display: ['"Cinzel"', "Georgia", "serif"],
        sans: ['"Plus Jakarta Sans"', "system-ui", "sans-serif"],
        mono: ['"JetBrains Mono"', "ui-monospace", "monospace"],
      },
    },
  },
  plugins: [],
} satisfies Config;
