/**
 * Page C: Inventory Management
 */

const InventoryPage = {
  items: [],
  categories: [],
  filters: {
    search: '',
    category: 'all',
    status: 'all',
    sortBy: 'stock_asc',
  },

  async render(container) {
    container.innerHTML = renderLoading('Loading inventory stock levels and supplier lead times...');
    try {
      const data = await Api.getInventory();
      this.items = data.items || [];
      this.categories = data.categories || [];
      this.paint(container, data.summary || {});
    } catch (err) {
      container.innerHTML = renderErrorState(
        'Could not load Inventory',
        err.message,
        '() => InventoryPage.render(document.getElementById("main-content"))'
      );
      lucide.createIcons();
    }
  },

  statusBadge(status) {
    const map = {
      out_of_stock: '<span class="px-2.5 py-1 rounded-full text-[11px] font-bold bg-rose-100 text-rose-800">Out of Stock</span>',
      low_stock: '<span class="px-2.5 py-1 rounded-full text-[11px] font-bold bg-amber-100 text-amber-800">Low Stock</span>',
      healthy: '<span class="px-2.5 py-1 rounded-full text-[11px] font-bold bg-emerald-100 text-emerald-800">Healthy</span>',
      overstock: '<span class="px-2.5 py-1 rounded-full text-[11px] font-bold bg-champagne-subtle text-champagne">High / Slow</span>',
    };
    return map[status] || map.healthy;
  },

  getFilteredRows() {
    const q = this.filters.search.trim().toLowerCase();
    let rows = this.items.filter((item) => {
      const matchSearch =
        !q ||
        item.product.toLowerCase().includes(q) ||
        item.category.toLowerCase().includes(q) ||
        (item.attributes || '').toLowerCase().includes(q);
      const matchCat = this.filters.category === 'all' || item.category === this.filters.category;
      const matchStatus = this.filters.status === 'all' || item.status === this.filters.status;
      return matchSearch && matchCat && matchStatus;
    });

    const sorters = {
      stock_asc: (a, b) => a.current_stock - b.current_stock,
      stock_desc: (a, b) => b.current_stock - a.current_stock,
      name_asc: (a, b) => a.product.localeCompare(b.product),
      cost_desc: (a, b) => b.unit_cost - a.unit_cost,
      lead_desc: (a, b) => b.supplier_lead_time - a.supplier_lead_time,
    };
    rows.sort(sorters[this.filters.sortBy] || sorters.stock_asc);
    return rows;
  },

  updateTable() {
    const tbody = document.getElementById('inventory-table-body');
    const countEl = document.getElementById('inventory-result-count');
    if (!tbody) return;

    const rows = this.getFilteredRows();
    if (countEl) {
      countEl.textContent = `Showing ${rows.length} of ${this.items.length} products`;
    }

    if (!rows.length) {
      tbody.innerHTML = `
        <tr>
          <td colspan="8" class="px-5 py-10 text-center text-slate-500">
            No products match your current search or filters.
          </td>
        </tr>
      `;
      return;
    }

    tbody.innerHTML = rows
      .map((item) => {
        const isLow = item.status === 'out_of_stock' || item.status === 'low_stock';
        const cap = Math.max(Number(item.reorder_level || 0) * 2, Number(item.current_stock || 0), 1);
        const pct = Math.max(4, Math.min(100, Math.round((Number(item.current_stock || 0) / cap) * 100)));
        const barColor =
          item.status === 'out_of_stock' || item.status === 'low_stock'
            ? 'bg-rose-600'
            : item.status === 'overstock'
            ? 'bg-amber-500'
            : 'bg-emerald-700';

        return `
        <tr class="${isLow ? 'bg-rose-50/40 urgent-pulse-twice' : ''} transition-colors">
          <td class="px-5 py-3.5">
            <div class="font-semibold text-slate-900">${Fmt.escapeHtml(item.product)}</div>
            <div class="text-[11px] text-slate-500 truncate max-w-xs">${Fmt.escapeHtml(item.attributes || 'Standard specification')}</div>
          </td>
          <td class="px-5 py-3.5">
            <span class="px-2.5 py-1 rounded-lg bg-slate-100 text-slate-700 text-xs font-medium">${Fmt.escapeHtml(item.category)}</span>
          </td>
          <td class="px-5 py-3.5 text-right font-bold ${isLow ? 'text-rose-700' : 'text-slate-900'}">
            <div>${Fmt.integer(item.current_stock)}</div>
            <div class="w-20 sm:w-24 h-1.5 rounded-full bg-slate-200 overflow-hidden ml-auto mt-1" aria-hidden="true">
              <div class="h-full ${barColor} stock-bar-fill rounded-full" style="width: ${pct}%;"></div>
            </div>
          </td>
          <td class="px-5 py-3.5 text-right text-slate-600 font-medium">${Fmt.integer(item.reorder_level)}</td>
          <td class="px-5 py-3.5 text-right text-slate-700">${Fmt.currencyExact(item.unit_cost)}</td>
          <td class="px-5 py-3.5 text-right text-slate-700">${Fmt.integer(item.supplier_lead_time)} days</td>
          <td class="px-5 py-3.5 text-right font-medium text-slate-800">${Fmt.currency(item.stock_value)}</td>
          <td class="px-5 py-3.5 text-center">${this.statusBadge(item.status)}</td>
        </tr>
      `;
      })
      .join('');
  },

  paint(container, summary) {
    container.innerHTML = `
      <div class="space-y-6 fade-in-up">
        <!-- KPI Summary -->
        <div class="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-5">
          <div class="saas-card p-5">
            <p class="text-xs font-semibold uppercase tracking-wider text-slate-500">Total SKUs Tracked</p>
            <p class="font-display font-bold text-2xl text-slate-900 mt-1.5">${Fmt.integer(summary.total_products)}</p>
            <p class="text-xs text-slate-500 mt-1">${Fmt.integer(summary.healthy_count)} healthy stock items</p>
          </div>
          <div class="saas-card p-5">
            <p class="text-xs font-semibold uppercase tracking-wider text-slate-500">Total Units on Hand</p>
            <p class="font-display font-bold text-2xl text-slate-900 mt-1.5">${Fmt.integer(summary.total_units)}</p>
            <p class="text-xs text-slate-500 mt-1">Across all categories</p>
          </div>
          <div class="saas-card p-5">
            <p class="text-xs font-semibold uppercase tracking-wider text-slate-500">Inventory Valuation</p>
            <p class="font-display font-bold text-2xl text-emerald-brand mt-1.5">${Fmt.currency(summary.total_inventory_value)}</p>
            <p class="text-xs text-slate-500 mt-1">Based on unit cost</p>
          </div>
          <div class="saas-card p-5">
            <p class="text-xs font-semibold uppercase tracking-wider text-slate-500">Attention Needed</p>
            <p class="font-display font-bold text-2xl text-rose-600 mt-1.5">${Fmt.integer((summary.low_stock_count || 0) + (summary.out_of_stock_count || 0))}</p>
            <p class="text-xs text-slate-500 mt-1">At or below reorder level</p>
          </div>
        </div>

        <!-- Search, Filter, Sort Controls -->
        <div class="saas-card p-4 sm:p-5">
          <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            <div class="relative">
              <i data-lucide="search" class="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2"></i>
              <input
                type="text"
                id="inv-search"
                placeholder="Search product, category, attributes..."
                value="${Fmt.escapeHtml(this.filters.search)}"
                oninput="InventoryPage.filters.search = this.value; InventoryPage.updateTable();"
                class="w-full pl-10 pr-3.5 py-2 rounded-xl border border-slate-200 text-sm"
              />
            </div>

            <select
              onchange="InventoryPage.filters.category = this.value; InventoryPage.updateTable();"
              class="px-3.5 py-2 rounded-xl border border-slate-200 text-sm bg-white"
            >
              <option value="all">All Categories</option>
              ${this.categories
                .map(
                  (c) =>
                    `<option value="${Fmt.escapeHtml(c)}" ${this.filters.category === c ? 'selected' : ''}>${Fmt.escapeHtml(c)}</option>`
                )
                .join('')}
            </select>

            <select
              onchange="InventoryPage.filters.status = this.value; InventoryPage.updateTable();"
              class="px-3.5 py-2 rounded-xl border border-slate-200 text-sm bg-white"
            >
              <option value="all">All Stock Statuses</option>
              <option value="out_of_stock" ${this.filters.status === 'out_of_stock' ? 'selected' : ''}>Out of Stock</option>
              <option value="low_stock" ${this.filters.status === 'low_stock' ? 'selected' : ''}>Low Stock</option>
              <option value="healthy" ${this.filters.status === 'healthy' ? 'selected' : ''}>Healthy</option>
              <option value="overstock" ${this.filters.status === 'overstock' ? 'selected' : ''}>High / Slow Stock</option>
            </select>

            <select
              onchange="InventoryPage.filters.sortBy = this.value; InventoryPage.updateTable();"
              class="px-3.5 py-2 rounded-xl border border-slate-200 text-sm bg-white"
            >
              <option value="stock_asc" ${this.filters.sortBy === 'stock_asc' ? 'selected' : ''}>Sort: Lowest Stock First</option>
              <option value="stock_desc" ${this.filters.sortBy === 'stock_desc' ? 'selected' : ''}>Sort: Highest Stock First</option>
              <option value="name_asc" ${this.filters.sortBy === 'name_asc' ? 'selected' : ''}>Sort: Product Name (A-Z)</option>
              <option value="cost_desc" ${this.filters.sortBy === 'cost_desc' ? 'selected' : ''}>Sort: Highest Unit Cost</option>
              <option value="lead_desc" ${this.filters.sortBy === 'lead_desc' ? 'selected' : ''}>Sort: Longest Lead Time</option>
            </select>
          </div>
          <div id="inventory-result-count" class="mt-3 text-xs font-medium text-slate-500"></div>
        </div>

        <!-- Inventory Table -->
        <div class="saas-card overflow-hidden">
          <div class="overflow-x-auto">
            <table class="w-full text-left text-sm">
              <thead class="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
                <tr>
                  <th class="px-5 py-3.5 font-semibold">Product &amp; Attributes</th>
                  <th class="px-5 py-3.5 font-semibold">Category</th>
                  <th class="px-5 py-3.5 font-semibold text-right">Current Stock</th>
                  <th class="px-5 py-3.5 font-semibold text-right">Reorder Level</th>
                  <th class="px-5 py-3.5 font-semibold text-right">Unit Cost</th>
                  <th class="px-5 py-3.5 font-semibold text-right">Lead Time</th>
                  <th class="px-5 py-3.5 font-semibold text-right">Stock Value</th>
                  <th class="px-5 py-3.5 font-semibold text-center">Status</th>
                </tr>
              </thead>
              <tbody id="inventory-table-body" class="divide-y divide-slate-100"></tbody>
            </table>
          </div>
        </div>
      </div>
    `;

    this.updateTable();
    lucide.createIcons();
  },
};
