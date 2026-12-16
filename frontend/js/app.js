"use strict";

const API = {
  sms: "/api/sms/incoming",
  inbox: "/api/sms/inbox",
  me: "/api/auth/me",
  logout: "/api/auth/logout",
  signupCode: "/api/auth/signup/request-code",
  signupVerify: "/api/auth/signup/verify",
  signinCode: "/api/auth/signin/request-code",
  signinVerify: "/api/auth/signin/verify",
  config: "/api/auth/config",
  googleEmail: "/api/auth/google/email",
  googleSignin: "/api/auth/google/signin",
  googleLink: "/api/auth/google/link",
};
const POLL_MS = 5000;
const EMAIL_SHAPE = /^\S+@\S+\.\S+$/;
const OFFLINE = "Can't reach Penzi. Check your connection and try again.";

const $ = (id) => document.getElementById(id);
const els = {
  auth: $("auth"),
  title: $("auth-title"),
  detailsForm: $("details-form"),
  number: $("number"),
  numberError: $("number-error"),
  emailField: $("email-field"),
  email: $("email"),
  emailError: $("email-error"),
  detailsError: $("details-error"),
  sendCode: $("send-code"),
  codeForm: $("code-form"),
  code: $("code"),
  codeStatus: $("code-status"),
  codeError: $("code-error"),
  verify: $("verify"),
  resend: $("resend"),
  changeNumber: $("change-number"),
  switchText: $("switch-text"),
  switchMode: $("switch-mode"),
  googleBlock: $("google-block"),
  googleButton: $("google-button"),
  emailVerified: $("email-verified"),
  connectBlock: $("connect-google"),
  connectButton: $("connect-google-button"),
  connectError: $("connect-error"),
  chat: $("chat"),
  who: $("who"),
  logout: $("logout"),
  log: $("log"),
  empty: $("empty"),
  chips: $("chips"),
  composer: $("composer"),
  message: $("message"),
  send: $("send"),
};

let account = null; // { phone, email } once signed in; the session cookie is the real proof
let mode = "signin"; // "signin" or "signup"
let pending = null; // { phone, email } while a code is on its way
let googleCredential = null; // the Google token, kept only while signing up with Google
let resendTimer = null;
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
function prettyNumber(phone) {
  const local = toLocalPart(phone);
  if (!local) return String(phone);
  return `+254 ${local.slice(0, 3)} ${local.slice(3, 6)} ${local.slice(6)}`;
}

/* ---- talking to the server ---- */

async function api(path, { method = "GET", body } = {}) {
  const options = { method, credentials: "same-origin", cache: "no-store", headers: {} };
  if (body !== undefined) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(body);
  }
  const res = await fetch(path, options);
  let data = null;
  try {
    data = await res.json();
  } catch {
    /* no JSON body */
  }
  return { ok: res.ok, status: res.status, data };
}

// The server sends { detail: { error, message, retry_after? } } for auth errors.
function errorInfo(result) {
  const detail = result.data && result.data.detail;
  if (detail && typeof detail === "object" && detail.message) {
    return { code: detail.error, message: detail.message, retryAfter: detail.retry_after || 0 };
  }
  if (result.status === 422) {
    return { code: "INVALID", message: "Check what you typed and try again.", retryAfter: 0 };
  }
  return { code: "UNKNOWN", message: "Penzi had a problem. Please try again.", retryAfter: 0 };
}

/* ---- error display ---- */

function showError(el, text) {
  el.textContent = text;
  el.hidden = false;
}
function clearErrors() {
  for (const el of [els.numberError, els.emailError, els.detailsError, els.codeError]) {
    el.textContent = "";
    el.hidden = true;
  }
}
function showDetailsError(info) {
  if (["BAD_PHONE", "ACCOUNT_EXISTS", "NO_ACCOUNT"].includes(info.code)) {
    showError(els.numberError, info.message);
    els.number.focus();
  } else if (["BAD_EMAIL", "EMAIL_TAKEN"].includes(info.code)) {
    showError(els.emailError, info.message);
    els.email.focus();
  } else {
    showError(els.detailsError, info.message);
  }
}

