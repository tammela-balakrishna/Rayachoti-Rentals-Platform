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
        canvas: "#F5F8F7",
        brand: {
          50: "#ECFDF5",
          100: "#D1FAE5",
          200: "#A7F3D0",
          500: "#059669",
          600: "#047857",
          700: "#065F46",
          900: "#102A2A",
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
