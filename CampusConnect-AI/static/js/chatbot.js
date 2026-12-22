/* CampusConnect AI - Interactive Chatbot Engine (Widget + Full Page) */

(function () {
  function initChatbotInstance(opts) {
    const messagesEl = document.getElementById(opts.messagesId);
    const inputEl = document.getElementById(opts.inputId);
    const sendBtn = document.getElementById(opts.sendBtnId);
    const chipsEl = document.getElementById(opts.chipsId);
    const langSelect = document.getElementById(opts.langSelectId);
    const clearBtn = document.getElementById(opts.clearBtnId);

    if (!messagesEl || !inputEl || !sendBtn) return null;

    const scrollToBottom = () => {
      messagesEl.scrollTop = messagesEl.scrollHeight;
    };

    const appendUserBubble = (text, timeText) => {
      const div = document.createElement("div");
      div.className = "chat-bubble user";
      div.innerHTML = `${window.ccFormatMessage(text)}<div class="text-end opacity-75 mt-1" style="font-size:0.68rem;">${timeText || nowTime()}</div>`;
      messagesEl.appendChild(div);
      scrollToBottom();
    };

    const appendTyping = () => {
      const div = document.createElement("div");
      div.className = "chat-bubble bot typing-indicator";
      div.innerHTML = `<div class="typing-dots"><span></span><span></span><span></span></div>`;
      messagesEl.appendChild(div);
      scrollToBottom();
      return div;
    };

    const appendBotBubble = (data) => {
      const div = document.createElement("div");
      div.className = "chat-bubble bot";

      let actionsHtml = "";
      if (data.actions && data.actions.length) {
        actionsHtml =
          `<div class="d-flex flex-wrap gap-2 mt-2">` +
          data.actions
            .map(
              (a) =>
                `<a href="${escapeAttr(a.url)}" class="btn btn-sm btn-cc-outline py-1 px-2" style="font-size:0.76rem;"><i class="bi bi-box-arrow-up-right me-1"></i>${escapeHtml(a.label)}</a>`
            )
            .join("") +
          `</div>`;
      }

      let metaHtml = `<div class="chat-meta">`;
      if (data.category) {
        metaHtml += `<span class="badge bg-purple-subtle">${escapeHtml(data.category)}</span>`;
      }
      if (data.language) {
        metaHtml += `<span class="badge border text-secondary">${data.language === "te" ? "తెలుగు" : "EN"}</span>`;
      }
      if (data.timestamp) {
        metaHtml += `<span>${escapeHtml(data.timestamp)}</span>`;
      }
      if (data.chat_id) {
        metaHtml += `
          <span class="ms-auto d-inline-flex gap-1">
            <button type="button" class="btn btn-sm p-0 px-1 border-0 text-success" title="Helpful" data-fb-id="${data.chat_id}" data-fb-val="1"><i class="bi bi-hand-thumbs-up"></i></button>
            <button type="button" class="btn btn-sm p-0 px-1 border-0 text-danger" title="Not helpful" data-fb-id="${data.chat_id}" data-fb-val="0"><i class="bi bi-hand-thumbs-down"></i></button>
          </span>`;
      }
      metaHtml += `</div>`;

      div.innerHTML = `${window.ccFormatMessage(data.reply)}${actionsHtml}${metaHtml}`;
      messagesEl.appendChild(div);

      // Attach feedback listeners
      div.querySelectorAll("[data-fb-id]").forEach((btn) => {
        btn.addEventListener("click", async function () {
          const chatId = this.dataset.fbId;
          const helpful = this.dataset.fbVal === "1";
          try {
            await fetch("/api/chat/feedback", {
              method: "POST",
              headers: {
                "Content-Type": "application/json",
                "X-CSRF-Token": window.ccCsrfToken(),
              },
              body: JSON.stringify({ chat_id: chatId, helpful }),
            });
            this.parentElement.innerHTML = `<span class="text-success small"><i class="bi bi-check2-circle"></i> Thanks!</span>`;
          } catch (_e) {}
        });
      });

      scrollToBottom();
    };

    const renderChips = (suggestions) => {
      if (!chipsEl || !suggestions || !suggestions.length) return;
      chipsEl.innerHTML = "";
      suggestions.slice(0, 5).forEach((q) => {
        const b = document.createElement("button");
        b.type = "button";
        b.className = "chat-chip";
        b.textContent = q;
        b.addEventListener("click", () => sendMessage(q));
        chipsEl.appendChild(b);
      });
    };

    const sendMessage = async (textOverride) => {
      const text = (textOverride !== undefined ? textOverride : inputEl.value).trim();
      if (!text) return;
      if (textOverride === undefined) inputEl.value = "";

      appendUserBubble(text);
      const typing = appendTyping();
      sendBtn.disabled = true;

      try {
        const res = await fetch("/api/chat", {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-CSRF-Token": window.ccCsrfToken(),
          },
          body: JSON.stringify({
            message: text,
            language: langSelect ? langSelect.value : "auto",
          }),
        });
        const data = await res.json();
        await new Promise((r) => setTimeout(r, 380)); // Smooth natural typing pause
        typing.remove();
        if (!res.ok || data.error) {
          appendBotBubble({
            reply: data.error || "Sorry, I couldn't reach the server right now.",
            category: "System",
            timestamp: nowTime(),
          });
        } else {
          appendBotBubble(data);
          if (data.suggestions) renderChips(data.suggestions);
        }
      } catch (_err) {
        typing.remove();
        appendBotBubble({
          reply: "Network error — please check that the Flask server is running and try again.",
          category: "System",
          timestamp: nowTime(),
        });
      } finally {
        sendBtn.disabled = false;
        inputEl.focus();
      }
    };

    sendBtn.addEventListener("click", () => sendMessage());
    inputEl.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        sendMessage();
      }
    });

    if (chipsEl) {
      chipsEl.querySelectorAll(".chat-chip").forEach((chip) => {
        chip.addEventListener("click", () => sendMessage(chip.textContent.trim()));
      });
    }

    if (clearBtn) {
      clearBtn.addEventListener("click", async () => {
        if (!confirm("Clear your current conversation history?")) return;
        await fetch("/api/chat/history", {
          method: "DELETE",
          headers: { "X-CSRF-Token": window.ccCsrfToken() },
        });
        messagesEl.innerHTML = "";
        appendBotBubble({
          reply: "Conversation cleared! 👋 How can I help you today?",
          category: "Greeting",
          timestamp: nowTime(),
        });
      });
    }

    scrollToBottom();
    return { sendMessage };
  }

  function nowTime() {
    return new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  }
  function escapeHtml(s) {
    return String(s || "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }
  function escapeAttr(s) {
    const str = String(s || "");
    if (!str.startsWith("/") && !str.startsWith("http://") && !str.startsWith("https://")) return "#";
    return escapeHtml(str).replace(/"/g, "&quot;");
  }

  document.addEventListener("DOMContentLoaded", () => {
    // Full-page chatbot initialization
    const fullChat = initChatbotInstance({
      messagesId: "fullChatMessages",
      inputId: "fullChatInput",
      sendBtnId: "fullChatSend",
      chipsId: "fullChatChips",
      langSelectId: "fullChatLang",
      clearBtnId: "fullChatClear",
    });

    // Floating widget chatbot initialization
    initChatbotInstance({
      messagesId: "widgetChatMessages",
      inputId: "widgetChatInput",
      sendBtnId: "widgetChatSend",
      chipsId: "widgetChatChips",
      langSelectId: "widgetChatLang",
      clearBtnId: "widgetChatClear",
    });

    const fab = document.getElementById("ccChatFab");
    const box = document.getElementById("ccChatWidget");
    const close = document.getElementById("ccWidgetClose");
    if (fab && box) {
      fab.addEventListener("click", () => {
        box.classList.toggle("open");
        const inp = document.getElementById("widgetChatInput");
        if (box.classList.contains("open") && inp) inp.focus();
      });
    }
    if (close && box) {
      close.addEventListener("click", () => box.classList.remove("open"));
    }

    // Smart FAQ search on /chatbot page
    const faqInput = document.getElementById("smartFaqSearch");
    const faqResults = document.getElementById("smartFaqResults");
    const langSel = document.getElementById("fullChatLang");
    if (faqInput && faqResults) {
      let timer = null;
      const runSearch = async () => {
        const q = faqInput.value.trim();
        const lang = langSel && langSel.value === "te" ? "te" : "en";
        const res = await fetch(`/api/faqs/search?q=${encodeURIComponent(q)}&lang=${lang}`);
        if (!res.ok) return;
        const items = await res.json();
        if (!items.length) {
          faqResults.innerHTML = `<div class="text-center cc-muted py-3 small">No matching FAQs found. Ask the chatbot above to log it for the admin!</div>`;
          return;
        }
        faqResults.innerHTML = items
          .map(
            (it) => `
            <div class="p-3 rounded-3 border mb-2 cc-surface-soft">
              <div class="d-flex justify-content-between align-items-start gap-2 mb-1">
                <span class="fw-semibold small">${escapeHtml(it.question)}</span>
                <span class="badge bg-purple-subtle">${escapeHtml(it.category)}</span>
              </div>
              <div class="small cc-muted mb-2">${window.ccFormatMessage(it.answer)}</div>
              <button type="button" class="btn btn-sm btn-cc-outline py-0 px-2 ask-faq-btn" style="font-size:0.74rem;" data-q="${escapeHtml(it.question).replace(/"/g, "&quot;")}">
                <i class="bi bi-chat-dots me-1"></i>Ask in chat
              </button>
            </div>`
          )
          .join("");
        faqResults.querySelectorAll(".ask-faq-btn").forEach((btn) => {
          btn.addEventListener("click", () => {
            if (fullChat) fullChat.sendMessage(btn.dataset.q);
            window.scrollTo({ top: 0, behavior: "smooth" });
          });
        });
      };
      faqInput.addEventListener("input", () => {
        clearTimeout(timer);
        timer = setTimeout(runSearch, 200);
      });
      if (langSel) langSel.addEventListener("change", runSearch);
    }

    // Bind initial FAQ "Ask in chat" buttons
    document.querySelectorAll(".ask-faq-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        if (fullChat) fullChat.sendMessage(btn.dataset.q);
        window.scrollTo({ top: 0, behavior: "smooth" });
      });
    });
  });
})();