/* ---- bubbles ---- */
const WA_LINK = /https:\/\/wa\.me\/\d{9,15}/g;

// Turns plain text into page content. Only wa.me links become clickable;
// everything else stays plain text, so a message can never inject markup.
function linkify(text) {
  const value = String(text);
  const fragment = document.createDocumentFragment();
  let last = 0;
  for (const match of value.matchAll(WA_LINK)) {
    fragment.append(document.createTextNode(value.slice(last, match.index)));
    const link = document.createElement("a");
    link.href = match[0];
    link.textContent = match[0].replace("https://", "");
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    fragment.append(link);
    last = match.index + match[0].length;
  }
  fragment.append(document.createTextNode(value.slice(last)));
  return fragment;
}

function addBubble(text, kind, when) {
  const bubble = document.createElement("div");
  bubble.className = `bubble bubble--${kind}`;
  bubble.append(linkify(text)); // text plus wa.me links only, never raw markup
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
  if (!account) return;
  try {
    const res = await fetch(`${API.inbox}?after_id=${lastId}`, {
      cache: "no-store",
      credentials: "same-origin",
    });
    if (res.status === 401) {
      sessionEnded();
      return;
    }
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



function stopCountdown() {
  if (resendTimer !== null) clearInterval(resendTimer);
  resendTimer = null;
}

function startCountdown(seconds) {
  stopCountdown();
  let left = Math.max(0, Number(seconds) || 0);
  const paint = () => {
    els.resend.disabled = left > 0;
    els.resend.textContent = left > 0 ? `Resend code (${left}s)` : "Resend code";
  };
  paint();
  if (left === 0) return;
  resendTimer = setInterval(() => {
    left -= 1;
    paint();
    if (left <= 0) stopCountdown();
  }, 1000);
}

/* ---- screens ---- */

function showStep(step) {
  els.detailsForm.hidden = step !== "details";
  els.codeForm.hidden = step !== "code";
  if (step === "details") stopCountdown();
}
function setMode(next) {
  mode = next;
  const signup = mode === "signup";
  els.title.textContent = signup ? "Create your account" : "Welcome back";
  els.emailField.hidden = !signup;
  els.switchText.textContent = signup ? "Already have an account?" : "New to Penzi?";
  els.switchMode.textContent = signup ? "Sign in" : "Sign up";
  pending = null;
  clearGoogle();
  clearErrors();
  showStep("details");
}

function showAuth(note) {
  stopPolling();
  stopCountdown();
  resetThread();
  els.chat.hidden = true;
  els.auth.hidden = false;
  els.number.value = "";
  els.email.value = "";
  els.code.value = "";
  setMode("signin");
  if (note) showError(els.detailsError, note);
  els.number.focus();
}

function showChat() {
  els.auth.hidden = true;
  els.chat.hidden = false;
  els.who.textContent = `You are ${prettyNumber(account.phone)} · SMS 22141`;
  resetThread();
  refresh();
  startPolling();
  refreshAccount();
  els.message.focus();
}

function sessionEnded() {
  account = null;
  showAuth("Your session ended. Please sign in again.");
}

/* ---- Continue with Google ---- */

let googleStarted = false;
let googleReady = false; // the Google library is set up and the Client ID is known
let connectRendered = false; // the "Connect Google" button has been drawn once

function clearGoogle() {
  googleCredential = null;
  els.email.readOnly = false;
  els.emailVerified.hidden = true;
}
async function refreshAccount() {
  // Sign-in replies carry only phone and email; /me also says if Google is linked.
  try {
    const result = await api(API.me);
    if (result.ok && result.data && result.data.phone) {
      account = result.data;
      updateConnectGoogle();
    }
  } catch {
    /* offline: the strip simply stays hidden */
  }
}

function updateConnectGoogle() {
  const show = Boolean(account) && account.google_linked === false && googleReady;
  els.connectBlock.hidden = !show;
  if (!show) return;
  if (!connectRendered) {
    connectRendered = true;
    window.google.accounts.id.renderButton(els.connectButton, {
      type: "standard",
      theme: "outline",
      size: "large",
      text: "continue_with",
      shape: "rectangular",
      width: Math.min(400, els.connectButton.parentElement.clientWidth || 320),
    });
  }
}

async function linkGoogle(credential) {
  els.connectError.hidden = true;
  try {
    const result = await api(API.googleLink, { method: "POST", body: { credential } });
    if (!result.ok) {
      if (result.status === 401) {
        sessionEnded();
        return;
      }
      showError(els.connectError, errorInfo(result).message);
      return;
    }
    account = { ...account, google_linked: true };
    updateConnectGoogle();
    addBubble("Google is connected. You can sign in with it next time.", "note");
  } catch {
    showError(els.connectError, OFFLINE);
  }
}

async function onGoogleCredential(response) {
  if (account) {
    // Already signed in: this is the "Connect Google" button, not sign-in/sign-up.
    linkGoogle(response.credential);
    return;
  }
  
  clearErrors();
  try {
    if (mode === "signin") {
      const result = await api(API.googleSignin, {
        method: "POST",
        body: { credential: response.credential },
      });
      if (!result.ok) {
        const info = errorInfo(result);
        showError(
          els.detailsError,
          info.code === "NO_ACCOUNT"
            ? "No Google account found. Sign in with your number, or sign up with Google."
            : info.message
        );
        return;
      }
      account = result.data;
      showChat();
      return;
    }
    // sign up: Google only supplies the confirmed email; the phone still needs its SMS code
    const result = await api(API.googleEmail, {
      method: "POST",
      body: { credential: response.credential },
    });
    if (!result.ok) {
      showError(els.detailsError, errorInfo(result).message);
      return;
    }
    googleCredential = response.credential;
    els.email.value = result.data.email;
    els.email.readOnly = true;
    els.emailVerified.hidden = false;
    els.number.focus();
  } catch {
    showError(els.detailsError, OFFLINE);
  }
}

async function initGoogle() {
  if (googleStarted || !window.google || !window.google.accounts) return;
  googleStarted = true;
  let clientId = "";
  try {
    const result = await api(API.config);
    clientId = (result.ok && result.data && result.data.google_client_id) || "";
  } catch {
    /* no Google button this time */
  }
  if (!clientId) return;
  window.google.accounts.id.initialize({ client_id: clientId, callback: onGoogleCredential });
  els.googleBlock.hidden = false;
google.accounts.id.renderButton(els.googleButton, {
  type: "standard",
  theme: "outline",
  size: "large",
  text: "continue_with",
  shape: "rectangular",
  width: Math.min(400, els.googleButton.parentElement.clientWidth || 320),
});
  googleReady = true;
  updateConnectGoogle();
  
}
window.onGoogleLibraryLoad = initGoogle; // Google calls this when its script has loaded
initGoogle(); // in case it loaded before this file ran



/* ---- sign up and sign in ---- */

function requestCode() {
  const signup = mode === "signup";
  return api(signup ? API.signupCode : API.signinCode, {
    method: "POST",
    body: signup ? { phone: pending.phone, email: pending.email } : { phone: pending.phone },
  });
}

function openCodeStep(resendIn, status) {
  els.codeStatus.textContent = status || `Code sent to ${prettyNumber(pending.phone)}.`;
  els.code.value = "";
  showStep("code");
  startCountdown(resendIn);
  els.code.focus();
}

els.detailsForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  clearErrors();

  const local = toLocalPart(els.number.value);
  if (!local) {
    showError(els.numberError, "Enter a Kenyan number with 9 digits after +254, like 711 222 333.");
    els.number.focus();
    return;
  }
  const email = els.email.value.trim();
  if (mode === "signup" && !EMAIL_SHAPE.test(email)) {
    showError(els.emailError, "Enter a valid email address.");
    els.email.focus();
    return;
  }

  pending = { phone: "254" + local, email };
  els.sendCode.disabled = true;
  try {
    const result = await requestCode();
    if (!result.ok) {
      showDetailsError(errorInfo(result));
      return;
    }
    openCodeStep(result.data.resend_in);
  } catch {
    showError(els.detailsError, OFFLINE);
  } finally {
    els.sendCode.disabled = false;
  }
});

