/**
 * Page: Platform Settings (Theme, Currency Info, and Dataset Controls)
 */

const SettingsPage = {
  async render(container) {
    container.innerHTML = renderLoading('Loading system settings...');
    try {
      const health = await Api.getHealth();
      this.paint(container, health);
    } catch (err) {
      container.innerHTML = renderErrorState(
        'Could not load Settings',
        err.message,
        '() => SettingsPage.render(document.getElementById("main-content"))'
      );
      lucide.createIcons();
    }
  },

  selectTheme(mode) {
    ThemeManager.setTheme(mode);
    this.render(document.getElementById('main-content'));
    showToast(`Switched to ${mode === 'dark' ? 'Dark Mode' : 'Light Mode'}.`, 'info');
  },

  async resetDemo() {
    try {
      await Api.resetToDemo();
      showToast('Restored INR demonstration dataset.', 'success');
      await refreshGlobalBadges();
      await this.render(document.getElementById('main-content'));
    } catch (err) {
      showToast(err.message, 'error');
    }
  },

  paint(container, health) {
    const isDark = ThemeManager.isDark();
    const isDemo = health.data_source === 'demo';
    const ds = health.datasets || {};

    container.innerHTML = `
      <div class="space-y-6 fade-in-up max-w-4xl">
        <!-- Appearance & Theme -->
        <div class="saas-card p-6">
          <div class="flex items-start justify-between gap-4 flex-wrap">
            <div>
              <h2 class="font-display font-bold text-base sm:text-lg text-slate-900">Appearance &amp; Theme</h2>
              <p class="text-xs text-slate-500 mt-0.5">Theme preference is saved automatically in your browser.</p>
            </div>
            <div class="flex items-center gap-2">
              <button
                onclick="SettingsPage.selectTheme('light')"
                class="px-4 py-2 rounded-xl text-xs font-semibold flex items-center gap-2 cursor-pointer border ${!isDark ? 'btn-brand-primary' : 'border-slate-200 bg-slate-50 text-slate-700'}"
              >
                <i data-lucide="sun" class="w-4 h-4"></i> Light Mode
              </button>
              <button
                onclick="SettingsPage.selectTheme('dark')"
                class="px-4 py-2 rounded-xl text-xs font-semibold flex items-center gap-2 cursor-pointer border ${isDark ? 'btn-brand-primary' : 'border-slate-200 bg-slate-50 text-slate-700'}"
              >
                <i data-lucide="moon" class="w-4 h-4"></i> Dark Mode
              </button>
            </div>
          </div>
        </div>

        <!-- Currency & Regional Formatting -->
        <div class="saas-card p-6">
          <h2 class="font-display font-bold text-base sm:text-lg text-slate-900">Currency &amp; Number Formatting</h2>
          <p class="text-xs text-slate-500 mt-0.5 mb-4">Applied consistently across dashboards, charts, AI assistant, and PDF/Excel/CSV reports.</p>
          <div class="grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs">
            <div class="p-3.5 rounded-xl bg-slate-50 border border-slate-200">
              <div class="text-slate-500 mb-0.5">Active Currency</div>
              <div class="font-bold text-sm text-slate-900">Indian Rupee (INR ₹)</div>
            </div>
            <div class="p-3.5 rounded-xl bg-slate-50 border border-slate-200">
              <div class="text-slate-500 mb-0.5">Locale &amp; Grouping</div>
              <div class="font-bold text-sm text-slate-900">en-IN (₹1,00,000)</div>
            </div>
            <div class="p-3.5 rounded-xl bg-slate-50 border border-slate-200">
              <div class="text-slate-500 mb-0.5">Active Date Range</div>
              <div class="font-bold text-sm text-slate-900">${Fmt.escapeHtml(health.date_bounds?.min_date || 'N/A')} to ${Fmt.escapeHtml(health.date_bounds?.max_date || 'N/A')}</div>
            </div>
          </div>
        </div>

        <!-- Dataset Management -->
        <div class="saas-card p-6">
          <div class="flex flex-wrap items-center justify-between gap-4 mb-4">
            <div>
              <h2 class="font-display font-bold text-base sm:text-lg text-slate-900">Database &amp; Active Datasets</h2>
              <p class="text-xs text-slate-500 mt-0.5">
                Current Mode: <strong>${isDemo ? 'Synthetic Demonstration Data' : 'Custom Uploaded CSV Data'}</strong>
              </p>
            </div>
            <div class="flex items-center gap-2">
              <button onclick="navigateTo('upload')" class="px-4 py-2 rounded-xl border border-slate-200 text-xs font-semibold text-slate-700 hover:bg-slate-50 cursor-pointer">
                Upload CSVs
              </button>
              <button onclick="SettingsPage.resetDemo()" class="btn-brand-primary px-4 py-2 rounded-xl text-xs font-semibold cursor-pointer">
                Restore Demo Data
              </button>
            </div>
          </div>
          <div class="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
            ${['sales', 'inventory', 'products']
              .map((k) => {
                const m = ds[k] || {};
                return `
                <div class="p-3.5 rounded-xl bg-slate-50 border border-slate-200">
                  <div class="font-bold text-slate-900 uppercase">${k}.csv</div>
                  <div class="text-slate-600 mt-1">${Fmt.integer(m.row_count || 0)} rows &bull; ${Fmt.escapeHtml(m.source_type || 'demo')}</div>
                </div>
              `;
              })
              .join('')}
          </div>
        </div>
      </div>
    `;
    lucide.createIcons();
  },
};
