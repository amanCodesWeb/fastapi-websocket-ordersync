/**
 * OrderSync — Notifications / Activity Log
 *
 * Loads the notification history from the API and renders it in a table.
 * Auto-refreshes via WebSocket events when new activity arrives.
 */

(function () {
  "use strict";

  const tbody = document.getElementById("notifications-tbody");
  const emptyMsg = document.getElementById("empty-msg");

  // ── Fetch & render ──────────────────────────────────────────
  async function loadNotifications() {
    try {
      const resp = await fetch("/api/notifications?limit=100");
      const data = await resp.json();
      renderNotifications(data);
    } catch (err) {
      console.error("Failed to load notifications:", err);
    }
  }

  function renderNotifications(notifications) {
    if (!notifications.length) {
      tbody.innerHTML = "";
      emptyMsg.style.display = "block";
      return;
    }
    emptyMsg.style.display = "none";
    tbody.innerHTML = notifications
      .map(
        (n) => `
      <tr>
        <td>${n.id}</td>
        <td><span class="event-badge event-badge--${n.event_type}">${formatEvent(n.event_type)}</span></td>
        <td>${n.order_id ? `<a href="/" class="order-link">#${n.order_id}</a>` : "-"}</td>
        <td>${esc(n.message)}</td>
        <td class="time-cell">${formatDate(n.created_at)}</td>
      </tr>`
      )
      .join("");
  }

  function formatEvent(type) {
    const labels = {
      order_created: "Created",
      order_updated: "Updated",
      status_changed: "Status Change",
      order_deleted: "Deleted",
    };
    return labels[type] || type;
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

  // ── WebSocket — auto-refresh on new events ──────────────────
  function connectWebSocket() {
    const protocol = location.protocol === "https:" ? "wss:" : "ws:";
    const ws = new WebSocket(`${protocol}//${location.host}/ws/orders`);

    ws.onopen = () => {
      document.getElementById("ws-status").innerHTML =
        '<span class="status-badge status-badge--connected">Connected</span>';
    };

    ws.onclose = () => {
      document.getElementById("ws-status").innerHTML =
        '<span class="status-badge status-badge--disconnected">Disconnected</span>';
      setTimeout(connectWebSocket, 3000);
    };

    ws.onmessage = (event) => {
      // Any order event → refresh the activity log
      loadNotifications();
    };
  }

  // ── Init ────────────────────────────────────────────────────
  loadNotifications();
  connectWebSocket();
})();
