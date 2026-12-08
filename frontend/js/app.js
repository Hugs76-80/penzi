"use strict";

const SMS_ENDPOINT = "/api/sms/incoming";
const INBOX_ENDPOINT = "/api/sms/inbox";
const STORAGE_KEY = "penzi.number";
const POLL_MS = 5000;

const $ = (id) => document.getElementById(id);
const els = {
  signin: $("signin"),
  signinForm: $("signin-form"),
  number: $("number"),
  numberError: $("number-error"),
  chat: $("chat"),
  who: $("who"),
  change: $("change"),
  log: $("log"),
  empty: $("empty"),
  chips: $("chips"),
  composer: $("composer"),
  message: $("message"),
  send: $("send"),
};

let me = null; // the 9-digit part after 254, e.g. "711222333"
let busy = false;
let lastId = 0; // newest inbox message already on screen
let pollTimer = null;
let queue = Promise.resolve(); // inbox requests run one at a time

/* ---- phone number helpers ---- */

function toLocalPart(raw) {
  let digits = String(raw).replace(/\D/g, "");
  if (digits.startsWith("254")) digits = digits.slice(3);
  else if (digits.startsWith("0")) digits = digits.slice(1);
  return /^[17]\d{8}$/.test(digits) ? digits : null;
}
const fullNumber = () => "254" + me;
const prettyNumber = () => `+254 ${me.slice(0, 3)} ${me.slice(3, 6)} ${me.slice(6)}`;

/* ---- storage (can throw in private windows, so always guarded) ---- */

function saveNumber(value) {
  try { localStorage.setItem(STORAGE_KEY, value); } catch { /* ignore */ }
}
function loadNumber() {
  try { return localStorage.getItem(STORAGE_KEY); } catch { return null; }
}
function forgetNumber() {
  try { localStorage.removeItem(STORAGE_KEY); } catch { /* ignore */ }
}

/* ---- bubbles ---- */

function addBubble(text, kind, when) {
  const bubble = document.createElement("div");
  bubble.className = `bubble bubble--${kind}`;
  bubble.append(document.createTextNode(text)); // text only: never HTML

  if (kind !== "note") {
    const time = document.createElement("time");
    const date = when ? new Date(when) : new Date();
    time.textContent = date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    bubble.append(time);
  }
  els.empty.hidden = true;
  els.log.append(bubble);
  els.log.scrollTop = els.log.scrollHeight;
}

function resetThread() {
  els.log.querySelectorAll(".bubble").forEach((node) => node.remove());
  els.empty.hidden = false;
  lastId = 0;
}

/* ---- inbox: the single source of truth for what is on screen ---- */

async function loadNewMessages() {
  if (!me) return;
  try {
    const url = `${INBOX_ENDPOINT}?phone=${fullNumber()}&after_id=${lastId}`;
    const res = await fetch(url, { cache: "no-store" });
    if (!res.ok) return;
    const data = await res.json();
    for (const m of data.messages) {
      if (m.id <= lastId) continue;
      // IN = sent by me to Penzi, OUT = sent to me by Penzi
      addBubble(m.text, m.direction === "IN" ? "out" : "in", m.created_at);
      lastId = m.id;
    }
  } catch {
    /* offline: the next check will try again */
  }
}

function refresh() {
  queue = queue.then(loadNewMessages);
  return queue;
}

function startPolling() {
  stopPolling();
  pollTimer = setInterval(() => {
    if (document.visibilityState === "visible") refresh();
  }, POLL_MS);
}

function stopPolling() {
  if (pollTimer !== null) clearInterval(pollTimer);
  pollTimer = null;
}

/* ---- screens ---- */

function showChat() {
  els.signin.hidden = true;
  els.chat.hidden = false;
  els.who.textContent = `You are ${prettyNumber()} · SMS 22141`;
  resetThread();
  refresh();
  startPolling();
  els.message.focus();
}

function showSignin() {
  stopPolling();
  els.chat.hidden = true;
  els.signin.hidden = false;
  els.number.focus();
}

/* ---- sending ---- */

function setBusy(value) {
  busy = value;
  els.send.disabled = value;
}

function failed(text, message) {
  addBubble(message, "note");
  if (!els.message.value) els.message.value = text; // let them resend
}

async function send(raw) {
  const text = raw.trim();
  if (!text || busy) return;

  setBusy(true);
  try {
    const res = await fetch(SMS_ENDPOINT, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ from: fullNumber(), text }),
    });
    if (!res.ok) {
      failed(
        text,
        res.status === 422
          ? "That message could not be sent. Check your number and try again."
          : "Penzi had a problem. Please send it again."
      );
      return;
    }
    await refresh(); // the inbox now holds your message and Penzi's reply
  } catch {
    failed(text, "Can't reach Penzi. Check your connection and send again.");
  } finally {
    setBusy(false);
    els.message.focus();
  }
}

/* ---- events ---- */

els.signinForm.addEventListener("submit", (event) => {
  event.preventDefault();
  const local = toLocalPart(els.number.value);
  if (!local) {
    els.numberError.textContent = "Enter a Kenyan number with 9 digits after +254, like 711 222 333.";
    els.numberError.hidden = false;
    els.number.focus();
    return;
  }
  els.numberError.hidden = true;
  me = local;
  saveNumber(local);
  showChat();
});

els.composer.addEventListener("submit", (event) => {
  event.preventDefault();
  const text = els.message.value;
  els.message.value = "";
  send(text);
});

els.chips.addEventListener("click", (event) => {
  const button = event.target.closest("button[data-text]");
  if (!button) return;
  if (button.dataset.send === "now") {
    send(button.dataset.text);
  } else {
    els.message.value = button.dataset.text;
    els.message.focus();
  }
});

els.change.addEventListener("click", () => {
  forgetNumber();
  me = null;
  resetThread();
  els.number.value = "";
  showSignin();
});

document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "visible" && me) refresh();
});

/* ---- start ---- */

const stored = toLocalPart(loadNumber() || "");
if (stored) {
  me = stored;
  showChat();
} else {
  showSignin();
}

/* ---- installable app: the service worker keeps the screens available ---- */

if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/sw.js").catch(() => {
      /* the site works fine without it */
    });
  });
}
