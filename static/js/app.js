"use strict";
// Forms remain usable without JavaScript; enhance only small interactions.
document.querySelectorAll(".favorite-form").forEach((form) =>
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const button = form.querySelector("button");
    button.disabled = true;
    try {
      const response = await fetch(form.action, {
        method: "POST",
        body: new FormData(form),
        headers: { "X-Requested-With": "XMLHttpRequest" },
      });
      if (response.redirected) {
        window.location.assign(response.url);
        return;
      }
      if (!response.ok) throw new Error("request");
      const { saved } = await response.json();
      if (!saved && form.closest("[data-favorites-collection]")) { window.location.reload(); return; }
      button.classList.toggle("saved", saved);
      button.setAttribute("aria-pressed", String(saved));
      button.setAttribute(
        "aria-label",
        saved ? "Убрать из избранного" : "В избранное",
      );
      const label = button.querySelector("span");
      if (label) label.textContent = saved ? "В избранном" : "В избранное";
    } catch {
      button.setAttribute(
        "aria-label",
        "Не удалось сохранить. Попробуйте ещё раз.",
      );
      button.title = "Не удалось сохранить. Попробуйте ещё раз.";
    } finally {
      button.disabled = false;
    }
  }),
);
document.querySelectorAll("[data-image]").forEach((button) =>
  button.addEventListener("click", () => {
    document.getElementById("gallery-main").src = button.dataset.image;
    document
      .querySelectorAll("[data-image]")
      .forEach((b) => b.classList.toggle("selected", b === button));
  }),
);
document.querySelectorAll("[data-confirm]").forEach((button) =>
  button.addEventListener("click", (event) => {
    if (!confirm(button.dataset.confirm)) event.preventDefault();
  }),
);
const fileInput = document.querySelector("input[name=photos]");
let previewUrls = [];
if (fileInput)
  fileInput.addEventListener("change", () => {
    const previews = document.getElementById("photo-previews");
    previewUrls.forEach(URL.revokeObjectURL);
    previewUrls = [];
    previews.replaceChildren();
    Array.from(fileInput.files)
      .slice(0, 8)
      .forEach((file) => {
        const image = document.createElement("img");
        const url = URL.createObjectURL(file);
        previewUrls.push(url);
        image.src = url;
        image.alt = file.name;
        previews.append(image);
      });
  });
document.querySelectorAll(".phone-form").forEach((form) =>
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const button = form.querySelector("button");
    button.disabled = true;
    const output = form.querySelector(".phone-result");
    try {
      const response = await fetch(form.action, {
        method: "POST",
        body: new FormData(form),
      });
      if (response.redirected) {
        window.location.assign(response.url);
        return;
      }
      if (!response.ok) throw new Error("request");
      const { phone } = await response.json();
      const link = document.createElement("a");
      link.href = "tel:" + phone.replace(/[^+\d]/g, "");
      link.textContent = phone;
      output.replaceChildren(link);
      button.hidden = true;
    } catch {
      output.textContent = "Не удалось показать телефон. Попробуйте ещё раз.";
    } finally {
      button.disabled = false;
    }
  }),
);
const chat = document.getElementById("chat-body");
if (chat) {
  chat.scrollTop = chat.scrollHeight;
  // Refresh only the transcript. Never replace a draft or reload the whole page.
  let busy = false;
  setInterval(async () => {
    if (document.hidden || busy) return;
    busy = true;
    try {
      const response = await fetch(window.location.href, {
        headers: { "X-Requested-With": "XMLHttpRequest" },
      });
      if (!response.ok || response.redirected) return;
      const doc = new DOMParser().parseFromString(
        await response.text(),
        "text/html",
      );
      const next = doc.getElementById("chat-body");
      if (next && next.innerHTML !== chat.innerHTML) {
        const atBottom =
          chat.scrollHeight - chat.scrollTop - chat.clientHeight < 90;
        chat.replaceChildren(...Array.from(next.childNodes));
        if (atBottom) chat.scrollTop = chat.scrollHeight;
      }
    } catch {
      /* The transcript stays readable and the manual refresh remains available. */
    } finally {
      busy = false;
    }
  }, 6000);
}
