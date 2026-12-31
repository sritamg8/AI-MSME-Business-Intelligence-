/**
 * Page A: Action-First Home Page ("What should I do now?" in 5 seconds)
 * - Top: "Today's actions" entering one by one (< 600ms total), slide away on completion
 * - Below: Only 3 key numbers (count up once) and 1 sales chart (details live on other pages)
 */

const DashboardPage = {
  cachedData: null,
  countedOnce: false,
  actionsAnimatedOnce: false,
  DONE_KEY: 'msme_bi_done_actions',

  getDoneActions() {
    try {
      const raw = sessionStorage.getItem(this.DONE_KEY);
      return new Set(raw ? JSON.parse(raw) : []);
    } catch {
      return new Set();
    }
  },

  saveDoneActions(set) {
    try {
      sessionStorage.setItem(this.DONE_KEY, JSON.stringify([...set]));
    } catch {
      // ignore storage quota errors
    }
  },

  completeAction(actionId) {
    const done = this.getDoneActions();
    done.add(actionId);
    this.saveDoneActions(done);

    const row = document.querySelector(`[data-action-id="${CSS.escape(actionId)}"]`);
    const reduced = prefersReducedMotion();

    const finalizeRemoval = () => {
      if (row) row.remove();
      const list = document.getElementById('todays-actions-list');
      if (list && !list.querySelector('[data-action-id]')) {
        list.innerHTML = this.renderAllDoneHtml();
      }
      const resetWrap = document.getElementById('actions-reset-wrap');
      if (resetWrap) resetWrap.classList.remove('hidden');
    };

    if (!row || reduced) {
      finalizeRemoval();
      return;
    }

    row.classList.add('action-slide-away');
    setTimeout(finalizeRemoval, 280);
  },

  resetCompletedActions() {
    this.saveDoneActions(new Set());
    if (this.cachedData) {
      this.paint(document.getElementById('main-content'), this.cachedData);
    }
  },

  renderAllDoneHtml() {
    return `
      <div class="px-4 sm:px-6 py-6 flex flex-wrap items-center justify-between gap-3">
        <div class="text-sm text-slate-600">All today's actions marked done.</div>
        <button
          onclick="DashboardPage.resetCompletedActions()"
          class="text-xs font-semibold text-emerald-brand hover:underline cursor-pointer"
        >
          Show actions again
        </button>
      </div>
    `;
  },

  animateNumbersOnce(kpis) {
    if (this.countedOnce || prefersReducedMotion()) {
      this.countedOnce = true;
      return;
    }
    this.countedOnce = true;

    const revEl = document.getElementById('kpi-total-revenue');
    const stockEl = document.getElementById('kpi-total-stock');
    const lowEl = document.getElementById('kpi-low-stock');
    const targets = [
      { el: revEl, value: Number(kpis.total_revenue || 0), format: (v) => Fmt.currency(v) },
      { el: stockEl, value: Number(kpis.total_stock || 0), format: (v) => Fmt.integer(v) },
      { el: lowEl, value: Number(kpis.low_stock_count || 0), format: (v) => Fmt.integer(v) },
    ].filter((t) => t.el);

    if (!targets.length) return;

    // Use GSAP sequence if available, otherwise pure requestAnimationFrame count-up
    if (typeof window.gsap !== 'undefined') {
      const state = { t: 0 };
      window.gsap.to(state, {
        t: 1,
        duration: 0.48,
        ease: 'power2.out',
        onUpdate: () => {
          targets.forEach((item) => {
            item.el.textContent = item.format(item.value * state.t);
          });
        },
        onComplete: () => {
          targets.forEach((item) => {
            item.el.textContent = item.format(item.value);
          });
        },
      });
      return;
    }

    const duration = 450;
    const start = performance.now();
    const tick = (now) => {
      const progress = Math.min(1, (now - start) / duration);
      const eased = 1 - Math.pow(1 - progress, 3);
      targets.forEach((item) => {
        item.el.textContent = item.format(item.value * eased);
      });
      if (progress < 1) {
        requestAnimationFrame(tick);
      } else {
        targets.forEach((item) => {
          item.el.textContent = item.format(item.value);
        });
      }
    };
    requestAnimationFrame(tick);
  },

  async render(container) {
    container.innerHTML = renderLoading("Checking today's numbers...");
    try {
      const data = await Api.getDashboard();
      this.cachedData = data;
      syncDataSourceBadge(data.data_source);
      this.paint(container, data);
    } catch (err) {
      container.innerHTML = renderErrorState(
        'Could not load Home',
        err.message,
        '() => DashboardPage.render(document.getElementById("main-content"))'
      );
      lucide.createIcons();
    }
  },

  async setPeriod(rangeKey) {
    AppState.dateRange.key = rangeKey;
    await this.render(document.getElementById('main-content'));
  },

  paint(container, data) {
    const kpis = data.kpis || {};
    const allActions = data.home_actions || [];
    const doneSet = this.getDoneActions();
    const visibleActions = allActions.filter((a) => !doneSet.has(a.id));
    const shouldStaggerActions = !this.actionsAnimatedOnce && !prefersReducedMotion();
    this.actionsAnimatedOnce = true;

    const statusStyles = {
      urgent: {
        dot: 'border-rose-600 text-rose-700 hover:bg-rose-50',
        tag: 'Urgent',
        tagClass: 'bg-rose-50 text-rose-700 border-rose-200',
      },
      warning: {
        dot: 'border-amber-600 text-amber-800 hover:bg-amber-50',
        tag: 'Action needed',
        tagClass: 'bg-amber-50 text-amber-800 border-amber-200',
      },
      info: {
        dot: 'border-slate-400 text-slate-600 hover:bg-slate-100',
        tag: 'Update',
        tagClass: 'bg-slate-100 text-slate-700 border-slate-200',
      },
      ok: {
        dot: 'border-emerald-700 text-emerald-700 hover:bg-emerald-50',
        tag: 'On track',
        tagClass: 'bg-emerald-50 text-emerald-700 border-emerald-200',
      },
    };

    const periodBtn = (key, label) => {
      const active = (AppState.dateRange.key || 'all') === key;
      return `
        <button
          onclick="DashboardPage.setPeriod('${key}')"
          class="px-2.5 py-1 rounded-md text-xs font-semibold cursor-pointer transition-colors ${
            active ? 'btn-brand-primary' : 'text-slate-600 hover:bg-slate-100'
          }"
        >
          ${label}
        </button>
      `;
    };

    container.innerHTML = `
      <div class="space-y-6">
        <!-- 1. Today's Actions (Top) -->
        <section aria-labelledby="todays-actions-heading" class="saas-card overflow-hidden">
          <div class="px-4 sm:px-6 py-3.5 border-b border-slate-200 flex items-center justify-between gap-2">
            <div>
              <h2 id="todays-actions-heading" class="font-display font-bold text-base sm:text-lg text-slate-900">
                Today's actions
              </h2>
              <p class="text-xs text-slate-500">What needs your attention right now (tick off completed items)</p>
            </div>
            <div id="actions-reset-wrap" class="${doneSet.size > 0 && visibleActions.length > 0 ? '' : 'hidden'}">
              <button
                onclick="DashboardPage.resetCompletedActions()"
                class="text-xs font-semibold text-emerald-brand hover:underline cursor-pointer"
              >
                Show hidden
              </button>
            </div>
          </div>

          <div class="divide-y divide-slate-200" id="todays-actions-list">
            ${
              visibleActions.length
                ? visibleActions
                    .map((item, idx) => {
                      const st = statusStyles[item.status] || statusStyles.info;
                      const enterCls = shouldStaggerActions
                        ? `home-action-enter home-action-enter-${Math.min(idx, 2)}`
                        : '';
                      return `
                  <div
                    data-action-id="${Fmt.escapeHtml(item.id)}"
                    class="home-action-row ${enterCls} px-4 sm:px-6 py-4 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3"
                  >
                    <div class="flex items-start gap-3 min-w-0">
                      <button
                        type="button"
                        onclick="DashboardPage.completeAction('${Fmt.escapeHtml(item.id)}')"
                        title="Mark action completed"
                        aria-label="Mark ${Fmt.escapeHtml(item.title)} completed"
                        class="w-5 h-5 mt-0.5 rounded-full border-2 ${st.dot} flex items-center justify-center shrink-0 cursor-pointer transition-colors"
                      >
                        <i data-lucide="check" class="w-3 h-3 opacity-60"></i>
                      </button>
                      <div class="min-w-0">
                        <div class="flex flex-wrap items-center gap-2">
                          <span class="font-display font-bold text-sm sm:text-base text-slate-900">
                            ${Fmt.escapeHtml(item.title)}
                          </span>
                          <span class="px-2 py-0.5 rounded-full text-[11px] font-semibold border ${st.tagClass}">
                            ${st.tag}
                          </span>
                        </div>
                        <p class="text-xs sm:text-sm text-slate-600 mt-0.5">
                          ${Fmt.escapeHtml(item.detail)}
                        </p>
                      </div>
                    </div>

                    <div class="shrink-0 pl-8 sm:pl-0">
                      <button
                        onclick="navigateTo('${Fmt.escapeHtml(item.target_page)}')"
                        class="btn-brand-primary px-4 py-2 rounded-lg text-xs sm:text-sm font-semibold cursor-pointer whitespace-nowrap w-full sm:w-auto text-center"
                      >
                        ${Fmt.escapeHtml(item.action_label)}
                      </button>
                    </div>
                  </div>
                `;
                    })
                    .join('')
                : this.renderAllDoneHtml()
            }
          </div>
        </section>

        <!-- 2. Three Key Numbers Only (Count up once) -->
        <section aria-label="Key shop numbers" class="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div class="saas-card p-4 sm:p-5">
            <div class="text-xs font-semibold uppercase tracking-wide text-slate-500">Total sales</div>
            <div id="kpi-total-revenue" class="font-display font-bold text-2xl sm:text-3xl text-slate-900 mt-1 tabular-nums">
              ${Fmt.currency(kpis.total_revenue)}
            </div>
            <div class="text-xs text-slate-500 mt-1.5">
              ${Fmt.integer(kpis.total_units_sold)} units sold (${Fmt.escapeHtml(data.date_filter?.label || 'All time')})
            </div>
          </div>

          <div class="saas-card p-4 sm:p-5">
            <div class="text-xs font-semibold uppercase tracking-wide text-slate-500">Stock in shop</div>
            <div class="font-display font-bold text-2xl sm:text-3xl text-slate-900 mt-1 tabular-nums">
              <span id="kpi-total-stock">${Fmt.integer(kpis.total_stock)}</span>
              <span class="text-sm font-medium text-slate-500">units</span>
            </div>
            <div class="text-xs text-slate-500 mt-1.5">
              Worth ${Fmt.currency(kpis.inventory_value)} across ${Fmt.integer(kpis.total_products)} items
            </div>
          </div>

          <div class="saas-card p-4 sm:p-5">
            <div class="text-xs font-semibold uppercase tracking-wide text-slate-500">Stock running low</div>
            <div class="font-display font-bold text-2xl sm:text-3xl ${
              kpis.low_stock_count > 0 ? 'text-rose-700' : 'text-emerald-700'
            } mt-1 tabular-nums">
              <span id="kpi-low-stock">${Fmt.integer(kpis.low_stock_count)}</span>
              <span class="text-sm font-medium text-slate-500">items</span>
            </div>
            <div class="text-xs text-slate-500 mt-1.5">
              ${Fmt.integer(kpis.out_of_stock_count)} finished completely
            </div>
          </div>
        </section>

        <!-- 3. One Sales Chart Only -->
        <section aria-label="Sales chart" class="saas-card p-4 sm:p-6">
          <div class="flex flex-wrap items-center justify-between gap-3 mb-4">
            <div>
              <h2 class="font-display font-bold text-base sm:text-lg text-slate-900">Sales over time</h2>
              <p class="text-xs text-slate-500">Daily shop sales (${Fmt.escapeHtml(data.date_filter?.label || 'All time')})</p>
            </div>
            <div class="flex flex-wrap items-center gap-1 border border-slate-200 rounded-lg p-1 bg-slate-50">
              ${periodBtn('all', 'All')}
              ${periodBtn('today', 'Today')}
              ${periodBtn('7d', '7 Days')}
              ${periodBtn('30d', '30 Days')}
              ${periodBtn('90d', '90 Days')}
            </div>
          </div>
          <div class="h-64 sm:h-72">
            <canvas id="dashboard-sales-chart"></canvas>
          </div>
        </section>
      </div>
    `;

    lucide.createIcons();
    this.animateNumbersOnce(kpis);
    ChartHelpers.renderDashboardSalesChart('dashboard-sales-chart', data.sales_performance || []);
  },
};
