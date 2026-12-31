/**
 * Page B: Sales Analytics (with Date Range Filter, Revenue vs Quantity Comparison, Category Performance, Profit, and Sales/Inventory Anomalies)
 */

const SalesPage = {
  async render(container) {
    container.innerHTML = renderLoading('Analyzing sales trends, category performance, profit, and anomalies...');
    try {
      const data = await Api.getSales(AppState.salesGranularity);
      this.paint(container, data);
    } catch (err) {
      container.innerHTML = renderErrorState(
        'Could not load Sales Analytics',
        err.message,
        '() => SalesPage.render(document.getElementById("main-content"))'
      );
      lucide.createIcons();
    }
  },

  refreshForRange() {
    return SalesPage.render(document.getElementById('main-content'));
  },

  async switchGranularity(granularity) {
    AppState.salesGranularity = granularity;
    await this.render(document.getElementById('main-content'));
  },

  switchMetric(metric) {
    AppState.salesMetric = metric;
    this.render(document.getElementById('main-content'));
  },

  paint(container, data) {
    const s = data.summary || {};
    const anomalies = data.anomalies || [];
    const invAnomalies = data.inventory_anomalies || [];
    const best = data.best_selling || [];
    const worst = data.worst_selling || [];
    const comparison = data.product_comparison || [];
    const categories = data.category_performance || [];

    const granBtn = (val, label) => {
      const active = AppState.salesGranularity === val;
      return `
        <button
          onclick="SalesPage.switchGranularity('${val}')"
          class="px-3.5 py-1.5 rounded-lg text-xs font-semibold transition-all cursor-pointer ${
            active
              ? 'btn-brand-primary shadow-sm'
              : 'text-slate-600 hover:bg-slate-100'
          }"
        >
          ${label}
        </button>
      `;
    };

    const metricBtn = (val, label) => {
      const active = AppState.salesMetric === val;
      return `
        <button
          onclick="SalesPage.switchMetric('${val}')"
          class="px-3 py-1 rounded-lg text-xs font-semibold cursor-pointer ${
            active ? 'btn-brand-primary' : 'text-slate-600 hover:bg-slate-200'
          }"
        >${label}</button>
      `;
    };

    container.innerHTML = `
      <div class="space-y-6 fade-in-up">
        <!-- Date Range Filter Bar -->
        ${renderDateFilterBar(data.date_filter, 'SalesPage.refreshForRange')}

        <!-- Summary Metrics -->
        <div class="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-5">
          <div class="saas-card p-5">
            <p class="text-xs font-semibold uppercase tracking-wider text-slate-500">Total Revenue</p>
            <p class="font-display font-bold text-2xl text-slate-900 mt-1.5">${Fmt.currency(s.total_revenue)}</p>
            <p class="text-xs text-slate-500 mt-1">${Fmt.integer(s.active_days)} active selling days</p>
          </div>
          <div class="saas-card p-5">
            <p class="text-xs font-semibold uppercase tracking-wider text-slate-500">Total Units Sold</p>
            <p class="font-display font-bold text-2xl text-slate-900 mt-1.5">${Fmt.integer(s.total_units)}</p>
            <p class="text-xs text-slate-500 mt-1">Avg order value: ${Fmt.currencyExact(s.avg_order_value)}</p>
          </div>
          <div class="saas-card p-5">
            <p class="text-xs font-semibold uppercase tracking-wider text-slate-500">Estimated Gross Profit</p>
            <p class="font-display font-bold text-2xl ${s.profit_available ? 'text-emerald-700' : 'text-slate-400'} mt-1.5">
              ${s.profit_available ? Fmt.currency(s.total_profit) : 'N/A'}
            </p>
            <p class="text-xs text-slate-500 mt-1">
              ${s.profit_available ? `Margin: ${s.profit_margin_pct}% (from Inventory unit cost)` : 'Requires reliable unit cost in Inventory.csv'}
            </p>
          </div>
          <div class="saas-card p-5">
            <p class="text-xs font-semibold uppercase tracking-wider text-slate-500">Unusual Sales &amp; Stock Events</p>
            <p class="font-display font-bold text-2xl ${anomalies.length + invAnomalies.length > 0 ? 'text-champagne' : 'text-slate-900'} mt-1.5">${anomalies.length + invAnomalies.length}</p>
            <p class="text-xs text-slate-500 mt-1">${anomalies.length} sales spikes/drops &bull; ${invAnomalies.length} stock changes</p>
          </div>
        </div>

        <!-- Trend Chart with Daily/Weekly/Monthly Toggle -->
        <div class="saas-card p-5 sm:p-6">
          <div class="flex flex-wrap items-center justify-between gap-3 mb-4">
            <div>
              <h2 class="font-display font-bold text-base sm:text-lg text-slate-900">Sales Trend Analysis</h2>
              <p class="text-xs text-slate-500">${Fmt.escapeHtml(data.date_filter?.label || '')}</p>
            </div>
            <div class="inline-flex items-center gap-1 p-1 rounded-xl bg-slate-100 border border-slate-200">
              ${granBtn('daily', 'Daily')}
              ${granBtn('weekly', 'Weekly')}
              ${granBtn('monthly', 'Monthly')}
            </div>
          </div>
          <div class="h-80">
            <canvas id="sales-trend-chart"></canvas>
          </div>
        </div>

        <!-- Product Comparison & Best/Worst -->
        <div class="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div class="lg:col-span-7 saas-card p-5 sm:p-6">
            <div class="flex flex-wrap items-center justify-between gap-2 mb-4">
              <div>
                <h2 class="font-display font-bold text-base sm:text-lg text-slate-900">Product-Wise Comparison</h2>
                <p class="text-xs text-slate-500">Top 10 products ranked by ${AppState.salesMetric === 'units' ? 'sales quantity' : 'total revenue'}</p>
              </div>
              <div class="inline-flex items-center gap-1 p-1 rounded-xl bg-slate-100 border border-slate-200">
                ${metricBtn('revenue', 'Revenue (₹)')}
                ${metricBtn('units', 'Quantity (Units)')}
              </div>
            </div>
            <div class="h-80">
              <canvas id="sales-product-chart"></canvas>
            </div>
          </div>

          <div class="lg:col-span-5 space-y-5">
            <!-- Best Selling -->
            <div class="saas-card p-5">
              <div class="flex items-center gap-2 mb-3">
                <span class="w-7 h-7 rounded-lg bg-emerald-100 text-emerald-700 flex items-center justify-center">
                  <i data-lucide="award" class="w-4 h-4"></i>
                </span>
                <h3 class="font-display font-bold text-sm sm:text-base text-slate-900">Best-Selling Products</h3>
              </div>
              <div class="space-y-2">
                ${best
                  .map(
                    (p) => `
                  <div class="flex items-center justify-between text-xs sm:text-sm py-1.5 border-b border-slate-100 last:border-0">
                    <span class="font-medium text-slate-800 truncate pr-2">${Fmt.escapeHtml(p.product)}</span>
                    <span class="text-slate-600 shrink-0">${Fmt.integer(p.units_sold)} units &bull; <strong class="text-slate-900">${Fmt.currency(p.revenue)}</strong></span>
                  </div>
                `
                  )
                  .join('')}
              </div>
            </div>

            <!-- Slow-Moving / Worst Selling -->
            <div class="saas-card p-5">
              <div class="flex items-center gap-2 mb-3">
                <span class="w-7 h-7 rounded-lg bg-amber-100 text-amber-700 flex items-center justify-center">
                  <i data-lucide="trending-down" class="w-4 h-4"></i>
                </span>
                <h3 class="font-display font-bold text-sm sm:text-base text-slate-900">Slow-Moving / Lowest Performers</h3>
              </div>
              <div class="space-y-2">
                ${worst
                  .map(
                    (p) => `
                  <div class="flex items-center justify-between text-xs sm:text-sm py-1.5 border-b border-slate-100 last:border-0">
                    <span class="font-medium text-slate-800 truncate pr-2">${Fmt.escapeHtml(p.product)}</span>
                    <span class="text-slate-600 shrink-0">${Fmt.integer(p.units_sold)} units &bull; <strong class="text-slate-900">${Fmt.currency(p.revenue)}</strong></span>
                  </div>
                `
                  )
                  .join('')}
              </div>
            </div>
          </div>
        </div>

        <!-- Category-Wise Performance -->
        <div class="saas-card overflow-hidden">
          <div class="p-5 border-b border-slate-100">
            <h2 class="font-display font-bold text-base text-slate-900">Category-Wise Performance</h2>
            <p class="text-xs text-slate-500">Revenue, sales quantity, and conditional profit grouped by category</p>
          </div>
          <div class="overflow-x-auto">
            <table class="w-full text-left text-sm">
              <thead class="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
                <tr>
                  <th class="px-5 py-3 font-semibold">Category</th>
                  <th class="px-5 py-3 font-semibold text-right">Products</th>
                  <th class="px-5 py-3 font-semibold text-right">Units Sold</th>
                  <th class="px-5 py-3 font-semibold text-right">Total Revenue</th>
                  <th class="px-5 py-3 font-semibold text-right">Est. Profit</th>
                  <th class="px-5 py-3 font-semibold text-right">Share</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-slate-100">
                ${categories
                  .map(
                    (c) => `
                  <tr class="hover:bg-slate-50/70">
                    <td class="px-5 py-3 font-semibold text-slate-900">${Fmt.escapeHtml(c.category)}</td>
                    <td class="px-5 py-3 text-right text-slate-600">${Fmt.integer(c.product_count)}</td>
                    <td class="px-5 py-3 text-right">${Fmt.integer(c.units_sold)}</td>
                    <td class="px-5 py-3 text-right font-semibold text-slate-900">${Fmt.currencyExact(c.revenue)}</td>
                    <td class="px-5 py-3 text-right ${c.cost_reliable ? 'text-emerald-700 font-semibold' : 'text-slate-400'}">
                      ${c.cost_reliable && c.profit !== null ? `${Fmt.currencyExact(c.profit)} (${c.profit_margin_pct}%)` : 'N/A'}
                    </td>
                    <td class="px-5 py-3 text-right font-semibold text-champagne">${c.revenue_share.toFixed(1)}%</td>
                  </tr>
                `
                  )
                  .join('')}
              </tbody>
            </table>
          </div>
        </div>

        <!-- Unusual Changes: Sales & Inventory Anomalies -->
        <div class="saas-card p-5 sm:p-6">
          <div class="flex items-center gap-2.5 mb-4">
            <div class="w-9 h-9 rounded-xl bg-champagne-subtle text-champagne flex items-center justify-center">
              <i data-lucide="zap" class="w-5 h-5"></i>
            </div>
            <div>
              <h2 class="font-display font-bold text-base sm:text-lg text-slate-900">Unusual Sales Spikes &amp; Drops</h2>
              <p class="text-xs text-slate-500">Days where sales or stock changed sharply compared to your normal average</p>
            </div>
          </div>

          ${
            anomalies.length || invAnomalies.length
              ? `
            <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
              ${anomalies
                .map(
                  (a) => `
                <div class="p-4 rounded-xl border ${a.type === 'spike' ? 'bg-emerald-subtle border-slate-200' : 'bg-rose-50/60 border-rose-200'}">
                  <div class="flex items-center justify-between gap-2 mb-1.5">
                    <span class="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-bold ${a.type === 'spike' ? 'btn-champagne' : 'bg-rose-600 text-white'}">
                      Sales ${a.type === 'spike' ? 'Spike' : 'Drop'} (${a.deviation_pct > 0 ? '+' : ''}${a.deviation_pct.toFixed(0)}%)
                    </span>
                    <span class="text-xs font-medium text-slate-500">${Fmt.escapeHtml(a.date)}</span>
                  </div>
                  <h4 class="font-semibold text-sm text-slate-900">${Fmt.escapeHtml(a.product)}</h4>
                  <p class="text-xs text-slate-700 mt-1 leading-relaxed">${Fmt.escapeHtml(a.explanation)}</p>
                </div>
              `
                )
                .join('')}
              ${invAnomalies
                .map(
                  (ia) => `
                <div class="p-4 rounded-xl border bg-amber-50/60 border-amber-200">
                  <div class="flex items-center justify-between gap-2 mb-1.5">
                    <span class="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-bold bg-amber-600 text-white">
                      Inventory Anomaly
                    </span>
                    <span class="text-xs font-medium text-slate-500">Stock: ${Fmt.integer(ia.current_stock)}</span>
                  </div>
                  <h4 class="font-semibold text-sm text-slate-900">${Fmt.escapeHtml(ia.product)}</h4>
                  <p class="text-xs text-slate-700 mt-1 leading-relaxed">${Fmt.escapeHtml(ia.explanation)}</p>
                </div>
              `
                )
                .join('')}
            </div>
          `
              : '<p class="text-sm text-slate-500 py-4">No statistically significant anomalies detected in this period.</p>'
          }
        </div>

        <!-- Complete Product Breakdown Table -->
        <div class="saas-card overflow-hidden">
          <div class="p-5 border-b border-slate-100">
            <h2 class="font-display font-bold text-base text-slate-900">All Products Sales &amp; Profit Breakdown</h2>
          </div>
          <div class="overflow-x-auto">
            <table class="w-full text-left text-sm">
              <thead class="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
                <tr>
                  <th class="px-5 py-3 font-semibold">Product</th>
                  <th class="px-5 py-3 font-semibold">Category</th>
                  <th class="px-5 py-3 font-semibold text-right">Units Sold</th>
                  <th class="px-5 py-3 font-semibold text-right">Avg Selling Price</th>
                  <th class="px-5 py-3 font-semibold text-right">Total Revenue</th>
                  <th class="px-5 py-3 font-semibold text-right">Est. Profit (Margin)</th>
                  <th class="px-5 py-3 font-semibold text-right">Share</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-slate-100">
                ${comparison
                  .map(
                    (row) => `
                  <tr class="hover:bg-slate-50/70">
                    <td class="px-5 py-3 font-medium text-slate-900">${Fmt.escapeHtml(row.product)}</td>
                    <td class="px-5 py-3 text-slate-600">${Fmt.escapeHtml(row.category)}</td>
                    <td class="px-5 py-3 text-right font-medium">${Fmt.integer(row.units_sold)}</td>
                    <td class="px-5 py-3 text-right text-slate-600">${Fmt.currencyExact(row.avg_price)}</td>
                    <td class="px-5 py-3 text-right font-semibold text-slate-900">${Fmt.currencyExact(row.revenue)}</td>
                    <td class="px-5 py-3 text-right ${row.cost_reliable ? 'text-emerald-700 font-semibold' : 'text-slate-400 text-xs'}">
                      ${row.cost_reliable && row.profit !== null ? `${Fmt.currencyExact(row.profit)} (${row.profit_margin_pct}%)` : 'N/A (Cost missing)'}
                    </td>
                    <td class="px-5 py-3 text-right text-champagne font-semibold">${row.revenue_share.toFixed(1)}%</td>
                  </tr>
                `
                  )
                  .join('')}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    `;

    lucide.createIcons();
    ChartHelpers.renderSalesTrendChart('sales-trend-chart', data.time_series || []);
    ChartHelpers.renderProductComparisonChart('sales-product-chart', comparison, AppState.salesMetric);
  },
};
