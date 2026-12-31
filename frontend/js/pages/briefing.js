/**
 * Page: Daily AI Business Briefing
 */

const BriefingPage = {
  async render(container) {
    container.innerHTML = renderLoading('Preparing your Daily AI Business Briefing...');
    try {
      const data = await Api.getDailyBriefing();
      this.paint(container, data);
    } catch (err) {
      container.innerHTML = renderErrorState(
        'Could not generate Daily AI Briefing',
        err.message,
        '() => BriefingPage.render(document.getElementById("main-content"))'
      );
      lucide.createIcons();
    }
  },

  paint(container, data) {
    const sp = data.sales_performance || {};
    const ic = data.inventory_changes || {};
    const attn = data.products_requiring_attention || [];
    const recs = data.purchase_recommendations || { summary: {}, top_items: [] };
    const insights = data.important_insights || [];
    const leak = data.profit_leakage_summary || {};

    container.innerHTML = `
      <div class="space-y-6 fade-in-up">
        <!-- Header Briefing Banner -->
        <div class="saas-card p-6 luxury-banner">
          <div class="flex flex-wrap items-center justify-between gap-4">
            <div>
              <div class="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-white/10 text-xs font-semibold text-indigo-200 mb-2">
                <i data-lucide="sparkles" class="w-3.5 h-3.5"></i>
                <span>Daily Executive Summary &bull; Latest Data: ${Fmt.escapeHtml(data.briefing_date)}</span>
              </div>
              <h2 class="font-display font-bold text-xl sm:text-2xl text-white">Good Day — Here Is Your Business Briefing</h2>
              <p class="text-xs sm:text-sm text-white/80 mt-1">
                Compiled directly from your active ${data.data_source === 'demo' ? 'demonstration' : 'uploaded'} dataset.
              </p>
            </div>
            <button onclick="BriefingPage.render(document.getElementById('main-content'))" class="px-4 py-2 rounded-xl bg-white/15 hover:bg-white/25 text-white text-xs font-semibold cursor-pointer flex items-center gap-1.5">
              <i data-lucide="refresh-cw" class="w-3.5 h-3.5"></i> Refresh Briefing
            </button>
          </div>
        </div>

        <!-- 4 Briefing Pillars -->
        <div class="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-5">
          <div class="saas-card p-5">
            <p class="text-xs font-semibold uppercase tracking-wider text-slate-500">Latest Day Sales (${Fmt.escapeHtml(sp.latest_day)})</p>
            <p class="font-display font-bold text-2xl text-slate-900 mt-1.5">${Fmt.currencyExact(sp.latest_day_revenue)}</p>
            <p class="text-xs text-slate-500 mt-1">${Fmt.integer(sp.latest_day_units)} units &bull; Last 7d: ${Fmt.currency(sp.last_7d_revenue)}</p>
          </div>
          <div class="saas-card p-5">
            <p class="text-xs font-semibold uppercase tracking-wider text-slate-500">Inventory Changes</p>
            <p class="font-display font-bold text-2xl text-emerald-brand mt-1.5">${Fmt.integer(ic.total_stock)} units</p>
            <p class="text-xs text-slate-500 mt-1">${Fmt.integer(ic.low_stock_count)} low-stock items &bull; ${(ic.inventory_anomalies || []).length} stock anomaly(ies)</p>
          </div>
          <div class="saas-card p-5">
            <p class="text-xs font-semibold uppercase tracking-wider text-slate-500">Reorder Plan Needed</p>
            <p class="font-display font-bold text-2xl text-champagne mt-1.5">${Fmt.integer(recs.summary.total_recommended_units || 0)} units</p>
            <p class="text-xs text-slate-500 mt-1">Across ${Fmt.integer(recs.summary.total_recommendations || 0)} SKUs (~${Fmt.currency(recs.summary.estimated_total_cost || 0)})</p>
          </div>
          <div class="saas-card p-5">
            <p class="text-xs font-semibold uppercase tracking-wider text-slate-500">Profit Leakage Watch</p>
            <p class="font-display font-bold text-2xl text-rose-600 mt-1.5">${Fmt.currency(leak.total_estimated_impact || 0)}</p>
            <p class="text-xs text-slate-500 mt-1">${Fmt.integer(leak.findings_count || 0)} finding(s) flagged</p>
          </div>
        </div>

        <!-- Two Column Details -->
        <div class="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <!-- Products Requiring Attention -->
          <div class="saas-card p-5 sm:p-6">
            <div class="flex items-center justify-between mb-4">
              <h3 class="font-display font-bold text-base text-slate-900">Products Requiring Attention</h3>
              <button onclick="navigateTo('alerts')" class="text-xs font-semibold text-champagne hover:underline cursor-pointer">Open Alerts &rarr;</button>
            </div>
            <div class="space-y-3">
              ${
                attn.length
                  ? attn
                      .map(
                        (a) => `
                  <div class="p-3.5 rounded-xl bg-slate-50 border border-slate-200/80">
                    <div class="flex items-center justify-between gap-2 mb-1">
                      <span class="font-bold text-sm text-slate-900">${Fmt.escapeHtml(a.product)}</span>
                      <span class="px-2 py-0.5 rounded-full text-[10px] font-bold uppercase ${a.priority === 'critical' ? 'bg-rose-100 text-rose-800' : 'bg-amber-100 text-amber-800'}">${Fmt.escapeHtml(a.status_label)}</span>
                    </div>
                    <p class="text-xs text-slate-600">${Fmt.escapeHtml(a.message)}</p>
                  </div>
                `
                      )
                      .join('')
                  : '<p class="text-sm text-slate-500">No urgent product alerts right now.</p>'
              }
            </div>
          </div>

          <!-- Top Purchase Recommendations -->
          <div class="saas-card p-5 sm:p-6">
            <div class="flex items-center justify-between mb-4">
              <h3 class="font-display font-bold text-base text-slate-900">Today's Top Purchase Actions</h3>
              <button onclick="navigateTo('recommendations')" class="text-xs font-semibold text-champagne hover:underline cursor-pointer">Full Reorder Plan &rarr;</button>
            </div>
            <div class="space-y-3">
              ${
                (recs.top_items || []).length
                  ? recs.top_items
                      .map(
                        (r) => `
                  <div class="p-3.5 rounded-xl bg-slate-50 border border-slate-200/80 flex items-center justify-between gap-3">
                    <div class="min-w-0">
                      <div class="font-bold text-sm text-slate-900 truncate">${Fmt.escapeHtml(r.product)}</div>
                      <div class="text-xs text-slate-500">${Fmt.escapeHtml(r.supplier_name)} &bull; ${r.lead_time}d lead</div>
                    </div>
                    <div class="text-right shrink-0">
                      <div class="font-bold text-sm text-emerald-brand">Order ${Fmt.integer(r.recommended_qty)} units</div>
                      <div class="text-xs text-slate-500">${Fmt.currencyExact(r.estimated_cost)}</div>
                    </div>
                  </div>
                `
                      )
                      .join('')
                  : '<p class="text-sm text-slate-500">No immediate purchase orders recommended.</p>'
              }
            </div>
          </div>
        </div>

        <!-- Key AI Insights -->
        <div class="saas-card p-5 sm:p-6">
          <h3 class="font-display font-bold text-base text-slate-900 mb-4">Important AI Insights</h3>
          <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
            ${insights
              .map(
                (ins) => `
              <div class="p-4 rounded-xl bg-slate-50 border border-slate-200">
                <div class="flex items-center justify-between mb-1">
                  <span class="text-[11px] font-bold uppercase text-champagne">${Fmt.escapeHtml(ins.category)}</span>
                  <span class="text-xs font-bold text-slate-900">${Fmt.escapeHtml(ins.metric)}</span>
                </div>
                <div class="font-bold text-sm text-slate-900">${Fmt.escapeHtml(ins.title)}</div>
                <p class="text-xs text-slate-600 mt-1 leading-relaxed">${Fmt.escapeHtml(ins.description)}</p>
              </div>
            `
              )
              .join('')}
          </div>
        </div>
      </div>
    `;
    lucide.createIcons();
  },
};
