/**
 * Chart.js Registry & Theme-Reactive Chart Builders
 */

const ChartRegistry = {
  instances: {},
  drawnOnce: new Set(),

  prefersReducedMotion() {
    return typeof window !== 'undefined' &&
      window.matchMedia &&
      window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  },

  getAnimationConfig(canvasId) {
    if (this.prefersReducedMotion() || this.drawnOnce.has(canvasId)) {
      return false;
    }
    this.drawnOnce.add(canvasId);
    return {
      duration: 360,
      easing: 'easeOutCubic',
    };
  },

  destroy(canvasId) {
    if (this.instances[canvasId]) {
      this.instances[canvasId].destroy();
      delete this.instances[canvasId];
    }
  },

  destroyAll() {
    Object.keys(this.instances).forEach((id) => this.destroy(id));
  },

  create(canvasId, config) {
    this.destroy(canvasId);
    const canvas = document.getElementById(canvasId);
    if (!canvas) return null;

    const animSetting = this.prefersReducedMotion() || this.drawnOnce.has(canvasId)
      ? false
      : (config.options?.animation !== undefined
          ? config.options.animation
          : this.getAnimationConfig(canvasId));

    if (animSetting !== false) {
      this.drawnOnce.add(canvasId);
    }

    const nextConfig = {
      ...config,
      options: {
        ...(config.options || {}),
        animation: animSetting,
      },
    };
    const ctx = canvas.getContext('2d');
    const chart = new Chart(ctx, nextConfig);
    this.instances[canvasId] = chart;
    return chart;
  },
};

