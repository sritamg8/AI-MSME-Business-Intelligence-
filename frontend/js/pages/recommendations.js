/**
 * Page F: Purchase Recommendations (Connected to Supplier Management & 1-Click PO Creation)
 */

const RecommendationsPage = {
  async render(container) {
    container.innerHTML = renderLoading('Calculating optimal replenishment quantities and supplier lead-time buffers...');
    try {
      const data = await Api.getRecommendations();
      this.paint(container, data);
    } catch (err) {
      container.innerHTML = renderErrorState(
        'Could not load Purchase Recommendations',
        err.message,
        '() => RecommendationsPage.render(document.getElementById("main-content"))'
      );
      lucide.createIcons();
    }
  },

  async createOrderFromRec(btnEl, product, supplierId, qty, unitCost) {
    await withButtonLoading(
      btnEl,
      async () => {
        try {
          const po = await Api.createPurchaseOrder({
            product,
            supplier_id: supplierId || null,
            quantity: qty,
            unit_cost: unitCost,
            notes: 'Generated from AI Purchase Recommendation',
          });
          showToast(`Created ${po.po_number} for ${qty} units of ${product}!`, 'success');
          await refreshGlobalBadges();
          await this.render(document.getElementById('main-content'));
        } catch (err) {
          showToast(err.message, 'error');
        }
      },
      'Creating Order...'
    );
  },

  paint(container, data) {
    const s = data.summary || {};
    const recs = data.recommendations || [];

    const prioBadge = {
      Critical: 'bg-rose-100 text-rose-800 border-rose-200',
      High: 'bg-amber-100 text-amber-800 border-amber-200',
      Medium: 'bg-emerald-subtle text-emerald-brand border-slate-200',
      Low: 'bg-slate-100 text-slate-700 border-slate-200',
    };

    container.innerHTML = `
      <div class="space-y-6 fade-in-up">
        <!-- KPI Summary -->
        <div class="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-5">
          <div class="saas-card p-5">
            <p class="text-xs font-semibold uppercase tracking-wider text-slate-500">Products to Reorder</p>
            <p class="font-display font-bold text-2xl text-slate-900 mt-1.5">${Fmt.integer(s.total_recommendations)}</p>
            <p class="text-xs text-rose-600 font-semibold mt-1">${Fmt.integer(s.critical_reorders)} critical priority</p>
          </div>
          <div class="saas-card p-5">
            <p class="text-xs font-semibold uppercase tracking-wider text-slate-500">Recommended Order Units</p>
            <p class="font-display font-bold text-2xl text-emerald-brand mt-1.5">${Fmt.integer(s.total_recommended_units)}</p>
            <p class="text-xs text-slate-500 mt-1">Across prioritized SKUs</p>
          </div>
          <div class="saas-card p-5">
            <p class="text-xs font-semibold uppercase tracking-wider text-slate-500">Estimated Purchase Budget</p>
            <p class="font-display font-bold text-2xl text-champagne mt-1.5">${Fmt.currency(s.estimated_total_cost)}</p>
            <p class="text-xs text-slate-500 mt-1">Calculated at unit cost</p>
          </div>
          <div class="saas-card p-5 luxury-banner">
            <p class="text-xs font-semibold uppercase tracking-wider text-indigo-200">Supplier-Connected AI</p>
            <p class="font-display font-bold text-base mt-1.5 text-white">Lead Time + Open POs</p>
            <p class="text-xs text-white/75 mt-1">Factors supplier lead time, safety buffer, and pending deliveries.</p>
          </div>
        </div>

        <!-- Recommendations Cards -->
        <div class="space-y-4">
          ${
            recs.length
              ? recs
                  .map(
                    (r) => `
                <div class="saas-card saas-card-hover p-5 sm:p-6">
                  <div class="flex flex-wrap items-start justify-between gap-4">
                    <div class="min-w-0 flex-1">
                      <div class="flex flex-wrap items-center gap-2 mb-1.5">
                        <span class="px-2.5 py-0.5 rounded-full text-xs font-bold border ${prioBadge[r.priority] || prioBadge.Medium}">
                          ${Fmt.escapeHtml(r.priority)} Priority
                        </span>
                        <span class="text-xs font-medium text-slate-500">${Fmt.escapeHtml(r.category)}</span>
                        <span class="text-xs text-slate-400">&bull;</span>
                        <span class="text-xs text-emerald-brand font-semibold flex items-center gap-1">
                          <i data-lucide="truck" class="w-3.5 h-3.5"></i>
                          ${Fmt.escapeHtml(r.supplier_name || 'Unassigned Supplier')} (${Fmt.integer(r.lead_time)}d lead)
                        </span>
                        ${
                          r.pending_po_number
                            ? `<span class="px-2 py-0.5 rounded-full text-[11px] font-bold bg-emerald-100 text-emerald-800">${Fmt.escapeHtml(r.pending_po_number)}: ${Fmt.integer(r.pending_po_qty)} ${Fmt.escapeHtml(r.pending_po_status)}</span>`
                            : ''
                        }
                      </div>
                      <h3 class="font-display font-bold text-lg text-slate-900">${Fmt.escapeHtml(r.product)}</h3>
                      <p class="text-sm text-slate-700 mt-1.5 leading-relaxed">${Fmt.escapeHtml(r.explanation)}</p>
                      <div class="mt-3 p-3 rounded-xl bg-slate-50 border border-slate-200/70 text-xs text-slate-600 flex flex-wrap gap-x-5 gap-y-1.5">
                        <span>In Stock Now: <strong class="text-slate-900">${Fmt.integer(r.current_stock)} units</strong></span>
                        <span>Minimum Target: <strong class="text-slate-900">${Fmt.integer(r.reorder_level)} units</strong></span>
                        <span>Sells Per Day: <strong class="text-slate-900">~${r.avg_daily_demand.toFixed(1)}/day</strong></span>
                        <span>Extra Buffer: <strong class="text-slate-900">${Fmt.integer(r.safety_stock)} units</strong></span>
                        <span>Est. Days Left: <strong class="${r.days_until_stockout !== null && r.days_until_stockout <= r.lead_time ? 'text-rose-600' : 'text-slate-900'}">${r.days_until_stockout === null ? 'N/A' : r.days_until_stockout.toFixed(1) + ' days'}</strong></span>
                      </div>
                      ${
                        r.decision_explainer
                          ? `
                        <details class="mt-3 rounded-xl border bg-emerald-subtle p-3 text-xs">
                          <summary class="font-bold text-emerald-brand cursor-pointer flex items-center gap-1.5">
                            <i data-lucide="lightbulb" class="w-3.5 h-3.5"></i>
                            <span>AI Decision Explainer (Why, Supporting Data, Impact &amp; Limitations)</span>
                          </summary>
                          <div class="mt-2.5 space-y-1.5 text-slate-700 leading-relaxed">
                            <p><strong>What:</strong> ${Fmt.escapeHtml(r.decision_explainer.what)}</p>
                            <p><strong>Why:</strong> ${Fmt.escapeHtml(r.decision_explainer.why)}</p>
                            <p><strong>Expected Impact:</strong> ${Fmt.escapeHtml(r.decision_explainer.expected_impact)}</p>
                            <div>
                              <strong>Supporting Data:</strong>
                              <ul class="list-disc pl-5 mt-0.5 space-y-0.5">
                                ${(r.decision_explainer.supporting_data || []).map((d) => `<li>${Fmt.escapeHtml(d)}</li>`).join('')}
                              </ul>
                            </div>
                            <p class="text-[11px] text-slate-500"><strong>Confidence &amp; Limitations:</strong> ${Fmt.escapeHtml(r.decision_explainer.confidence_and_limitations)}</p>
                          </div>
                        </details>
                      `
                          : ''
                      }
                    </div>

                    <div class="luxury-banner rounded-xl p-4 sm:p-5 w-full sm:w-auto sm:min-w-[225px] shrink-0">
                      <div class="text-[11px] uppercase tracking-wider text-indigo-200 font-semibold">Recommended Reorder</div>
                      <div class="font-display font-extrabold text-3xl text-white mt-1">${Fmt.integer(r.recommended_qty)} <span class="text-sm font-medium text-indigo-200">units</span></div>
                      <div class="mt-2 pt-2 border-t border-white/15 flex items-center justify-between text-xs">
                        <span class="text-white/75">Est. Cost</span>
                        <span class="font-bold text-white">${Fmt.currencyExact(r.estimated_cost)}</span>
                      </div>
                      <button
                        onclick="RecommendationsPage.createOrderFromRec(this, '${Fmt.escapeHtml(r.product).replace(/'/g, "\\'")}', ${r.supplier_id || 'null'}, ${r.recommended_qty}, ${r.unit_cost})"
                        class="mt-3 w-full py-2 rounded-xl btn-champagne text-xs font-semibold cursor-pointer inline-flex items-center justify-center gap-1.5"
                      >
                        + Create Purchase Order
                      </button>
                    </div>
                  </div>
                </div>
              `
                  )
                  .join('')
              : `
            <div class="saas-card p-10 text-center text-slate-500">
              All products currently have adequate stock above reorder and lead-time demand requirements.
            </div>
          `
          }
        </div>
      </div>
    `;

    lucide.createIcons();
  },
};