els.codeForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!pending) {
    showStep("details");
    return;
  }
  clearErrors();

  const code = els.code.value.replace(/\s/g, "");
  if (!code) {
    showError(els.codeError, "Enter the code from the SMS.");
    els.code.focus();
    return;
  }

  const signup = mode === "signup";
  els.verify.disabled = true;
  try {
    const result = await api(signup ? API.signupVerify : API.signinVerify, {
      method: "POST",
      body: signup
        ? {
          phone: pending.phone,
          email: pending.email,
          code,
          google_credential: googleCredential,
        }
        : { phone: pending.phone, code },
    });
    if (!result.ok) {
      const info = errorInfo(result);
      showError(els.codeError, info.message);
      if (["EXPIRED", "NO_CODE", "TOO_MANY_ATTEMPTS"].includes(info.code)) els.code.value = "";
      els.code.focus();
      return;
    }
    account = result.data;
    pending = null;
    stopCountdown();
    els.code.value = "";
    showChat();
  } catch {
    showError(els.codeError, OFFLINE);
  } finally {
    els.verify.disabled = false;
  }
});

els.resend.addEventListener("click", async () => {
  if (!pending) return;
  clearErrors();
  els.resend.disabled = true;
  try {
    const result = await requestCode();
     if (!result.ok) {
    const info = errorInfo(result);
    if (info.code === "BAD_GOOGLE") {
      // Google tokens expire after about an hour; start the Google step again.
      clearGoogle();
      showStep("details");
      showError(els.detailsError, info.message);
      return;
    }
    showError(els.codeError, info.message);
      if (info.retryAfter) startCountdown(info.retryAfter);
      else els.resend.disabled = false;
      return;
    }
    els.codeStatus.textContent = "New code sent.";
    startCountdown(result.data.resend_in);
  } catch {
    showError(els.codeError, OFFLINE);
    els.resend.disabled = false;
  }
});

