/**
 * Page: Hidden Profit Leakage Detector
 */

const ProfitLeakagePage = {
  async render(container) {
    container.innerHTML = renderLoading('Scanning inventory, margins, and sales patterns for hidden profit leakage...');
    try {
      const data = await Api.getProfitLeakage();
      this.paint(container, data);
    } catch (err) {
      container.innerHTML = renderErrorState('Profit Leakage Detector Error', err.message, '() => ProfitLeakagePage.render(document.getElementById("main-content"))');
      lucide.createIcons();
    }
  },

  paint(container, data) {
    const s = data.summary || {};
    const findings = data.findings || [];

    const sevStyle = {
      critical: 'border-rose-300 bg-rose-50/50',
      high: 'border-amber-300 bg-amber-50/50',
      medium: 'border-slate-200 bg-emerald-subtle',
    };

    container.innerHTML = `
      <div class="space-y-6 fade-in-up">
        <div class="grid grid-cols-1 sm:grid-cols-3 gap-5">
          <div class="saas-card p-5">
            <p class="text-xs font-semibold uppercase tracking-wider text-slate-500">Leakage Risks Found</p>
            <p class="font-display font-bold text-2xl text-slate-900 mt-1.5">${Fmt.integer(s.findings_count)}</p>
            <p class="text-xs text-slate-500 mt-1">Across stock, margins &amp; sales drops</p>
          </div>
          <div class="saas-card p-5">
            <p class="text-xs font-semibold uppercase tracking-wider text-slate-500">Total Estimated Impact</p>
            <p class="font-display font-bold text-2xl text-rose-600 mt-1.5">${Fmt.currencyExact(s.total_estimated_impact)}</p>
            <p class="text-xs text-slate-500 mt-1">Tied cash, stockout risk &amp; margin upside</p>
          </div>
          <div class="saas-card p-5">
            <p class="text-xs font-semibold uppercase tracking-wider text-slate-500">Inventory Audited</p>
            <p class="font-display font-bold text-2xl text-emerald-brand mt-1.5">${Fmt.currencyExact(s.inventory_value_checked)}</p>
            <p class="text-xs text-slate-500 mt-1">Verified against real unit costs</p>
          </div>
        </div>

        <div class="space-y-4">
          ${
            findings.length
              ? findings
                  .map(
                    (f) => `
                <div class="saas-card p-5 sm:p-6 border ${sevStyle[f.severity] || ''}">
                  <div class="flex flex-wrap items-start justify-between gap-4">
                    <div class="flex-1 min-w-0">
                      <div class="flex items-center gap-2 mb-1">
                        <span class="px-2.5 py-0.5 rounded-full text-[11px] font-bold uppercase ${f.severity === 'critical' ? 'bg-rose-600 text-white' : f.severity === 'high' ? 'bg-amber-600 text-white' : 'btn-champagne'}">${Fmt.escapeHtml(f.severity)}</span>
                        <span class="text-xs font-bold text-champagne">${Fmt.escapeHtml(f.impact_label)}</span>
                      </div>
                      <h3 class="font-display font-bold text-lg text-slate-900">${Fmt.escapeHtml(f.type)}</h3>
                      <p class="text-sm text-slate-700 mt-1 leading-relaxed">${Fmt.escapeHtml(f.explanation)}</p>
                      <p class="text-xs font-semibold text-emerald-brand mt-2">Recommended Fix: ${Fmt.escapeHtml(f.action)}</p>
                    </div>
                    <div class="text-right shrink-0">
                      <div class="text-[11px] uppercase font-semibold text-slate-400">Est. Financial Impact</div>
                      <div class="font-display font-extrabold text-2xl text-rose-600">${Fmt.currencyExact(f.estimated_impact)}</div>
                    </div>
                  </div>
                </div>
              `
                  )
                  .join('')
              : '<div class="saas-card p-10 text-center text-slate-500">No significant profit leakages detected!</div>'
          }
        </div>
      </div>
    `;
    lucide.createIcons();
  },
};
