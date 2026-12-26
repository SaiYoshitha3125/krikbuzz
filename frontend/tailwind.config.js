/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "system-ui", "sans-serif"],
        display: ["Space Grotesk", "Inter", "sans-serif"],
      },
      colors: {
        stadium: {
          bg: "#070b14",
          surface: "#0d1424",
          emerald: "#10b981",
          lime: "#a3e635",
        },
      },
    },
  },
  plugins: [],
};
