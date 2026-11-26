/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        navy: {
          900: '#0a192f',
          800: '#112240',
          700: '#1d3557',
        },
        teal: {
          600: '#0d9488',
          500: '#14b8a6',
          50: '#f0fdfa',
        },
      },
    },
  },
  plugins: [],
}
