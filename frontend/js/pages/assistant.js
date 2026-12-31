/**
 * Page G: AI Business Assistant
 */

const AssistantPage = {
  isTyping: false,
  sampleQuestions: [
    'Which product generated the highest revenue?',
    'Which products have low stock?',
    'What are my best-selling products?',
    'Which products are moving slowly?',
    'What should I reorder?',
    'What is the expected demand next month?',
    'Show my 30-day cash flow outlook',
    'Where am I losing profit?',
    'Which suppliers are most reliable?',
  ],

  render(container) {
    if (!AppState.chatHistory.length) {
      AppState.chatHistory.push({
        role: 'assistant',
        reply:
          'Hello! I am your **AI Business Assistant**. Every answer I provide is computed directly from your active business dataset (Sales, Inventory, and Products) — never guessed or fabricated.\n\nTry clicking one of the questions below or ask anything about your revenue, low stock, slow movers, reorder plan, or next month\'s demand.',
      });
    }

    container.innerHTML = `
      <div class="grid grid-cols-1 lg:grid-cols-12 gap-6 fade-in-up">
        <!-- Left Sidebar: Suggested Prompts -->
        <div class="lg:col-span-4 space-y-4">
          <div class="saas-card p-5">
            <div class="flex items-center gap-2.5 mb-3">
              <div class="w-9 h-9 rounded-xl btn-brand-primary flex items-center justify-center">
                <i data-lucide="sparkles" class="w-4.5 h-4.5"></i>
              </div>
              <div>
                <h2 class="font-display font-bold text-base text-slate-900">Quick Questions</h2>
                <p class="text-xs text-slate-500">Click to query your live dataset</p>
              </div>
            </div>
            <div class="space-y-2">
              ${this.sampleQuestions
                .map(
                  (q) => `
                <button
                  onclick="AssistantPage.sendPrompt('${Fmt.escapeHtml(q)}')"
                  class="w-full text-left px-3.5 py-2.5 rounded-xl border border-slate-200 bg-slate-50/70 hover:bg-accent-soft text-xs sm:text-sm font-medium text-slate-700 transition-all flex items-center justify-between gap-2 cursor-pointer"
                >
                  <span>${Fmt.escapeHtml(q)}</span>
                  <i data-lucide="arrow-up-right" class="w-3.5 h-3.5 shrink-0 text-slate-400"></i>
                </button>
              `
                )
                .join('')}
            </div>
          </div>

          <div class="saas-card p-5 luxury-banner">
            <div class="flex items-center gap-2 text-violet-300 text-xs font-semibold uppercase tracking-wider mb-1.5">
              <i data-lucide="shield-check" class="w-4 h-4"></i>
              <span>Data-Grounded Guarantee</span>
            </div>
            <p class="text-xs text-white/80 leading-relaxed">
              Responses are calculated directly against your SQLite records and Scikit-learn forecasts. If a product or metric is missing from your uploaded CSVs, the assistant tells you honestly.
            </p>
          </div>
        </div>

        <!-- Right Panel: Chat Interface -->
        <div class="lg:col-span-8 saas-card flex flex-col h-[640px]">
          <div class="px-5 py-4 border-b border-slate-100 flex items-center justify-between">
            <div class="flex items-center gap-2.5">
              <span class="w-2.5 h-2.5 rounded-full bg-emerald-500"></span>
              <span class="font-display font-bold text-sm sm:text-base text-slate-900">AI MSME Business Analyst</span>
            </div>
            <button
              onclick="AssistantPage.clearChat()"
              class="text-xs font-semibold text-slate-500 hover:text-slate-800 cursor-pointer"
            >
              Clear conversation
            </button>
          </div>

          <div id="chat-messages" class="flex-1 p-5 overflow-y-auto custom-scrollbar space-y-4 bg-slate-50/40"></div>

          <form
            onsubmit="event.preventDefault(); AssistantPage.handleSubmit();"
            class="p-4 border-t border-slate-200 bg-white rounded-b-2xl flex items-center gap-3"
          >
            <input
              id="chat-input"
              type="text"
              placeholder="Ask about revenue, stock alerts, slow movers, reorders, or forecasts..."
              class="flex-1 px-4 py-2.5 rounded-xl border border-slate-200 text-sm"
              autocomplete="off"
            />
            <button
              type="submit"
              id="chat-send-btn"
              class="btn-brand-primary px-4 py-2.5 rounded-xl text-sm font-semibold flex items-center gap-2 cursor-pointer"
            >
              <span>Ask AI</span>
              <i data-lucide="send" class="w-4 h-4"></i>
            </button>
          </form>
        </div>
      </div>
    `;

    this.renderMessages();
    lucide.createIcons();
  },

  clearChat() {
    AppState.chatHistory = [];
    this.render(document.getElementById('main-content'));
  },

  formatReplyHtml(text) {
    let html = Fmt.escapeHtml(text);
    html = html.replace(/\*\*(.+?)\*\*/g, '<strong class="font-semibold text-slate-900">$1</strong>');
    const lines = html.split('\n');
    let out = [];
    let inList = false;
    for (const line of lines) {
      const trimmed = line.trim();
      if (trimmed.startsWith('- ') || trimmed.startsWith('• ')) {
        if (!inList) {
          out.push('<ul>');
          inList = true;
        }
        out.push(`<li>${trimmed.slice(2)}</li>`);
      } else {
        if (inList) {
          out.push('</ul>');
          inList = false;
        }
        if (trimmed) {
          out.push(`<p>${trimmed}</p>`);
        }
      }
    }
    if (inList) out.push('</ul>');
    return out.join('');
  },

  renderMessages() {
    const box = document.getElementById('chat-messages');
    if (!box) return;

    const chartsToRender = [];

    const typingHtml = this.isTyping
      ? `
        <div id="ai-typing-indicator" class="flex justify-start items-start gap-2.5" aria-live="polite">
          <div class="w-8 h-8 rounded-xl bg-champagne-subtle text-champagne flex items-center justify-center shrink-0 mt-1">
            <i data-lucide="bot" class="w-4 h-4"></i>
          </div>
          <div class="px-4 py-3 rounded-2xl rounded-tl-sm bg-white border border-slate-200 text-xs text-slate-600 flex items-center gap-2">
            <span>Checking your shop data</span>
            <span class="inline-flex items-center gap-1" aria-hidden="true">
              <span class="ai-typing-dot"></span>
              <span class="ai-typing-dot"></span>
              <span class="ai-typing-dot"></span>
            </span>
          </div>
        </div>
      `
      : '';

    box.innerHTML =
      AppState.chatHistory
        .map((msg, idx) => {
          if (msg.role === 'user') {
            return `
            <div class="flex justify-end">
              <div class="max-w-[82%] px-4 py-3 rounded-2xl rounded-tr-sm btn-brand-primary text-sm">
                ${Fmt.escapeHtml(msg.text)}
              </div>
            </div>
          `;
          }

          let chartHtml = '';
          if (msg.chart && msg.chart.labels && msg.chart.labels.length) {
            const canvasId = `chat-chart-${idx}`;
            chartsToRender.push({ canvasId, spec: msg.chart });
            chartHtml = `
            <div class="mt-3 p-3 rounded-xl border border-slate-200 bg-slate-50/70">
              <div class="text-xs font-bold text-slate-800 mb-2">${Fmt.escapeHtml(msg.chart.title || 'Visual Summary')}</div>
              <div class="h-44">
                <canvas id="${canvasId}"></canvas>
              </div>
            </div>
          `;
          }

          const tableHtml =
            msg.table && msg.table.rows && msg.table.rows.length
              ? `
          <div class="mt-3 overflow-x-auto rounded-xl border border-slate-200 bg-white">
            <table class="w-full text-left text-xs">
              <thead class="bg-slate-50 text-slate-600 border-b border-slate-200">
                <tr>
                  ${msg.table.headers.map((h) => `<th class="px-3 py-2 font-semibold">${Fmt.escapeHtml(h)}</th>`).join('')}
                </tr>
              </thead>
              <tbody class="divide-y divide-slate-100">
                ${msg.table.rows
                  .map(
                    (row) => `
                  <tr>
                    ${row.map((cell) => `<td class="px-3 py-2 text-slate-700">${Fmt.escapeHtml(cell)}</td>`).join('')}
                  </tr>
                `
                  )
                  .join('')}
              </tbody>
            </table>
          </div>
        `
              : '';

          return `
          <div class="flex justify-start items-start gap-2.5">
            <div class="w-8 h-8 rounded-xl bg-champagne-subtle text-champagne flex items-center justify-center shrink-0 mt-1">
              <i data-lucide="bot" class="w-4 h-4"></i>
            </div>
            <div class="max-w-[88%] px-4 py-3.5 rounded-2xl rounded-tl-sm bg-white border border-slate-200 text-sm text-slate-700 shadow-2xs chat-bubble-ai">
              ${this.formatReplyHtml(msg.reply)}
              ${chartHtml}
              ${tableHtml}
            </div>
          </div>
        `;
        })
        .join('') + typingHtml;

    box.scrollTop = box.scrollHeight;
    lucide.createIcons();
    chartsToRender.forEach((c) => ChartHelpers.renderAssistantMiniChart(c.canvasId, c.spec));
  },

  async sendPrompt(text) {
    const input = document.getElementById('chat-input');
    if (input) input.value = text;
    await this.handleSubmit();
  },

  async handleSubmit() {
    const input = document.getElementById('chat-input');
    const btn = document.getElementById('chat-send-btn');
    if (!input) return;

    const message = input.value.trim();
    if (!message) return;

    input.value = '';
    AppState.chatHistory.push({ role: 'user', text: message });
    this.isTyping = true;
    this.renderMessages();

    await withButtonLoading(
      btn,
      async () => {
        try {
          const res = await Api.askAssistant(message);
          AppState.chatHistory.push({
            role: 'assistant',
            reply: res.reply,
            table: res.table || null,
            chart: res.chart || null,
          });
        } catch (err) {
          AppState.chatHistory.push({
            role: 'assistant',
            reply: `I encountered an error querying your business data: ${err.message}`,
          });
        } finally {
          this.isTyping = false;
        }
      },
      'Thinking...'
    );
    this.renderMessages();
    input.focus();
  },
};
