// ===== Configuração e estado =====
const state = {
  token: localStorage.getItem("lm_token"),
  year: new Date().getFullYear(),
  month: new Date().getMonth() + 1,
  view: "dashboard", // "dashboard" ou "calendar"
  selectedDate: null, // dia escolhido no calendário (AAAA-MM-DD)
  calendarItems: [],
};

// Data local em AAAA-MM-DD (toISOString usaria UTC e erraria o dia à noite)
const isoDate = (d) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const todayISO = () => isoDate(new Date());

const $ = (sel) => document.querySelector(sel);
const brl = (v) => v.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
const fmtDate = (iso) => iso.split("-").reverse().join("/");
const esc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

function toast(msg, isError = false) {
  const t = $("#toast");
  t.textContent = msg;
  t.classList.toggle("error-toast", isError);
  t.classList.remove("hidden");
  clearTimeout(t._timer);
  t._timer = setTimeout(() => t.classList.add("hidden"), 3000);
}

// ===== Chamadas à API =====
async function api(path, { method = "GET", body, form } = {}) {
  const headers = {};
  if (state.token) headers.Authorization = `Bearer ${state.token}`;
  let payload;
  if (form) {
    payload = new URLSearchParams(form);
  } else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }
  const res = await fetch(path, { method, headers, body: payload });

  if (res.status === 401 && state.token) {
    logout();
    throw new Error("Sessão expirada. Entre novamente.");
  }
  if (res.status === 204) return null;
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    let detail = data?.detail ?? "Erro inesperado";
    if (Array.isArray(detail)) detail = detail.map((d) => d.msg).join(", ");
    throw new Error(detail);
  }
  return data;
}

// Converte os campos de um <form> em objeto
function formData(form) {
  const obj = {};
  for (const el of form.elements) {
    if (!el.name) continue;
    if (el.type === "checkbox") obj[el.name] = el.checked;
    else if (el.type === "number") obj[el.name] = el.value === "" ? null : Number(el.value);
    else if (el.tagName === "SELECT" && /^\d+$/.test(el.value)) obj[el.name] = Number(el.value);
    else obj[el.name] = el.value === "" ? null : el.value;
  }
  return obj;
}

// ===== Login / cadastro =====
document.querySelectorAll(".tab").forEach((tab) =>
  tab.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((t) => t.classList.toggle("active", t === tab));
    $("#login-form").classList.toggle("hidden", tab.dataset.tab !== "login");
    $("#register-form").classList.toggle("hidden", tab.dataset.tab !== "register");
    $("#auth-error").textContent = "";
  })
);

async function doLogin(email, password) {
  const data = await api("/auth/login", { method: "POST", form: { username: email, password } });
  state.token = data.access_token;
  localStorage.setItem("lm_token", state.token);
  await showApp();
}

$("#login-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const { email, password } = formData(e.target);
  try {
    await doLogin(email, password);
  } catch (err) {
    $("#auth-error").textContent = err.message;
  }
});

$("#register-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const data = formData(e.target);
  try {
    await api("/auth/register", { method: "POST", body: data });
    await doLogin(data.email, data.password);
    toast(`Conta criada. Bem-vindo, ${data.name}.`);
  } catch (err) {
    $("#auth-error").textContent = err.message;
  }
});

function logout() {
  state.token = null;
  localStorage.removeItem("lm_token");
  $("#app-view").classList.add("hidden");
  $("#auth-view").classList.remove("hidden");
}
$("#logout").addEventListener("click", logout);

// ===== Navegação por mês =====
function changeMonth(delta) {
  const d = new Date(state.year, state.month - 1 + delta, 1);
  state.year = d.getFullYear();
  state.month = d.getMonth() + 1;
  refresh();
}
$("#prev-month").addEventListener("click", () => changeMonth(-1));
$("#next-month").addEventListener("click", () => changeMonth(1));

// Data padrão dos formulários: hoje se for o mês atual, senão dia 1 do mês escolhido
function defaultDate() {
  const now = new Date();
  if (now.getFullYear() === state.year && now.getMonth() + 1 === state.month) {
    return todayISO();
  }
  return `${state.year}-${String(state.month).padStart(2, "0")}-01`;
}

// ===== Renderização =====
async function showApp() {
  const me = await api("/auth/me");
  $("#user-name").textContent = me.name;
  $("#auth-view").classList.add("hidden");
  $("#app-view").classList.remove("hidden");
  await refresh();
}

