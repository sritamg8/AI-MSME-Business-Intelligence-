/**
 * API Client, Formatting Helpers, and Global UI State
 */

const AppState = {
  currentPage: 'dashboard',
  dataSource: 'demo', // 'demo' | 'uploaded'
  dateRange: {
    key: 'all', // 'all' | 'today' | '7d' | '30d' | '90d' | 'custom'
    startDate: '',
    endDate: '',
  },
  salesGranularity: 'daily',
  salesMetric: 'revenue', // 'revenue' | 'units'
  forecastProduct: null,
  forecastHorizon: 30,
  chatHistory: [],
};

function buildRangeQuery(extra = {}) {
  const params = new URLSearchParams();
  params.set('range', AppState.dateRange.key || 'all');
  if (AppState.dateRange.key === 'custom') {
    if (AppState.dateRange.startDate) params.set('start_date', AppState.dateRange.startDate);
    if (AppState.dateRange.endDate) params.set('end_date', AppState.dateRange.endDate);
  }
  Object.entries(extra).forEach(([k, v]) => {
    if (v !== undefined && v !== null) params.set(k, v);
  });
  return params.toString();
}

function getCsrfToken() {
  const meta = document.querySelector('meta[name="csrf-token"]');
  return meta ? meta.getAttribute('content') || '' : '';
}

