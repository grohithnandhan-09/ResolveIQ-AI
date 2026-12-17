/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
        mono: ['JetBrains Mono', 'monospace'],
      },
      colors: {
        navy: {
          950: '#070B14',
          900: '#0B1120',
          800: '#11192C',
          700: '#18233C',
        },
      },
      boxShadow: {
        glow: '0 0 30px -8px rgba(59, 130, 246, 0.35)',
        violetGlow: '0 0 30px -8px rgba(139, 92, 246, 0.35)',
      },
    },
  },
  plugins: [],
}