async function refresh() {
  const q = `year=${state.year}&month=${state.month}`;
  const label = new Date(state.year, state.month - 1).toLocaleDateString("pt-BR", {
    month: "long",
    year: "numeric",
  });
  $("#month-label").textContent = label.charAt(0).toUpperCase() + label.slice(1);
  document
    .querySelectorAll('#income-form input[name="date"], #expense-form input[name="date"]')
    .forEach((i) => (i.value = defaultDate()));

  try {
    if (state.view === "calendar") {
      const cal = await api(`/calendar?${q}`);
      state.calendarItems = cal.items;
      const sel = state.selectedDate;
      if (!sel || !sel.startsWith(`${state.year}-${String(state.month).padStart(2, "0")}`)) {
        state.selectedDate = defaultDate();
      }
      renderCalendar();
      renderDay();
      return;
    }
    const [summary, incomes, expenses, goals, deadlines] = await Promise.all([
      api(`/summary?${q}`),
      api(`/incomes?${q}`),
      api(`/expenses?${q}`),
      api("/goals"),
      api("/calendar/deadlines?days=15"),
    ]);
    renderSummary(summary);
    renderIncomes(incomes);
    renderExpenses(expenses, summary.expenses_by_category);
    renderGoals(goals);
    renderDeadlines(deadlines);
  } catch (err) {
    toast(err.message, true);
  }
}

function renderSummary(s) {
  $("#s-income").textContent = brl(s.total_income);
  $("#s-expenses").textContent = brl(s.total_expenses);
  const bal = $("#s-balance");
  bal.textContent = brl(s.balance);
  bal.className = s.balance >= 0 ? "pos" : "neg";
  $("#s-rate").textContent = s.total_income
    ? `${s.savings_rate.toLocaleString("pt-BR", { maximumFractionDigits: 1 })}%`
    : "—";
  $("#alerts").innerHTML = s.alerts.length
    ? s.alerts.map((a) => `<li>${esc(a)}</li>`).join("")
    : '<li class="ok">Tudo em ordem neste mês.</li>';
}

function renderIncomes(items) {
  $("#income-list").innerHTML = items.length
    ? items
        .map(
          (i) => `
      <li>
        <div class="info">
          <div>${esc(i.description)}${i.recurring ? '<span class="tag">mensal</span>' : ""}</div>
          <small>${esc(i.category)} · ${fmtDate(i.date)}</small>
        </div>
        <strong class="pos">${brl(i.amount)}</strong>
        <button class="icon-btn" title="Excluir" onclick="removeItem('incomes', ${i.id})">✕</button>
      </li>`
        )
        .join("")
    : '<li class="empty">Nenhuma receita lançada neste mês.</li>';
}

function renderExpenses(items, byCategory) {
  $("#category-bars").innerHTML = byCategory
    .map(
      (c) => `
    <div class="cat-row">
      <span>${esc(c.category)}</span>
      <div class="bar"><div style="width:${c.percent}%"></div></div>
      <span>${brl(c.total)}</span>
    </div>`
    )
    .join("");

  $("#expense-list").innerHTML = items.length
    ? items
        .map(
          (e) => `
      <li>
        <div class="info">
          <div>${esc(e.description)}${e.recurring ? '<span class="tag">mensal</span>' : ""}</div>
          <small>${esc(e.category)} · ${fmtDate(e.date)}</small>
        </div>
        ${
          e.paid
            ? '<span class="tag paid">pago</span>'
            : `<button class="btn small" onclick="payExpense(${e.id}, ${state.year}, ${state.month})">Pagar</button>`
        }
        <strong class="neg">${brl(e.amount)}</strong>
        <button class="icon-btn" title="Excluir" onclick="removeItem('expenses', ${e.id})">✕</button>
      </li>`
        )
        .join("")
    : '<li class="empty">Nenhuma despesa lançada neste mês.</li>';
}

