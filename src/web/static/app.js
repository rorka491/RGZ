/* Онлайн-аптека: клиентская логика с вкладками по ролям. */

const API = "/api/v1";

const ROLES = [
  { value: "buyer", label: "🛒 Покупатель", actor: "Иванов" },
  { value: "pharmacist", label: "🩺 Фармацевт", actor: "Петрова" },
  { value: "warehouse", label: "📦 Склад", actor: "Сидоров" },
  { value: "courier", label: "🚴 Курьер", actor: "Кузнецов" },
];

const STATUS_LABELS = {
  created: "Создан",
  on_review: "На проверке рецепта",
  awaiting_payment: "Ожидает оплаты",
  paid: "Оплачен",
  in_delivery: "В доставке",
  delivered: "Доставлен",
  completed: "Завершён",
  cancelled: "Отменён",
  refunded: "Возврат",
};

const ACTION_LABELS = {
  verify_prescription: "Проверить рецепт",
  cancel: "Отменить",
  mark_paid: "💳 Оплатить заказ",
  expire: "Истек срок оплаты",
  pack: "Собрать заказ",
  assign_courier: "Назначить курьера",
  deliver: "Доставить",
  confirm_delivery: "Подтвердить доставку",
  refund: "Возврат денег",
};

let state = {
  role: "buyer",
  actor: "Иванов",
  products: [],
  ws: null,
};

/* ---------- вспомогательное ---------- */

function $(sel) { return document.querySelector(sel); }
function $$(sel) { return document.querySelectorAll(sel); }

function headers() {
  return { "X-Role": state.role, "X-Actor": encodeURIComponent(state.actor) };
}

async function api(path, options = {}) {
  const res = await fetch(API + path, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...headers(),
      ...(options.headers || {}),
    },
  });
  const body = await res.json().catch(() => null);
  if (!res.ok) {
    const detail = body && body.detail ? body.detail : `HTTP ${res.status}`;
    throw new Error(detail);
  }
  return body;
}

function showToast(message, type = "info") {
  const container = $("#toastContainer");
  const toast = document.createElement("div");
  toast.className = `toast toast-${type}`;
  toast.textContent = message;
  container.appendChild(toast);
  
  setTimeout(() => toast.classList.add("show"), 10);
  setTimeout(() => {
    toast.classList.remove("show");
    setTimeout(() => toast.remove(), 300);
  }, 4000);
}

function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[c]));
}

/* ---------- вкладки ролей ---------- */

function initRoleTabs() {
  const tabs = $("#roleTabs");
  ROLES.forEach((r, idx) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "role-tab" + (idx === 0 ? " active" : "");
    btn.textContent = r.label;
    btn.dataset.role = r.value;
    btn.onclick = () => switchRole(r.value, r.actor);
    tabs.appendChild(btn);
  });
}

function switchRole(role, actor) {
  state.role = role;
  state.actor = actor;
  
  $$(".role-tab").forEach(t => t.classList.remove("active"));
  $(`.role-tab[data-role="${role}"]`).classList.add("active");
  
  renderRoleContent();
}

function renderRoleContent() {
  const content = $("#roleContent");
  content.innerHTML = "";
  
  if (state.role === "buyer") {
    renderBuyerView(content);
  } else {
    renderOrdersView(content, state.role);
  }
}

/* ---------- Покупатель ---------- */

function renderBuyerView(container) {
  const tabs = document.createElement("nav");
  tabs.className = "tabs";
  tabs.innerHTML = `
    <button class="tab active" data-tab="orders">Мои заказы</button>
    <button class="tab" data-tab="new">Новый заказ</button>
  `;
  container.appendChild(tabs);
  
  const ordersDiv = document.createElement("div");
  ordersDiv.id = "tab-orders";
  ordersDiv.className = "tab-content";
  ordersDiv.innerHTML = `
    <div class="filters">
      <select id="statusFilter">
        <option value="">Все статусы</option>
      </select>
      <button id="refreshBtn" class="btn">Обновить</button>
    </div>
    <div id="ordersList" class="orders-list"></div>
  `;
  container.appendChild(ordersDiv);
  
  const newDiv = document.createElement("div");
  newDiv.id = "tab-new";
  newDiv.className = "tab-content";
  newDiv.hidden = true;
  newDiv.innerHTML = `
    <div class="card">
      <h2>Оформить заказ</h2>
      <form id="orderForm">
        <label>Телефон</label>
        <input id="phoneInput" type="text" value="+79990001122" required>
        <label>Адрес доставки</label>
        <input id="addressInput" type="text" placeholder="ул. Ленина, д. 1" required>
        <label>Товары</label>
        <div id="itemsEditor"></div>
        <button type="button" id="addItemBtn" class="btn btn-small">+ Добавить товар</button>
        <div class="form-actions">
          <button type="submit" class="btn btn-primary">Создать заказ</button>
        </div>
      </form>
      <div id="orderResult" class="result-box" hidden></div>
    </div>
  `;
  container.appendChild(newDiv);
  
  // Переключение вкладок
  tabs.querySelectorAll(".tab").forEach(tab => {
    tab.onclick = () => {
      tabs.querySelectorAll(".tab").forEach(t => t.classList.remove("active"));
      tab.classList.add("active");
      container.querySelectorAll(".tab-content").forEach(c => { c.hidden = true; });
      $(`#tab-${tab.dataset.tab}`).hidden = false;
    };
  });
  
  $("#refreshBtn").onclick = () => loadOrders();
  $("#statusFilter").onchange = () => loadOrders();
  $("#addItemBtn").onclick = addItemsRow;
  $("#orderForm").onsubmit = handleOrderSubmit;
  
  loadProducts();
  loadOrders();
}

