/**
 * Page: Festival & Seasonal Demand Intelligence
 */

const SeasonalPage = {
  async render(container) {
    container.innerHTML = renderLoading('Analyzing weekly & monthly seasonal demand patterns...');
    try {
      const data = await Api.getSeasonal();
      this.paint(container, data);
    } catch (err) {
      container.innerHTML = renderErrorState('Seasonal Intelligence Error', err.message, '() => SeasonalPage.render(document.getElementById("main-content"))');
      lucide.createIcons();
    }
  },

  async addEvent(e) {
    e.preventDefault();
    const f = e.target;
    try {
      await Api.createBusinessEvent({
        name: f.ev_name.value.trim(),
        event_date: f.ev_date.value,
        duration_days: Number(f.ev_days.value),
        category: f.ev_cat.value,
        expected_lift_pct: Number(f.ev_lift.value),
        notes: f.ev_notes.value.trim(),
      });
      showToast('Added business event to seasonal planner!', 'success');
      await this.render(document.getElementById('main-content'));
    } catch (err) {
      showToast(err.message, 'error');
    }
  },

  async removeEvent(id) {
    try {
      await Api.deleteBusinessEvent(id);
      showToast('Removed event.', 'info');
      await this.render(document.getElementById('main-content'));
    } catch (err) {
      showToast(err.message, 'error');
    }
  },

  paint(container, data) {
    const events = data.events || [];
    const wk = data.weekday_pattern || [];

    container.innerHTML = `
      <div class="space-y-6 fade-in-up">
        <!-- Seasonal Summary & Weekday Chart -->
        <div class="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div class="lg:col-span-7 saas-card p-5 sm:p-6">
            <h2 class="font-display font-bold text-base sm:text-lg text-slate-900">Historical Day-of-Week Sales Pattern</h2>
            <p class="text-xs text-slate-500 mb-4">${Fmt.escapeHtml(data.summary_note || 'Observed daily average revenue by weekday')}</p>
            <div class="h-72">
              <canvas id="seasonal-weekday-chart"></canvas>
            </div>
          </div>

          <!-- Add Custom Festival / Business Event -->
          <form onsubmit="SeasonalPage.addEvent(event)" class="lg:col-span-5 saas-card p-5 sm:p-6 space-y-3">
            <h2 class="font-display font-bold text-base text-slate-900">Add Festival or Business Event</h2>
            <p class="text-xs text-slate-500">Plan stock for upcoming holidays, flash sales, or seasonal peaks</p>
            <input name="ev_name" required placeholder="Event Name (e.g., Diwali Sale) *" class="w-full px-3 py-2 rounded-xl border border-slate-200 text-xs sm:text-sm" />
            <div class="grid grid-cols-2 gap-3">
              <input name="ev_date" type="date" required class="px-3 py-2 rounded-xl border border-slate-200 text-xs sm:text-sm" />
              <input name="ev_days" type="number" min="1" max="60" value="7" required placeholder="Days" class="px-3 py-2 rounded-xl border border-slate-200 text-xs sm:text-sm" />
            </div>
            <div class="grid grid-cols-2 gap-3">
              <select name="ev_cat" class="px-3 py-2 rounded-xl border border-slate-200 text-xs sm:text-sm bg-white">
                <option value="All Categories">All Categories</option>
                <option value="Peripherals">Peripherals</option>
                <option value="Smart Accessories">Smart Accessories</option>
                <option value="Office Equipment">Office Equipment</option>
                <option value="Networking">Networking</option>
                <option value="Storage & Power">Storage &amp; Power</option>
              </select>
              <input name="ev_lift" type="number" min="-80" max="300" value="30" required placeholder="Expected Lift %" class="px-3 py-2 rounded-xl border border-slate-200 text-xs sm:text-sm" />
            </div>
            <input name="ev_notes" placeholder="Notes (e.g., Prepare extra gift stock)" class="w-full px-3 py-2 rounded-xl border border-slate-200 text-xs sm:text-sm" />
            <button type="submit" class="btn-brand-primary w-full py-2.5 rounded-xl text-xs font-semibold cursor-pointer">
              + Add Business Event
            </button>
          </form>
        </div>

        <!-- Upcoming & Historical Events Demand Forecast -->
        <div class="saas-card overflow-hidden">
          <div class="p-5 border-b border-slate-100">
            <h2 class="font-display font-bold text-base text-slate-900">Festival &amp; Event Demand Planner</h2>
            <p class="text-xs text-slate-500">Baseline demand comes from your historical sales rate; event estimates apply your expected seasonal lift</p>
          </div>
          <div class="overflow-x-auto">
            <table class="w-full text-left text-sm">
              <thead class="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
                <tr>
                  <th class="px-5 py-3 font-semibold">Event</th>
                  <th class="px-5 py-3 font-semibold">Start Date</th>
                  <th class="px-5 py-3 font-semibold">Category</th>
                  <th class="px-5 py-3 font-semibold text-right">Baseline Units</th>
                  <th class="px-5 py-3 font-semibold text-right">Est. Event Units</th>
                  <th class="px-5 py-3 font-semibold text-right">Est. Event Revenue</th>
                  <th class="px-5 py-3 font-semibold text-right">Action</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-slate-100">
                ${events
                  .map(
                    (ev) => `
                  <tr class="hover:bg-slate-50/70">
                    <td class="px-5 py-3">
                      <div class="font-bold text-slate-900">${Fmt.escapeHtml(ev.name)}</div>
                      <div class="text-[11px] text-slate-500">${ev.duration_days} days &bull; ${ev.expected_lift_pct >= 0 ? '+' : ''}${ev.expected_lift_pct}% expected lift</div>
                    </td>
                    <td class="px-5 py-3 text-xs text-slate-600">${Fmt.escapeHtml(ev.event_date)}</td>
                    <td class="px-5 py-3 text-xs font-medium text-slate-700">${Fmt.escapeHtml(ev.category)}</td>
                    <td class="px-5 py-3 text-right">${Fmt.number(ev.baseline_units)}</td>
                    <td class="px-5 py-3 text-right font-bold text-champagne">${Fmt.number(ev.estimated_event_units)}</td>
                    <td class="px-5 py-3 text-right font-semibold text-slate-900">${Fmt.currencyExact(ev.estimated_event_revenue)}</td>
                    <td class="px-5 py-3 text-right">
                      <button onclick="SeasonalPage.removeEvent(${ev.id})" class="text-xs font-semibold text-rose-600 hover:underline cursor-pointer">Remove</button>
                    </td>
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
    if (wk.length) ChartHelpers.renderSeasonalWeekdayChart('seasonal-weekday-chart', wk);
  },
};
