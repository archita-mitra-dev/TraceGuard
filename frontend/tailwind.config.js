/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  darkMode: ["class", '[data-theme="dark"]'],
  theme: {
    extend: {
      colors: {
        bg: "var(--bg)", sidebar: "var(--sidebar)", surface: "var(--surface)",
        elevated: "var(--elevated)", line: "var(--border)",
        fg: "var(--text)", fg2: "var(--text-2)", fg3: "var(--text-3)",
        accent: "var(--accent)", "accent-hover": "var(--accent-hover)",
        critical: "var(--critical)", error: "var(--error)", warning: "var(--warning)",
        success: "var(--success)", info: "var(--info)",
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "monospace"],
      },
      fontSize: { "2xs": ["11px", "16px"], xs: ["12px", "16px"], sm: ["13px", "20px"] },
      borderRadius: { DEFAULT: "4px", md: "6px" },
    },
  },
  plugins: [],
};
