import type { Config } from 'tailwindcss'
export default {
  darkMode: ['class', '[data-theme="dark"]'],
  content: ['./index.html', './src/**/*.{vue,ts,js}'],
  theme: {
    extend: {
      fontFamily: { sans: ['Aspekta', 'system-ui', 'sans-serif'], mono: ['DM Mono', 'ui-monospace', 'monospace'] },
      borderRadius: { xl: '28px', '2xl': '28px' },
      colors: {
        acc: 'var(--acc)',
        ink: 'var(--ink)',
        mut: 'var(--mut)',
        line: 'var(--line)',
        canvas: 'var(--bg)',
        card: 'var(--card)',
      },
    },
  },
  plugins: [],
} satisfies Config