/* ---------- Остальные роли ---------- */

function renderOrdersView(container, role) {
  container.innerHTML = `
    <div class="role-header">
      <h2>${ROLES.find(r => r.value === role).label}</h2>
      <p class="hint">Заказы, доступные для действия</p>
    </div>
    <div id="roleOrdersList" class="orders-list"></div>
  `;
  loadRoleOrders(role);
}

async function loadRoleOrders(role) {
  // Для buyer используется другой интерфейс
  if (role === "buyer") return;
  
  try {
    const data = await api("/orders?limit=50");
    renderRoleOrders(data.items, role);
  } catch (e) {
    showToast("Ошибка загрузки заказов: " + e.message, "error");
  }
}

function renderRoleOrders(items, role) {
  const list = $("#roleOrdersList");
  if (!list) return; // Защита если элемент не найден
  list.innerHTML = "";
  
  // Фильтруем заказы, где есть действия для этой роли
  const relevant = items.filter(item => {
    // Простая фильтрация по статусу для демонстрации
    if (role === "pharmacist") return item.status === "on_review";
    if (role === "warehouse") {
      // Склад видит: оплаченные заказы (для сборки) и собранные (для назначения курьера)
      return item.status === "paid";
    }
    if (role === "courier") return item.status === "in_delivery";
    return true;
  });
  
  if (!relevant.length) {
    list.innerHTML = '<p class="hint">Нет заказов для действия.</p>';
    return;
  }
  
  relevant.forEach(order => {
    const card = document.createElement("div");
    card.className = "order-card";
    card.innerHTML = `
      <div class="order-info">
        <div class="order-number">${esc(order.number)}</div>
        <div class="order-meta">
          ${esc(order.delivery_address)} · ${order.total_amount} ₽ ·
          ${new Date(order.created_at).toLocaleString("ru-RU")}
        </div>
      </div>
      <span class="status-badge status-${esc(order.status)}">
        ${esc(STATUS_LABELS[order.status] || order.status)}
      </span>`;
    card.onclick = () => openOrder(order.id);
    list.appendChild(card);
  });
}

/* ---------- товары ---------- */

async function loadProducts() {
  try {
    state.products = await api("/products");
  } catch {
    state.products = [];
  }
  renderItemEditor();
  renderStatusFilter();
}

function renderItemEditor() {
  const editor = $("#itemsEditor");
  if (!editor) return;
  editor.innerHTML = "";
  addItemsRow();
}

function addItemsRow() {
  const editor = $("#itemsEditor");
  if (!editor) return;
  
  const row = document.createElement("div");
  row.className = "items-editor-row";

  const select = document.createElement("select");
  state.products.forEach((p) => {
    const opt = document.createElement("option");
    opt.value = p.id;
    opt.textContent = `${p.name} — ${p.price} ₽${p.rx_required ? " (рецепт)" : ""}`;
    select.appendChild(opt);
  });

  const qty = document.createElement("input");
  qty.type = "number";
  qty.min = "1";
  qty.value = "1";

  const remove = document.createElement("button");
  remove.type = "button";
  remove.className = "btn btn-small btn-danger";
  remove.textContent = "×";
  remove.onclick = () => row.remove();

  row.append(select, qty, remove);
  editor.appendChild(row);
}

function renderStatusFilter() {
  const sel = $("#statusFilter");
  if (!sel) return;
  const current = sel.value;
  sel.innerHTML = '<option value="">Все статусы</option>';
  Object.entries(STATUS_LABELS).forEach(([value, label]) => {
    const opt = document.createElement("option");
    opt.value = value;
    opt.textContent = label;
    sel.appendChild(opt);
  });
  sel.value = current;
}

