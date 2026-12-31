/**
 * Page D: AI Demand Forecasting
 */

const ForecastingPage = {
  products: [],

  async render(container) {
    container.innerHTML = renderLoading('Initializing Scikit-learn demand forecasting models...');
    try {
      const listRes = await Api.getForecastProducts();
      this.products = listRes.products || [];
      if (!this.products.length) {
        container.innerHTML = renderErrorState(
          'No Products Found',
          'Upload Sales.csv and Inventory.csv to generate ML demand forecasts.'
        );
        lucide.createIcons();
        return;
      }

      if (
        !AppState.forecastProduct ||
        !this.products.some((p) => p.product === AppState.forecastProduct)
      ) {
        AppState.forecastProduct = this.products[0].product;
      }

      const forecastData = await Api.getForecast(AppState.forecastProduct, AppState.forecastHorizon);
      this.paint(container, forecastData);
    } catch (err) {
      container.innerHTML = renderErrorState(
        'Forecasting Error',
        err.message,
        '() => ForecastingPage.render(document.getElementById("main-content"))'
      );
      lucide.createIcons();
    }
  },

  async updateSelection(product, horizon) {
    AppState.forecastProduct = product;
    AppState.forecastHorizon = Number(horizon);
    await this.render(document.getElementById('main-content'));
  },

  paint(container, data) {
    const horizonBtn = (days) => {
      const active = Number(AppState.forecastHorizon) === days;
      return `
        <button
          onclick="ForecastingPage.updateSelection(AppState.forecastProduct, ${days})"
          class="px-3.5 py-1.5 rounded-lg text-xs font-semibold transition-all cursor-pointer ${
            active
              ? 'btn-brand-primary shadow-sm'
              : 'text-slate-600 hover:bg-slate-100'
          }"
        >
          ${days}-Day Forecast
        </button>
      `;
    };

    const sufficient = Boolean(data.sufficient_data);
    const s = data.summary || {};
    const m = data.model_info || {};
    const factors = data.factors || [];

    container.innerHTML = `
      <div class="space-y-6 fade-in-up">
        <!-- Controls Bar -->
        <div class="saas-card p-4 sm:p-5 flex flex-wrap items-center justify-between gap-3 sm:gap-4">
          <div class="flex flex-wrap items-center gap-2.5 flex-1 min-w-0">
            <label for="forecast-product-select" class="text-xs font-bold uppercase tracking-wider text-slate-500">
              Select Product:
            </label>
            <select
              id="forecast-product-select"
              onchange="ForecastingPage.updateSelection(this.value, AppState.forecastHorizon)"
              class="px-3 py-2 rounded-lg border border-slate-200 text-sm font-semibold text-slate-800 bg-white w-full sm:w-auto sm:min-w-[240px] max-w-full"
            >
              ${this.products
                .map(
                  (p) => `
                <option value="${Fmt.escapeHtml(p.product)}" ${p.product === AppState.forecastProduct ? 'selected' : ''}>
                  ${Fmt.escapeHtml(p.product)} (${p.active_sales_days} active days${p.sufficient_data ? '' : ' - Limited Data'})
                </option>
              `
                )
                .join('')}
            </select>
          </div>

          <div class="inline-flex items-center gap-1 p-1 rounded-xl bg-slate-100 border border-slate-200">
            ${horizonBtn(7)}
            ${horizonBtn(30)}
            ${horizonBtn(90)}
          </div>
        </div>

        ${
          !sufficient
            ? `
          <!-- Honest Insufficient Data Warning -->
          <div class="saas-card p-6 border-amber-300 bg-amber-50/70">
            <div class="flex items-start gap-4">
              <div class="w-11 h-11 rounded-xl bg-amber-100 text-amber-700 flex items-center justify-center shrink-0">
                <i data-lucide="shield-alert" class="w-6 h-6"></i>
              </div>
              <div>
                <h3 class="font-display font-bold text-base text-amber-950">Insufficient Historical Data for Reliable ML Forecasting</h3>
                <p class="text-sm text-amber-900 mt-1 leading-relaxed">
                  ${Fmt.escapeHtml(data.data_status?.message || 'This product does not have enough historical sales records to train a reliable Scikit-learn model.')}
                </p>
                <div class="mt-3 flex flex-wrap gap-3 text-xs font-semibold text-amber-900">
                  <span class="px-3 py-1 rounded-lg bg-white/80 border border-amber-200">Active Sales Days: ${data.data_status?.active_sales_days || 0}</span>
                  <span class="px-3 py-1 rounded-lg bg-white/80 border border-amber-200">Minimum Required: ${data.data_status?.min_required_days || 10} days</span>
                </div>
              </div>
            </div>
          </div>
        `
            : `
          <!-- Forecast KPI Cards -->
          <div class="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-5">
            <div class="saas-card p-5">
              <p class="text-xs font-semibold uppercase tracking-wider text-slate-500">Expected Sales (${data.horizon_days} Days)</p>
              <p class="font-display font-bold text-2xl text-emerald-brand mt-1.5">${Fmt.integer(s.total_predicted_units)} units</p>
              <p class="text-xs text-slate-500 mt-1">About ${Fmt.number(s.avg_daily_forecast)} units per day</p>
            </div>
            <div class="saas-card p-5">
              <p class="text-xs font-semibold uppercase tracking-wider text-slate-500">Sales Trend</p>
              <p class="font-display font-bold text-2xl ${s.growth_pct >= 0 ? 'text-emerald-600' : 'text-rose-600'} mt-1.5">${Fmt.percent(s.growth_pct)}</p>
              <p class="text-xs text-slate-500 mt-1">Compared to your ${Fmt.number(s.historical_avg_daily)}/day past average</p>
            </div>
            <div class="saas-card p-5">
              <p class="text-xs font-semibold uppercase tracking-wider text-slate-500">What You Have in Stock</p>
              <p class="font-display font-bold text-2xl text-slate-900 mt-1.5">${Fmt.integer(s.current_stock)} units</p>
              <p class="text-xs ${s.stock_deficit > 0 ? 'text-rose-600 font-semibold' : 'text-emerald-600 font-medium'} mt-1">
                ${s.stock_deficit > 0 ? `You will need ~${Fmt.integer(s.stock_deficit)} more units` : `Enough stock for the next ${data.horizon_days} days`}
              </p>
            </div>
            <div class="saas-card p-5">
              <p class="text-xs font-semibold uppercase tracking-wider text-slate-500">Forecast Confidence</p>
              <p class="font-display font-bold text-xl text-champagne mt-1.5">
                ${Fmt.escapeHtml(m.confidence_label || 'Ready')}${m.confidence_pct ? ` (${m.confidence_pct}%)` : ''}
              </p>
              <p class="text-xs text-slate-500 mt-1">Usually accurate within &plusmn;${Number(m.mae || 0).toFixed(1)} units/day</p>
            </div>
          </div>
        `
        }

        <!-- Interactive Chart (Always shows historical even if insufficient for ML) -->
        <div class="saas-card p-5 sm:p-6">
          <div class="flex flex-wrap items-center justify-between gap-3 mb-4">
            <div>
              <h2 class="font-display font-bold text-base sm:text-lg text-slate-900">
                ${Fmt.escapeHtml(data.product)} &mdash; Historical Sales &amp; ${sufficient ? `${data.horizon_days}-Day AI Forecast` : 'Recorded History'}
              </h2>
              <p class="text-xs text-slate-500">
                ${sufficient ? 'Shaded band represents 90% prediction uncertainty interval' : 'Historical sales points recorded so far'}
              </p>
            </div>
            ${
              sufficient
                ? `<span class="px-3 py-1 rounded-full text-xs font-semibold bg-champagne-subtle text-champagne border">${Fmt.escapeHtml(m.algorithm)}</span>`
                : ''
            }
          </div>
          <div class="h-80 sm:h-96">
            <canvas id="forecast-main-chart"></canvas>
          </div>
        </div>

        ${
          sufficient && factors.length
            ? `
          <!-- Explainable AI Factors -->
          <div class="saas-card p-5 sm:p-6">
            <div class="flex items-center gap-2.5 mb-4">
              <div class="w-9 h-9 rounded-xl bg-emerald-subtle text-emerald-brand flex items-center justify-center">
                <i data-lucide="cpu" class="w-5 h-5"></i>
              </div>
              <div>
                <h2 class="font-display font-bold text-base sm:text-lg text-slate-900">Why the AI Predicts This</h2>
                <p class="text-xs text-slate-500">Simple breakdown of the patterns found in your sales history</p>
              </div>
            </div>
            <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
              ${factors
                .map(
                  (f) => `
                <div class="p-4 rounded-xl bg-slate-50 border border-slate-200/80">
                  <div class="flex items-center justify-between gap-2 mb-1.5">
                    <span class="font-semibold text-sm text-slate-900">${Fmt.escapeHtml(f.factor)}</span>
                    <span class="px-2.5 py-0.5 rounded-full text-[11px] font-bold ${
                      f.direction === 'up'
                        ? 'bg-emerald-100 text-emerald-800'
                        : f.direction === 'down'
                          ? 'bg-rose-100 text-rose-800'
                          : 'bg-champagne-subtle text-champagne'
                    }">${Fmt.escapeHtml(f.impact)}</span>
                  </div>
                  <p class="text-xs text-slate-600 leading-relaxed">${Fmt.escapeHtml(f.explanation)}</p>
                </div>
              `
                )
                .join('')}
            </div>
          </div>
        `
            : ''
        }
      </div>
    `;

    lucide.createIcons();
    ChartHelpers.renderForecastChart(
      'forecast-main-chart',
      data.historical || [],
      sufficient ? data.forecast || [] : []
    );
  },
};
