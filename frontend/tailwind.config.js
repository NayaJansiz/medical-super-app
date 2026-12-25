/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        // White text on 600 and darker, and 700 on 50 or 100, pass WCAG AA.
        brand: {
          50: "#edf6f2",
          100: "#d3e9e0",
          200: "#a9d3c4",
          600: "#0b6b55",
          700: "#095545",
          900: "#0c3a31",
        },
        page: "#f3f7f5",
      },
      fontFamily: {
        // One family that covers both Latin and Arabic.
        sans: ['"Readex Pro Variable"', "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
};