function renderGoals(goals) {
  const PRIORITY = { 1: "alta", 2: "média", 3: "baixa" };
  $("#goal-list").innerHTML = goals.length
    ? goals
        .map((g) => {
          let meta = `prioridade ${PRIORITY[g.priority]}`;
          if (g.completed) meta = "concluída";
          else if (g.deadline) {
            meta = `até ${fmtDate(g.deadline)} · guardar <b>${brl(g.monthly_needed)}</b> por mês`;
            if (g.on_track === false) meta += ' · <span class="neg">abaixo do ritmo</span>';
          }
          return `
      <div class="goal ${g.completed ? "done" : ""}">
        <div class="goal-head">
          <strong>${esc(g.title)}</strong>
          <button class="icon-btn" title="Excluir meta" onclick="removeItem('goals', ${g.id})">✕</button>
        </div>
        <div class="goal-pct">${Math.round(g.progress_percent)}%<small>${brl(g.saved_amount)} de ${brl(g.target_amount)}</small></div>
        <div class="bar"><div style="width:${g.progress_percent}%"></div></div>
        <div class="meta">${meta}</div>
        ${
          g.completed
            ? ""
            : `<form onsubmit="contribute(event, ${g.id})">
                 <input type="number" step="0.01" placeholder="Valor a guardar (negativo retira)" required>
                 <button class="btn small">Guardar</button>
               </form>`
        }
      </div>`;
        })
        .join("")
    : '<p class="muted">Nenhuma meta ainda. Que tal começar por uma reserva de emergência?</p>';
}

// ===== Ações =====
function bindCreate(formSel, path, msg) {
  $(formSel).addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await api(path, { method: "POST", body: formData(e.target) });
      const category = e.target.elements.category?.value;
      e.target.reset();
      if (e.target.elements.category) e.target.elements.category.value = category;
      toast(msg);
      refresh();
    } catch (err) {
      toast(err.message, true);
    }
  });
}
bindCreate("#income-form", "/incomes", "Receita adicionada");
bindCreate("#expense-form", "/expenses", "Despesa adicionada");
bindCreate("#goal-form", "/goals", "Meta criada");

async function removeItem(kind, id) {
  if (!confirm("Excluir este item?")) return;
  try {
    await api(`/${kind}/${id}`, { method: "DELETE" });
    refresh();
  } catch (err) {
    toast(err.message, true);
  }
}

async function payExpense(id, year, month, paid = true) {
  try {
    await api(`/expenses/${id}/pay?year=${year}&month=${month}&paid=${paid}`, { method: "POST" });
    toast(paid ? "Conta marcada como paga" : "Pagamento desmarcado");
    refresh();
  } catch (err) {
    toast(err.message, true);
  }
}

async function contribute(event, goalId) {
  event.preventDefault();
  const amount = Number(event.target.querySelector("input").value);
  try {
    await api(`/goals/${goalId}/contributions`, { method: "POST", body: { amount } });
    toast(amount > 0 ? "Valor guardado na meta" : "Valor retirado da meta");
    refresh();
  } catch (err) {
    toast(err.message, true);
  }
}

// ===== Navegação Painel / Calendário =====
function setView(view) {
  state.view = view;
  document.querySelectorAll(".nav-btn").forEach((b) => b.classList.toggle("active", b.dataset.view === view));
  $("#dashboard-view").classList.toggle("hidden", view !== "dashboard");
  $("#calendar-view").classList.toggle("hidden", view !== "calendar");
  refresh();
}
document.querySelectorAll(".nav-btn").forEach((b) => b.addEventListener("click", () => setView(b.dataset.view)));
$("#go-calendar").addEventListener("click", () => setView("calendar"));

// ===== Itens de calendário (eventos, contas, receitas, metas) =====
const KIND_LABEL = { event: "Compromisso", expense: "Conta", income: "Receita", goal: "Meta" };

function whenText(days) {
  if (days < -1) return `há ${-days} dias`;
  if (days === -1) return "ontem";
  if (days === 0) return "hoje";
  if (days === 1) return "amanhã";
  return `em ${days} dias`;
}

// Botão de ação conforme o tipo do item
function itemAction(i) {
  const [y, m] = i.date.split("-").map(Number);
  if (i.kind === "expense") {
    return i.done
      ? `<button class="btn small" onclick="payExpense(${i.id}, ${y}, ${m}, false)">Desfazer</button>`
      : `<button class="btn small" onclick="payExpense(${i.id}, ${y}, ${m})">Pagar</button>`;
  }
  if (i.kind === "event" && !i.recurring) {
    return i.done
      ? `<button class="btn small" onclick="setEventDone(${i.id}, false)">Desfazer</button>`
      : `<button class="btn small" onclick="setEventDone(${i.id}, true)">Concluir</button>`;
  }
  return "";
}

