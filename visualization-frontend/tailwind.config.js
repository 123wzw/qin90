/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        'deep-sea': '#0A2463',
        'molecule-orange': '#FF6B35',
        'deep-space': '#1A1A2E',
        'cyber-teal': '#00D4FF',
        'synonymous': '#2ECC71',
        'missense': '#FFB800',
        'nonsense': '#E74C3C',
        'splice': '#9B59B6',
      },
      fontFamily: {
        mono: ['JetBrains Mono', 'Fira Code', 'monospace'],
        sans: ['Inter', 'system-ui', 'sans-serif'],
      },
    },
  },
  plugins: [],
};
