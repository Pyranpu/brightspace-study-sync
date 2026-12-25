"use strict";

const DEFAULT_PORT = 9495;

const statusPill = document.getElementById("status-pill");
const statusMsg = document.getElementById("status-msg");
const tokenInput = document.getElementById("token-input");
const portInput = document.getElementById("port-input");
const saveTestBtn = document.getElementById("save-test-btn");
const autoSortToggle = document.getElementById("auto-sort-toggle");
const cleanupExplicitToggle = document.getElementById("cleanup-explicit-toggle");
const cleanupNativeToggle = document.getElementById("cleanup-native-toggle");
const enableDomainBtn = document.getElementById("enable-domain-btn");
const domainMsg = document.getElementById("domain-msg");
const historyList = document.getElementById("history-list");
const welcomeGuide = document.getElementById("welcome-guide");
const guideToggleBtn = document.getElementById("guide-toggle-btn");
const dismissGuideBtn = document.getElementById("dismiss-guide-btn");

let activeTabOrigin = "";

function updateOpenPanelLinks(port) {
  const num = Number(port);
  const safePort = Number.isInteger(num) && num >= 1024 && num <= 65535 ? num : DEFAULT_PORT;
  const href = `http://127.0.0.1:${safePort}`;
  const links = document.querySelectorAll ? document.querySelectorAll("[data-open-panel-link]") : [];
  for (const link of links) {
    if (link && typeof link.setAttribute === "function") {
      link.setAttribute("href", href);
    } else if (link) {
      link.href = href;
    }
  }
}

function setGuideVisible(visible) {
  if (!welcomeGuide || !guideToggleBtn) {
    return;
  }
  welcomeGuide.classList.toggle("hidden", !visible);
  guideToggleBtn.setAttribute("aria-expanded", visible ? "true" : "false");
  guideToggleBtn.textContent = visible ? "Hide" : "Guide";
}

function setStatus(label, tone, detail) {
  statusPill.textContent = label;
  statusPill.className = tone ? `pill ${tone}` : "pill";
  if (typeof detail === "string") {
    statusMsg.textContent = detail;
  }
}

function renderHistory(items) {
  historyList.replaceChildren();
  if (!Array.isArray(items) || items.length === 0) {
    const li = document.createElement("li");
    li.className = "history-item";
    li.textContent = "No synced files yet.";
    historyList.appendChild(li);
    return;
  }
  for (const item of items.slice(0, 8)) {
    const li = document.createElement("li");
    li.className = "history-item";
    const strong = document.createElement("strong");
    strong.textContent = item.status || "info";
    li.appendChild(strong);
    li.appendChild(document.createTextNode(`: ${item.message || item.filename || ""}`));
    historyList.appendChild(li);
  }
}

function runConnectionTest() {
  setStatus("Testing...", "", "");
  chrome.runtime.sendMessage({ type: "BSS_TEST_CONNECTION" }, (resp) => {
    if (chrome.runtime.lastError || !resp) {
      setStatus("Error", "err", "Background worker unreachable.");
      return;
    }
    if (resp.ok) {
      const port = resp.data && resp.data.port ? resp.data.port : DEFAULT_PORT;
      setStatus("Connected", "ok", `Ready on 127.0.0.1:${port}`);
    } else {
      setStatus("Offline", "warn", resp.error || "Unable to connect.");
    }
  });
}

