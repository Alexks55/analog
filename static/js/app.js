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
if (fileInput && typeof DataTransfer === "function") {
  const previews = document.getElementById("photo-previews");
  const selection = new DataTransfer();
  let previewUrls = [];
  const renderPreviews = () => {
    previewUrls.forEach(URL.revokeObjectURL);
    previewUrls = [];
    previews.replaceChildren();
    Array.from(selection.files).forEach((file, index) => {
      const item = document.createElement("div");
      item.className = "preview-item";
      const image = document.createElement("img");
      const url = URL.createObjectURL(file);
      previewUrls.push(url);
      image.src = url;
      image.alt = file.name;
      const remove = document.createElement("button");
      remove.type = "button";
      remove.className = "preview-remove";
      remove.textContent = "Удалить";
      remove.setAttribute("aria-label", `Убрать фотографию ${index + 1}`);
      remove.addEventListener("click", () => {
        const remaining = Array.from(selection.files).filter((_, i) => i !== index);
        selection.items.clear();
        remaining.forEach((f) => selection.items.add(f));
        fileInput.files = selection.files;
        renderPreviews();
      });
      item.append(image, remove);
      previews.append(item);
    });
  };
  fileInput.addEventListener("change", () => {
    const current = Array.from(selection.files);
    Array.from(fileInput.files).forEach((file) => {
      if (selection.files.length >= 8) return;
      const duplicate = current.some(
        (f) =>
          f.name === file.name &&
          f.size === file.size &&
          f.lastModified === file.lastModified,
      );
      if (!duplicate) {
        selection.items.add(file);
        current.push(file);
      }
    });
    fileInput.files = selection.files;
    renderPreviews();
  });
}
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
  const chatForm = document.querySelector("[data-chat-form]");
  const chatInput = document.querySelector("[data-chat-input]");
  const chatImage = document.querySelector("[data-chat-image]");
  const chatPreview = document.querySelector("[data-chat-preview]");
  let chatPreviewUrl = null;
  const resizeChatInput = () => {
    chatInput.style.height = "auto";
    chatInput.style.height = Math.min(chatInput.scrollHeight, 160) + "px";
    chatInput.style.overflowY = chatInput.scrollHeight > 160 ? "auto" : "hidden";
  };
  const clearChatImage = () => {
    if (chatPreviewUrl) URL.revokeObjectURL(chatPreviewUrl);
    chatPreviewUrl = null;
    chatImage.value = "";
    chatPreview.hidden = true;
    chatPreview.replaceChildren();
    resizeChatInput();
  };
  resizeChatInput();
  chatInput.addEventListener("input", resizeChatInput);
  chatInput.addEventListener("keydown", (event) => {
    if (
      event.key === "Enter" &&
      !event.shiftKey &&
      !event.isComposing &&
      window.matchMedia("(pointer: fine)").matches
    ) {
      event.preventDefault();
      if (chatInput.value.trim() || chatImage.files.length) chatForm.requestSubmit();
    }
  });
  chatImage.addEventListener("change", () => {
    if (chatPreviewUrl) URL.revokeObjectURL(chatPreviewUrl);
    chatPreviewUrl = null;
    chatPreview.replaceChildren();
    const file = chatImage.files[0];
    if (!file) {
      chatPreview.hidden = true;
      return;
    }
    chatPreviewUrl = URL.createObjectURL(file);
    const thumb = document.createElement("img");
    thumb.src = chatPreviewUrl;
    thumb.alt = file.name;
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "preview-remove";
    remove.textContent = "Убрать фото";
    remove.addEventListener("click", () => {
      clearChatImage();
      chatInput.focus();
    });
    chatPreview.append(thumb, remove);
    chatPreview.hidden = false;
    resizeChatInput();
    chatInput.focus();
  });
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
