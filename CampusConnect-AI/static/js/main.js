/* CampusConnect AI - Core UI Helpers (Theme, Sidebar, Loader, Modals) */

(function () {
  // Apply saved theme immediately to avoid flash
  const savedTheme = localStorage.getItem("cc_theme") || "light";
  document.documentElement.setAttribute("data-theme", savedTheme);

  document.addEventListener("DOMContentLoaded", function () {
    // Top loading bar polish
    const loader = document.getElementById("ccPageLoader");
    if (loader) {
      loader.style.width = "100%";
      setTimeout(() => {
        loader.style.opacity = "0";
      }, 280);
    }

    // Theme toggle buttons
    const syncThemeIcons = (theme) => {
      document.querySelectorAll("[data-theme-toggle] i").forEach((icon) => {
        icon.className = theme === "dark" ? "bi bi-sun-fill text-warning" : "bi bi-moon-stars-fill";
      });
    };
    syncThemeIcons(savedTheme);

    document.querySelectorAll("[data-theme-toggle]").forEach((btn) => {
      btn.addEventListener("click", function () {
        const current = document.documentElement.getAttribute("data-theme") || "light";
        const next = current === "dark" ? "light" : "dark";
        document.documentElement.setAttribute("data-theme", next);
        localStorage.setItem("cc_theme", next);
        syncThemeIcons(next);
        window.dispatchEvent(new CustomEvent("cc-theme-changed", { detail: next }));
      });
    });

    // Responsive sidebar drawer
    const sidebar = document.getElementById("ccSidebar");
    const backdrop = document.getElementById("ccSidebarBackdrop");
    const openBtn = document.getElementById("ccSidebarToggle");
    const closeBtn = document.getElementById("ccSidebarClose");

    const toggleSidebar = (force) => {
      if (!sidebar) return;
      const shouldOpen = typeof force === "boolean" ? force : !sidebar.classList.contains("open");
      sidebar.classList.toggle("open", shouldOpen);
      if (backdrop) backdrop.classList.toggle("show", shouldOpen);
    };
    if (openBtn) openBtn.addEventListener("click", () => toggleSidebar());
    if (closeBtn) closeBtn.addEventListener("click", () => toggleSidebar(false));
    if (backdrop) backdrop.addEventListener("click", () => toggleSidebar(false));

    // Auto-dismiss flash alerts after 5.5s
    document.querySelectorAll(".alert.auto-dismiss").forEach((el) => {
      setTimeout(() => {
        if (window.bootstrap && bootstrap.Alert) {
          bootstrap.Alert.getOrCreateInstance(el).close();
        }
      }, 5500);
    });

    // Subtle navigation progress indicator on internal links
    document.querySelectorAll("a[href^='/']").forEach((a) => {
      a.addEventListener("click", () => {
        if (a.target === "_blank" || a.getAttribute("href").startsWith("#")) return;
        if (loader) {
          loader.style.opacity = "1";
          loader.style.width = "65%";
        }
      });
    });
  });

  // Expose CSRF helper for fetch()
  window.ccCsrfToken = function () {
    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute("content") : "";
  };

  // Safe minimal markdown renderer (escapes HTML first to prevent XSS!)
  window.ccFormatMessage = function (text) {
    if (!text) return "";
    const escaped = String(text)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
    return escaped
      .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
      .replace(/\*(.+?)\*/g, "<em>$1</em>")
      .replace(/`([^`]+)`/g, "<code>$1</code>")
      .replace(/\n/g, "<br>");
  };
})();