function itemRow(i, { showWhen = true, showDelete = false } = {}) {
  const whenCls = i.overdue ? "late" : i.days_left <= 3 ? "soon" : "";
  const meta = [KIND_LABEL[i.kind], i.category && i.category !== "Meta" ? i.category : null, i.time, i.recurring ? "repete" : null]
    .filter(Boolean)
    .map(esc)
    .join(" · ");
  const amountCls = i.kind === "income" ? "pos" : i.kind === "expense" ? "neg" : "";
  return `
    <li class="${i.done ? "is-done" : ""}">
      <i class="dot k-${i.kind}"></i>
      ${showWhen ? `<span class="when ${whenCls}">${fmtDate(i.date).slice(0, 5)} · ${whenText(i.days_left)}</span>` : ""}
      <div class="info"><div>${esc(i.title)}</div><small>${meta}</small></div>
      ${i.amount != null && i.kind !== "goal" ? `<strong class="${amountCls}">${brl(i.amount)}</strong>` : ""}
      ${itemAction(i)}
      ${showDelete && i.kind === "event" ? `<button class="icon-btn" title="Excluir" onclick="removeItem('events', ${i.id})">✕</button>` : ""}
    </li>`;
}

function renderDeadlines(d) {
  const groups = [];
  if (d.overdue.length) {
    groups.push(`<div class="deadline-group overdue"><h4>Em atraso · ${d.overdue.length}</h4>
      <ul class="list">${d.overdue.map((i) => itemRow(i)).join("")}</ul></div>`);
  }
  groups.push(`<div class="deadline-group"><h4>Próximos 15 dias</h4>
    <ul class="list">${
      d.upcoming.length
        ? d.upcoming.map((i) => itemRow(i)).join("")
        : '<li class="empty">Nada vence nos próximos 15 dias.</li>'
    }</ul></div>`);
  $("#deadlines").innerHTML = groups.join("");
}

// ===== Calendário =====
function renderCalendar() {
  const byDay = {};
  for (const i of state.calendarItems) (byDay[i.date] ??= []).push(i);

  const first = new Date(state.year, state.month - 1, 1);
  const start = new Date(first);
  start.setDate(1 - first.getDay()); // volta até o domingo
  const today = todayISO();

  const cells = [];
  for (let n = 0; n < 42; n++) {
    const d = new Date(start);
    d.setDate(start.getDate() + n);
    if (n >= 35 && d.getMonth() !== state.month - 1) break; // não precisa da 6ª semana
    const key = isoDate(d);
    const items = byDay[key] || [];
    const chips = items
      .slice(0, 3)
      .map((i) => `<div class="chip k-${i.kind} ${i.done ? "done" : ""} ${i.overdue ? "late" : ""}">${esc(i.title)}</div>`)
      .join("");
    const more = items.length > 3 ? `<div class="more">+${items.length - 3} mais</div>` : "";
    const cls = [
      "cal-day",
      d.getMonth() !== state.month - 1 ? "other" : "",
      key === today ? "today" : "",
      key === state.selectedDate ? "selected" : "",
    ].join(" ");
    cells.push(`<button class="${cls}" onclick="selectDay('${key}')"><span class="num">${d.getDate()}</span>${chips}${more}</button>`);
  }
  $("#cal-grid").innerHTML = cells.join("");
}

function selectDay(key) {
  const [y, m] = key.split("-").map(Number);
  state.selectedDate = key;
  if (y !== state.year || m !== state.month) {
    state.year = y;
    state.month = m;
    refresh(); // dia de outro mês: carrega o mês dele
    return;
  }
  renderCalendar();
  renderDay();
}

function renderDay() {
  const key = state.selectedDate;
  const d = new Date(key + "T12:00:00");
  const label = d.toLocaleDateString("pt-BR", { weekday: "long", day: "numeric", month: "long" });
  $("#day-title").textContent = label.charAt(0).toUpperCase() + label.slice(1);
  const items = state.calendarItems.filter((i) => i.date === key);
  $("#day-items").innerHTML = items.length
    ? items.map((i) => itemRow(i, { showWhen: false, showDelete: true })).join("")
    : '<li class="empty">Dia livre.</li>';
  $("#event-form").elements.date.value = key;
}

$("#event-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const data = formData(e.target);
  try {
    await api("/events", { method: "POST", body: data });
    e.target.reset();
    e.target.elements.category.value = "Pessoal";
    state.selectedDate = data.date;
    toast("Adicionado ao calendário");
    refresh();
  } catch (err) {
    toast(err.message, true);
  }
});

async function setEventDone(id, done) {
  try {
    await api(`/events/${id}/done?done=${done}`, { method: "POST" });
    toast(done ? "Marcado como feito" : "Voltou para pendente");
    refresh();
  } catch (err) {
    toast(err.message, true);
  }
}

// ===== Início =====
if (state.token) {
  showApp().catch(() => logout());
} else {
  logout();
}