const Api = {
  async request(url, options = {}) {
    const method = (options.method || 'GET').toUpperCase();
    const fetchOptions = { ...options };
    if (['POST', 'PUT', 'PATCH', 'DELETE'].includes(method)) {
      const headers = new Headers(options.headers || {});
      const token = getCsrfToken();
      if (token && !headers.has('X-CSRFToken')) {
        headers.set('X-CSRFToken', token);
      }
      fetchOptions.headers = headers;
    }

    const response = await fetch(url, fetchOptions);
    if (response.status === 401) {
      window.location.href = '/login';
      throw new Error('Please sign in to continue.');
    }

    const contentType = response.headers.get('content-type') || '';
    const data = contentType.includes('application/json')
      ? await response.json()
      : { error: await response.text() };

    if (!response.ok) {
      const err = new Error(data.error || data.message || `Request failed (${response.status})`);
      err.payload = data;
      err.status = response.status;
      throw err;
    }
    return data;
  },

  getHealth() {
    return this.request('/api/health');
  },

  getMe() {
    return this.request('/api/auth/me');
  },

  getDashboard() {
    return this.request(`/api/dashboard?${buildRangeQuery()}`);
  },

  getSales(granularity = 'daily') {
    return this.request(`/api/sales?${buildRangeQuery({ granularity })}`);
  },

  getNotifications() {
    return this.request('/api/notifications');
  },

  getSuppliers() {
    return this.request('/api/suppliers');
  },

  createSupplier(payload) {
    return this.request('/api/suppliers', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
  },

  assignSupplier(product, supplierId) {
    return this.request('/api/suppliers/assign', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ product, supplier_id: supplierId }),
    });
  },

  createPurchaseOrder(payload) {
    return this.request('/api/purchase-orders', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
  },

  updatePurchaseOrderStatus(orderId, status) {
    return this.request(`/api/purchase-orders/${orderId}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ status }),
    });
  },

  getDataQuality() {
    return this.request('/api/upload/quality');
  },

  getSimulatorProducts() {
    return this.request('/api/ai/simulator/products');
  },

  runWhatIf(payload) {
    return this.request('/api/ai/what-if', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
  },

  getDeadStock(days = 30, maxUnits = 2) {
    return this.request(`/api/ai/dead-stock?days=${encodeURIComponent(days)}&max_units=${encodeURIComponent(maxUnits)}`);
  },

  getCashFlow(days = 30) {
    return this.request(`/api/ai/cash-flow?days=${encodeURIComponent(days)}`);
  },

  getSeasonal() {
    return this.request('/api/ai/seasonal');
  },

  createBusinessEvent(payload) {
    return this.request('/api/ai/seasonal/events', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
  },

  deleteBusinessEvent(id) {
    return this.request(`/api/ai/seasonal/events/${id}`, { method: 'DELETE' });
  },

  runDigitalTwin(payload) {
    return this.request('/api/ai/digital-twin', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
  },

  getProfitLeakage() {
    return this.request('/api/ai/profit-leakage');
  },

  getDailyBriefing() {
    return this.request('/api/ai/daily-briefing');
  },

  getInventory() {
    return this.request('/api/inventory');
  },

  getForecastProducts() {
    return this.request('/api/forecasting/products');
  },

  getForecast(product, horizon = 30) {
    return this.request(
      `/api/forecasting?product=${encodeURIComponent(product)}&horizon=${encodeURIComponent(horizon)}`
    );
  },

  getAlerts() {
    return this.request('/api/alerts');
  },

  getRecommendations() {
    return this.request('/api/recommendations');
  },

  askAssistant(message) {
    return this.request('/api/assistant', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message }),
    });
  },

  getUploadStatus() {
    return this.request('/api/upload/status');
  },

  uploadCsvFiles(formData) {
    return this.request('/api/upload', {
      method: 'POST',
      body: formData,
    });
  },

  resetToDemo() {
    return this.request('/api/upload/reset-demo', {
      method: 'POST',
    });
  },
};

const currencyFormatter = new Intl.NumberFormat('en-IN', {
  style: 'currency',
  currency: 'INR',
  maximumFractionDigits: 2,
});

const currencyCompactFormatter = new Intl.NumberFormat('en-IN', {
  style: 'currency',
  currency: 'INR',
  maximumFractionDigits: 0,
});

function formatCurrency(value, exact = true) {
  const num = Number(value || 0);
  if (!exact && Math.abs(num) >= 1000) {
    return currencyCompactFormatter.format(num);
  }
  return currencyFormatter.format(num);
}

const Fmt = {
  currency(value) {
    return formatCurrency(value, false);
  },

  currencyExact(value) {
    return formatCurrency(value, true);
  },

  number(value) {
    return new Intl.NumberFormat('en-IN', {
      maximumFractionDigits: 1,
    }).format(Number(value || 0));
  },

  integer(value) {
    return new Intl.NumberFormat('en-IN', {
      maximumFractionDigits: 0,
    }).format(Math.round(Number(value || 0)));
  },

  percent(value) {
    const num = Number(value || 0);
    const sign = num > 0 ? '+' : '';
    return `${sign}${num.toFixed(1)}%`;
  },

  escapeHtml(str) {
    return String(str ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  },
};

function showToast(message, type = 'info') {
  const container = document.getElementById('toast-container');
  if (!container) return;

  const palette = {
    success: 'bg-emerald-900 text-white border-emerald-700',
    error: 'bg-rose-900 text-white border-rose-700',
    warning: 'bg-amber-900 text-white border-amber-700',
    info: 'bg-slate-900 text-white border-slate-700',
  };

  const el = document.createElement('div');
  el.className = `px-4 py-3 rounded-xl border shadow-lg text-sm font-medium flex items-center gap-2.5 fade-in-up ${palette[type] || palette.info}`;
  el.textContent = message;
  container.appendChild(el);

  setTimeout(() => {
    el.style.opacity = '0';
    el.style.transform = 'translateY(6px)';
    el.style.transition = 'all 0.2s ease';
    setTimeout(() => el.remove(), 220);
  }, 4200);
}

async function withButtonLoading(buttonEl, asyncTask, loadingLabel = 'Working...') {
  const btn =
    typeof buttonEl === 'string' ? document.querySelector(buttonEl) : buttonEl;
  if (!btn) {
    return await asyncTask();
  }
  const originalHtml = btn.innerHTML;
  const wasDisabled = btn.disabled;
  btn.disabled = true;
  btn.setAttribute('aria-busy', 'true');
  btn.classList.add('btn-is-loading');
  btn.innerHTML = `<span class="inline-btn-spinner" aria-hidden="true"></span><span>${Fmt.escapeHtml(loadingLabel)}</span>`;
  try {
    return await asyncTask();
  } finally {
    btn.disabled = wasDisabled;
    btn.removeAttribute('aria-busy');
    btn.classList.remove('btn-is-loading');
    btn.innerHTML = originalHtml;
    if (typeof lucide !== 'undefined') lucide.createIcons();
  }
}

function renderLoading(message = 'Analyzing business data...') {
  return `
    <div class="flex items-center justify-center py-24">
      <div class="flex flex-col items-center gap-3 text-slate-500">
        <div class="spinner"></div>
        <span class="text-sm font-medium">${Fmt.escapeHtml(message)}</span>
      </div>
    </div>
  `;
}

function renderErrorState(title, message, retryFnName = null) {
  return `
    <div class="saas-card p-8 max-w-xl mx-auto my-12 text-center fade-in-up">
      <div class="w-12 h-12 rounded-2xl bg-rose-50 text-rose-600 flex items-center justify-center mx-auto mb-4">
        <i data-lucide="alert-triangle" class="w-6 h-6"></i>
      </div>
      <h3 class="font-display font-bold text-lg text-slate-900 mb-2">${Fmt.escapeHtml(title)}</h3>
      <p class="text-sm text-slate-600 mb-5">${Fmt.escapeHtml(message)}</p>
      ${
        retryFnName
          ? `<button onclick="${retryFnName}()" class="px-4 py-2 rounded-xl bg-blue-900 text-white text-sm font-semibold hover:bg-blue-800 transition-colors cursor-pointer">Try Again</button>`
          : ''
      }
    </div>
  `;
}