/* ---------- заказы ---------- */

async function loadOrders() {
  const statusEl = $("#statusFilter");
  const status = statusEl ? statusEl.value : "";
  const params = new URLSearchParams({ limit: "50" });
  if (status) params.set("status", status);
  
  try {
    const data = await api(`/orders?${params}`);
    renderOrders(data.items);
  } catch (e) {
    showToast("Не удалось загрузить заказы: " + e.message, "error");
  }
}

function renderOrders(items) {
  const list = $("#ordersList");
  if (!list) return;
  
  list.innerHTML = "";
  if (!items.length) {
    list.innerHTML = '<p class="hint">Заказов пока нет.</p>';
    return;
  }
  
  items.forEach((order) => {
    const card = document.createElement("div");
    card.className = "order-card";
    card.innerHTML = `
      <div class="order-info">
        <div class="order-number">${esc(order.number)}</div>
        <div class="order-meta">
          ${esc(order.delivery_address)} · ${order.total_amount} ₽ ·
          ${new Date(order.created_at).toLocaleString("ru-RU")}
        </div>
      </div>
      <span class="status-badge status-${esc(order.status)}">
        ${esc(STATUS_LABELS[order.status] || order.status)}
      </span>`;
    card.onclick = () => openOrder(order.id);
    list.appendChild(card);
  });
}

/* ---------- создание заказа ---------- */

async function handleOrderSubmit(e) {
  e.preventDefault();
  const rows = $$(".items-editor-row");
  const items = [];
  for (const row of rows) {
    const [select, qty] = row.querySelectorAll("select, input");
    items.push({ product_id: select.value, quantity: Number(qty.value) });
  }
  
  try {
    const order = await api("/orders", {
      method: "POST",
      body: JSON.stringify({
        customer_phone: $("#phoneInput").value,
        delivery_address: $("#addressInput").value,
        items,
        actor: state.actor,
      }),
    });
    
    $("#orderResult").hidden = false;
    $("#orderResult").textContent =
      `Заказ ${order.number} создан, статус: ${STATUS_LABELS[order.status]}`;
    showToast("Заказ создан", "success");
    loadOrders();
  } catch (err) {
    showToast("Ошибка: " + err.message, "error");
  }
}

/* ---------- модальное окно заказа ---------- */

async function openOrder(id) {
  try {
    const order = await api(`/orders/${id}`);
    const actions = await api(`/orders/${id}/actions`).catch(() => []);
    const history = await api(`/orders/${id}/history`).catch(() => []);
    renderOrderModal(order, actions, history);
  } catch (e) {
    showToast("Ошибка: " + e.message, "error");
  }
}

