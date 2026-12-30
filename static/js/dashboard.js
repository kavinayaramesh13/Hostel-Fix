/* HostelFix Dashboard & Interactive UI Scripts */

document.addEventListener("DOMContentLoaded", () => {
  initSidebarToggle();
  initDeleteConfirmationModal();
  initDashboardCharts();
  autoDismissAlerts();
});

function initSidebarToggle() {
  const sidebar = document.getElementById("hfSidebar");
  const backdrop = document.getElementById("hfSidebarBackdrop");
  const toggleBtn = document.getElementById("hfSidebarToggle");

  if (!sidebar || !backdrop || !toggleBtn) return;

  const closeSidebar = () => {
    sidebar.classList.remove("open");
    backdrop.classList.remove("show");
  };

  toggleBtn.addEventListener("click", () => {
    sidebar.classList.toggle("open");
    backdrop.classList.toggle("show");
  });

  backdrop.addEventListener("click", closeSidebar);
}

function initDeleteConfirmationModal() {
  const deleteModalEl = document.getElementById("deleteComplaintModal");
  if (!deleteModalEl) return;

  deleteModalEl.addEventListener("show.bs.modal", (event) => {
    const button = event.relatedTarget;
    if (!button) return;

    const actionUrl = button.getAttribute("data-delete-url");
    const complaintCode = button.getAttribute("data-complaint-code") || "this complaint";
    const roomNumber = button.getAttribute("data-complaint-room") || "";

    const form = deleteModalEl.querySelector("#deleteComplaintForm");
    const label = deleteModalEl.querySelector("#deleteComplaintCodeLabel");

    if (form && actionUrl) {
      form.setAttribute("action", actionUrl);
    }
    if (label) {
      label.textContent = roomNumber ? `${complaintCode} (Room ${roomNumber})` : complaintCode;
    }
  });
}

function autoDismissAlerts() {
  const alerts = document.querySelectorAll(".hf-flash-alert");
  alerts.forEach((alertEl) => {
    setTimeout(() => {
      if (window.bootstrap && bootstrap.Alert) {
        const bsAlert = bootstrap.Alert.getOrCreateInstance(alertEl);
        bsAlert.close();
      }
    }, 6500);
  });
}

async function initDashboardCharts() {
  const statusCanvas = document.getElementById("statusDistributionChart");
  const priorityCanvas = document.getElementById("priorityDistributionChart");
  const statsEndpoint = document.body.getAttribute("data-stats-url");

  if ((!statusCanvas && !priorityCanvas) || !statsEndpoint || typeof Chart === "undefined") {
    return;
  }

  try {
    const response = await fetch(statsEndpoint, {
      headers: { Accept: "application/json" },
      credentials: "same-origin",
    });

    if (!response.ok) return;
    const stats = await response.json();

    updateStatCards(stats);
    renderStatusChart(statusCanvas, stats.status_distribution);
    renderPriorityChart(priorityCanvas, stats.priority_distribution);
  } catch (err) {
    console.error("Failed to load live dashboard statistics:", err);
  }
}

function updateStatCards(stats) {
  const mappings = {
    statTotalComplaints: stats.total,
    statPendingComplaints: stats.pending,
    statResolvedComplaints: stats.resolved,
    statHighPriorityComplaints: stats.high_priority,
  };

  Object.entries(mappings).forEach(([id, value]) => {
    const el = document.getElementById(id);
    if (el && typeof value === "number") {
      el.textContent = value;
    }
  });
}

function renderStatusChart(canvas, distribution) {
  if (!canvas || !distribution) return;

  const dataValues = [
    distribution.PENDING || 0,
    distribution.ASSIGNED || 0,
    distribution.IN_PROGRESS || 0,
    distribution.RESOLVED || 0,
  ];
  const total = dataValues.reduce((sum, n) => sum + n, 0);

  const emptyEl = document.getElementById("statusChartEmpty");
  if (total === 0) {
    canvas.classList.add("d-none");
    if (emptyEl) emptyEl.classList.remove("d-none");
    return;
  }

  canvas.classList.remove("d-none");
  if (emptyEl) emptyEl.classList.add("d-none");

  new Chart(canvas, {
    type: "doughnut",
    data: {
      labels: ["Pending", "Assigned", "In Progress", "Resolved"],
      datasets: [
        {
          data: dataValues,
          backgroundColor: ["#F59E0B", "#3B82F6", "#8B5CF6", "#10B981"],
          borderColor: "#FFFFFF",
          borderWidth: 3,
          hoverOffset: 6,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      cutout: "66%",
      plugins: {
        legend: {
          position: "bottom",
          labels: {
            usePointStyle: true,
            pointStyle: "circle",
            padding: 16,
            font: { family: "Inter, sans-serif", size: 12 },
            color: "#334155",
          },
        },
        tooltip: {
          backgroundColor: "#0F1B33",
          padding: 10,
          cornerRadius: 8,
          callbacks: {
            label(context) {
              const value = context.parsed || 0;
              const pct = total > 0 ? Math.round((value / total) * 100) : 0;
              return ` ${context.label}: ${value} (${pct}%)`;
            },
          },
        },
      },
    },
  });
}

function renderPriorityChart(canvas, distribution) {
  if (!canvas || !distribution) return;

  const dataValues = [
    distribution.LOW || 0,
    distribution.MEDIUM || 0,
    distribution.HIGH || 0,
  ];
  const total = dataValues.reduce((sum, n) => sum + n, 0);

  const emptyEl = document.getElementById("priorityChartEmpty");
  if (total === 0) {
    canvas.classList.add("d-none");
    if (emptyEl) emptyEl.classList.remove("d-none");
    return;
  }

  canvas.classList.remove("d-none");
  if (emptyEl) emptyEl.classList.add("d-none");

  new Chart(canvas, {
    type: "bar",
    data: {
      labels: ["Low", "Medium", "High"],
      datasets: [
        {
          label: "Complaints",
          data: dataValues,
          backgroundColor: ["#10B981", "#F97316", "#EF4444"],
          borderRadius: 8,
          maxBarThickness: 56,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false },
        tooltip: {
          backgroundColor: "#0F1B33",
          padding: 10,
          cornerRadius: 8,
        },
      },
      scales: {
        x: {
          grid: { display: false },
          ticks: {
            font: { family: "Inter, sans-serif", size: 12, weight: "500" },
            color: "#334155",
          },
        },
        y: {
          beginAtZero: true,
          ticks: {
            precision: 0,
            stepSize: 1,
            color: "#64748B",
            font: { family: "Inter, sans-serif", size: 12 },
          },
          grid: { color: "#F1F5F9" },
        },
      },
    },
  });
}
