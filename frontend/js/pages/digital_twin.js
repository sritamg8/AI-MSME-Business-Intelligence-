/**
 * Page: Digital Inventory Twin
 */

const DigitalTwinPage = {
  products: [],
  selectedProduct: null,
  result: null,

  async render(container) {
    container.innerHTML = renderLoading('Initializing Digital Inventory Twin...');
    try {
      const res = await Api.getSimulatorProducts();
      this.products = res.products || [];
      if (!this.products.length) {
        container.innerHTML = renderErrorState('No Inventory Loaded', 'Upload Inventory.csv to simulate your warehouse twin.');
        lucide.createIcons();
        return;
      }
      if (!this.selectedProduct || !this.products.some((p) => p.product === this.selectedProduct)) {
        this.selectedProduct = this.products[0].product;
      }
      this.result = await Api.runDigitalTwin({
        product: this.selectedProduct,
        demand_surge_pct: 35,
        supplier_delay_days: 5,
        stock_shock_pct: 0,
        horizon_days: 30,
      });
      this.paint(container);
    } catch (err) {
      container.innerHTML = renderErrorState('Digital Twin Error', err.message, '() => DigitalTwinPage.render(document.getElementById("main-content"))');
      lucide.createIcons();
    }
  },

  async runStressTest(e) {
    if (e) e.preventDefault();
    const submitBtn = e?.target?.querySelector('button[type="submit"]') || null;
    this.selectedProduct = document.getElementById('twin-product').value;
    const payload = {
      product: this.selectedProduct,
      demand_surge_pct: Number(document.getElementById('twin-surge').value),
      supplier_delay_days: Number(document.getElementById('twin-delay').value),
      stock_shock_pct: Number(document.getElementById('twin-shock').value),
      horizon_days: 30,
    };
    await withButtonLoading(
      submitBtn,
      async () => {
        try {
          this.result = await Api.runDigitalTwin(payload);
          this.paint(document.getElementById('main-content'));
        } catch (err) {
          showToast(err.message, 'error');
        }
      },
      'Running Test...'
    );
  },

  paint(container) {
    const r = this.result;
    const base = r.baseline;
    const str = r.stressed;
    const imp = r.impact;

    const surgePct = Math.round(((str.daily_demand / Math.max(0.01, base.daily_demand)) - 1) * 100);
    const delayDays = str.lead_time_days - base.lead_time_days;
    const shockPct = base.start_stock > 0 ? Math.round(((str.start_stock / base.start_stock) - 1) * 100) : 0;

    container.innerHTML = `
      <div class="space-y-6 fade-in-up">
        <form onsubmit="DigitalTwinPage.runStressTest(event)" class="saas-card p-5 sm:p-6 space-y-4">
          <div class="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 class="font-display font-bold text-base sm:text-lg text-slate-900">Warehouse Stress-Test Controls</h2>
              <p class="text-xs text-slate-500">Simulate sudden demand spikes, supplier delays, or unexpected stock shrinkage (includes ${Fmt.integer(r.incoming_open_po_qty)} units on open POs)</p>
            </div>
            <button type="submit" class="btn-brand-primary px-5 py-2.5 rounded-xl text-xs sm:text-sm font-semibold cursor-pointer flex items-center gap-2">
              <i data-lucide="layers" class="w-4 h-4"></i> Simulate Twin
            </button>
          </div>

          <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 text-xs sm:text-sm">
            <div>
              <label class="block text-xs font-semibold text-slate-500 mb-1">Product</label>
              <select id="twin-product" onchange="DigitalTwinPage.runStressTest()" class="w-full px-3 py-2 rounded-xl border border-slate-200 bg-white font-semibold">
                ${this.products.map((p) => `<option value="${Fmt.escapeHtml(p.product)}" ${p.product === this.selectedProduct ? 'selected' : ''}>${Fmt.escapeHtml(p.product)}</option>`).join('')}
              </select>
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-500 mb-1">Demand Increase / Drop (%)</label>
              <input id="twin-surge" type="number" min="-80" max="300" value="${surgePct}" class="w-full px-3 py-2 rounded-xl border border-slate-200" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-500 mb-1">Supplier Delay (+Days)</label>
              <input id="twin-delay" type="number" min="0" max="45" value="${delayDays}" class="w-full px-3 py-2 rounded-xl border border-slate-200" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-500 mb-1">Stock Loss / Shock (%)</label>
              <input id="twin-shock" type="number" min="-90" max="100" value="${shockPct}" class="w-full px-3 py-2 rounded-xl border border-slate-200" />
            </div>
          </div>
        </form>

        <div class="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-5">
          <div class="saas-card p-5">
            <p class="text-xs font-semibold uppercase tracking-wider text-slate-500">Baseline Stockout Day</p>
            <p class="font-display font-bold text-2xl text-slate-900 mt-1.5">${base.stockout_day ? `Day ${base.stockout_day}` : 'No Stockout'}</p>
            <p class="text-xs text-slate-500 mt-1">At ${base.daily_demand}/day &amp; ${base.lead_time_days}d lead</p>
          </div>
          <div class="saas-card p-5">
            <p class="text-xs font-semibold uppercase tracking-wider text-slate-500">Stressed Stockout Day</p>
            <p class="font-display font-bold text-2xl ${str.stockout_day ? 'text-rose-600' : 'text-emerald-600'} mt-1.5">${str.stockout_day ? `Day ${str.stockout_day}` : 'No Stockout'}</p>
            <p class="text-xs text-slate-500 mt-1">At ${str.daily_demand}/day &amp; ${str.lead_time_days}d lead</p>
          </div>
          <div class="saas-card p-5">
            <p class="text-xs font-semibold uppercase tracking-wider text-slate-500">Revenue at Risk</p>
            <p class="font-display font-bold text-2xl text-rose-600 mt-1.5">${Fmt.currencyExact(imp.revenue_at_risk)}</p>
            <p class="text-xs text-slate-500 mt-1">${Fmt.number(str.lost_units)} lost units in stressed scenario</p>
          </div>
          <div class="saas-card p-5">
            <p class="text-xs font-semibold uppercase tracking-wider text-slate-500">Extra Safety Buffer</p>
            <p class="font-display font-bold text-2xl text-champagne mt-1.5">+${Fmt.integer(imp.recommended_extra_buffer)} units</p>
            <p class="text-xs text-slate-500 mt-1">Recommended to absorb this shock</p>
          </div>
        </div>

        <div class="saas-card p-5 sm:p-6">
          <h3 class="font-display font-bold text-base text-slate-900 mb-1">30-Day Digital Twin Stock Trajectory</h3>
          <p class="text-xs text-slate-500 mb-4">Compares normal warehouse depletion against your stressed scenario</p>
          <div class="h-80">
            <canvas id="digital-twin-chart"></canvas>
          </div>
        </div>
      </div>
    `;

    lucide.createIcons();
    ChartHelpers.renderSimulationComparisonChart(
      'digital-twin-chart',
      r.days,
      base.stock_series,
      str.stock_series,
      'Normal Operations',
      'Stressed Digital Twin'
    );
  },
};