function renderOrderModal(order, actions, history) {
  const modal = $("#orderModal");
  const content = $("#modalContent");

  const rows = [
    ["Номер", order.number],
    ["Статус", STATUS_LABELS[order.status] || order.status],
    ["Телефон", order.customer_phone],
    ["Адрес", order.delivery_address],
    ["Сумма", order.total_amount + " ₽"],
    ["Рецепт требуется", order.requires_prescription ? "да" : "нет"],
    ["Рецепт проверен", order.prescription_verified === null ? "—" : (order.prescription_verified ? "да" : "нет")],
    ["Собран", order.packed ? "да" : "нет"],
    ["Курьер назначен", order.courier_assigned ? "да" : "нет"],
  ];

  let html = `<h3>Заказ ${esc(order.number)}</h3>`;
  rows.forEach(([k, v]) => {
    html += `<div class="detail-row"><span class="k">${esc(k)}</span><span>${esc(v)}</span></div>`;
  });

  html += `<div class="detail-row"><span class="k">Товары</span><span>`;
  order.items.forEach((it) => {
    html += `${esc(it.drug_name)} × ${it.quantity} = ${it.unit_price * it.quantity} ₽<br>`;
  });
  html += `</span></div>`;

  // рецепт
  if (order.requires_prescription) {
    html += `<div class="detail-row"><span class="k">Рецепт</span><span>`;
    if (order.prescription_path) {
      html += `загружен <br><img class="rx-preview" src="${API}/orders/${order.id}/prescription" alt="рецепт">`;
    } else {
      html += `не загружен`;
    }
    html += `</span></div>`;
    if (order.status === "on_review") {
      html += `<div class="upload-zone" id="rxZone">
        📎 Нажмите, чтобы загрузить изображение рецепта
        <input type="file" id="rxFile" accept="image/*" hidden>
      </div>`;
    }
  }

  // действия
  if (actions.length) {
    html += `<div class="actions-row">`;
    actions.forEach((a) => {
      const label = ACTION_LABELS[a.action] || a.action;
      const cls = a.action === "cancel" ? "btn btn-danger" : "btn btn-primary";
      html += `<button class="${cls}" data-action="${esc(a.action)}">${esc(label)}</button>`;
    });
    html += `</div>`;
  }

  // история заказа
  html += `<div class="order-history">
    <h4>📜 История заказа</h4>`;
  if (history.length) {
    html += `<div class="history-timeline">`;
    history.forEach((rec) => {
      const from = STATUS_LABELS[rec.from_status] || rec.from_status || "—";
      const to = STATUS_LABELS[rec.to_status] || rec.to_status;
      const action = ACTION_LABELS[rec.action] || rec.action;
      const time = new Date(rec.occurred_at).toLocaleString("ru-RU");
      html += `
        <div class="history-item">
          <div class="history-time">${esc(time)}</div>
          <div class="history-content">
            <div class="history-action">${esc(action)}</div>
            <div class="history-transition">${esc(from)} → ${esc(to)}</div>
            <div class="history-actor">Роль: ${esc(rec.actor_role)} · ${esc(rec.actor)}</div>
            ${rec.comment ? `<div class="history-comment">${esc(rec.comment)}</div>` : ""}
          </div>
        </div>`;
    });
    html += `</div>`;
  } else {
    html += `<p class="hint">История пуста.</p>`;
  }
  html += `</div>`;

  content.innerHTML = html;
  modal.hidden = false;

  // загрузка рецепта
  const zone = $("#rxZone");
  if (zone) {
    zone.onclick = () => $("#rxFile").click();
    $("#rxFile").onchange = async (e) => {
      const file = e.target.files[0];
      if (!file) return;
      const form = new FormData();
      form.append("file", file);
      try {
        const res = await fetch(`${API}/orders/${order.id}/prescription`, {
          method: "POST",
          headers: headers(),
          body: form,
        });
        if (!res.ok) {
          const body = await res.json().catch(() => null);
          throw new Error(body?.detail || `HTTP ${res.status}`);
        }
        showToast("Рецепт загружен", "success");
        openOrder(order.id);
        loadOrders();
      } catch (err) {
        showToast("Ошибка загрузки рецепта: " + err.message, "error");
      }
    };
  }

  // кнопки действий
  content.querySelectorAll("[data-action]").forEach((btn) => {
    btn.onclick = async () => {
      const action = btn.dataset.action;
      const body = action === "verify_prescription"
        ? { verified: true }
        : {};
      try {
        const res = await fetch(`${API}/orders/${order.id}/actions/${action}`, {
          method: "POST",
          headers: { ...headers(), "Content-Type": "application/json" },
          body: JSON.stringify(body),
        });
        const data = await res.json().catch(() => null);
        if (!res.ok) throw new Error(data?.detail || `HTTP ${res.status}`);
        showToast(`Действие «${ACTION_LABELS[action] || action}» выполнено`, "success");
        modal.hidden = true;
        loadOrders();
        loadRoleOrders(state.role);
      } catch (err) {
        showToast("Ошибка: " + err.message, "error");
      }
    };
  });
}

$("#modalClose").onclick = () => { $("#orderModal").hidden = true; };
$("#orderModal").onclick = (e) => {
  if (e.target === $("#orderModal")) $("#orderModal").hidden = true;
};

/* ---------- WebSocket ---------- */

function connectWs() {
  if (state.ws) { state.ws.close(); }
  const proto = location.protocol === "https:" ? "wss:" : "ws:";
  const ws = new WebSocket(`${proto}//${location.host}/ws`);
  state.ws = ws;

  ws.onopen = () => {
    console.log("WebSocket подключен");
  };
  
  ws.onclose = () => {
    console.log("WebSocket отключен, переподключение...");
    setTimeout(connectWs, 3000);
  };
  
  ws.onmessage = (e) => {
    const event = JSON.parse(e.data);
    showEventToast(event);
    
    if (event.event === "order_status_changed" || event.event === "order_created") {
      loadOrders();
      loadRoleOrders(state.role);
    }
  };
}

function showEventToast(event) {
  const p = event.payload || {};
  let message = "";
  
  switch (event.event) {
    case "order_created":
      message = `📦 Создан заказ ${p.number}`;
      break;
    case "order_status_changed":
      message = `🔄 Заказ ${p.number}: ${STATUS_LABELS[p.from_status] || p.from_status} → ${STATUS_LABELS[p.status] || p.status}`;
      break;
    default:
      return;
  }
  
  showToast(message, "info");
}

/* ---------- старт ---------- */

initRoleTabs();
renderRoleContent();
loadProducts();
connectWs();