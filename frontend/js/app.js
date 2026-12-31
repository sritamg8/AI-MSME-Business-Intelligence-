/**
 * Main Application Router, Top-Bar & Sub-Tab Navigation, and Global Helpers
 */

const SECTIONS = {
  home: {
    label: 'Home',
    defaultPage: 'dashboard',
    tabs: [{ id: 'dashboard', label: 'Overview' }],
  },
  sales: {
    label: 'Sales',
    defaultPage: 'sales',
    tabs: [
      { id: 'sales', label: 'Sales Trends' },
      { id: 'forecasting', label: 'Demand Forecast' },
      { id: 'seasonal', label: 'Festivals & Seasons' },
      { id: 'simulator', label: 'What-If Simulator' },
      { id: 'profit-leakage', label: 'Profit Check' },
    ],
  },
  stock: {
    label: 'Stock',
    defaultPage: 'inventory',
    tabs: [
      { id: 'inventory', label: 'All Stock' },
      { id: 'alerts', label: 'Stock Running Out', hasBadge: true },
      { id: 'dead-stock', label: 'Slow / Dead Stock' },
      { id: 'digital-twin', label: 'Stock Delay Test' },
    ],
  },
  buying: {
    label: 'Buying',
    defaultPage: 'recommendations',
    tabs: [
      { id: 'recommendations', label: 'What to Reorder' },
      { id: 'suppliers', label: 'Suppliers & Orders' },
      { id: 'cash-flow', label: 'Cash Flow' },
    ],
  },
  reports: {
    label: 'Reports',
    defaultPage: 'reports',
    tabs: [
      { id: 'reports', label: 'Download Reports' },
      { id: 'briefing', label: 'Morning Briefing' },
      { id: 'upload', label: 'Uploaded Data & Checks' },
      { id: 'settings', label: 'Settings' },
    ],
  },
  'ask-ai': {
    label: 'Ask AI',
    defaultPage: 'assistant',
    tabs: [{ id: 'assistant', label: 'Ask AI' }],
  },
};

const PAGE_META = {
  dashboard: { title: 'Home', section: 'home', module: DashboardPage },
  sales: { title: 'Sales Trends', section: 'sales', module: SalesPage },
  forecasting: { title: 'Demand Forecast', section: 'sales', module: ForecastingPage },
  seasonal: { title: 'Festivals & Seasons', section: 'sales', module: SeasonalPage },
  simulator: { title: 'What-If Simulator', section: 'sales', module: SimulatorPage },
  'profit-leakage': { title: 'Profit Check', section: 'sales', module: ProfitLeakagePage },
  inventory: { title: 'All Stock', section: 'stock', module: InventoryPage },
  alerts: { title: 'Stock Running Out', section: 'stock', module: AlertsPage },
  'dead-stock': { title: 'Slow / Dead Stock', section: 'stock', module: DeadStockPage },
  'digital-twin': { title: 'Stock Delay Test', section: 'stock', module: DigitalTwinPage },
  recommendations: { title: 'What to Reorder', section: 'buying', module: RecommendationsPage },
  suppliers: { title: 'Suppliers & Orders', section: 'buying', module: SuppliersPage },
  'cash-flow': { title: 'Cash Flow', section: 'buying', module: CashFlowPage },
  reports: { title: 'Download Reports', section: 'reports', module: ReportsPage },
  briefing: { title: 'Morning Briefing', section: 'reports', module: BriefingPage },
  upload: { title: 'Upload Data', section: 'reports', module: UploadPage },
  settings: { title: 'Settings', section: 'reports', module: SettingsPage },
  assistant: { title: 'Ask AI', section: 'ask-ai', module: AssistantPage },
};

function toggleMobileSidebar() {
  // Retained as a safe no-op for legacy callers after sidebar removal.
}

function toggleGuideModal() {
  // Retained as a safe no-op for legacy callers.
}

function syncDataSourceBadge(source) {
  AppState.dataSource = source || 'demo';
  const isDemo = AppState.dataSource === 'demo';
  const badge = document.getElementById('demo-data-badge');
  if (badge) {
    badge.classList.toggle('hidden', !isDemo);
  }
}

function updateAlertBadge(count) {
  AppState.urgentAlertCount = Number(count || 0);
  const badge = document.getElementById('nav-stock-badge');
  if (badge) {
    if (AppState.urgentAlertCount > 0) {
      badge.textContent = AppState.urgentAlertCount > 99 ? '99+' : String(AppState.urgentAlertCount);
      badge.classList.remove('hidden');
    } else {
      badge.classList.add('hidden');
    }
  }
  const subBadge = document.getElementById('subtab-stock-badge');
  if (subBadge) {
    if (AppState.urgentAlertCount > 0) {
      subBadge.textContent = String(AppState.urgentAlertCount);
      subBadge.classList.remove('hidden');
    } else {
      subBadge.classList.add('hidden');
    }
  }
}