const ChartHelpers = {
  baseFont: {
    family: "'Mukta', system-ui, sans-serif",
    size: 12,
  },

  palette() {
    if (typeof ThemeManager !== 'undefined') {
      return ThemeManager.getChartPalette();
    }
    const styles = getComputedStyle(document.documentElement);
    const read = (v) => styles.getPropertyValue(v).trim();
    const primary = read('--primary');
    const warning = read('--warning');
    const success = read('--success');
    const urgent = read('--urgent');
    const text = read('--text');
    const border = read('--border');
    return {
      dark: false,
      primary,
      primaryFillTop: read('--accent-soft'),
      primaryFillBottom: read('--accent-soft'),
      secondary: warning,
      secondarySoft: read('--warning-bg'),
      teal: success,
      danger: urgent,
      textMain: text,
      textSecondary: read('--text-secondary') || text,
      gridColor: border,
      cardBg: read('--bg-card') || read('--background'),
      tooltipBg: text,
      tooltipBorder: read('--primary-hover') || primary,
      doughnutPalette: [primary, warning, success, urgent, read('--primary-hover') || primary, text],
    };
  },

  updateAllThemes() {
    const p = this.palette();
    Object.values(ChartRegistry.instances).forEach((chart) => {
      if (!chart || !chart.options) return;

      if (chart.options.plugins?.legend?.labels) {
        chart.options.plugins.legend.labels.color = p.textMain;
      }
      if (chart.options.plugins?.tooltip) {
        chart.options.plugins.tooltip.backgroundColor = p.tooltipBg;
        chart.options.plugins.tooltip.borderColor = p.tooltipBorder;
        chart.options.plugins.tooltip.borderWidth = 1;
      }

      if (chart.options.scales) {
        Object.entries(chart.options.scales).forEach(([axisKey, axis]) => {
          if (axis.ticks) {
            axis.ticks.color = axisKey === 'y1' ? p.secondary : p.textSecondary;
          }
          if (axis.grid && axis.grid.display !== false) {
            axis.grid.color = p.gridColor;
          }
        });
      }

      if (chart.config.type === 'doughnut' && chart.data.datasets?.[0]) {
        chart.data.datasets[0].borderColor = p.cardBg;
        chart.data.datasets[0].backgroundColor = chart.data.labels.map(
          (_, idx) => p.doughnutPalette[idx % p.doughnutPalette.length]
        );
      } else if (chart.config.type === 'bar' && chart.data.datasets?.length) {
        chart.data.datasets.forEach((ds, idx) => {
          if (Array.isArray(ds.backgroundColor)) {
            ds.backgroundColor = ds.backgroundColor.map((_, i) => p.doughnutPalette[i % p.doughnutPalette.length]);
          } else {
            ds.backgroundColor = idx === 0 ? p.primary : p.secondary;
          }
        });
      } else if (chart.config.type === 'line' && chart.data.datasets?.length) {
        chart.data.datasets.forEach((ds, idx) => {
          if (ds.borderColor && ds.borderColor !== 'transparent') {
            ds.borderColor = idx % 2 === 0 ? p.primary : p.secondary;
          }
        });
      }

      chart.update('none');
    });
  },

  renderDashboardSalesChart(canvasId, series) {
    const p = this.palette();
    const labels = series.map((d) => d.date);
    const revenues = series.map((d) => d.revenue);
    const units = series.map((d) => d.units);

    return ChartRegistry.create(canvasId, {
      type: 'line',
      data: {
        labels,
        datasets: [
          {
            label: 'Revenue (₹)',
            data: revenues,
            borderColor: p.primary,
            backgroundColor: p.primaryFillTop,
            borderWidth: 2.25,
            fill: true,
            tension: 0.25,
            pointRadius: 2,
            pointHoverRadius: 5,
            yAxisID: 'y',
          },
          {
            label: 'Units Sold',
            data: units,
            borderColor: p.secondary,
            borderDash: [5, 4],
            borderWidth: 2,
            fill: false,
            tension: 0.35,
            pointRadius: 0,
            pointHoverRadius: 4,
            yAxisID: 'y1',
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: 'index', intersect: false },
        plugins: {
          legend: {
            position: 'top',
            align: 'end',
            labels: { usePointStyle: true, boxWidth: 8, font: this.baseFont, color: p.textMain },
          },
          tooltip: {
            backgroundColor: p.tooltipBg,
            borderColor: p.tooltipBorder,
            borderWidth: 1,
            padding: 10,
            cornerRadius: 10,
          },
        },
        scales: {
          x: {
            grid: { display: false },
            ticks: { color: p.textSecondary, maxTicksLimit: 8, font: this.baseFont },
          },
          y: {
            position: 'left',
            grid: { color: p.gridColor },
            ticks: {
              color: p.textSecondary,
              font: this.baseFont,
              callback: (v) => '₹' + Number(v).toLocaleString('en-IN'),
            },
          },
          y1: {
            position: 'right',
            grid: { drawOnChartArea: false },
            ticks: { color: p.secondary, font: this.baseFont },
          },
        },
      },
    });
  },

  renderMonthlyBarChart(canvasId, monthly) {
    const p = this.palette();
    const barColors = [p.primary, p.teal, p.secondary, p.primary, p.teal];
    return ChartRegistry.create(canvasId, {
      type: 'bar',
      data: {
        labels: monthly.map((m) => m.label),
        datasets: [
          {
            label: 'Monthly Revenue (₹)',
            data: monthly.map((m) => m.revenue),
            backgroundColor: monthly.map((_, i) => barColors[i % barColors.length]),
            borderRadius: 8,
            maxBarThickness: 44,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
          tooltip: {
            backgroundColor: p.tooltipBg,
            borderColor: p.tooltipBorder,
            borderWidth: 1,
            padding: 10,
            cornerRadius: 10,
            callbacks: {
              label: (ctx) => ` Revenue: ${Fmt.currencyExact(ctx.raw)}`,
            },
          },
        },
        scales: {
          x: { grid: { display: false }, ticks: { color: p.textSecondary, font: this.baseFont } },
          y: {
            grid: { color: p.gridColor },
            ticks: {
              color: p.textSecondary,
              font: this.baseFont,
              callback: (v) => '₹' + Number(v).toLocaleString('en-IN'),
            },
          },
        },
      },
    });
  },

  renderSalesTrendChart(canvasId, series) {
    const p = this.palette();
    return ChartRegistry.create(canvasId, {
      type: 'line',
      data: {
        labels: series.map((s) => s.label),
        datasets: [
          {
            label: 'Revenue (₹)',
            data: series.map((s) => s.revenue),
            borderColor: p.primary,
            backgroundColor: p.primaryFillTop,
            borderWidth: 2.5,
            fill: true,
            tension: 0.3,
            pointRadius: series.length > 45 ? 1.5 : 3.5,
            pointHoverRadius: 6,
          },
          {
            label: 'Rolling Trend (₹)',
            data: series.map((s) => s.rolling_avg),
            borderColor: p.secondary,
            borderWidth: 2,
            borderDash: [6, 4],
            fill: false,
            tension: 0.35,
            pointRadius: 0,
            animation: { duration: 360, delay: 220, easing: 'easeOutCubic' },
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: 'index', intersect: false },
        animation: { duration: 420, easing: 'easeOutCubic' },
        plugins: {
          legend: {
            position: 'top',
            align: 'end',
            labels: { usePointStyle: true, boxWidth: 8, font: this.baseFont, color: p.textMain },
          },
          tooltip: {
            backgroundColor: p.tooltipBg,
            borderColor: p.tooltipBorder,
            borderWidth: 1,
            padding: 10,
            cornerRadius: 10,
          },
        },
        scales: {
          x: { grid: { display: false }, ticks: { color: p.textSecondary, maxTicksLimit: 12 } },
          y: {
            grid: { color: p.gridColor },
            ticks: {
              color: p.textSecondary,
              callback: (v) => '₹' + Number(v).toLocaleString('en-IN'),
            },
          },
        },
      },
    });
  },

  renderProductComparisonChart(canvasId, products, metric = 'revenue') {
    const p = this.palette();
    const sorted = [...products].sort((a, b) =>
      metric === 'units' ? b.units_sold - a.units_sold : b.revenue - a.revenue
    );
    const top = sorted.slice(0, 10);
    const isUnits = metric === 'units';
    return ChartRegistry.create(canvasId, {
      type: 'bar',
      data: {
        labels: top.map((item) =>
          item.product.length > 22 ? item.product.slice(0, 20) + '...' : item.product
        ),
        datasets: [
          {
            label: isUnits ? 'Units Sold' : 'Revenue (₹)',
            data: top.map((item) => (isUnits ? item.units_sold : item.revenue)),
            backgroundColor: isUnits ? p.secondary : p.primary,
            borderRadius: 6,
          },
        ],
      },
      options: {
        indexAxis: 'y',
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
          tooltip: {
            backgroundColor: p.tooltipBg,
            borderColor: p.tooltipBorder,
            borderWidth: 1,
            padding: 10,
            cornerRadius: 10,
            callbacks: {
              label: (ctx) => {
                const row = top[ctx.dataIndex];
                return ` ${Fmt.currencyExact(row.revenue)} (${Fmt.integer(row.units_sold)} units)`;
              },
            },
          },
        },
        scales: {
          x: {
            grid: { color: p.gridColor },
            ticks: {
              color: p.textSecondary,
              callback: (v) => (isUnits ? Number(v).toLocaleString('en-IN') : '₹' + Number(v).toLocaleString('en-IN')),
            },
          },
          y: { grid: { display: false }, ticks: { color: p.textMain, font: { size: 11 } } },
        },
      },
    });
  },

  renderCategoryPerformanceChart(canvasId, categories) {
    const p = this.palette();
    return ChartRegistry.create(canvasId, {
      type: 'doughnut',
      data: {
        labels: categories.map((c) => c.category),
        datasets: [
          {
            data: categories.map((c) => c.revenue),
            backgroundColor: categories.map((_, i) => p.doughnutPalette[i % p.doughnutPalette.length]),
            borderWidth: 2,
            borderColor: p.cardBg,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: '62%',
        plugins: {
          legend: {
            position: 'bottom',
            labels: {
              usePointStyle: true,
              boxWidth: 8,
              padding: 12,
              font: { size: 11 },
              color: p.textMain,
            },
          },
          tooltip: {
            backgroundColor: p.tooltipBg,
            borderColor: p.tooltipBorder,
            borderWidth: 1,
            padding: 10,
            cornerRadius: 10,
            callbacks: {
              label: (ctx) => {
                const c = categories[ctx.dataIndex];
                return ` ${c.category}: ${Fmt.currencyExact(c.revenue)} (${c.revenue_share}%)`;
              },
            },
          },
        },
      },
    });
  },

  renderForecastChart(canvasId, historical, forecast) {
    const p = this.palette();
    const histTail = historical.slice(-60);
    const labels = [...histTail.map((h) => h.date), ...forecast.map((f) => f.date)];
    const histData = [...histTail.map((h) => h.units), ...forecast.map(() => null)];

    const lastHistVal = histTail.length ? histTail[histTail.length - 1].units : null;
    const forecastPadding = histTail.length
      ? [...histTail.slice(0, -1).map(() => null), lastHistVal]
      : [];

    const predData = [...forecastPadding, ...forecast.map((f) => f.predicted_units)];
    const upperData = [...forecastPadding, ...forecast.map((f) => f.upper_bound)];
    const lowerData = [...forecastPadding, ...forecast.map((f) => f.lower_bound)];

    return ChartRegistry.create(canvasId, {
      type: 'line',
      data: {
        labels,
        datasets: [
          {
            label: 'Upper Confidence',
            data: upperData,
            borderColor: 'transparent',
            backgroundColor: p.secondarySoft,
            fill: '+1',
            pointRadius: 0,
            tension: 0.3,
            animation: { duration: 320, delay: 360 },
          },
          {
            label: 'Lower Confidence',
            data: lowerData,
            borderColor: 'transparent',
            backgroundColor: p.secondarySoft,
            fill: false,
            pointRadius: 0,
            tension: 0.3,
            animation: { duration: 320, delay: 360 },
          },
          {
            label: 'Historical Sales (Units)',
            data: histData,
            borderColor: p.primary,
            backgroundColor: p.primaryFillTop,
            borderWidth: 2.4,
            fill: true,
            tension: 0.25,
            pointRadius: 2,
            animation: { duration: 340, delay: 0, easing: 'easeOutCubic' },
          },
          {
            label: 'AI Predicted Demand (Units)',
            data: predData,
            borderColor: p.secondary,
            borderDash: [6, 4],
            borderWidth: 2.8,
            fill: false,
            tension: 0.3,
            pointRadius: 2.5,
            animation: { duration: 380, delay: 360, easing: 'easeOutCubic' },
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: 'index', intersect: false },
        animation: { duration: 740, easing: 'easeOutCubic' },
        plugins: {
          legend: {
            position: 'top',
            align: 'end',
            labels: {
              usePointStyle: true,
              color: p.textMain,
              filter: (item) => !item.text.includes('Confidence'),
            },
          },
          tooltip: {
            backgroundColor: p.tooltipBg,
            borderColor: p.tooltipBorder,
            borderWidth: 1,
            padding: 10,
            cornerRadius: 10,
          },
        },
        scales: {
          x: { grid: { display: false }, ticks: { color: p.textSecondary, maxTicksLimit: 10 } },
          y: {
            beginAtZero: true,
            grid: { color: p.gridColor },
            ticks: { color: p.textSecondary },
          },
        },
      },
    });
  },

  renderSimulationComparisonChart(canvasId, labels, baseSeries, simSeries, baseLabel = 'Current Baseline', simLabel = 'Simulated Scenario') {
    const p = this.palette();
    return ChartRegistry.create(canvasId, {
      type: 'line',
      data: {
        labels,
        datasets: [
          {
            label: baseLabel,
            data: baseSeries,
            borderColor: p.textSecondary,
            borderDash: [5, 4],
            borderWidth: 2,
            fill: false,
            tension: 0.25,
            pointRadius: 1.5,
          },
          {
            label: simLabel,
            data: simSeries,
            borderColor: p.secondary,
            backgroundColor: p.secondarySoft,
            borderWidth: 2.8,
            fill: true,
            tension: 0.25,
            pointRadius: 2,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: 'index', intersect: false },
        plugins: {
          legend: { position: 'top', align: 'end', labels: { usePointStyle: true, color: p.textMain } },
          tooltip: { backgroundColor: p.tooltipBg, borderColor: p.tooltipBorder, borderWidth: 1, padding: 10, cornerRadius: 10 },
        },
        scales: {
          x: { grid: { display: false }, ticks: { color: p.textSecondary, maxTicksLimit: 10 } },
          y: { beginAtZero: true, grid: { color: p.gridColor }, ticks: { color: p.textSecondary } },
        },
      },
    });
  },

  renderCashFlowChart(canvasId, timeline) {
    const p = this.palette();
    return ChartRegistry.create(canvasId, {
      type: 'bar',
      data: {
        labels: timeline.map((t) => t.date),
        datasets: [
          {
            label: 'Cash Inflow (₹)',
            data: timeline.map((t) => t.inflow),
            backgroundColor: timeline.map((t) => (t.kind === 'Actual' ? p.primary : p.secondary)),
            borderRadius: 5,
          },
          {
            label: 'Projected Outflow (₹)',
            data: timeline.map((t) => -t.outflow),
            backgroundColor: p.danger,
            borderRadius: 5,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: 'index', intersect: false },
        plugins: {
          legend: { position: 'top', align: 'end', labels: { usePointStyle: true, color: p.textMain } },
          tooltip: { backgroundColor: p.tooltipBg, borderColor: p.tooltipBorder, borderWidth: 1, padding: 10, cornerRadius: 10 },
        },
        scales: {
          x: { grid: { display: false }, ticks: { color: p.textSecondary, maxTicksLimit: 10 } },
          y: {
            grid: { color: p.gridColor },
            ticks: { color: p.textSecondary, callback: (v) => '₹' + Number(v).toLocaleString('en-IN') },
          },
        },
      },
    });
  },

  renderSeasonalWeekdayChart(canvasId, weekdayPattern) {
    const p = this.palette();
    return ChartRegistry.create(canvasId, {
      type: 'bar',
      data: {
        labels: weekdayPattern.map((w) => w.day.slice(0, 3)),
        datasets: [
          {
            label: 'Avg Daily Revenue (₹)',
            data: weekdayPattern.map((w) => w.avg_revenue),
            backgroundColor: weekdayPattern.map((w) => (w.index_pct >= 0 ? p.primary : p.textSecondary)),
            borderRadius: 8,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
          tooltip: {
            backgroundColor: p.tooltipBg,
            borderColor: p.tooltipBorder,
            borderWidth: 1,
            padding: 10,
            cornerRadius: 10,
            callbacks: {
              label: (ctx) => {
                const row = weekdayPattern[ctx.dataIndex];
                return ` ${Fmt.currencyExact(row.avg_revenue)}/day (${row.index_pct > 0 ? '+' : ''}${row.index_pct}% vs avg)`;
              },
            },
          },
        },
        scales: {
          x: { grid: { display: false }, ticks: { color: p.textSecondary } },
          y: {
            beginAtZero: true,
            grid: { color: p.gridColor },
            ticks: { color: p.textSecondary, callback: (v) => '₹' + Number(v).toLocaleString('en-IN') },
          },
        },
      },
    });
  },

  renderAssistantMiniChart(canvasId, chartSpec) {
    const p = this.palette();
    return ChartRegistry.create(canvasId, {
      type: chartSpec.type || 'bar',
      data: {
        labels: chartSpec.labels || [],
        datasets: [
          {
            label: chartSpec.dataset_label || 'Value',
            data: chartSpec.values || [],
            backgroundColor: p.doughnutPalette,
            borderRadius: 6,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
          tooltip: { backgroundColor: p.tooltipBg, borderColor: p.tooltipBorder, borderWidth: 1, padding: 8, cornerRadius: 8 },
        },
        scales: {
          x: { grid: { display: false }, ticks: { color: p.textSecondary, font: { size: 10 } } },
          y: { beginAtZero: true, grid: { color: p.gridColor }, ticks: { color: p.textSecondary, font: { size: 10 } } },
        },
      },
    });
  },
};
