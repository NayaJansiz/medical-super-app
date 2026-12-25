/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        // White pages, a beige frame, black, and one blue. Blue means "you can act on this" or "on".
        night: { DEFAULT: "#12100d", muted: "#cfc5b4" },
        ink: { DEFAULT: "#16130f", muted: "#5f574b" },
        sand: "#f3ecdf",
        beige: { DEFAULT: "#e9dcc5", light: "#f6eddd" },
        paper: "#ffffff",
        line: "#dccfba",
        // Edges of boxes to type in: 3:1 against sand and paper.
        edge: "#857a67",
        accent: { DEFAULT: "#1f4fe0", dark: "#183fb5" },
      },
      fontFamily: {
        // Geist has no Arabic letters, so those come from IBM Plex.
        sans: [
          '"Geist Variable"',
          '"IBM Plex Sans Arabic"',
          "system-ui",
          "sans-serif",
        ],
      },
    },
  },
  plugins: [],
};