async function refreshGlobalBadges() {
  try {
    const [health, alerts] = await Promise.all([Api.getHealth(), Api.getAlerts()]);
    syncDataSourceBadge(health.data_source);
    updateAlertBadge(alerts.summary?.urgent_total || 0);
  } catch {
    // Non-fatal background sync
  }
}

async function syncUserProfile() {
  try {
    const me = await Api.getMe();
    const fullName = me.full_name || me.username || 'Shop Owner';
    const username = me.username || 'owner';
    const initial = fullName.trim().charAt(0).toUpperCase() || 'S';

    const initEl = document.getElementById('profile-initials');
    const dispEl = document.getElementById('profile-display-name');
    const fullEl = document.getElementById('profile-full-name');
    const userEl = document.getElementById('profile-username');
    if (initEl) initEl.textContent = initial;
    if (dispEl) dispEl.textContent = fullName;
    if (fullEl) fullEl.textContent = fullName;
    if (userEl) userEl.textContent = `@${username}`;
  } catch {
    // Non-fatal
  }
}

function toggleProfileMenu(forceState) {
  const pop = document.getElementById('profile-popover');
  const btn = document.getElementById('profile-menu-btn');
  if (!pop) return;
  const shouldShow = typeof forceState === 'boolean' ? forceState : pop.classList.contains('hidden');
  pop.classList.toggle('hidden', !shouldShow);
  if (btn) btn.setAttribute('aria-expanded', shouldShow ? 'true' : 'false');
}

function downloadReport(kind, btnEl) {
  const q = buildRangeQuery();
  let url = `/api/reports/pdf?${q}`;
  if (kind === 'excel') url = `/api/reports/excel?${q}`;
  else if (kind === 'csv-sales') url = `/api/reports/csv?${buildRangeQuery({ dataset: 'sales' })}`;
  else if (kind === 'csv-inventory') url = `/api/reports/csv?${buildRangeQuery({ dataset: 'inventory' })}`;

  if (btnEl && typeof withButtonLoading === 'function') {
    withButtonLoading(
      btnEl,
      () =>
        new Promise((resolve) => {
          window.location.href = url;
          setTimeout(resolve, 650);
        }),
      'Preparing...'
    );
  } else {
    window.location.href = url;
  }
  showToast('Generating downloadable business report...', 'info');
}

function renderDateFilterBar(dateFilter, refreshCallbackName) {
  const cur = AppState.dateRange.key || 'all';
  const btn = (key, label) => {
    const active = cur === key;
    return `
      <button
        onclick="setDateRangePreset('${key}', ${refreshCallbackName})"
        class="px-3 py-1.5 rounded-lg text-xs font-semibold transition-all cursor-pointer ${
          active ? 'btn-brand-primary' : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
        }"
      >
        ${label}
      </button>
    `;
  };

  const sVal = AppState.dateRange.startDate || dateFilter?.min_available || '';
  const eVal = AppState.dateRange.endDate || dateFilter?.max_available || '';

  return `
    <div class="saas-card p-3.5 sm:p-4 flex flex-wrap items-center justify-between gap-3">
      <div class="flex flex-wrap items-center gap-1.5 sm:gap-2">
        <span class="text-xs font-bold uppercase tracking-wider text-slate-500 mr-1 flex items-center gap-1.5">
          <i data-lucide="calendar" class="w-3.5 h-3.5 text-champagne"></i>
          Period:
        </span>
        ${btn('all', 'All Time')}
        ${btn('today', 'Today')}
        ${btn('7d', 'Last 7 Days')}
        ${btn('30d', 'Last 30 Days')}
        ${btn('90d', 'Last 90 Days')}
      </div>

      <div class="flex flex-wrap items-center gap-2">
        <input
          type="date"
          id="filter-start-date"
          value="${Fmt.escapeHtml(sVal)}"
          class="px-2.5 py-1.5 rounded-lg border border-slate-200 text-xs text-slate-700 bg-white focus:outline-none"
        />
        <span class="text-xs text-slate-400">to</span>
        <input
          type="date"
          id="filter-end-date"
          value="${Fmt.escapeHtml(eVal)}"
          class="px-2.5 py-1.5 rounded-lg border border-slate-200 text-xs text-slate-700 bg-white focus:outline-none"
        />
        <button
          onclick="applyCustomDateRange(${refreshCallbackName})"
          class="btn-brand-primary px-3 py-1.5 rounded-lg text-xs font-semibold cursor-pointer"
        >
          Apply
        </button>
      </div>
    </div>
  `;
}

