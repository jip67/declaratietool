// Registreer de service worker, zodat de tool als app op het beginscherm kan.
if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/sw.js", { scope: "/" }).catch(() => {});
  });
}

// Teller op het app-icoon: het aantal taken dat op jou wacht.
// Werkt op iPhone/iPad (app op beginscherm, meldingen toegestaan) en op Windows/macOS;
// Android toont geen teller zonder pushmeldingen.
function setBadge(count) {
  if (!("setAppBadge" in navigator)) return;
  (count > 0 ? navigator.setAppBadge(count) : navigator.clearAppBadge()).catch(() => {});
}

const badge = document.body.dataset.badge;
if (badge !== undefined) setBadge(parseInt(badge, 10) || 0);

// Komt de app terug op de voorgrond zonder te herladen, haal dan het actuele aantal op.
document.addEventListener("visibilitychange", () => {
  if (document.visibilityState !== "visible" || document.body.dataset.badge === undefined) return;
  if (!document.body.classList.contains("has-sidebar")) return;
  fetch("/badge", { headers: { Accept: "application/json" } })
    .then((r) => (r.ok && (r.headers.get("content-type") || "").startsWith("application/json") ? r.json() : null))
    .then((data) => { if (data) setBadge(data.count); })
    .catch(() => {});
});

// iPhone/iPad tonen de teller alleen als meldingen zijn toegestaan; daarvoor een knop op Mijn account.
const allow = document.getElementById("badge-allow");
const standalone = window.matchMedia("(display-mode: standalone)").matches || navigator.standalone;
if (allow && standalone && "setAppBadge" in navigator && "Notification" in window && Notification.permission === "default") {
  allow.hidden = false;
  allow.querySelector("button").addEventListener("click", () => {
    Notification.requestPermission().then(() => {
      allow.hidden = true;
      setBadge(parseInt(document.body.dataset.badge, 10) || 0);
    });
  });
}

// Betaling vastleggen: de datum hoort bij de gekozen optie, en de knop zegt wat er gebeurt.
document.querySelectorAll("form.pay").forEach((form) => {
  const button = form.querySelector("button.primary");
  const update = (focus) => {
    let label = button.dataset.default;
    form.querySelectorAll("input[name=payment_when]").forEach((radio) => {
      const date = radio.closest("label").querySelector("input[type=date]");
      if (date) date.required = radio.checked;
      if (radio.checked) {
        label = radio.dataset.button || label;
        if (focus && date && !date.value) date.focus();
      }
    });
    button.textContent = label;
  };
  form.addEventListener("change", (event) => {
    if (event.target.name === "payment_when") update(true);
  });
  // Wie eerst een datum invult, kiest daarmee die optie.
  form.querySelectorAll("input[type=date]").forEach((date) => {
    date.addEventListener("input", () => {
      const radio = date.closest("label").querySelector("input[name=payment_when]");
      if (!radio.checked) { radio.checked = true; update(false); }
    });
  });
  update(false);
});
