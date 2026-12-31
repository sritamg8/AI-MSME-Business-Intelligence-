/**
 * Page E: Stock Alerts
 */

const AlertsPage = {
  filterType: 'all',
  alerts: [],
  invAnomalies: [],
  summary: {},

  async render(container) {
    container.innerHTML = renderLoading('Scanning stockout risks, unexpected shortages, inventory anomalies, and slow movers...');
    try {
      const data = await Api.getAlerts();
      this.alerts = data.alerts || [];
      this.invAnomalies = data.inventory_anomalies || [];
      this.summary = data.summary || {};
      updateAlertBadge(this.summary.urgent_total || 0);
      this.paint(container);
    } catch (err) {
      container.innerHTML = renderErrorState(
        'Could not load Stock Alerts',
        err.message,
        '() => AlertsPage.render(document.getElementById("main-content"))'
      );
      lucide.createIcons();
    }
  },

  setFilter(type) {
    this.filterType = type;
    this.paint(document.getElementById('main-content'));
  },

  paint(container) {
    const s = this.summary;
    const filtered =
      this.filterType === 'all'
        ? this.alerts
        : this.alerts.filter((a) => a.alert_type === this.filterType);

    const priorityStyle = {
      critical: { badge: 'bg-rose-600 text-white', card: 'border-rose-200 bg-rose-50/40', icon: 'octagon-alert' },
      high: { badge: 'bg-amber-600 text-white', card: 'border-amber-200 bg-amber-50/40', icon: 'alert-triangle' },
      medium: { badge: 'btn-brand-primary', card: 'border-slate-200 bg-emerald-subtle', icon: 'clock' },
      watch: { badge: 'btn-champagne', card: 'border-slate-200 bg-champagne-subtle', icon: 'turtle' },
    };

    const filterTab = (key, label, count) => {
      const active = this.filterType === key;
      return `
        <button
          onclick="AlertsPage.setFilter('${key}')"
          class="px-3.5 py-2 rounded-xl text-xs font-semibold transition-all cursor-pointer flex items-center gap-2 ${
            active
              ? 'btn-brand-primary shadow-sm'
              : 'bg-white border border-slate-200 text-slate-600 hover:bg-slate-50'
          }"
        >
          <span>${label}</span>
          <span class="px-1.5 py-0.5 rounded-full text-[10px] ${active ? 'bg-white/20 text-white' : 'bg-slate-100 text-slate-700'}">${count}</span>
        </button>
      `;
    };

    container.innerHTML = `
      <div class="space-y-6 fade-in-up">
        <!-- Summary Cards -->
        <div class="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-5">
          <div class="saas-card p-5 border-l-4 border-l-rose-600">
            <p class="text-xs font-semibold uppercase tracking-wider text-slate-500">Critical Stock Risks</p>
            <p class="font-display font-bold text-2xl text-rose-600 mt-1.5">${Fmt.integer(s.critical_count)}</p>
            <p class="text-xs text-slate-500 mt-1">Out of stock or &le; lead time</p>
          </div>
          <div class="saas-card p-5 border-l-4 border-l-amber-500">
            <p class="text-xs font-semibold uppercase tracking-wider text-slate-500">Unexpected Shortages</p>
            <p class="font-display font-bold text-2xl text-amber-700 mt-1.5">${Fmt.integer(s.unexpected_shortage_count)}</p>
            <p class="text-xs text-slate-500 mt-1">Triggered by recent demand surges</p>
          </div>
          <div class="saas-card p-5 border-l-4 border-l-[var(--primary)]">
            <p class="text-xs font-semibold uppercase tracking-wider text-slate-500">Slow-Moving Products</p>
            <p class="font-display font-bold text-2xl text-champagne mt-1.5">${Fmt.integer(s.slow_moving_count)}</p>
            <p class="text-xs text-slate-500 mt-1">Low turnover / excess capital tied up</p>
          </div>
          <div class="saas-card p-5 border-l-4 border-l-[var(--warning)]">
            <p class="text-xs font-semibold uppercase tracking-wider text-slate-500">Total Active Alerts</p>
            <p class="font-display font-bold text-2xl text-slate-900 mt-1.5">${Fmt.integer(this.alerts.length)}</p>
            <p class="text-xs text-slate-500 mt-1">Prioritized by business impact</p>
          </div>
        </div>

        <!-- Filter Pills -->
        <div class="flex flex-wrap items-center gap-2.5">
          ${filterTab('all', 'All Alerts', this.alerts.length)}
          ${filterTab('stockout_imminent', 'Running Out Soon', this.alerts.filter((a) => a.alert_type === 'stockout_imminent').length)}
          ${filterTab('unexpected_shortage', 'Sudden Demand Jump', this.alerts.filter((a) => a.alert_type === 'unexpected_shortage').length)}
          ${filterTab('low_stock', 'Below Reorder Level', this.alerts.filter((a) => a.alert_type === 'low_stock').length)}
          ${filterTab('slow_moving', 'Selling Slowly', this.alerts.filter((a) => a.alert_type === 'slow_moving').length)}
        </div>

        <!-- Alert List -->
        <div class="space-y-4">
          ${
            filtered.length
              ? filtered
                  .map((a) => {
                    const st = priorityStyle[a.priority] || priorityStyle.medium;
                    const isUrgent = a.priority === 'critical' || a.priority === 'high';
                    return `
                <div class="saas-card p-5 border ${st.card} ${isUrgent ? 'urgent-pulse-twice' : ''}">
                  <div class="flex flex-wrap items-start justify-between gap-4">
                    <div class="flex items-start gap-3.5 min-w-0 flex-1">
                      <div class="w-10 h-10 rounded-xl bg-white border border-slate-200 flex items-center justify-center shrink-0 mt-0.5 shadow-2xs">
                        <i data-lucide="${st.icon}" class="w-5 h-5 text-slate-800"></i>
                      </div>
                      <div class="min-w-0 flex-1">
                        <div class="flex flex-wrap items-center gap-2 mb-1">
                          <span class="px-2.5 py-0.5 rounded-full text-[11px] font-bold uppercase ${st.badge}">
                            ${Fmt.escapeHtml(a.priority)}
                          </span>
                          <span class="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-white border border-slate-200 text-slate-700">
                            ${Fmt.escapeHtml(a.status_label)}
                          </span>
                          <span class="text-xs text-slate-500">${Fmt.escapeHtml(a.category)}</span>
                        </div>
                        <h3 class="font-display font-bold text-base text-slate-900">${Fmt.escapeHtml(a.product)}</h3>
                        <p class="text-sm text-slate-700 mt-1 leading-relaxed">${Fmt.escapeHtml(a.message)}</p>
                        <p class="text-xs font-semibold text-emerald-brand mt-2">Recommended Action: ${Fmt.escapeHtml(a.action_summary)}</p>
                      </div>
                    </div>

                    <div class="grid grid-cols-3 gap-3 bg-white/90 border border-slate-200/80 rounded-xl p-3 text-center shrink-0">
                      <div>
                        <div class="text-[10px] uppercase font-semibold text-slate-400">Stock</div>
                        <div class="text-sm font-bold text-slate-900">${Fmt.integer(a.current_stock)}</div>
                      </div>
                      <div>
                        <div class="text-[10px] uppercase font-semibold text-slate-400">Reorder Lvl</div>
                        <div class="text-sm font-bold text-slate-700">${Fmt.integer(a.reorder_level)}</div>
                      </div>
                      <div>
                        <div class="text-[10px] uppercase font-semibold text-slate-400">Days Left</div>
                        <div class="text-sm font-bold ${a.days_until_stockout !== null && a.days_until_stockout <= a.lead_time ? 'text-rose-600' : 'text-slate-900'}">
                          ${a.days_until_stockout === null ? '999+' : a.days_until_stockout.toFixed(1) + 'd'}
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              `;
                  })
                  .join('')
              : `
            <div class="saas-card p-10 text-center text-slate-500">
              No stock alerts in this category. Inventory levels look balanced!
            </div>
          `
          }
        </div>

        <!-- Unusual Inventory Changes -->
        <div class="saas-card p-5 sm:p-6">
          <div class="flex items-center gap-2.5 mb-4">
            <div class="w-9 h-9 rounded-xl bg-amber-100 text-amber-700 flex items-center justify-center">
              <i data-lucide="activity" class="w-5 h-5"></i>
            </div>
            <div>
              <h2 class="font-display font-bold text-base text-slate-900">Unusual Stock Level Changes</h2>
              <p class="text-xs text-slate-500">Sudden drops in inventory or products sitting unsold for too long</p>
            </div>
          </div>
          ${
            this.invAnomalies.length
              ? `
            <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
              ${this.invAnomalies
                .map(
                  (ia) => `
                <div class="p-4 rounded-xl border border-amber-200 bg-amber-50/50">
                  <div class="flex items-center justify-between gap-2 mb-1">
                    <span class="px-2 py-0.5 rounded-full text-[10px] font-bold uppercase bg-amber-600 text-white">${Fmt.escapeHtml(ia.type.replace('_', ' '))}</span>
                    <span class="text-xs font-semibold text-slate-600">Current Stock: ${Fmt.integer(ia.current_stock)}</span>
                  </div>
                  <h4 class="font-bold text-sm text-slate-900">${Fmt.escapeHtml(ia.product)}</h4>
                  <p class="text-xs text-slate-700 mt-1">${Fmt.escapeHtml(ia.explanation)}</p>
                </div>
              `
                )
                .join('')}
            </div>
          `
              : '<p class="text-sm text-slate-500">No unusual inventory changes detected across snapshots or turnover ratios.</p>'
          }
        </div>
      </div>
    `;

    lucide.createIcons();
  },
};
