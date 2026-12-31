/**
 * Page: Suppliers & Purchase Orders Management
 */

const SuppliersPage = {
  data: null,
  orderFilter: 'all',

  async render(container) {
    container.innerHTML = renderLoading('Loading supplier directory, lead times, and purchase orders...');
    try {
      const [supData, invData] = await Promise.all([Api.getSuppliers(), Api.getInventory()]);
      this.data = supData;
      this.inventoryItems = invData.items || [];
      this.paint(container);
    } catch (err) {
      container.innerHTML = renderErrorState(
        'Could not load Suppliers & Orders',
        err.message,
        '() => SuppliersPage.render(document.getElementById("main-content"))'
      );
      lucide.createIcons();
    }
  },

  setOrderFilter(status) {
    this.orderFilter = status;
    this.paint(document.getElementById('main-content'));
  },

  async handleCreateSupplier(e) {
    e.preventDefault();
    const form = e.target;
    const submitBtn = form.querySelector('button[type="submit"]');
    const payload = {
      name: form.sup_name.value.trim(),
      contact_person: form.sup_contact.value.trim(),
      email: form.sup_email.value.trim(),
      phone: form.sup_phone.value.trim(),
      lead_time_days: Number(form.sup_lead.value || 7),
      notes: form.sup_notes.value.trim(),
    };
    await withButtonLoading(
      submitBtn,
      async () => {
        try {
          await Api.createSupplier(payload);
          showToast(`Added supplier "${payload.name}"`, 'success');
          await this.render(document.getElementById('main-content'));
        } catch (err) {
          showToast(err.message, 'error');
        }
      },
      'Adding...'
    );
  },

  async handleCreatePO(e) {
    e.preventDefault();
    const form = e.target;
    const submitBtn = form.querySelector('button[type="submit"]');
    const payload = {
      product: form.po_product.value,
      supplier_id: form.po_supplier.value ? Number(form.po_supplier.value) : null,
      quantity: Number(form.po_qty.value),
      notes: form.po_notes.value.trim(),
    };
    await withButtonLoading(
      submitBtn,
      async () => {
        try {
          const po = await Api.createPurchaseOrder(payload);
          showToast(`Created ${po.po_number} for ${po.product}`, 'success');
          await refreshGlobalBadges();
          await this.render(document.getElementById('main-content'));
        } catch (err) {
          showToast(err.message, 'error');
        }
      },
      'Creating PO...'
    );
  },

  async updateOrderStatus(orderId, status) {
    try {
      const res = await Api.updatePurchaseOrderStatus(orderId, status);
      showToast(
        status === 'Received'
          ? `${res.po_number} marked Received — inventory stock updated!`
          : `${res.po_number} updated to ${status}.`,
        'success'
      );
      await refreshGlobalBadges();
      await this.render(document.getElementById('main-content'));
    } catch (err) {
      showToast(err.message, 'error');
    }
  },

  paint(container) {
    const s = this.data.summary || {};
    const suppliers = this.data.suppliers || [];
    const orders = this.data.purchase_orders || [];
    const filteredOrders =
      this.orderFilter === 'all'
        ? orders
        : orders.filter((o) => o.status === this.orderFilter);

    const statusBadge = {
      Pending: 'bg-amber-100 text-amber-800',
      'In Transit': 'bg-emerald-subtle text-emerald-brand',
      Received: 'bg-emerald-100 text-emerald-800',
      Cancelled: 'bg-slate-200 text-slate-600',
    };

    const filterBtn = (key, label) => {
      const active = this.orderFilter === key;
      return `
        <button
          onclick="SuppliersPage.setOrderFilter('${key}')"
          class="px-3 py-1.5 rounded-lg text-xs font-semibold cursor-pointer ${
            active
              ? 'btn-brand-primary'
              : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
          }"
        >${label}</button>
      `;
    };

    container.innerHTML = `
      <div class="space-y-6 fade-in-up">
        <!-- KPI Summary -->
        <div class="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-5">
          <div class="saas-card p-5">
            <p class="text-xs font-semibold uppercase tracking-wider text-slate-500">Active Suppliers</p>
            <p class="font-display font-bold text-2xl text-slate-900 mt-1.5">${Fmt.integer(s.total_suppliers)}</p>
            <p class="text-xs text-slate-500 mt-1">Connected to product catalog</p>
          </div>
          <div class="saas-card p-5">
            <p class="text-xs font-semibold uppercase tracking-wider text-slate-500">Pending / In-Transit POs</p>
            <p class="font-display font-bold text-2xl text-amber-700 mt-1.5">${Fmt.integer(s.pending_orders_count)}</p>
            <p class="text-xs text-slate-500 mt-1">Awaiting delivery</p>
          </div>
          <div class="saas-card p-5">
            <p class="text-xs font-semibold uppercase tracking-wider text-slate-500">Open Order Commitment</p>
            <p class="font-display font-bold text-2xl text-emerald-brand mt-1.5">${Fmt.currency(s.pending_orders_value)}</p>
            <p class="text-xs text-slate-500 mt-1">Pending purchase capital</p>
          </div>
          <div class="saas-card p-5">
            <p class="text-xs font-semibold uppercase tracking-wider text-slate-500">Completed Deliveries</p>
            <p class="font-display font-bold text-2xl text-emerald-600 mt-1.5">${Fmt.integer(s.completed_orders_count)}</p>
            <p class="text-xs text-slate-500 mt-1">Historical POs received</p>
          </div>
        </div>

        <!-- Forms Row: Add Supplier + Create Purchase Order -->
        <div class="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <!-- Add Supplier -->
          <form onsubmit="SuppliersPage.handleCreateSupplier(event)" class="saas-card p-5 space-y-3">
            <div class="flex items-center gap-2 mb-1">
              <div class="w-8 h-8 rounded-lg bg-emerald-subtle text-emerald-brand flex items-center justify-center">
                <i data-lucide="building-2" class="w-4 h-4"></i>
              </div>
              <h2 class="font-display font-bold text-base text-slate-900">Add New Supplier</h2>
            </div>
            <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <input name="sup_name" required placeholder="Supplier Name *" class="px-3 py-2 rounded-xl border border-slate-200 text-xs sm:text-sm" />
              <input name="sup_contact" placeholder="Contact Person" class="px-3 py-2 rounded-xl border border-slate-200 text-xs sm:text-sm" />
              <input name="sup_email" type="email" placeholder="Email Address" class="px-3 py-2 rounded-xl border border-slate-200 text-xs sm:text-sm" />
              <input name="sup_phone" placeholder="Phone Number" class="px-3 py-2 rounded-xl border border-slate-200 text-xs sm:text-sm" />
              <input name="sup_lead" type="number" min="1" value="7" required placeholder="Lead Time (days)" class="px-3 py-2 rounded-xl border border-slate-200 text-xs sm:text-sm" />
              <input name="sup_notes" placeholder="Notes / Specialties" class="px-3 py-2 rounded-xl border border-slate-200 text-xs sm:text-sm" />
            </div>
            <button type="submit" class="btn-brand-primary px-4 py-2 rounded-xl text-xs font-semibold cursor-pointer">
              Save Supplier
            </button>
          </form>

          <!-- Create Purchase Order -->
          <form onsubmit="SuppliersPage.handleCreatePO(event)" class="saas-card p-5 space-y-3">
            <div class="flex items-center gap-2 mb-1">
              <div class="w-8 h-8 rounded-lg bg-champagne-subtle text-champagne flex items-center justify-center">
                <i data-lucide="clipboard-plus" class="w-4 h-4"></i>
              </div>
              <h2 class="font-display font-bold text-base text-slate-900">Create Purchase Order</h2>
            </div>
            <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <select name="po_product" required class="px-3 py-2 rounded-xl border border-slate-200 text-xs sm:text-sm bg-white">
                ${this.inventoryItems
                  .map((i) => `<option value="${Fmt.escapeHtml(i.product)}">${Fmt.escapeHtml(i.product)} (Stock: ${Fmt.integer(i.current_stock)})</option>`)
                  .join('')}
              </select>
              <select name="po_supplier" class="px-3 py-2 rounded-xl border border-slate-200 text-xs sm:text-sm bg-white">
                <option value="">Auto-match Assigned Supplier</option>
                ${suppliers
                  .map((sup) => `<option value="${sup.id}">${Fmt.escapeHtml(sup.name)} (${sup.lead_time_days}d)</option>`)
                  .join('')}
              </select>
              <input name="po_qty" type="number" min="1" value="25" required placeholder="Order Quantity *" class="px-3 py-2 rounded-xl border border-slate-200 text-xs sm:text-sm" />
              <input name="po_notes" placeholder="Order Notes" class="px-3 py-2 rounded-xl border border-slate-200 text-xs sm:text-sm" />
            </div>
            <button type="submit" class="btn-brand-primary px-4 py-2 rounded-xl text-xs font-semibold cursor-pointer">
              Create Pending PO
            </button>
          </form>
        </div>

        <!-- Suppliers Directory -->
        <div class="saas-card p-5 sm:p-6">
          <h2 class="font-display font-bold text-base sm:text-lg text-slate-900 mb-4">Supplier Directory &amp; Lead Times</h2>
          <div class="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
            ${suppliers
              .map(
                (sup) => `
              <div class="p-4 rounded-xl border border-slate-200 bg-slate-50/70">
                <div class="flex items-start justify-between gap-2">
                  <h3 class="font-bold text-sm text-slate-900">${Fmt.escapeHtml(sup.name)}</h3>
                  <span class="px-2 py-0.5 rounded-full text-[11px] font-bold bg-champagne-subtle text-champagne">${sup.lead_time_days}d lead</span>
                </div>
                <p class="text-xs text-slate-600 mt-1">${Fmt.escapeHtml(sup.contact_person || 'Account Rep')} &bull; ${Fmt.escapeHtml(sup.email || 'No email')}</p>
                <p class="text-xs text-slate-500 mt-1">${Fmt.escapeHtml(sup.notes || '')}</p>
                <div class="mt-3 p-2.5 rounded-lg bg-white border border-slate-200/80 text-[11px]">
                  <div class="flex items-center justify-between mb-1">
                    <span class="font-semibold text-slate-600">Supplier Reliability Score</span>
                    ${
                      sup.reliability_sufficient
                        ? `<span class="px-2 py-0.5 rounded-full font-bold ${sup.reliability_score >= 85 ? 'bg-emerald-100 text-emerald-800' : sup.reliability_score >= 65 ? 'bg-amber-100 text-amber-800' : 'bg-rose-100 text-rose-800'}">${sup.reliability_score}% (${Fmt.escapeHtml(sup.reliability_label)})</span>`
                        : `<span class="px-2 py-0.5 rounded-full font-semibold bg-slate-100 text-slate-600">Insufficient History</span>`
                    }
                  </div>
                  <div class="text-slate-500">
                    ${
                      sup.reliability_sufficient
                        ? `${sup.on_time_deliveries}/${sup.completed_orders} on-time &bull; ${sup.late_deliveries} late &bull; Avg delivery: ${sup.avg_actual_delivery_days}d`
                        : `Completed orders: ${sup.completed_orders || 0} (need at least 2 completed POs to score reliably)`
                    }
                  </div>
                </div>
                <div class="mt-2.5 pt-2 border-t border-slate-200/70 flex items-center justify-between text-[11px] text-slate-600">
                  <span>${sup.assigned_products} assigned SKU(s)</span>
                  <span class="font-semibold text-amber-600">&#9733; ${Number(sup.rating).toFixed(1)}</span>
                </div>
              </div>
            `
              )
              .join('')}
          </div>
        </div>

        <!-- Purchase Orders & History -->
        <div class="saas-card overflow-hidden">
          <div class="p-5 border-b border-slate-100 flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 class="font-display font-bold text-base text-slate-900">Purchase History &amp; Pending Orders</h2>
              <p class="text-xs text-slate-500">Marking a pending order as Received automatically adds units to current stock</p>
            </div>
            <div class="flex flex-wrap gap-1.5">
              ${filterBtn('all', 'All')}
              ${filterBtn('Pending', 'Pending')}
              ${filterBtn('In Transit', 'In Transit')}
              ${filterBtn('Received', 'Received')}
            </div>
          </div>
          <div class="overflow-x-auto">
            <table class="w-full text-left text-sm">
              <thead class="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
                <tr>
                  <th class="px-4 py-3 font-semibold">PO #</th>
                  <th class="px-4 py-3 font-semibold">Product</th>
                  <th class="px-4 py-3 font-semibold">Supplier</th>
                  <th class="px-4 py-3 font-semibold text-right">Qty</th>
                  <th class="px-4 py-3 font-semibold text-right">Total Cost</th>
                  <th class="px-4 py-3 font-semibold">Expected</th>
                  <th class="px-4 py-3 font-semibold text-center">Status</th>
                  <th class="px-4 py-3 font-semibold text-right">Action</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-slate-100">
                ${
                  filteredOrders.length
                    ? filteredOrders
                        .map(
                          (o) => `
                    <tr class="hover:bg-slate-50/70">
                      <td class="px-4 py-3 font-semibold text-slate-900">${Fmt.escapeHtml(o.po_number)}</td>
                      <td class="px-4 py-3 text-slate-800">${Fmt.escapeHtml(o.product)}</td>
                      <td class="px-4 py-3 text-slate-600 text-xs">${Fmt.escapeHtml(o.supplier_name)}</td>
                      <td class="px-4 py-3 text-right font-medium">${Fmt.integer(o.quantity)}</td>
                      <td class="px-4 py-3 text-right font-semibold text-slate-900">${Fmt.currencyExact(o.total_cost)}</td>
                      <td class="px-4 py-3 text-xs text-slate-600">${Fmt.escapeHtml(o.expected_date)}</td>
                      <td class="px-4 py-3 text-center">
                        <span class="px-2.5 py-0.5 rounded-full text-[11px] font-bold ${statusBadge[o.status] || statusBadge.Pending}">
                          ${Fmt.escapeHtml(o.status)}
                        </span>
                      </td>
                      <td class="px-4 py-3 text-right whitespace-nowrap">
                        ${
                          o.status === 'Pending'
                            ? `<button onclick="SuppliersPage.updateOrderStatus(${o.id}, 'In Transit')" class="text-xs font-semibold text-champagne hover:underline mr-2 cursor-pointer">Ship</button>
                               <button onclick="SuppliersPage.updateOrderStatus(${o.id}, 'Received')" class="text-xs font-semibold text-emerald-700 hover:underline cursor-pointer">Receive</button>`
                            : o.status === 'In Transit'
                              ? `<button onclick="SuppliersPage.updateOrderStatus(${o.id}, 'Received')" class="text-xs font-semibold text-emerald-700 hover:underline cursor-pointer">Mark Received</button>`
                              : `<span class="text-xs text-slate-400">${Fmt.escapeHtml(o.received_date || 'Closed')}</span>`
                        }
                      </td>
                    </tr>
                  `
                        )
                        .join('')
                    : '<tr><td colspan="8" class="px-5 py-8 text-center text-slate-500">No purchase orders match this filter.</td></tr>'
                }
              </tbody>
            </table>
          </div>
        </div>
      </div>
    `;

    lucide.createIcons();
  },
};