async function init() {
  const data = await chrome.storage.local.get({
    pairToken: "",
    port: DEFAULT_PORT,
    autoSortEnabled: false,
    cleanupExplicitSync: true,
    cleanupNativeDownload: false,
    welcomeDismissed: false,
    syncHistory: [],
  });
  tokenInput.value = data.pairToken || "";
  portInput.value = String(data.port || DEFAULT_PORT);
  updateOpenPanelLinks(data.port || DEFAULT_PORT);
  autoSortToggle.checked = Boolean(data.autoSortEnabled);
  if (cleanupExplicitToggle) {
    cleanupExplicitToggle.checked = data.cleanupExplicitSync !== false;
  }
  if (cleanupNativeToggle) {
    cleanupNativeToggle.checked = Boolean(data.cleanupNativeDownload);
  }
  setGuideVisible(!data.welcomeDismissed);
  renderHistory(data.syncHistory);

  // Pre-compute active tab origin so click handler can invoke chrome.permissions.request synchronously.
  try {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (tab && tab.url && tab.url.startsWith("https://")) {
      activeTabOrigin = new URL(tab.url).origin;
      domainMsg.textContent = `Current origin: ${activeTabOrigin}`;
    } else {
      domainMsg.textContent = "Open an HTTPS Brightspace tab to grant access.";
    }
  } catch {
    domainMsg.textContent = "Unable to inspect current tab URL.";
  }

  if (data.pairToken) {
    runConnectionTest();
  } else {
    setStatus("Unpaired", "warn", "Paste your pair code from Study Panel Settings.");
  }
}

if (guideToggleBtn) {
  guideToggleBtn.addEventListener("click", () => {
    const isHidden = welcomeGuide && welcomeGuide.classList.contains("hidden");
    setGuideVisible(Boolean(isHidden));
  });
}

if (dismissGuideBtn) {
  dismissGuideBtn.addEventListener("click", async () => {
    setGuideVisible(false);
    await chrome.storage.local.set({ welcomeDismissed: true });
  });
}

saveTestBtn.addEventListener("click", async () => {
  const pairToken = tokenInput.value.trim();
  const parsedPort = Number(portInput.value);
  if (!Number.isInteger(parsedPort) || parsedPort < 1024 || parsedPort > 65535) {
    portInput.value = String(DEFAULT_PORT);
    updateOpenPanelLinks(DEFAULT_PORT);
    setStatus("Invalid port", "warn", `Port must be between 1024 and 65535. Reset to ${DEFAULT_PORT}.`);
    await chrome.storage.local.set({ pairToken, port: DEFAULT_PORT });
    return;
  }
  await chrome.storage.local.set({ pairToken, port: parsedPort });
  updateOpenPanelLinks(parsedPort);
  runConnectionTest();
});

autoSortToggle.addEventListener("change", async () => {
  await chrome.storage.local.set({ autoSortEnabled: Boolean(autoSortToggle.checked) });
});

if (cleanupExplicitToggle) {
  cleanupExplicitToggle.addEventListener("change", async () => {
    await chrome.storage.local.set({ cleanupExplicitSync: Boolean(cleanupExplicitToggle.checked) });
  });
}

if (cleanupNativeToggle) {
  cleanupNativeToggle.addEventListener("change", async () => {
    await chrome.storage.local.set({ cleanupNativeDownload: Boolean(cleanupNativeToggle.checked) });
  });
}

enableDomainBtn.addEventListener("click", () => {
  if (!activeTabOrigin || !activeTabOrigin.startsWith("https://")) {
    domainMsg.textContent = "Open an HTTPS Brightspace page first.";
    return;
  }
  const originPattern = `${activeTabOrigin}/*`;
  // Call chrome.permissions.request synchronously inside the user gesture handler before any await.
  chrome.permissions.request({ origins: [originPattern] }, (granted) => {
    if (chrome.runtime.lastError) {
      domainMsg.textContent = chrome.runtime.lastError.message || "Permission request failed.";
      return;
    }
    if (!granted) {
      domainMsg.textContent = "Domain permission denied.";
      return;
    }
    chrome.runtime.sendMessage({ type: "BSS_REGISTER_ORIGIN", origin: activeTabOrigin }, (resp) => {
      if (chrome.runtime.lastError || !resp || !resp.ok) {
        domainMsg.textContent = (resp && resp.error) || "Failed to register content script.";
        return;
      }
      domainMsg.textContent = `Enabled on ${resp.origin}. Reload tab to inject buttons.`;
    });
  });
});

chrome.storage.onChanged.addListener((changes, area) => {
  if (area === "local" && changes.syncHistory) {
    renderHistory(changes.syncHistory.newValue || []);
  }
});

init();
