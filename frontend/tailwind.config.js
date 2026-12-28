/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        // FinSight dark financial terminal palette
        surface: {
          base:     '#050a14',   // deepest background
          DEFAULT:  '#0d1424',   // primary surface (cards, panels)
          elevated: '#111d31',   // elevated panels, dropdowns
          hover:    '#162238',   // hover state
          border:   '#1e3a5f',   // borders
        },
        brand: {
          DEFAULT: '#2563eb',
          light:   '#3b82f6',
          glow:    '#60a5fa',
        },
        risk: {
          critical: '#ef4444',
          high:     '#f97316',
          elevated: '#f59e0b',
          low:      '#10b981',
          none:     '#6b7280',
        },
        text: {
          primary:   '#e2e8f0',
          secondary: '#94a3b8',
          muted:     '#475569',
          accent:    '#38bdf8',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
        mono: ['JetBrains Mono', 'Fira Code', 'monospace'],
      },
      fontSize: {
        '2xs': ['0.65rem', { lineHeight: '1rem' }],
      },
      boxShadow: {
        'glow-blue':     '0 0 20px rgba(37, 99, 235, 0.3)',
        'glow-critical': '0 0 20px rgba(239, 68, 68, 0.3)',
        'panel':         '0 4px 24px rgba(0, 0, 0, 0.5)',
      },
      animation: {
        'pulse-slow':   'pulse 3s cubic-bezier(0.4, 0, 0.6, 1) infinite',
        'slide-in':     'slideIn 0.2s ease-out',
        'fade-in':      'fadeIn 0.3s ease-out',
      },
      keyframes: {
        slideIn: {
          '0%':   { transform: 'translateY(-8px)', opacity: '0' },
          '100%': { transform: 'translateY(0)',    opacity: '1' },
        },
        fadeIn: {
          '0%':   { opacity: '0' },
          '100%': { opacity: '1' },
        },
      },
    },
  },
  plugins: [],
}