async function setDateRangePreset(key, refreshFn) {
  AppState.dateRange.key = key;
  if (typeof refreshFn === 'function') await refreshFn();
}

async function applyCustomDateRange(refreshFn) {
  const s = document.getElementById('filter-start-date')?.value || '';
  const e = document.getElementById('filter-end-date')?.value || '';
  if (!s && !e) {
    showToast('Please select a start or end date.', 'warning');
    return;
  }
  AppState.dateRange = { key: 'custom', startDate: s, endDate: e };
  if (typeof refreshFn === 'function') await refreshFn();
}

document.addEventListener('click', (e) => {
  const pop = document.getElementById('profile-popover');
  const btn = document.getElementById('profile-menu-btn');
  if (pop && btn && !pop.contains(e.target) && !btn.contains(e.target)) {
    toggleProfileMenu(false);
  }
});

function renderSectionSubtabs(sectionKey, activePageKey) {
  const bar = document.getElementById('subtabs-bar');
  const list = document.getElementById('subtabs-list');
  if (!bar || !list) return;

  const section = SECTIONS[sectionKey];
  if (!section || !section.tabs || section.tabs.length <= 1) {
    bar.classList.add('hidden');
    list.innerHTML = '';
    return;
  }

  bar.classList.remove('hidden');
  const urgentCount = AppState.urgentAlertCount || 0;

  list.innerHTML = section.tabs
    .map((tab) => {
      const isActive = tab.id === activePageKey;
      const badgeHtml = tab.hasBadge
        ? `<span id="subtab-stock-badge" class="${
            urgentCount > 0 ? '' : 'hidden '
          }ml-1 px-1.5 py-0.5 rounded-full text-[10px] font-bold bg-rose-600 text-white leading-none">${urgentCount}</span>`
        : '';
      return `
        <button
          data-subtab="${tab.id}"
          onclick="navigateTo('${tab.id}')"
          class="subtab-link ${isActive ? 'active' : ''}"
        >
          <span>${Fmt.escapeHtml(tab.label)}</span>
          ${badgeHtml}
        </button>
      `;
    })
    .join('');
}

function prefersReducedMotion() {
  return Boolean(
    typeof window !== 'undefined' &&
      window.matchMedia &&
      window.matchMedia('(prefers-reduced-motion: reduce)').matches
  );
}

function runViewTransition(updateDomFn) {
  if (
    !prefersReducedMotion() &&
    typeof document.startViewTransition === 'function'
  ) {
    try {
      return document.startViewTransition(updateDomFn);
    } catch {
      return updateDomFn();
    }
  }
  return updateDomFn();
}

async function navigateSection(sectionKey) {
  const section = SECTIONS[sectionKey] || SECTIONS.home;
  await navigateTo(section.defaultPage);
}

async function navigateTo(pageKey) {
  const resolvedKey = PAGE_META[pageKey] ? pageKey : 'dashboard';
  const meta = PAGE_META[resolvedKey];
  AppState.currentPage = resolvedKey;

  if (window.location.hash !== `#${resolvedKey}`) {
    history.replaceState(null, '', `#${resolvedKey}`);
  }

  // Highlight active top-bar section and update header immediately
  document.querySelectorAll('.top-nav-link').forEach((btn) => {
    btn.classList.toggle('active', btn.getAttribute('data-section') === meta.section);
  });

  renderSectionSubtabs(meta.section, resolvedKey);

  const titleEl = document.getElementById('page-title');
  if (titleEl) titleEl.textContent = meta.title;
  document.title = `${meta.title} — AI MSME Business Intelligence`;

  toggleProfileMenu(false);
  ChartRegistry.destroyAll();

  const mainEl = document.getElementById('main-content');
  if (!mainEl) return;

  runViewTransition(() => {
    mainEl.classList.remove('tab-panel-enter');
    void mainEl.offsetWidth;
    mainEl.classList.add('tab-panel-enter');
  });

  await meta.module.render(mainEl);
  lucide.createIcons();
}

document.addEventListener('DOMContentLoaded', async () => {
  ThemeManager.init();
  lucide.createIcons();
  const initialHash = window.location.hash.replace('#', '');
  const startPage = PAGE_META[initialHash] ? initialHash : 'dashboard';
  await Promise.all([syncUserProfile(), refreshGlobalBadges()]);
  await navigateTo(startPage);
});
