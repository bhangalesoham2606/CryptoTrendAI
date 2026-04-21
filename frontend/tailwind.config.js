/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        // Design system – dark navy palette
        navy: {
          950: '#020817',
          900: '#0a0f1e',
          800: '#0d1526',
          700: '#111d35',
          600: '#1a2744',
        },
        // Signal colors
        buy:  { DEFAULT: '#10b981', light: '#34d399', dark: '#059669' },
        sell: { DEFAULT: '#ef4444', light: '#f87171', dark: '#dc2626' },
        hold: { DEFAULT: '#f59e0b', light: '#fbbf24', dark: '#d97706' },
        // Accent
        brand: { DEFAULT: '#6366f1', light: '#818cf8', dark: '#4f46e5' },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
        mono: ['JetBrains Mono', 'monospace'],
      },
      backgroundImage: {
        'grid-pattern': "url(\"data:image/svg+xml,%3csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32' width='32' height='32' fill='none' stroke='rgb(255 255 255 / 0.04)'%3e%3cpath d='M0 .5H31.5V32'/%3e%3c/svg%3e\")",
      },
      animation: {
        'pulse-slow': 'pulse 3s cubic-bezier(0.4, 0, 0.6, 1) infinite',
        'fade-in':    'fadeIn 0.5s ease-in-out',
        'slide-up':   'slideUp 0.4s ease-out',
      },
      keyframes: {
        fadeIn:  { '0%': { opacity: 0 }, '100%': { opacity: 1 } },
        slideUp: { '0%': { opacity: 0, transform: 'translateY(16px)' }, '100%': { opacity: 1, transform: 'translateY(0)' } },
      },
      boxShadow: {
        'glow-buy':   '0 0 20px rgba(16, 185, 129, 0.25)',
        'glow-sell':  '0 0 20px rgba(239, 68, 68, 0.25)',
        'glow-hold':  '0 0 20px rgba(245, 158, 11, 0.25)',
        'glow-brand': '0 0 20px rgba(99, 102, 241, 0.30)',
      },
    },
  },
  plugins: [],
}
