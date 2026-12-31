/**
 * Page H: Data Upload (CSV)
 */

const UploadPage = {
  selectedFiles: {
    sales: null,
    inventory: null,
    products: null,
  },
  activePreviewTab: 'sales',
  statusData: null,

  async render(container) {
    container.innerHTML = renderLoading('Loading dataset status and CSV previews...');
    try {
      this.statusData = await Api.getUploadStatus();
      syncDataSourceBadge(this.statusData.data_source);
      this.paint(container);
    } catch (err) {
      container.innerHTML = renderErrorState(
        'Could not load Upload Manager',
        err.message,
        '() => UploadPage.render(document.getElementById("main-content"))'
      );
      lucide.createIcons();
    }
  },

  fileSpec: [
    {
      key: 'sales',
      title: 'Sales.csv',
      icon: 'receipt',
      columns: ['Date', 'Product', 'Quantity', 'Selling Price', 'Sales Value'],
      desc: 'Historical transactions with valid dates and positive numeric quantities/values.',
    },
    {
      key: 'inventory',
      title: 'Inventory.csv',
      icon: 'boxes',
      columns: ['Product', 'Current Stock', 'Reorder Level', 'Unit Cost', 'Supplier Lead Time'],
      desc: 'Current stock on hand, reorder thresholds, unit cost, and supplier lead time in days.',
    },
    {
      key: 'products',
      title: 'Products.csv',
      icon: 'tags',
      columns: ['Product Name', 'Product Category', 'Product Attributes'],
      desc: 'Product catalog metadata mapping products to categories and attributes.',
    },
  ],

  onFileSelected(key, fileList) {
    const file = fileList && fileList[0];
    if (!file) return;
    if (!file.name.toLowerCase().endsWith('.csv')) {
      showToast(`Invalid file "${file.name}". Only .csv files are supported.`, 'error');
      return;
    }
    this.selectedFiles[key] = file;
    const labelEl = document.getElementById(`file-label-${key}`);
    if (labelEl) {
      labelEl.innerHTML = `<span class="text-emerald-brand font-semibold">${Fmt.escapeHtml(file.name)}</span> (${(file.size / 1024).toFixed(1)} KB)`;
    }
  },

  async submitUploads() {
    const formData = new FormData();
    let count = 0;
    for (const key of ['sales', 'inventory', 'products']) {
      if (this.selectedFiles[key]) {
        formData.append(key, this.selectedFiles[key]);
        count++;
      }
    }

    if (count === 0) {
      showToast('Please select at least one CSV file to upload and replace.', 'warning');
      return;
    }

    const btn = document.getElementById('upload-submit-btn');
    const errorBox = document.getElementById('upload-error-box');
    const progressEl = document.getElementById('upload-progress-status');
    if (errorBox) errorBox.classList.add('hidden');
    if (progressEl) {
      progressEl.classList.remove('hidden');
      progressEl.innerHTML = `
        <div class="saas-card p-3.5 text-xs space-y-2">
          <div class="flex items-center justify-between font-semibold text-slate-700">
            <span>Checking columns &amp; analyzing ${count} file(s)...</span>
            <span>Working</span>
          </div>
          <div class="w-full h-1.5 rounded-full bg-slate-200 overflow-hidden">
            <div class="h-full bg-emerald-700 progress-track-fill" style="transform: scaleX(0.7);"></div>
          </div>
        </div>
      `;
    }

    await withButtonLoading(
      btn,
      async () => {
        try {
          const res = await Api.uploadCsvFiles(formData);
          this.selectedFiles = { sales: null, inventory: null, products: null };
          if (progressEl) {
            progressEl.innerHTML = `
              <div class="saas-card p-3.5 flex items-center gap-2.5 text-xs font-semibold text-emerald-700">
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" aria-hidden="true">
                  <path class="success-tick-draw" d="M5 13l4 4L19 7" stroke-linecap="round" stroke-linejoin="round" />
                </svg>
                <span>Uploaded &amp; analyzed cleanly! Refreshing numbers...</span>
              </div>
            `;
          }
          showToast(res.message || 'CSV files uploaded and analyzed successfully!', 'success');
          await refreshGlobalBadges();
          if (!prefersReducedMotion()) {
            await new Promise((resolve) => setTimeout(resolve, 350));
          }
          await this.render(document.getElementById('main-content'));
        } catch (err) {
          if (progressEl) progressEl.classList.add('hidden');
          const details = err.payload?.errors || [err.message];
          if (errorBox) {
            errorBox.classList.remove('hidden');
            errorBox.innerHTML = `
              <div class="flex items-start gap-3">
                <i data-lucide="x-circle" class="w-5 h-5 text-rose-600 shrink-0 mt-0.5"></i>
                <div>
                  <h4 class="font-bold text-sm text-rose-900">CSV Validation Failed</h4>
                  <ul class="mt-1.5 list-disc pl-4 text-xs text-rose-800 space-y-1">
                    ${details.map((d) => `<li>${Fmt.escapeHtml(d)}</li>`).join('')}
                  </ul>
                </div>
              </div>
            `;
            lucide.createIcons();
          }
          showToast('Upload failed. Check validation errors below.', 'error');
        }
      },
      'Uploading...'
    );
  },

  async resetDemo() {
    try {
      await Api.resetToDemo();
      this.selectedFiles = { sales: null, inventory: null, products: null };
      showToast('Restored synthetic demonstration dataset.', 'info');
      await refreshGlobalBadges();
      await this.render(document.getElementById('main-content'));
    } catch (err) {
      showToast(err.message, 'error');
    }
  },

  switchPreviewTab(tab) {
    this.activePreviewTab = tab;
    this.renderPreviewTable();
  },

  renderPreviewTable() {
    const wrap = document.getElementById('csv-preview-wrap');
    const tabBtns = document.querySelectorAll('[data-preview-tab]');
    tabBtns.forEach((btn) => {
      const isActive = btn.getAttribute('data-preview-tab') === this.activePreviewTab;
      btn.className = `px-4 py-2 rounded-xl text-xs font-semibold transition-all cursor-pointer ${
        isActive
          ? 'btn-brand-primary shadow-sm'
          : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
      }`;
    });

    if (!wrap || !this.statusData) return;
    const tableData = this.statusData.previews?.[this.activePreviewTab];
    if (!tableData || !tableData.rows || !tableData.rows.length) {
      wrap.innerHTML = '<p class="p-8 text-center text-sm text-slate-500">No records stored for this table.</p>';
      return;
    }

    wrap.innerHTML = `
      <div class="overflow-x-auto max-h-[420px] custom-scrollbar">
        <table class="w-full text-left text-xs sm:text-sm">
          <thead class="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200 sticky top-0">
            <tr>
              ${tableData.columns.map((c) => `<th class="px-4 py-3 font-semibold whitespace-nowrap">${Fmt.escapeHtml(c)}</th>`).join('')}
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100">
            ${tableData.rows
              .map(
                (row) => `
              <tr class="hover:bg-slate-50/70">
                ${row.map((cell) => `<td class="px-4 py-2.5 text-slate-700 whitespace-nowrap">${Fmt.escapeHtml(cell)}</td>`).join('')}
              </tr>
            `
              )
              .join('')}
          </tbody>
        </table>
      </div>
      <div class="px-4 py-2.5 bg-slate-50 border-t border-slate-200 text-xs text-slate-500 flex items-center justify-between">
        <span>Showing first ${tableData.rows.length} of ${Fmt.integer(tableData.total_rows)} total rows</span>
        <span>Stored in SQLite database</span>
      </div>
    `;
  },

  paint(container) {
    const st = this.statusData || {};
    const datasets = st.datasets || {};
    const warnings = st.warnings || [];
    const quality = st.quality || { quality_score: 100, total_issues: 0, per_dataset: {}, issues: [] };

    container.innerHTML = `
      <div class="space-y-6 fade-in-up">
        <!-- Dataset Mode Banner -->
        <div class="saas-card p-5 flex flex-wrap items-center justify-between gap-4">
          <div>
            <div class="flex items-center gap-2">
              <span class="px-2.5 py-0.5 rounded-full text-xs font-bold ${
                st.data_source === 'demo' ? 'bg-amber-100 text-amber-800' : 'bg-emerald-100 text-emerald-800'
              }">
                ${st.data_source === 'demo' ? 'Demonstration Data Active' : 'Custom Business Data Active'}
              </span>
              <span class="text-xs text-slate-500">All charts, ML forecasts, and assistant answers reflect the datasets below.</span>
            </div>
            <h2 class="font-display font-bold text-lg text-slate-900 mt-1.5">Upload &amp; Validate Business CSV Files</h2>
          </div>

          <button
            onclick="UploadPage.resetDemo()"
            class="px-3.5 py-2 rounded-xl border border-slate-200 text-xs font-semibold text-slate-700 hover:bg-slate-100 flex items-center gap-1.5 cursor-pointer"
          >
            <i data-lucide="rotate-ccw" class="w-3.5 h-3.5"></i>
            <span>Reset to Demo Data</span>
          </button>
        </div>

        <!-- Validation Error Alert -->
        <div id="upload-error-box" class="hidden p-4 rounded-2xl border border-rose-300 bg-rose-50"></div>

        ${
          warnings.length
            ? `
          <div class="p-4 rounded-2xl border border-amber-300 bg-amber-50 text-xs text-amber-900 space-y-1">
            <div class="font-bold flex items-center gap-1.5"><i data-lucide="alert-triangle" class="w-4 h-4"></i> Cross-File Data Notices</div>
            <ul class="list-disc pl-5 space-y-0.5">
              ${warnings.map((w) => `<li>${Fmt.escapeHtml(w)}</li>`).join('')}
            </ul>
          </div>
        `
            : ''
        }

        <!-- Simple 3-Step Upload Guide -->
        <div class="saas-card p-4 sm:p-5 grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
          <div class="flex items-start gap-3">
            <span class="w-6 h-6 rounded-full btn-brand-primary text-xs font-bold flex items-center justify-center shrink-0">1</span>
            <div>
              <div class="font-bold text-slate-900">Prepare Your CSV Files</div>
              <p class="text-slate-500 mt-0.5">Export Sales, Inventory, or Products from Excel/POS as `.csv` files using the column names below.</p>
            </div>
          </div>
          <div class="flex items-start gap-3">
            <span class="w-6 h-6 rounded-full btn-brand-primary text-xs font-bold flex items-center justify-center shrink-0">2</span>
            <div>
              <div class="font-bold text-slate-900">Drop Files Into Any Card</div>
              <p class="text-slate-500 mt-0.5">You can replace one file at a time or upload all three together.</p>
            </div>
          </div>
          <div class="flex items-start gap-3">
            <span class="w-6 h-6 rounded-full btn-brand-primary text-xs font-bold flex items-center justify-center shrink-0">3</span>
            <div>
              <div class="font-bold text-slate-900">Click Upload &amp; Analyze</div>
              <p class="text-slate-500 mt-0.5">All charts, stock alerts, forecasts, and the AI Assistant update automatically.</p>
            </div>
          </div>
        </div>

        <!-- 3 CSV Upload Cards -->
        <div class="grid grid-cols-1 lg:grid-cols-3 gap-5">
          ${this.fileSpec
            .map((spec) => {
              const meta = datasets[spec.key] || {};
              return `
              <div class="saas-card p-5 flex flex-col justify-between">
                <div>
                  <div class="flex items-center justify-between mb-3">
                    <div class="flex items-center gap-2.5">
                      <div class="w-9 h-9 rounded-xl bg-emerald-subtle text-emerald-brand flex items-center justify-center">
                        <i data-lucide="${spec.icon}" class="w-4.5 h-4.5"></i>
                      </div>
                      <div>
                        <h3 class="font-display font-bold text-base text-slate-900">${spec.title}</h3>
                        <p class="text-[11px] text-slate-500">${Fmt.integer(meta.row_count || 0)} rows loaded</p>
                      </div>
                    </div>
                  </div>
                  <p class="text-xs text-slate-600 leading-relaxed mb-3">${spec.desc}</p>
                  <div class="mb-4">
                    <div class="text-[10px] font-bold uppercase tracking-wider text-slate-400 mb-1.5">Required Columns</div>
                    <div class="flex flex-wrap gap-1.5">
                      ${spec.columns.map((c) => `<span class="px-2 py-0.5 rounded-md bg-slate-100 text-slate-700 text-[11px] font-medium">${Fmt.escapeHtml(c)}</span>`).join('')}
                    </div>
                  </div>
                </div>

                <label
                  ondragover="event.preventDefault(); this.classList.add('dropzone-active')"
                  ondragleave="this.classList.remove('dropzone-active')"
                  ondrop="event.preventDefault(); this.classList.remove('dropzone-active'); UploadPage.onFileSelected('${spec.key}', event.dataTransfer.files)"
                  class="block border-2 border-dashed border-slate-200 hover:border-[var(--primary)] rounded-xl p-4 text-center cursor-pointer transition-colors bg-slate-50/60"
                >
                  <input
                    type="file"
                    accept=".csv,text/csv"
                    class="hidden"
                    onchange="UploadPage.onFileSelected('${spec.key}', this.files)"
                  />
                  <i data-lucide="file-up" class="w-5 h-5 text-champagne mx-auto mb-1.5"></i>
                  <div id="file-label-${spec.key}" class="text-xs text-slate-600">
                    Click or drag <strong>${spec.title}</strong> here
                  </div>
                </label>
              </div>
            `;
            })
            .join('')}
        </div>

        <!-- Upload Progress & Success Tick + Submit Upload Action -->
        <div id="upload-progress-status" class="hidden"></div>
        <div class="flex justify-end">
          <button
            id="upload-submit-btn"
            onclick="UploadPage.submitUploads()"
            class="btn-brand-primary px-5 py-3 rounded-xl text-sm font-semibold flex items-center gap-2 cursor-pointer"
          >
            <i data-lucide="upload-cloud" class="w-4 h-4"></i>
            <span>Upload &amp; Analyze Selected Files</span>
          </button>
        </div>

        <!-- Data Quality Checker Card -->
        <div class="saas-card p-5 sm:p-6">
          <div class="flex flex-wrap items-center justify-between gap-4 mb-4">
            <div class="flex items-center gap-3">
              <div class="w-10 h-10 rounded-xl bg-emerald-subtle text-emerald-brand flex items-center justify-center">
                <i data-lucide="shield-check" class="w-5 h-5"></i>
              </div>
              <div>
                <h2 class="font-display font-bold text-base text-slate-900">Spreadsheet Health Check</h2>
                <p class="text-xs text-slate-500">100% means your data has no blank cells, duplicate rows, or price mismatches</p>
              </div>
            </div>
            <div class="flex items-center gap-3">
              <div class="text-right">
                <div class="text-[11px] uppercase font-semibold text-slate-400">Quality Score</div>
                <div class="font-display font-extrabold text-2xl ${quality.quality_score >= 90 ? 'text-emerald-600' : 'text-amber-600'}">
                  ${quality.quality_score}%
                </div>
              </div>
            </div>
          </div>

          <div class="grid grid-cols-1 md:grid-cols-3 gap-4 mb-4">
            ${['sales', 'inventory', 'products']
              .map((k) => {
                const qd = quality.per_dataset?.[k] || {};
                return `
                <div class="p-3.5 rounded-xl bg-slate-50 border border-slate-200/80 text-xs">
                  <div class="flex items-center justify-between font-bold text-slate-900 mb-1.5">
                    <span>${k.toUpperCase()}.csv</span>
                    <span class="px-2 py-0.5 rounded-full text-[10px] ${qd.status === 'Clean' ? 'bg-emerald-100 text-emerald-800' : 'bg-amber-100 text-amber-800'}">${Fmt.escapeHtml(qd.status || 'Unknown')}</span>
                  </div>
                  <div class="grid grid-cols-3 gap-2 text-slate-600">
                    <div>Blank Cells: <strong class="text-slate-900">${qd.missing_values || 0}</strong></div>
                    <div>Duplicates: <strong class="text-slate-900">${qd.duplicate_rows || 0}</strong></div>
                    <div>Checks: <strong class="text-slate-900">${qd.inconsistencies || 0}</strong></div>
                  </div>
                </div>
              `;
              })
              .join('')}
          </div>

          ${
            quality.issues && quality.issues.length
              ? `
            <div class="space-y-1.5 text-xs">
              ${quality.issues
                .map(
                  (iss) => `
                <div class="p-2.5 rounded-lg bg-amber-50 border border-amber-200 text-amber-900 flex items-center gap-2">
                  <span class="px-2 py-0.5 rounded-md bg-amber-200/80 font-bold uppercase text-[10px]">${Fmt.escapeHtml(iss.dataset)}</span>
                  <span>${Fmt.escapeHtml(iss.message)}</span>
                </div>
              `
                )
                .join('')}
            </div>
          `
              : '<p class="text-xs text-emerald-700 font-semibold">All active datasets passed missing-value, duplicate, and consistency checks with zero issues.</p>'
          }
        </div>

        <!-- Uploaded Data Preview Tables -->
        <div class="saas-card overflow-hidden">
          <div class="p-4 sm:p-5 border-b border-slate-100 flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 class="font-display font-bold text-base text-slate-900">Active Dataset Preview</h2>
              <p class="text-xs text-slate-500">Inspect currently stored records from SQLite</p>
            </div>
            <div class="flex items-center gap-2">
              <button data-preview-tab="sales" onclick="UploadPage.switchPreviewTab('sales')">Sales.csv</button>
              <button data-preview-tab="inventory" onclick="UploadPage.switchPreviewTab('inventory')">Inventory.csv</button>
              <button data-preview-tab="products" onclick="UploadPage.switchPreviewTab('products')">Products.csv</button>
            </div>
          </div>
          <div id="csv-preview-wrap"></div>
        </div>
      </div>
    `;

    this.renderPreviewTable();
    lucide.createIcons();
  },
};
