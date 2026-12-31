/**
 * Centralized Theme Management System — Reads CSS Variables Dynamically
 */

const ThemeManager = {
  STORAGE_KEY: 'msme_bi_theme',

  getSavedTheme() {
    const saved = localStorage.getItem(this.STORAGE_KEY);
    return saved === 'dark' ? 'dark' : 'light';
  },

  getCurrentTheme() {
    return document.documentElement.getAttribute('data-theme') === 'dark' ? 'dark' : 'light';
  },

  isDark() {
    return this.getCurrentTheme() === 'dark';
  },

  init() {
    this.apply(this.getSavedTheme(), false);
  },

  toggle() {
    const next = this.isDark() ? 'light' : 'dark';
    this.apply(next, true);
  },

  setTheme(theme) {
    this.apply(theme === 'dark' ? 'dark' : 'light', true);
  },

  apply(theme, redrawCharts = true) {
    const resolved = theme === 'dark' ? 'dark' : 'light';
    document.documentElement.setAttribute('data-theme', resolved);
    localStorage.setItem(this.STORAGE_KEY, resolved);
    this.syncToggleUI(resolved);

    if (redrawCharts && typeof ChartHelpers !== 'undefined') {
      ChartHelpers.updateAllThemes();
    }
    if (typeof lucide !== 'undefined') {
      lucide.createIcons();
    }
  },

  syncToggleUI(resolved) {
    const lightChip = document.getElementById('theme-chip-light');
    const darkChip = document.getElementById('theme-chip-dark');
    if (lightChip && darkChip) {
      lightChip.classList.toggle('active-light', resolved === 'light');
      darkChip.classList.toggle('active-dark', resolved === 'dark');
    }
  },

  cssVar(name, fallback = '') {
    const val = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
    return val || fallback;
  },

  hexToRgba(hex, alpha) {
    const clean = String(hex || '').replace('#', '');
    if (clean.length === 3) {
      const r = parseInt(clean[0] + clean[0], 16);
      const g = parseInt(clean[1] + clean[1], 16);
      const b = parseInt(clean[2] + clean[2], 16);
      return `rgba(${r}, ${g}, ${b}, ${alpha})`;
    }
    if (clean.length === 6) {
      const r = parseInt(clean.slice(0, 2), 16);
      const g = parseInt(clean.slice(2, 4), 16);
      const b = parseInt(clean.slice(4, 6), 16);
      return `rgba(${r}, ${g}, ${b}, ${alpha})`;
    }
    return hex;
  },

  getChartPalette() {
    const primary = this.cssVar('--primary');
    const primaryHover = this.cssVar('--primary-hover');
    const warning = this.cssVar('--warning');
    const success = this.cssVar('--success');
    const urgent = this.cssVar('--urgent');
    const accent = this.cssVar('--accent', warning);
    const textMain = this.cssVar('--text');
    const textSecondary = this.cssVar('--text-secondary', textMain);
    const gridColor = this.cssVar('--border');
    const cardBg = this.cssVar('--bg-card', this.cssVar('--background'));

    return {
      dark: this.isDark(),
      primary,
      primaryFillTop: this.hexToRgba(primary, 0.1),
      primaryFillBottom: this.hexToRgba(primary, 0.1),
      secondary: accent,
      secondarySoft: this.hexToRgba(accent, 0.14),
      teal: success,
      danger: urgent,
      warning,
      success,
      textMain,
      textSecondary,
      gridColor,
      cardBg,
      tooltipBg: this.isDark() ? this.cssVar('--background') : textMain,
      tooltipBorder: primaryHover,
      doughnutPalette: [primary, accent, success, urgent, warning, textSecondary],
    };
  },
};
