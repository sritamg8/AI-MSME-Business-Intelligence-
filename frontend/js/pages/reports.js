/**
 * Page: Business Reports Center (PDF with Charts, Multi-Sheet Excel, and CSV Exports)
 */

const ReportsPage = {
  async render(container) {
    container.innerHTML = renderLoading('Loading report summary and active period metrics...');
    try {
      const data = await Api.getDashboard();
      this.paint(container, data);
    } catch (err) {
      container.innerHTML = renderErrorState(
        'Could not load Business Reports',
        err.message,
        '() => ReportsPage.render(document.getElementById("main-content"))'
      );
      lucide.createIcons();
    }
  },

  refreshForRange() {
    return ReportsPage.render(document.getElementById('main-content'));
  },

  async exportWithFeedback(kind, btnEl) {
    const slot = document.getElementById(`report-progress-${kind}`);
    if (slot) {
      slot.classList.remove('hidden');
      slot.innerHTML = `
        <div class="space-y-1.5">
          <div class="flex items-center justify-between text-[11px] font-semibold text-slate-600">
            <span>Preparing report...</span>
            <span>75%</span>
          </div>
          <div class="w-full h-1.5 rounded-full bg-slate-200 overflow-hidden">
            <div class="h-full bg-emerald-700 progress-track-fill" style="transform: scaleX(0.75);"></div>
          </div>
        </div>
      `;
    }

    await downloadReport(kind, btnEl);

    if (slot) {
      slot.innerHTML = `
        <div class="flex items-center gap-2 text-emerald-700 font-semibold text-xs">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" aria-hidden="true">
            <path class="success-tick-draw" d="M5 13l4 4L19 7" stroke-linecap="round" stroke-linejoin="round" />
          </svg>
          <span>Report ready &amp; downloading</span>
        </div>
      `;
    }
  },

  paint(container, data) {
    const k = data.kpis;
    container.innerHTML = `
      <div class="space-y-6 fade-in-up">
        ${renderDateFilterBar(data.date_filter, 'ReportsPage.refreshForRange')}

        <div class="saas-card p-6 luxury-banner rounded-2xl">
          <div class="flex flex-wrap items-center justify-between gap-4">
            <div>
              <div class="text-xs font-bold uppercase tracking-widest text-indigo-200 mb-1">Report Scope Ready</div>
              <h2 class="font-display font-bold text-xl text-white">Executive Business Reports (INR ₹)</h2>
              <p class="text-xs text-white/75 mt-1">
                Active Period: <strong>${Fmt.escapeHtml(data.date_filter?.label || 'All Time')}</strong> &bull;
                Revenue: <strong>${Fmt.currency(k.total_revenue)}</strong> &bull;
                Products: <strong>${Fmt.integer(k.total_products)}</strong>
              </p>
            </div>
          </div>
        </div>

        <div class="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div class="saas-card saas-card-hover p-6 flex flex-col justify-between">
            <div>
              <div class="w-11 h-11 rounded-xl bg-rose-50 text-rose-600 border border-rose-100 flex items-center justify-center mb-4">
                <i data-lucide="file-text" class="w-5 h-5"></i>
              </div>
              <h3 class="font-display font-bold text-lg text-slate-900">Executive PDF Report</h3>
              <p class="text-xs sm:text-sm text-slate-600 mt-1.5 leading-relaxed">
                Includes KPI summary in INR (₹), embedded monthly revenue &amp; top-5 product vector charts, AI-generated insights, and prioritized reorder recommendations.
              </p>
            </div>
            <button onclick="ReportsPage.exportWithFeedback('pdf', this)" class="btn-brand-primary mt-5 px-4 py-2.5 rounded-xl text-xs sm:text-sm font-semibold cursor-pointer inline-flex items-center justify-center gap-2">
              <i data-lucide="download" class="w-4 h-4"></i> Download PDF Report
            </button>
            <div id="report-progress-pdf" class="hidden mt-3 text-xs"></div>
          </div>

          <div class="saas-card saas-card-hover p-6 flex flex-col justify-between">
            <div>
              <div class="w-11 h-11 rounded-xl bg-emerald-50 text-emerald-700 border border-emerald-100 flex items-center justify-center mb-4">
                <i data-lucide="sheet" class="w-5 h-5"></i>
              </div>
              <h3 class="font-display font-bold text-lg text-slate-900">Multi-Sheet Excel Workbook (.xlsx)</h3>
              <p class="text-xs sm:text-sm text-slate-600 mt-1.5 leading-relaxed">
                Contains 6 styled sheets: Executive Summary, Product Performance, Inventory Status, Purchase Recommendations, Suppliers &amp; Orders, and filtered Sales Data formatted in ₹.
              </p>
            </div>
            <button onclick="ReportsPage.exportWithFeedback('excel', this)" class="btn-brand-primary mt-5 px-4 py-2.5 rounded-xl text-xs sm:text-sm font-semibold cursor-pointer inline-flex items-center justify-center gap-2">
              <i data-lucide="download" class="w-4 h-4"></i> Export Excel (.xlsx)
            </button>
            <div id="report-progress-excel" class="hidden mt-3 text-xs"></div>
          </div>

          <div class="saas-card saas-card-hover p-6 flex flex-col justify-between">
            <div>
              <div class="w-11 h-11 rounded-xl bg-emerald-subtle border flex items-center justify-center mb-4 text-emerald-brand">
                <i data-lucide="table" class="w-5 h-5"></i>
              </div>
              <h3 class="font-display font-bold text-lg text-slate-900">Filtered Sales Data (.csv)</h3>
              <p class="text-xs sm:text-sm text-slate-600 mt-1.5 leading-relaxed">
                Clean UTF-8 CSV export of transactions for your selected date range with INR price and sales value columns.
              </p>
            </div>
            <button onclick="ReportsPage.exportWithFeedback('csv-sales', this)" class="mt-5 px-4 py-2.5 rounded-xl border border-slate-200 hover:bg-slate-50 text-slate-800 text-xs sm:text-sm font-semibold cursor-pointer inline-flex items-center justify-center gap-2">
              <i data-lucide="download" class="w-4 h-4"></i> Download Sales CSV
            </button>
            <div id="report-progress-csv-sales" class="hidden mt-3 text-xs"></div>
          </div>

          <div class="saas-card saas-card-hover p-6 flex flex-col justify-between">
            <div>
              <div class="w-11 h-11 rounded-xl bg-champagne-subtle border flex items-center justify-center mb-4 text-champagne">
                <i data-lucide="boxes" class="w-5 h-5"></i>
              </div>
              <h3 class="font-display font-bold text-lg text-slate-900">Inventory Snapshot (.csv)</h3>
              <p class="text-xs sm:text-sm text-slate-600 mt-1.5 leading-relaxed">
                Full inventory catalog export with stock quantities, reorder thresholds, supplier lead times, unit costs (INR), and stock statuses.
              </p>
            </div>
            <button onclick="ReportsPage.exportWithFeedback('csv-inventory', this)" class="mt-5 px-4 py-2.5 rounded-xl border border-slate-200 hover:bg-slate-50 text-slate-800 text-xs sm:text-sm font-semibold cursor-pointer inline-flex items-center justify-center gap-2">
              <i data-lucide="download" class="w-4 h-4"></i> Download Inventory CSV
            </button>
            <div id="report-progress-csv-inventory" class="hidden mt-3 text-xs"></div>
          </div>
        </div>
      </div>
    `;
    lucide.createIcons();
  },
};
