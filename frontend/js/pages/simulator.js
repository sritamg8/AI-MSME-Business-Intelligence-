/**
 * Page: AI What-If Business Simulator
 */

const SimulatorPage = {
  products: [],
  selectedProduct: null,
  lastResult: null,

  async render(container) {
    container.innerHTML = renderLoading('Loading product baselines for What-If simulation...');
    try {
      const res = await Api.getSimulatorProducts();
      this.products = res.products || [];
      if (!this.products.length) {
        container.innerHTML = renderErrorState('No Products Available', 'Upload Inventory.csv and Sales.csv to run simulations.');
        lucide.createIcons();
        return;
      }
      if (!this.selectedProduct || !this.products.some((p) => p.product === this.selectedProduct)) {
        this.selectedProduct = this.products[0].product;
      }
      const meta = this.getSelectedMeta();
      this.lastResult = await Api.runWhatIf({
        product: meta.product,
        selling_price: meta.selling_price,
        expected_daily_demand: meta.baseline_daily_demand,
        purchase_quantity: Math.max(0, Math.round(meta.reorder_level)),
        supplier_lead_time: meta.supplier_lead_time,
        horizon_days: 30,
      });
      this.paint(container);
    } catch (err) {
      container.innerHTML = renderErrorState('Simulator Error', err.message, '() => SimulatorPage.render(document.getElementById("main-content"))');
      lucide.createIcons();
    }
  },

  getSelectedMeta() {
    return this.products.find((p) => p.product === this.selectedProduct) || this.products[0];
  },

  async onProductChange(productName) {
    this.selectedProduct = productName;
    await this.render(document.getElementById('main-content'));
  },

  async runFromForm(e) {
    if (e) e.preventDefault();
    const submitBtn = e?.target?.querySelector('button[type="submit"]') || null;
    const payload = {
      product: this.selectedProduct,
      selling_price: Number(document.getElementById('sim-price').value),
      expected_daily_demand: Number(document.getElementById('sim-demand').value),
      purchase_quantity: Number(document.getElementById('sim-qty').value),
      supplier_lead_time: Number(document.getElementById('sim-lead').value),
      horizon_days: Number(document.getElementById('sim-horizon').value || 30),
    };
    await withButtonLoading(
      submitBtn,
      async () => {
        try {
          this.lastResult = await Api.runWhatIf(payload);
          this.paint(document.getElementById('main-content'));
        } catch (err) {
          showToast(err.message, 'error');
        }
      },
      'Simulating...'
    );
  },

  paint(container) {
    const meta = this.getSelectedMeta();
    const r = this.lastResult;
    const simIn = r.inputs.simulated;
    const base = r.baseline;
    const sim = r.simulated;
    const d = r.deltas;

    container.innerHTML = `
      <div class="space-y-6 fade-in-up">
        <!-- Controls & Parameters -->
        <form onsubmit="SimulatorPage.runFromForm(event)" class="saas-card p-5 sm:p-6 space-y-4">
          <div class="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 class="font-display font-bold text-base sm:text-lg text-slate-900">Configure What-If Scenario</h2>
              <p class="text-xs text-slate-500">Adjust selling price, expected daily sales, order size, or supplier delivery time</p>
            </div>
            <button type="submit" class="btn-brand-primary px-5 py-2.5 rounded-xl text-xs sm:text-sm font-semibold cursor-pointer flex items-center gap-2">
              <i data-lucide="play" class="w-4 h-4"></i> Run Simulation
            </button>
          </div>

          <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 text-xs sm:text-sm">
            <div>
              <label class="block text-xs font-semibold text-slate-500 mb-1">Product</label>
              <select id="sim-product" onchange="SimulatorPage.onProductChange(this.value)" class="w-full px-3 py-2 rounded-xl border border-slate-200 bg-white font-semibold">
                ${this.products.map((p) => `<option value="${Fmt.escapeHtml(p.product)}" ${p.product === this.selectedProduct ? 'selected' : ''}>${Fmt.escapeHtml(p.product)} (Stock: ${Fmt.integer(p.current_stock)})</option>`).join('')}
              </select>
            </div>

            <div>
              <label class="block text-xs font-semibold text-slate-500 mb-1">Selling Price (₹) <span class="text-slate-400">(Current: ${formatCurrency(meta.selling_price)})</span></label>
              <input id="sim-price" type="number" step="0.01" min="0" value="${simIn.selling_price}" class="w-full px-3 py-2 rounded-xl border border-slate-200" required />
            </div>

            <div>
              <label class="block text-xs font-semibold text-slate-500 mb-1">Expected Daily Demand (Units/Day) <span class="text-slate-400">(Avg: ${meta.baseline_daily_demand})</span></label>
              <input id="sim-demand" type="number" step="0.1" min="0" value="${simIn.expected_daily_demand}" class="w-full px-3 py-2 rounded-xl border border-slate-200" required />
            </div>

            <div>
              <label class="block text-xs font-semibold text-slate-500 mb-1">Planned Purchase Quantity (Units)</label>
              <input id="sim-qty" type="number" step="1" min="0" value="${simIn.purchase_quantity}" class="w-full px-3 py-2 rounded-xl border border-slate-200" required />
            </div>

            <div>
              <label class="block text-xs font-semibold text-slate-500 mb-1">Supplier Delivery Time (Days) <span class="text-slate-400">(Current: ${meta.supplier_lead_time}d)</span></label>
              <input id="sim-lead" type="number" step="1" min="0" value="${simIn.supplier_lead_time}" class="w-full px-3 py-2 rounded-xl border border-slate-200" required />
            </div>

            <div>
              <label class="block text-xs font-semibold text-slate-500 mb-1">Simulation Period</label>
              <select id="sim-horizon" class="w-full px-3 py-2 rounded-xl border border-slate-200 bg-white">
                <option value="14" ${r.horizon_days === 14 ? 'selected' : ''}>14 Days</option>
                <option value="30" ${r.horizon_days === 30 ? 'selected' : ''}>30 Days</option>
                <option value="60" ${r.horizon_days === 60 ? 'selected' : ''}>60 Days</option>
                <option value="90" ${r.horizon_days === 90 ? 'selected' : ''}>90 Days</option>
              </select>
            </div>
          </div>
        </form>

        <!-- Impact Summary Cards -->
        <div class="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-5">
          <div class="saas-card p-5">
            <p class="text-xs font-semibold uppercase tracking-wider text-slate-500">Projected ${r.horizon_days}d Revenue</p>
            <p class="font-display font-bold text-2xl text-slate-900 mt-1.5">${Fmt.currencyExact(sim.projected_revenue)}</p>
            <p class="text-xs ${d.revenue_change >= 0 ? 'text-emerald-600' : 'text-rose-600'} font-semibold mt-1">
              ${d.revenue_change >= 0 ? '+' : ''}${Fmt.currencyExact(d.revenue_change)} vs baseline (${Fmt.currencyExact(base.projected_revenue)})
            </p>
          </div>
          <div class="saas-card p-5">
            <p class="text-xs font-semibold uppercase tracking-wider text-slate-500">Estimated Profit</p>
            <p class="font-display font-bold text-2xl ${r.cost_reliable ? 'text-emerald-700' : 'text-slate-400'} mt-1.5">
              ${r.cost_reliable ? Fmt.currencyExact(sim.projected_profit) : 'N/A'}
            </p>
            <p class="text-xs text-slate-500 mt-1">
              ${r.cost_reliable && d.profit_change !== null ? `${d.profit_change >= 0 ? '+' : ''}${Fmt.currencyExact(d.profit_change)} vs baseline` : 'Unit cost missing in Inventory'}
            </p>
          </div>
          <div class="saas-card p-5">
            <p class="text-xs font-semibold uppercase tracking-wider text-slate-500">Projected Units Sold</p>
            <p class="font-display font-bold text-2xl text-emerald-brand mt-1.5">${Fmt.number(sim.projected_units_sold)} units</p>
            <p class="text-xs ${sim.lost_sales_units > 0 ? 'text-rose-600 font-semibold' : 'text-slate-500'} mt-1">
              ${sim.lost_sales_units > 0 ? `${sim.lost_sales_units} missed sales from stockout` : 'Zero stockout losses'}
            </p>
          </div>
          <div class="saas-card p-5">
            <p class="text-xs font-semibold uppercase tracking-wider text-slate-500">Extra Purchasing Needed</p>
            <p class="font-display font-bold text-2xl text-champagne mt-1.5">${Fmt.integer(sim.additional_units_needed)} units</p>
            <p class="text-xs text-slate-500 mt-1">Ending stock: ${Fmt.number(sim.ending_stock)} units</p>
          </div>
        </div>

        <!-- Comparison Chart -->
        <div class="saas-card p-5 sm:p-6">
          <div class="mb-4">
            <h3 class="font-display font-bold text-base text-slate-900">Simulated Inventory Path vs Current Baseline</h3>
            <p class="text-xs text-slate-500">${Fmt.escapeHtml(r.limitation_note)}</p>
          </div>
          <div class="h-80">
            <canvas id="whatif-chart"></canvas>
          </div>
        </div>
      </div>
    `;

    lucide.createIcons();
    ChartHelpers.renderSimulationComparisonChart(
      'whatif-chart',
      r.days,
      base.daily_stock,
      sim.daily_stock,
      'Current Baseline Stock',
      'Simulated Scenario Stock'
    );
  },
};