els.changeNumber.addEventListener("click", () => {
  clearErrors();
  pending = null;
  showStep("details");
  els.number.focus();
});

els.switchMode.addEventListener("click", () => {
  setMode(mode === "signin" ? "signup" : "signin");
  els.number.focus();
});

els.logout.addEventListener("click", async () => {
  try {
    await api(API.logout, { method: "POST" });
  } catch {
    /* the cookie is cleared by the server when it can be reached */
  }
  account = null;
  showAuth();
});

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
  if (!text || busy || !account) return;

  setBusy(true);
  try {
    const res = await fetch(API.sms, {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text }),
    });
    if (res.status === 401) {
      sessionEnded();
      return;
    }
    if (!res.ok) {
      failed(
        text,
        res.status === 422
          ? "That message could not be sent. Check it and try again."
          : "Penzi had a problem. Please send it again."
      );
      return;
    }
    await refresh(); // the inbox now holds your message and Penzi's reply
  } catch {
    failed(text, OFFLINE);
  } finally {
    setBusy(false);
    els.message.focus();
  }
}

/* ---- chat events ---- */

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

document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "visible" && account) refresh();
});


async function start() {
  try {
    const result = await api(API.me);
    if (result.ok && result.data && result.data.phone) {
      account = result.data;
      showChat();
      return;
    }
  } catch {
  
  }
  showAuth();
}
start();



if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/sw.js").catch(() => {
     
    });
  });
}