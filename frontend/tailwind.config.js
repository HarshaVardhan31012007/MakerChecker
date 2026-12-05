/** @type {import('tailwindcss').Config} */
export default {
  darkMode: ['class', '[data-theme="dark"]'],
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['-apple-system', 'BlinkMacSystemFont', '"Inter"', '"Segoe UI"', 'Roboto', 'Helvetica', 'Arial', 'sans-serif'],
        mono: ['"SF Mono"', 'ui-monospace', 'SFMono-Regular', '"Cascadia Mono"', 'Menlo', 'Consolas', 'monospace'],
      },
      colors: {
        canvas: 'var(--bg)',
        surface: 'var(--surface)',
        elevated: 'var(--surface-elevated)',
        recessed: 'var(--surface-alt)',
        ink: 'var(--text)',
        'ink-secondary': 'var(--text-secondary)',
        'ink-muted': 'var(--text-muted)',
        hairline: 'var(--border)',
        'hairline-strong': 'var(--border-strong)',
        accent: {
          DEFAULT: 'var(--primary)',
          hover: 'var(--primary-hover)',
          ink: 'var(--primary-ink)',
          soft: 'var(--primary-soft)',
        },
      },
      borderRadius: {
        DEFAULT: '6px',
        sm: '5px',
        xs: '4px',
      },
    },
  },
  plugins: [],
};
