/** @type {import('tailwindcss').Config} */
export default {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        ink: {
          900: "#070a0f",
          800: "#0b1018",
          700: "#111826",
          600: "#1a2435",
          500: "#26334a",
        },
        pulse: {
          DEFAULT: "#22d3ee",
          glow: "#06b6d4",
        },
      },
      fontFamily: {
        mono: ["ui-monospace", "SFMono-Regular", "Menlo", "monospace"],
      },
      keyframes: {
        beat: {
          "0%, 100%": { transform: "scale(1)" },
          "30%": { transform: "scale(1.06)" },
        },
        shimmer: {
          "0%": { opacity: "0.4" },
          "50%": { opacity: "1" },
          "100%": { opacity: "0.4" },
        },
      },
      animation: {
        beat: "beat 0.8s ease-in-out",
        shimmer: "shimmer 1.6s ease-in-out infinite",
      },
    },
  },
  plugins: [],
};
