"use strict";

const ENDPOINT = "/api/sms/incoming";
const STORAGE_KEY = "penzi.number";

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

/* ---- screens ---- */

function showChat() {
  els.signin.hidden = true;
  els.chat.hidden = false;
  els.who.textContent = `You are ${prettyNumber()} · SMS 22141`;
  els.message.focus();
}

function showSignin() {
  els.chat.hidden = true;
  els.signin.hidden = false;
  els.number.focus();
}

/* ---- messages ---- */

function addBubble(text, kind) {
  const bubble = document.createElement("div");
  bubble.className = `bubble bubble--${kind}`;
  bubble.append(document.createTextNode(text)); // text only: never HTML

  if (kind !== "note") {
    const time = document.createElement("time");
    time.textContent = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    bubble.append(time);
  }
  els.empty.hidden = true;
  els.log.append(bubble);
  els.log.scrollTop = els.log.scrollHeight;
}

function setBusy(value) {
  busy = value;
  els.send.disabled = value;
}

async function send(raw) {
  const text = raw.trim();
  if (!text || busy) return;

  setBusy(true);
  addBubble(text, "out");
  try {
    const res = await fetch(ENDPOINT, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ from: fullNumber(), text }),
    });
    if (!res.ok) {
      addBubble(
        res.status === 422
          ? "That message could not be sent. Check your number and try again."
          : "Penzi had a problem. Please send it again.",
        "note"
      );
      return;
    }
    const data = await res.json();
    for (const reply of data.replies) {
      if (reply.to === fullNumber()) addBubble(reply.text, "in");
    }
  } catch {
    addBubble("Can't reach Penzi. Check your connection and send again.", "note");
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
  els.log.querySelectorAll(".bubble").forEach((node) => node.remove());
  els.empty.hidden = false;
  els.number.value = "";
  showSignin();
});

/* ---- start ---- */

const stored = toLocalPart(loadNumber() || "");
if (stored) {
  me = stored;
  showChat();
} else {
  showSignin();
}
