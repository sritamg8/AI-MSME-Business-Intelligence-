/**
 * Page: Dead Stock Recovery Assistant
 */

const DeadStockPage = {
  days: 30,
  maxUnits: 2,

  async render(container) {
    container.innerHTML = renderLoading('Scanning slow-moving inventory and building recovery plans...');
    try {
      const data = await Api.getDeadStock(this.days, this.maxUnits);
      this.paint(container, data);
    } catch (err) {
      container.innerHTML = renderErrorState('Could not load Dead Stock Recovery', err.message, '() => DeadStockPage.render(document.getElementById("main-content"))');
      lucide.createIcons();
    }
  },

  async updateFilters() {
    this.days = Number(document.getElementById('ds-days').value);
    this.maxUnits = Number(document.getElementById('ds-max-units').value);
    await this.render(document.getElementById('main-content'));
  },

  paint(container, data) {
    const s = data.summary || {};
    const items = data.items || [];

    container.innerHTML = `
      <div class="space-y-6 fade-in-up">
        <!-- Configurable Filter Bar -->
        <div class="saas-card p-4 sm:p-5 flex flex-wrap items-center justify-between gap-4">
          <div class="flex flex-wrap items-center gap-3 text-xs sm:text-sm">
            <label class="font-semibold text-slate-600">Lookback Period:</label>
            <select id="ds-days" onchange="DeadStockPage.updateFilters()" class="px-3 py-1.5 rounded-xl border border-slate-200 bg-white font-semibold">
              ${[14, 30, 45, 60, 90].map((d) => `<option value="${d}" ${this.days === d ? 'selected' : ''}>Last ${d} Days</option>`).join('')}
            </select>
            <label class="font-semibold text-slate-600 ml-2">Max Units Sold:</label>
            <select id="ds-max-units" onchange="DeadStockPage.updateFilters()" class="px-3 py-1.5 rounded-xl border border-slate-200 bg-white font-semibold">
              ${[0, 1, 2, 5, 10].map((u) => `<option value="${u}" ${this.maxUnits === u ? 'selected' : ''}>&le; ${u} units</option>`).join('')}
            </select>
          </div>
          <span class="text-xs text-slate-500">${Fmt.escapeHtml(s.data_note || '')}</span>
        </div>

        <!-- Summary Cards -->
        <div class="grid grid-cols-1 sm:grid-cols-3 gap-5">
          <div class="saas-card p-5">
            <p class="text-xs font-semibold uppercase tracking-wider text-slate-500">Dead / Slow Products</p>
            <p class="font-display font-bold text-2xl text-amber-700 mt-1.5">${Fmt.integer(s.dead_stock_count)}</p>
            <p class="text-xs text-slate-500 mt-1">Sold &le; ${s.max_units_sold} units in ${s.lookback_days} days</p>
          </div>
          <div class="saas-card p-5">
            <p class="text-xs font-semibold uppercase tracking-wider text-slate-500">Working Capital Tied Up</p>
            <p class="font-display font-bold text-2xl text-rose-600 mt-1.5">${Fmt.currencyExact(s.capital_tied_up)}</p>
            <p class="text-xs text-slate-500 mt-1">Based on Inventory unit cost</p>
          </div>
          <div class="saas-card p-5">
            <p class="text-xs font-semibold uppercase tracking-wider text-slate-500">Recovery Strategy</p>
            <p class="font-display font-bold text-lg text-champagne mt-1.5">Discounts + Bundles</p>
            <p class="text-xs text-slate-500 mt-1">Paired with your real top-selling items</p>
          </div>
        </div>

        <!-- Dead Stock Action Cards -->
        <div class="space-y-4">
          ${
            items.length
              ? items
                  .map(
                    (it) => `
                <div class="saas-card p-5 sm:p-6">
                  <div class="flex flex-wrap items-start justify-between gap-4 mb-4">
                    <div>
                      <div class="flex items-center gap-2 mb-1">
                        <span class="px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-amber-100 text-amber-800">${Fmt.integer(it.sold_in_period)} sold in ${s.lookback_days}d</span>
                        <span class="text-xs text-slate-500">${Fmt.escapeHtml(it.category)}</span>
                      </div>
                      <h3 class="font-display font-bold text-lg text-slate-900">${Fmt.escapeHtml(it.product)}</h3>
                    </div>
                    <div class="text-right">
                      <div class="text-xs text-slate-500">${Fmt.integer(it.current_stock)} units sitting in stock</div>
                      <div class="font-display font-bold text-lg text-rose-600">${Fmt.currencyExact(it.capital_tied_up)} tied up</div>
                    </div>
                  </div>

                  <div class="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                    <div class="p-3 rounded-xl bg-slate-50 border border-slate-200/80">
                      <div class="font-bold text-slate-900 mb-0.5">1. Margin-Safe Discount</div>
                      <p class="text-slate-600">${Fmt.escapeHtml(it.actions.discount)}</p>
                    </div>
                    <div class="p-3 rounded-xl bg-slate-50 border border-slate-200/80">
                      <div class="font-bold text-slate-900 mb-0.5">2. Smart Product Bundle</div>
                      <p class="text-slate-600">${Fmt.escapeHtml(it.actions.bundle)}</p>
                    </div>
                    <div class="p-3 rounded-xl bg-slate-50 border border-slate-200/80">
                      <div class="font-bold text-slate-900 mb-0.5">3. Promotional Campaign</div>
                      <p class="text-slate-600">${Fmt.escapeHtml(it.actions.campaign)}</p>
                    </div>
                    <div class="p-3 rounded-xl bg-slate-50 border border-slate-200/80">
                      <div class="font-bold text-slate-900 mb-0.5">4. Reduce Future Purchasing</div>
                      <p class="text-slate-600">${Fmt.escapeHtml(it.actions.purchasing)}</p>
                    </div>
                  </div>
                </div>
              `
                  )
                  .join('')
              : '<div class="saas-card p-10 text-center text-slate-500">No dead stock found for this period and threshold!</div>'
          }
        </div>
      </div>
    `;
    lucide.createIcons();
  },
};
