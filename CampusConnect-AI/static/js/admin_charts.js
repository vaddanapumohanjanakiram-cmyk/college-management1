/* CampusConnect AI - Admin Dashboard Analytics Charts (Chart.js) */

(function () {
  let charts = [];

  function themeColors() {
    const dark = document.documentElement.getAttribute("data-theme") === "dark";
    return {
      text: dark ? "#dbe4ff" : "#334155",
      grid: dark ? "rgba(148,163,184,0.16)" : "rgba(15,29,64,0.08)",
    };
  }

  async function renderAdminCharts() {
    const usageCanvas = document.getElementById("chartDailyUsage");
    if (!usageCanvas || typeof Chart === "undefined") return;

    const res = await fetch("/api/admin/analytics");
    if (!res.ok) return;
    const data = await res.json();

    charts.forEach((c) => c.destroy());
    charts = [];
    const tc = themeColors();

    // 1. Chatbot Usage (Last 7 Days)
    charts.push(
      new Chart(usageCanvas, {
        type: "line",
        data: {
          labels: data.daily_usage.labels,
          datasets: [
            {
              label: "Chatbot Inquiries",
              data: data.daily_usage.data,
              borderColor: "#7c3aed",
              backgroundColor: "rgba(124, 58, 237, 0.16)",
              fill: true,
              tension: 0.38,
              pointRadius: 4,
              pointBackgroundColor: "#0f1d40",
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { labels: { color: tc.text } } },
          scales: {
            x: { ticks: { color: tc.text }, grid: { color: tc.grid } },
            y: { beginAtZero: true, ticks: { stepSize: 1, color: tc.text }, grid: { color: tc.grid } },
          },
        },
      })
    );

    // 2. Popular Question Categories
    const catCanvas = document.getElementById("chartCategories");
    if (catCanvas) {
      charts.push(
        new Chart(catCanvas, {
          type: "bar",
          data: {
            labels: data.categories.labels,
            datasets: [
              {
                label: "Questions",
                data: data.categories.data,
                backgroundColor: ["#0f1d40", "#4c1d95", "#6d28d9", "#7c3aed", "#8b5cf6", "#3b82f6", "#a78bfa"],
                borderRadius: 8,
              },
            ],
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { display: false } },
            scales: {
              x: { ticks: { color: tc.text }, grid: { display: false } },
              y: { beginAtZero: true, ticks: { stepSize: 1, color: tc.text }, grid: { color: tc.grid } },
            },
          },
        })
      );
    }

    // 3. Certificate Request Status
    const certCanvas = document.getElementById("chartCertificates");
    if (certCanvas) {
      charts.push(
        new Chart(certCanvas, {
          type: "doughnut",
          data: {
            labels: data.certificates.labels,
            datasets: [
              {
                data: data.certificates.data,
                backgroundColor: ["#f59e0b", "#3b82f6", "#10b981", "#ef4444"],
                borderWidth: 0,
              },
            ],
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { position: "bottom", labels: { color: tc.text } } },
          },
        })
      );
    }

    // 4. Student Registrations by Department
    const deptCanvas = document.getElementById("chartDepartments");
    if (deptCanvas) {
      charts.push(
        new Chart(deptCanvas, {
          type: "pie",
          data: {
            labels: data.departments.labels,
            datasets: [
              {
                data: data.departments.data,
                backgroundColor: ["#0f1d40", "#7c3aed", "#3b82f6", "#8b5cf6", "#14b8a6"],
                borderWidth: 0,
              },
            ],
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { position: "bottom", labels: { color: tc.text } } },
          },
        })
      );
    }
  }

  document.addEventListener("DOMContentLoaded", renderAdminCharts);
  window.addEventListener("cc-theme-changed", renderAdminCharts);
})();
