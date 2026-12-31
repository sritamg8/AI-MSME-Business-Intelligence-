/**
 * Page: Smart Cash Flow Predictor (Clearly distinguishes Actual vs Estimated values)
 */

const CashFlowPage = {
  horizon: 30,

  async render(container) {
    container.innerHTML = renderLoading('Calculating actual cash commitments and ML-projected cash flow...');
    try {
      const data = await Api.getCashFlow(this.horizon);
      this.paint(container, data);
    } catch (err) {
      container.innerHTML = renderErrorState('Cash Flow Predictor Error', err.message, '() => CashFlowPage.render(document.getElementById("main-content"))');
      lucide.createIcons();
    }
  },

  async setHorizon(days) {
    this.horizon = days;
    await this.render(document.getElementById('main-content'));
  },

  paint(container, data) {
    if (!data.actual) {
      container.innerHTML = renderErrorState('Insufficient Data', data.message || 'Upload Sales.csv to predict cash flow.');
      lucide.createIcons();
      return;
    }

    const a = data.actual;
    const e = data.estimated;

    const btn = (days) => `
      <button onclick="CashFlowPage.setHorizon(${days})" class="px-3.5 py-1.5 rounded-lg text-xs font-semibold cursor-pointer ${this.horizon === days ? 'btn-brand-primary' : 'bg-slate-100 text-slate-600 hover:bg-slate-200'}">
        Next ${days} Days
      </button>
    `;

    container.innerHTML = `
      <div class="space-y-6 fade-in-up">
        <!-- Disclosure & Horizon Toggle -->
        <div class="saas-card p-4 sm:p-5 flex flex-wrap items-center justify-between gap-3">
          <div class="text-xs text-slate-600 max-w-2xl">
            <strong class="text-slate-900">Transparency Notice:</strong> ${Fmt.escapeHtml(data.disclosure)}
          </div>
          <div class="flex items-center gap-1.5">
            ${btn(14)} ${btn(30)} ${btn(60)} ${btn(90)}
          </div>
        </div>

        <!-- Actual vs Estimated Cards -->
        <div class="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-5">
          <div class="saas-card p-5 border-l-4 border-l-[var(--primary)]">
            <span class="px-2 py-0.5 rounded-full text-[10px] font-bold uppercase bg-emerald-subtle text-emerald-brand">Actual (Past 30d)</span>
            <p class="font-display font-bold text-2xl text-slate-900 mt-2">${Fmt.currencyExact(a.last_30d_revenue)}</p>
            <p class="text-xs text-slate-500 mt-1">Recorded sales inflow (${Fmt.currencyExact(a.avg_daily_inflow)}/day)</p>
          </div>

          <div class="saas-card p-5 border-l-4 border-l-amber-500">
            <span class="px-2 py-0.5 rounded-full text-[10px] font-bold uppercase bg-amber-100 text-amber-800">Actual Open POs</span>
            <p class="font-display font-bold text-2xl text-slate-900 mt-2">${Fmt.currencyExact(a.committed_open_po_outflow)}</p>
            <p class="text-xs text-slate-500 mt-1">${Fmt.integer(a.open_po_count)} pending/in-transit PO(s)</p>
          </div>

          <div class="saas-card p-5 border-l-4 border-l-[var(--primary)]">
            <span class="px-2 py-0.5 rounded-full text-[10px] font-bold uppercase bg-champagne-subtle text-champagne">Estimated Inflow (${data.horizon_days}d)</span>
            <p class="font-display font-bold text-2xl text-champagne mt-2">${Fmt.currencyExact(e.projected_sales_inflow)}</p>
            <p class="text-xs text-slate-500 mt-1">ML forecasts on ${e.ml_covered_products} SKUs + baseline</p>
          </div>

          <div class="saas-card p-5 border-l-4 border-l-emerald-600">
            <span class="px-2 py-0.5 rounded-full text-[10px] font-bold uppercase bg-emerald-100 text-emerald-800">Estimated Net (${data.horizon_days}d)</span>
            <p class="font-display font-bold text-2xl ${e.projected_net_cash_flow >= 0 ? 'text-emerald-700' : 'text-rose-600'} mt-2">${Fmt.currencyExact(e.projected_net_cash_flow)}</p>
            <p class="text-xs text-slate-500 mt-1">After ~${Fmt.currencyExact(e.total_projected_outflow)} purchase outflow</p>
          </div>
        </div>

        <!-- Timeline Chart -->
        <div class="saas-card p-5 sm:p-6">
          <div class="mb-4">
            <h3 class="font-display font-bold text-base text-slate-900">Actual (Blue) vs Estimated (Violet) Daily Cash Flow</h3>
            <p class="text-xs text-slate-500">Last 14 actual days followed by next ${data.horizon_days} estimated days</p>
          </div>
          <div class="h-80">
            <canvas id="cash-flow-chart"></canvas>
          </div>
        </div>
      </div>
    `;
    lucide.createIcons();
    ChartHelpers.renderCashFlowChart('cash-flow-chart', data.timeline || []);
  },
};
