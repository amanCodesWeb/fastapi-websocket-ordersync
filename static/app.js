/**
 * OrderSync — Real-Time Order Management
 *
 * Vanilla JavaScript frontend.
 *
 * - Renders the orders table from the REST API
 * - Opens a WebSocket to receive real-time updates
 * - Supports Create / Edit / Delete / Status-Change via modals
 * - Shows toast notifications on events
 */

(function () {
  "use strict";

  // ── DOM refs ─────────────────────────────────────────────────
  const tbody = document.getElementById("orders-tbody");
  const emptyMsg = document.getElementById("empty-msg");
  const wsStatus = document.getElementById("ws-status");
  const createForm = document.getElementById("create-order-form");
  const toastContainer = document.getElementById("toast-container");

  // Edit modal
  const editModal = document.getElementById("edit-modal");
  const editForm = document.getElementById("edit-form");
  const editId = document.getElementById("edit-id");
  const editCustomer = document.getElementById("edit-customer");
  const editProduct = document.getElementById("edit-product");
  const editStatus = document.getElementById("edit-status");

  // Delete modal
  const deleteModal = document.getElementById("delete-modal");
  const deleteConfirm = document.getElementById("delete-confirm");
  const deleteCancel = document.getElementById("delete-cancel");
  let pendingDeleteId = null;

  // ── State ────────────────────────────────────────────────────
  let orders = [];

  // ── HTTP helpers ─────────────────────────────────────────────
  async function api(url, options = {}) {
    const resp = await fetch(url, {
      headers: { "Content-Type": "application/json", ...options.headers },
      ...options,
    });
    if (options.method === "DELETE") {
      if (!resp.ok && resp.status !== 204) {
        const err = await resp.json().catch(() => ({}));
        throw new Error(err.detail || `HTTP ${resp.status}`);
      }
      return null;
    }
    if (!resp.ok) {
      const err = await resp.json().catch(() => ({}));
      throw new Error(err.detail || `HTTP ${resp.status}`);
    }
    if (resp.status === 204) return null;
    return resp.json();
  }

  // ── Toast notifications ──────────────────────────────────────
  function showToast(message, type = "info") {
    const el = document.createElement("div");
    el.className = `toast toast--${type}`;
    el.textContent = message;
    toastContainer.appendChild(el);
    setTimeout(() => {
      el.classList.add("toast--remove");
      setTimeout(() => el.remove(), 250);
    }, 3500);
  }

  // ── Render table ─────────────────────────────────────────────
  function renderOrders() {
    if (!orders.length) {
      tbody.innerHTML = "";
      emptyMsg.style.display = "block";
      return;
    }
    emptyMsg.style.display = "none";
    tbody.innerHTML = orders
      .map(
        (o) => `
      <tr data-id="${o.id}">
        <td>${o.id}</td>
        <td>${esc(o.customer_name)}</td>
        <td>${esc(o.product_name)}</td>
        <td><span class="status-badge-order status-badge-order--${o.status}">${o.status}</span></td>
        <td>${formatDate(o.updated_at)}</td>
        <td>
          <div class="actions">
            <select class="status-select" data-id="${o.id}" aria-label="Change status">
              <option value="pending" ${o.status === "pending" ? "selected" : ""}>Pending</option>
              <option value="shipped" ${o.status === "shipped" ? "selected" : ""}>Shipped</option>
              <option value="delivered" ${o.status === "delivered" ? "selected" : ""}>Delivered</option>
            </select>
            <button class="btn btn--small btn--secondary edit-btn" data-id="${o.id}">Edit</button>
            <button class="btn btn--small btn--danger delete-btn" data-id="${o.id}">Delete</button>
          </div>
        </td>
      </tr>`
      )
      .join("");
  }

  function esc(str) {
    const div = document.createElement("div");
    div.textContent = str;
    return div.innerHTML;
  }

  function formatDate(iso) {
    if (!iso) return "-";
    const d = new Date(iso);
    return d.toLocaleString();
  }

  // ── Load orders from API ─────────────────────────────────────
  async function loadOrders() {
    try {
      orders = await api("/api/orders");
      renderOrders();
    } catch (err) {
      showToast("Failed to load orders: " + err.message, "error");
    }
  }

  // ── WebSocket connection ─────────────────────────────────────
  function connectWebSocket() {
    const protocol = location.protocol === "https:" ? "wss:" : "ws:";
    const ws = new WebSocket(`${protocol}//${location.host}/ws/orders`);

    ws.onopen = () => {
      wsStatus.innerHTML = '<span class="status-badge status-badge--connected">Connected</span>';
    };

    ws.onclose = () => {
      wsStatus.innerHTML =
        '<span class="status-badge status-badge--disconnected">Disconnected</span>';
      showToast("WebSocket disconnected — auto-reconnecting...", "error");
      setTimeout(connectWebSocket, 3000);
    };

    ws.onerror = () => {
      ws.close();
    };

    ws.onmessage = (event) => {
      try {
        const msg = JSON.parse(event.data);
        handleWebSocketEvent(msg);
      } catch (e) {
        console.warn("Invalid WS message", event.data);
      }
    };
  }

  function handleWebSocketEvent(msg) {
    const { event, data } = msg;

    switch (event) {
      case "order_created":
        showToast(`Order #${data.id} created`, "success");
        // Prepend optimistically
        orders.unshift(data);
        renderOrders();
        break;

      case "order_updated":
      case "status_changed":
        showToast(
          `Order #${data.id} ${event === "status_changed" ? "status changed" : "updated"}`,
          "info"
        );
        const idx = orders.findIndex((o) => o.id === data.id);
        if (idx !== -1) orders[idx] = data;
        renderOrders();
        break;

      case "order_deleted":
        showToast(`Order #${data.id} deleted`, "info");
        orders = orders.filter((o) => o.id !== data.id);
        renderOrders();
        break;

      default:
        console.log("Unknown WS event:", event);
    }
  }

  // ── Create order ─────────────────────────────────────────────
  createForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = {
      customer_name: document.getElementById("customer_name").value.trim(),
      product_name: document.getElementById("product_name").value.trim(),
      status: document.getElementById("status").value,
    };
    if (!payload.customer_name || !payload.product_name) {
      showToast("Please fill in all fields", "error");
      return;
    }
    try {
      await api("/api/orders", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      createForm.reset();
      // Order will arrive via WebSocket, no need to reload manually
    } catch (err) {
      showToast("Create failed: " + err.message, "error");
    }
  });

  // ── Edit order (modal) ───────────────────────────────────────
  tbody.addEventListener("click", (e) => {
    const btn = e.target.closest(".edit-btn");
    if (!btn) return;
    const id = parseInt(btn.dataset.id, 10);
    const order = orders.find((o) => o.id === id);
    if (!order) return;
    editId.value = order.id;
    editCustomer.value = order.customer_name;
    editProduct.value = order.product_name;
    editStatus.value = order.status;
    editModal.style.display = "flex";
  });

  document.getElementById("modal-cancel").addEventListener("click", () => {
    editModal.style.display = "none";
  });

  editModal.addEventListener("click", (e) => {
    if (e.target === editModal) editModal.style.display = "none";
  });

  editForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const id = parseInt(editId.value, 10);
    const payload = {
      customer_name: editCustomer.value.trim(),
      product_name: editProduct.value.trim(),
      status: editStatus.value,
    };
    try {
      await api(`/api/orders/${id}`, {
        method: "PUT",
        body: JSON.stringify(payload),
      });
      editModal.style.display = "none";
      showToast(`Order #${id} updated`, "success");
      // Update arrives via WebSocket
    } catch (err) {
      showToast("Update failed: " + err.message, "error");
    }
  });

  // ── Delete order (modal) ─────────────────────────────────────
  tbody.addEventListener("click", (e) => {
    const btn = e.target.closest(".delete-btn");
    if (!btn) return;
    pendingDeleteId = parseInt(btn.dataset.id, 10);
    document.getElementById("delete-msg").textContent =
      `Are you sure you want to delete order #${pendingDeleteId}?`;
    deleteModal.style.display = "flex";
  });

  deleteConfirm.addEventListener("click", async () => {
    if (!pendingDeleteId) return;
    try {
      await api(`/api/orders/${pendingDeleteId}`, { method: "DELETE" });
      showToast(`Order #${pendingDeleteId} deleted`, "info");
      deleteModal.style.display = "none";
      pendingDeleteId = null;
      // Removed via WebSocket
    } catch (err) {
      showToast("Delete failed: " + err.message, "error");
    }
  });

  deleteCancel.addEventListener("click", () => {
    deleteModal.style.display = "none";
    pendingDeleteId = null;
  });

  deleteModal.addEventListener("click", (e) => {
    if (e.target === deleteModal) {
      deleteModal.style.display = "none";
      pendingDeleteId = null;
    }
  });

  // ── Status change via dropdown ───────────────────────────────
  tbody.addEventListener("change", async (e) => {
    const sel = e.target.closest(".status-select");
    if (!sel) return;
    const id = parseInt(sel.dataset.id, 10);
    const newStatus = sel.value;
    // Optimistic UI
    const order = orders.find((o) => o.id === id);
    if (order) order.status = newStatus;
    renderOrders();
    try {
      await api(`/api/orders/${id}/status`, {
        method: "PATCH",
        body: JSON.stringify({ status: newStatus }),
      });
      // Server will broadcast via WebSocket for confirmation
    } catch (err) {
      showToast("Status change failed: " + err.message, "error");
      loadOrders(); // Reload to correct state
    }
  });

  // ── Init ─────────────────────────────────────────────────────
  loadOrders();
  connectWebSocket();
})();
