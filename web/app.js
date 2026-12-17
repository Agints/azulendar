(() => {
  const state = {
    shifts: [],
    trades: [],
    activeView: "roster",
  };

  const els = {
    navBtns: document.querySelectorAll(".nav-btn"),
    viewTitle: document.getElementById("view-title"),
    viewRoster: document.getElementById("view-roster"),
    viewTrades: document.getElementById("view-trades"),
    rosterTbody: document.getElementById("roster-tbody"),
    tradesTbody: document.getElementById("trades-tbody"),
    pendingCount: document.getElementById("pending-trade-count"),
    metricTotal: document.getElementById("metric-total"),
    metricOnDuty: document.getElementById("metric-on-duty"),
    metricCovered: document.getElementById("metric-covered"),
    metricPending: document.getElementById("metric-pending"),
    healthPill: document.getElementById("health-pill"),
    filterWatch: document.getElementById("filter-watch"),
    filterDivision: document.getElementById("filter-division"),
    filterStatus: document.getElementById("filter-status"),
    filterSearch: document.getElementById("filter-search"),
    filterTradeStatus: document.getElementById("filter-trade-status"),
    backdrop: document.getElementById("drawer-backdrop"),
    shiftDrawer: document.getElementById("shift-drawer"),
    shiftDrawerTitle: document.getElementById("shift-drawer-title"),
    shiftForm: document.getElementById("shift-form"),
    tradeDrawer: document.getElementById("trade-drawer"),
    tradeForm: document.getElementById("trade-form"),
    tradeShiftSelect: document.getElementById("trade-shift-id"),
    tradeRequesting: document.getElementById("trade-requesting"),
    toast: document.getElementById("toast"),
  };

  function escapeHtml(text) {
    const div = document.createElement("div");
    div.textContent = text == null ? "" : String(text);
    return div.innerHTML;
  }

  function showToast(message) {
    els.toast.textContent = message;
    els.toast.hidden = false;
    clearTimeout(showToast._timer);
    showToast._timer = setTimeout(() => {
      els.toast.hidden = true;
    }, 3000);
  }

  function statusClass(status) {
    return "badge-" + String(status || "").toLowerCase().replace(/\s+/g, "-");
  }

  async function api(url, options = {}) {
    const res = await fetch(url, {
      headers: { "Content-Type": "application/json" },
      ...options,
    });
    if (!res.ok) {
      let detail = `HTTP ${res.status}`;
      try {
        const body = await res.json();
        if (body && body.detail) detail = body.detail;
      } catch (_) {}
      throw new Error(detail);
    }
    return res.json();
  }

  async function checkHealth() {
    try {
      const data = await api("/health");
      els.healthPill.textContent = data.status === "ok" ? "API Connected" : "Degraded";
    } catch (_) {
      els.healthPill.textContent = "API Offline";
    }
  }

  function buildShiftQuery() {
    const params = new URLSearchParams();
    if (els.filterWatch.value) params.set("watch", els.filterWatch.value);
    if (els.filterDivision.value) params.set("division", els.filterDivision.value);
    if (els.filterStatus.value) params.set("status", els.filterStatus.value);
    if (els.filterSearch.value.trim()) params.set("q", els.filterSearch.value.trim());
    const qs = params.toString();
    return qs ? `?${qs}` : "";
  }

  async function loadShifts() {
    const data = await api(`/api/shifts${buildShiftQuery()}`);
    state.shifts = data.shifts || [];
    renderShifts();
    updateMetrics();
  }

  async function loadTrades() {
    const st = els.filterTradeStatus.value;
    const qs = st ? `?status=${encodeURIComponent(st)}` : "";
    const data = await api(`/api/trades${qs}`);
    state.trades = data.trades || [];
    renderTrades();
    updateMetrics();
  }

  function updateMetrics() {
    const total = state.shifts.length;
    const onDuty = state.shifts.filter((s) => s.status === "On Duty").length;
    const covered = state.shifts.filter((s) => s.status === "Covered").length;
    const pending = state.trades.filter((t) => t.status === "Pending").length;
    els.metricTotal.textContent = String(total);
    els.metricOnDuty.textContent = String(onDuty);
    els.metricCovered.textContent = String(covered);
    els.metricPending.textContent = String(pending);
    els.pendingCount.textContent = String(pending);
  }

  function renderShifts() {
    if (!state.shifts.length) {
      els.rosterTbody.innerHTML = '<tr><td colspan="8" class="empty-cell">No shifts match the current filter.</td></tr>';
      return;
    }
    els.rosterTbody.innerHTML = state.shifts
      .map(
        (s) => `
      <tr>
        <td>
          <span class="officer-cell">${escapeHtml(s.officer_name)}</span>
          <span class="officer-rank">${escapeHtml(s.rank)}</span>
        </td>
        <td>${escapeHtml(s.badge_number)}</td>
        <td>${escapeHtml(s.division)}</td>
        <td>${escapeHtml(s.watch)}</td>
        <td>${escapeHtml(s.start_time)}-${escapeHtml(s.end_time)}</td>
        <td>${escapeHtml(s.beat || "-")}</td>
        <td><span class="badge ${statusClass(s.status)}">${escapeHtml(s.status)}</span></td>
        <td class="col-actions">
          <div class="action-group">
            <button class="btn btn-secondary btn-xs" data-edit-shift="${s.id}" type="button">Edit</button>
            <button class="btn btn-secondary btn-xs" data-trade-shift="${s.id}" type="button">Trade</button>
          </div>
        </td>
      </tr>`
      )
      .join("");
  }

  function renderTrades() {
    if (!state.trades.length) {
      els.tradesTbody.innerHTML = '<tr><td colspan="7" class="empty-cell">No shift-trade requests found.</td></tr>';
      return;
    }
    els.tradesTbody.innerHTML = state.trades
      .map(
        (t) => `
      <tr>
        <td>#${t.id}</td>
        <td>
          <strong>${escapeHtml(t.watch)}</strong>
          <span class="officer-rank">${escapeHtml(t.division)} (${escapeHtml(t.shift_date)})</span>
        </td>
        <td>${escapeHtml(t.requesting_officer)}</td>
        <td>${escapeHtml(t.covering_officer)}</td>
        <td>${escapeHtml(t.reason || "-")}</td>
        <td><span class="badge ${statusClass(t.status)}">${escapeHtml(t.status)}</span></td>
        <td class="col-actions">
          <div class="action-group">
            <button class="btn btn-approve btn-xs" data-review-trade="${t.id}" data-decision="Approved" type="button">Approve</button>
            <button class="btn btn-deny btn-xs" data-review-trade="${t.id}" data-decision="Denied" type="button">Deny</button>
          </div>
        </td>
      </tr>`
      )
      .join("");
  }

  function closeDrawers() {
    els.backdrop.hidden = true;
    els.shiftDrawer.hidden = true;
    els.tradeDrawer.hidden = true;
    els.shiftDrawer.setAttribute("aria-hidden", "true");
    els.tradeDrawer.setAttribute("aria-hidden", "true");
  }

  function openShiftDrawer(shift = null) {
    closeDrawers();
    els.shiftDrawerTitle.textContent = shift ? `Edit Shift #${shift.id}` : "Assign Shift";
    document.getElementById("shift-id").value = shift ? shift.id : "";
    document.getElementById("shift-officer").value = shift ? shift.officer_name : "";
    document.getElementById("shift-badge").value = shift ? shift.badge_number : "";
    document.getElementById("shift-rank").value = shift ? shift.rank : "Officer";
    document.getElementById("shift-division").value = shift ? shift.division : "Central Division";
    document.getElementById("shift-watch").value = shift ? shift.watch : "1st Watch";
    document.getElementById("shift-date").value = shift ? shift.shift_date : "2026-05-04";
    document.getElementById("shift-start").value = shift ? shift.start_time : "06:00";
    document.getElementById("shift-end").value = shift ? shift.end_time : "14:00";
    document.getElementById("shift-beat").value = shift ? shift.beat : "";
    document.getElementById("shift-status").value = shift ? shift.status : "Scheduled";
    document.getElementById("shift-notes").value = shift ? shift.notes : "";

    els.backdrop.hidden = false;
    els.shiftDrawer.hidden = false;
    els.shiftDrawer.setAttribute("aria-hidden", "false");
  }

  function openTradeDrawer(preselectedShiftId = null) {
    closeDrawers();
    els.tradeShiftSelect.innerHTML = state.shifts
      .map(
        (s) =>
          `<option value="${s.id}">#${s.id} - ${escapeHtml(s.officer_name)} (${escapeHtml(s.watch)}, ${escapeHtml(s.division)})</option>`
      )
      .join("");

    if (preselectedShiftId) {
      els.tradeShiftSelect.value = String(preselectedShiftId);
    }
    const selected = state.shifts.find((s) => String(s.id) === els.tradeShiftSelect.value);
    els.tradeRequesting.value = selected ? selected.officer_name : "";
    document.getElementById("trade-covering").value = "";
    document.getElementById("trade-reason").value = "";

    els.backdrop.hidden = false;
    els.tradeDrawer.hidden = false;
    els.tradeDrawer.setAttribute("aria-hidden", "false");
  }

  function switchView(view) {
    state.activeView = view;
    els.navBtns.forEach((b) => b.classList.toggle("active", b.dataset.view === view));
    els.viewRoster.classList.toggle("active", view === "roster");
    els.viewTrades.classList.toggle("active", view === "trades");
    els.viewTitle.textContent = view === "roster" ? "Watch & Shift Roster" : "Peer Shift-Trade Requests";
  }

  // Event wiring
  els.navBtns.forEach((btn) => {
    btn.addEventListener("click", () => switchView(btn.dataset.view));
  });

  [els.filterWatch, els.filterDivision, els.filterStatus].forEach((el) =>
    el.addEventListener("change", () => loadShifts().catch((e) => showToast(e.message)))
  );
  els.filterSearch.addEventListener("input", () => loadShifts().catch((e) => showToast(e.message)));
  els.filterTradeStatus.addEventListener("change", () => loadTrades().catch((e) => showToast(e.message)));

  document.getElementById("btn-open-shift").addEventListener("click", () => openShiftDrawer(null));
  document.getElementById("btn-open-trade").addEventListener("click", () => openTradeDrawer(null));
  document.getElementById("btn-export-csv").addEventListener("click", () => {
    window.location.href = `/api/export/roster.csv${buildShiftQuery()}`;
  });

  document.querySelectorAll("[data-close-drawer]").forEach((btn) =>
    btn.addEventListener("click", closeDrawers)
  );
  els.backdrop.addEventListener("click", closeDrawers);

  els.tradeShiftSelect.addEventListener("change", () => {
    const selected = state.shifts.find((s) => String(s.id) === els.tradeShiftSelect.value);
    if (selected) els.tradeRequesting.value = selected.officer_name;
  });

  els.rosterTbody.addEventListener("click", (e) => {
    const editBtn = e.target.closest("[data-edit-shift]");
    if (editBtn) {
      const shift = state.shifts.find((s) => s.id === Number(editBtn.dataset.editShift));
      if (shift) openShiftDrawer(shift);
      return;
    }
    const tradeBtn = e.target.closest("[data-trade-shift]");
    if (tradeBtn) {
      openTradeDrawer(Number(tradeBtn.dataset.tradeShift));
    }
  });

  els.tradesTbody.addEventListener("click", async (e) => {
    const btn = e.target.closest("[data-review-trade]");
    if (!btn) return;
    const tradeId = Number(btn.dataset.reviewTrade);
    const decision = btn.dataset.decision;
    try {
      await api(`/api/trades/${tradeId}`, {
        method: "PATCH",
        body: JSON.stringify({ status: decision, reviewed_by: "Watch Commander" }),
      });
      showToast(`Trade #${tradeId} marked ${decision}.`);
      await Promise.all([loadShifts(), loadTrades()]);
    } catch (err) {
      showToast(err.message);
    }
  });

  els.shiftForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const id = document.getElementById("shift-id").value;
    const payload = {
      officer_name: document.getElementById("shift-officer").value.trim(),
      badge_number: document.getElementById("shift-badge").value.trim(),
      rank: document.getElementById("shift-rank").value.trim(),
      division: document.getElementById("shift-division").value,
      watch: document.getElementById("shift-watch").value,
      shift_date: document.getElementById("shift-date").value,
      start_time: document.getElementById("shift-start").value,
      end_time: document.getElementById("shift-end").value,
      beat: document.getElementById("shift-beat").value.trim(),
      status: document.getElementById("shift-status").value,
      notes: document.getElementById("shift-notes").value.trim(),
    };
    try {
      if (id) {
        await api(`/api/shifts/${id}`, { method: "PATCH", body: JSON.stringify(payload) });
        showToast(`Shift #${id} updated.`);
      } else {
        await api("/api/shifts", { method: "POST", body: JSON.stringify(payload) });
        showToast("Shift assigned.");
      }
      closeDrawers();
      await loadShifts();
    } catch (err) {
      showToast(err.message);
    }
  });

  els.tradeForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = {
      shift_id: Number(els.tradeShiftSelect.value),
      requesting_officer: els.tradeRequesting.value.trim(),
      covering_officer: document.getElementById("trade-covering").value.trim(),
      reason: document.getElementById("trade-reason").value.trim(),
    };
    try {
      await api("/api/trades", { method: "POST", body: JSON.stringify(payload) });
      showToast("Peer shift-trade request submitted.");
      closeDrawers();
      switchView("trades");
      await loadTrades();
    } catch (err) {
      showToast(err.message);
    }
  });

  // Initial load
  Promise.all([checkHealth(), loadShifts(), loadTrades()]).catch((err) => showToast(err.message));
})();
