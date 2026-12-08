// ===== Configuração e estado =====
const state = {
  token: localStorage.getItem("lm_token"),
  year: new Date().getFullYear(),
  month: new Date().getMonth() + 1,
};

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
    toast(`Bem-vindo, ${data.name}!`);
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
    return now.toISOString().slice(0, 10);
  }
  return `${state.year}-${String(state.month).padStart(2, "0")}-01`;
}

// ===== Renderização =====
async function showApp() {
  const me = await api("/auth/me");
  $("#user-name").textContent = `Olá, ${me.name}`;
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
  document.querySelectorAll('input[type="date"][name="date"]').forEach((i) => (i.value = defaultDate()));

  try {
    const [summary, incomes, expenses, goals] = await Promise.all([
      api(`/summary?${q}`),
      api(`/incomes?${q}`),
      api(`/expenses?${q}`),
      api("/goals"),
    ]);
    renderSummary(summary);
    renderIncomes(incomes);
    renderExpenses(expenses, summary.expenses_by_category);
    renderGoals(goals);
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
  $("#s-rate").textContent = s.total_income ? `${s.savings_rate}%` : "—";
  $("#alerts").innerHTML = s.alerts.map((a) => `<div class="alert">⚠️ ${esc(a)}</div>`).join("");
}

function renderIncomes(items) {
  $("#income-list").innerHTML = items.length
    ? items
        .map(
          (i) => `
      <li>
        <div class="info">
          <div>${esc(i.description)} ${i.recurring ? '<span class="tag">todo mês</span>' : ""}</div>
          <small>${esc(i.category)} · ${fmtDate(i.date)}</small>
        </div>
        <strong class="pos">${brl(i.amount)}</strong>
        <button class="icon-btn" title="Excluir" onclick="removeItem('incomes', ${i.id})">✕</button>
      </li>`
        )
        .join("")
    : '<li class="empty">Nenhuma receita neste mês</li>';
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
          <div>${esc(e.description)} ${e.recurring ? '<span class="tag">todo mês</span>' : ""}</div>
          <small>${esc(e.category)} · ${fmtDate(e.date)}</small>
        </div>
        ${
          e.paid
            ? '<span class="tag paid">paga</span>'
            : `<button class="btn small" onclick="payExpense(${e.id})">Marcar paga</button>`
        }
        <strong class="neg">${brl(e.amount)}</strong>
        <button class="icon-btn" title="Excluir" onclick="removeItem('expenses', ${e.id})">✕</button>
      </li>`
        )
        .join("")
    : '<li class="empty">Nenhuma despesa neste mês</li>';
}

function renderGoals(goals) {
  $("#goal-list").innerHTML = goals.length
    ? goals
        .map((g) => {
          let info = "Sem prazo definido";
          if (g.completed) info = "🎉 Meta concluída!";
          else if (g.deadline) {
            info = `Prazo: ${fmtDate(g.deadline)} · guardar <strong>${brl(g.monthly_needed)}/mês</strong>`;
            if (g.on_track === false) info += ' · <span class="neg">atrasada</span>';
          }
          return `
      <div class="goal">
        <div class="goal-head">
          <strong>${esc(g.title)}</strong>
          <button class="icon-btn" title="Excluir meta" onclick="removeItem('goals', ${g.id})">✕</button>
        </div>
        <div class="bar"><div style="width:${g.progress_percent}%"></div></div>
        <div>${brl(g.saved_amount)} de ${brl(g.target_amount)} (${g.progress_percent}%)</div>
        <small>${info}</small>
        ${
          g.completed
            ? ""
            : `<form onsubmit="contribute(event, ${g.id})">
                 <input type="number" step="0.01" placeholder="Valor (negativo retira)" required>
                 <button class="btn small primary">Guardar</button>
               </form>`
        }
      </div>`;
        })
        .join("")
    : '<p class="muted">Nenhuma meta ainda. Crie a primeira acima!</p>';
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

async function payExpense(id) {
  try {
    await api(`/expenses/${id}/pay`, { method: "POST" });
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

// ===== Início =====
if (state.token) {
  showApp().catch(() => logout());
} else {
  logout();
}
