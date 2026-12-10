import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{js,ts,jsx,tsx,mdx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: [
          "Plus Jakarta Sans",
          "Inter",
          "Segoe UI",
          "Nirmala UI",
          "Noto Sans Telugu",
          "system-ui",
          "sans-serif",
        ],
      },
      colors: {
        canvas: "#FAF8F5",
        brand: {
          50: "#EEF4FF",
          100: "#DBE7FF",
          200: "#BFD4FF",
          500: "#2563EB",
          600: "#1D4ED8",
          700: "#1E3A8A",
          900: "#0F1E4A",
        },
        saffron: {
          50: "#FFFBEB",
          100: "#FEF3C7",
          400: "#FBBF24",
          500: "#F59E0B",
          600: "#D97706",
          700: "#B45309",
        },
      },
      boxShadow: {
        card: "0 1px 3px rgba(15, 23, 42, 0.06), 0 8px 24px -8px rgba(15, 23, 42, 0.08)",
        "card-hover":
          "0 4px 12px rgba(15, 23, 42, 0.08), 0 20px 36px -12px rgba(30, 58, 138, 0.16)",
        dock: "0 14px 40px -12px rgba(15, 30, 74, 0.16)",
      },
    },
  },
  plugins: [],
};

export default config;
