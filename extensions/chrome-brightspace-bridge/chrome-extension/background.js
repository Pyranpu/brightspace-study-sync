"use strict";

const DEFAULT_PORT = 9495;
const MENU_ID = "bss-sync-link";
const MAX_HISTORY = 15;
const STATUS_TIMEOUT_MS = 5000;
const IMPORT_TIMEOUT_MS = 120000;
const ARM_TTL_MS = 15000;
const claimedDownloadIds = new Set();

function pendingUrlKey(urlStr) {
  let hash = 2166136261;
  const s = String(urlStr || "");
  for (let i = 0; i < s.length; i += 1) {
    hash ^= s.charCodeAt(i);
    hash = Math.imul(hash, 16777619);
  }
  return `pending_url_${(hash >>> 0).toString(16)}`;
}

function isValidHttpsOrigin(originStr) {
  try {
    const raw = String(originStr || "").trim();
    const u = new URL(raw);
    return u.protocol === "https:" && u.origin === raw && !u.username && !u.password && Boolean(u.hostname);
  } catch {
    return false;
  }
}

const BLOCKED_PATH_PATTERNS = [
  /\/d2l\/lms\/quizzing\//i,
  /\/d2l\/lms\/survey\//i,
  /\/d2l\/lms\/dropbox\//i,
  /[?&]type=(?:quiz|survey|exam)\b/i,
];

const BLOCKED_DOMAINS = [
  "gradescope.com",
  "crowdmark.com",
  "mobius.cloud",
  "digitaled.com",
  "webwork",
  "pearson.com",
  "mheducation.com",
  "wiley.com",
];

const ASSESSMENT_KEYWORDS = /\b(?:quiz|quizzes|midterm|final\s+exam|exam\b|survey|graded\s+lti|assessment|submission\s+box|dropbox)\b/i;
const LECTURE_MEDIA_KEYWORDS = /\b(?:kaltura|mediaspace|panopto|echo360|lecture\s+recording|video)\b/i;

function isBlockedAssessment(urlStr, titleStr) {
  const raw = String(urlStr || "").trim();
  const low = raw.toLowerCase();
  const title = String(titleStr || "").toLowerCase();
  if (BLOCKED_PATH_PATTERNS.some((re) => re.test(raw))) {
    return true;
  }
  if (BLOCKED_DOMAINS.some((dom) => low.includes(dom))) {
    return true;
  }
  if (low.includes("/lti/")) {
    const combined = `${low} ${title}`;
    if (!LECTURE_MEDIA_KEYWORDS.test(combined)) {
      return true;
    }
  }
  if (ASSESSMENT_KEYWORDS.test(title) && (low.includes("/d2l/lms/") || low.includes("/lti/"))) {
    return true;
  }
  return false;
}

function isBrightspaceHost(urlStr, customOrigins) {
  try {
    const raw = String(urlStr || "").trim().replace(/^blob:/i, "");
    const u = new URL(raw);
    const host = u.hostname.toLowerCase();
    if (host.endsWith(".brightspace.com") || host.endsWith(".d2l.com") || host === "brightspace.com" || host === "d2l.com") {
      return true;
    }
    if (Array.isArray(customOrigins)) {
      return customOrigins.some((origin) => {
        try {
          return new URL(origin).origin === u.origin;
        } catch {
          return false;
        }
      });
    }
    return false;
  } catch {
    return false;
  }
}

function extractOrgUnitId(urlStr) {
  const patterns = [
    /\/d2l\/home\/(\d+)/i,
    /\/d2l\/le\/content\/(\d+)/i,
    /\/d2l\/le\/lessons\/(\d+)/i,
    /\/d2l\/le\/(\d+)/i,
    /[?&]ou=(\d+)/i,
  ];
  for (const re of patterns) {
    const m = String(urlStr || "").match(re);
    if (m && m[1]) {
      return m[1];
    }
  }
  return "";
}

function isCourseHomepageUrl(urlStr) {
  const raw = String(urlStr || "").trim();
  try {
    const u = new URL(raw);
    const normPath = u.pathname.replace(/\/+$/, "");
    const patterns = [
      /^\/d2l\/home(?:\/(\d+))?$/i,
      /^\/d2l\/le\/content\/(\d+)(?:\/Home)?$/i,
      /^\/d2l\/le\/lessons\/(\d+)$/i,
    ];
    for (const re of patterns) {
      const m = normPath.match(re);
      if (m) {
        return { isHomepage: true, orgUnitId: m[1] || "" };
      }
    }
  } catch {
    // Fall through to non-homepage return.
  }
  return { isHomepage: false, orgUnitId: extractOrgUnitId(raw) };
}

function isBrightspaceHtmlWrapperDownload(filename, sourceUrl, finalUrl, mime) {
  const name = String(filename || "").trim();
  const base = name.split(/[\\/]/).pop() || name;
  const isHtmlExt = /\.(?:html?)$/i.test(base);
  const isHtmlMime = String(mime || "").toLowerCase().includes("text/html");
  if (!isHtmlExt && !isHtmlMime) {
    return false;
  }
  const urls = [String(sourceUrl || ""), String(finalUrl || "")];
  const wrapperRe =
    /\/d2l\/home(?:\/\d+)?\/?(?:[?#]|$)|\/d2l\/le\/(?:content|lessons)\/\d+(?:\/Home|\/downloads\/toc)?\/?(?:[?#]|$)|\/d2l\/lp\/auth\/login|\/d2l\/error/i;
  if (urls.some((u) => wrapperRe.test(u))) {
    return true;
  }
  const contentFileRe = /\/content\/enforced\/|\/viewContent\/|\/d2l\/api\/le\//i;
  if (/^home(?:\s*\(\d+\))?\.html?$/i.test(base) && !urls.some((u) => contentFileRe.test(u))) {
    return true;
  }
  return false;
}

async function getConfig() {
  const data = await chrome.storage.local.get({
    pairToken: "",
    port: DEFAULT_PORT,
    autoSortEnabled: false,
    cleanupExplicitSync: true,
    cleanupNativeDownload: false,
    customOrigins: [],
    syncHistory: [],
  });
  const portNum = Number(data.port);
  return {
    pairToken: String(data.pairToken || "").trim(),
    port: Number.isInteger(portNum) && portNum >= 1024 && portNum <= 65535 ? portNum : DEFAULT_PORT,
    autoSortEnabled: Boolean(data.autoSortEnabled),
    cleanupExplicitSync: data.cleanupExplicitSync !== false,
    cleanupNativeDownload: Boolean(data.cleanupNativeDownload),
    customOrigins: Array.isArray(data.customOrigins) ? data.customOrigins : [],
    syncHistory: Array.isArray(data.syncHistory) ? data.syncHistory : [],
  };
}

async function cleanupSyncedDownload(downloadId) {
  let removed = false;
  try {
    if (chrome.downloads && typeof chrome.downloads.removeFile === "function") {
      await chrome.downloads.removeFile(downloadId);
      removed = true;
    }
  } catch {
    // File may already be removed or locked; keep going safely.
  }
  try {
    if (chrome.downloads && typeof chrome.downloads.erase === "function") {
      await chrome.downloads.erase({ id: downloadId });
    }
  } catch {
    // Ignore Chrome download history erase errors.
  }
  return removed;
}

async function appendHistory(entry) {
  const cfg = await getConfig();
  const next = [{ ...entry, timestamp: new Date().toISOString() }, ...cfg.syncHistory].slice(0, MAX_HISTORY);
  await chrome.storage.local.set({ syncHistory: next });
}

async function notifyUser(title, message) {
  try {
    await chrome.notifications.create({
      type: "basic",
      iconUrl: "icons/icon-128.png",
      title,
      message,
    });
  } catch {
    // Notifications may be disabled by OS policy.
  }
}

async function sendTabToast(tabId, message, tone) {
  if (!Number.isInteger(tabId) || tabId < 0) {
    return;
  }
  try {
    await chrome.tabs.sendMessage(tabId, { type: "BSS_TOAST", message, tone });
  } catch {
    // Tab may not have content script loaded.
  }
}

async function setBadge(text, color) {
  try {
    await chrome.action.setBadgeText({ text });
    if (color) {
      await chrome.action.setBadgeBackgroundColor({ color });
    }
  } catch {
    // Ignore badge errors.
  }
}

async function queueSyncDownload(payload, tabId) {
  const url = String(payload && (payload.url || payload.source_url) || "").trim();
  if (!url || !/^https?:\/\//i.test(url)) {
    return { ok: false, error: "Invalid download URL." };
  }
  const titleHint = `${payload.module_title || ""} ${payload.topic_title || ""}`.trim();
  if (isBlockedAssessment(url, titleHint)) {
    return { ok: false, error: "Blocked: quizzes, exams, surveys, and graded LTI links are excluded." };
  }

  const pendingMeta = {
    explicit: true,
    tabId: Number.isInteger(tabId) ? tabId : -1,
    source_url: url,
    page_url: String(payload.page_url || ""),
    org_unit_id: String(payload.org_unit_id || ""),
    course_code: String(payload.course_code || ""),
    course_title: String(payload.course_title || ""),
    module_title: String(payload.module_title || ""),
    topic_title: String(payload.topic_title || ""),
  };
  const urlGuardKey = pendingUrlKey(url);
  await chrome.storage.session.set({ [urlGuardKey]: pendingMeta });

  let downloadId;
  try {
    downloadId = await chrome.downloads.download({
      url,
      conflictAction: "uniquify",
      saveAs: false,
    });
  } catch (err) {
    await chrome.storage.session.remove(urlGuardKey);
    return { ok: false, error: `Download failed: ${err && err.message ? err.message : String(err)}` };
  }

  const key = `pending_dl_${downloadId}`;
  await chrome.storage.session.set({ [key]: pendingMeta });
  await chrome.storage.session.remove(urlGuardKey);

  await setBadge("...", "#1A73E8");
  await syncIfAlreadyComplete(downloadId, key);
  return { ok: true, downloadId, message: "Download queued. Will sync to BSS on completion." };
}

async function claimAndSyncCompletedDownload(downloadId, key) {
  if (claimedDownloadIds.has(downloadId)) {
    return false;
  }
  claimedDownloadIds.add(downloadId);
  try {
    const stored = await chrome.storage.session.get(key);
    const meta = stored && stored[key];
    if (!meta) {
      return false;
    }
    await chrome.storage.session.remove(key);
    await syncCompletedDownload(downloadId, meta);
    return true;
  } finally {
    claimedDownloadIds.delete(downloadId);
  }
}

async function syncIfAlreadyComplete(downloadId, key) {
  if (!chrome.downloads || typeof chrome.downloads.search !== "function") {
    return false;
  }
  let results = [];
  try {
    results = await chrome.downloads.search({ id: downloadId });
  } catch {
    return false;
  }
  const found = results && results[0];
  if (!found || found.state !== "complete") {
    return false;
  }
  return claimAndSyncCompletedDownload(downloadId, key);
}

async function syncCompletedDownload(downloadId, meta) {
  const cfg = await getConfig();
  if (!cfg.pairToken) {
    const msg = "Pair your extension token in Settings -> Chrome Extension Bridge first.";
    await setBadge("!", "#F59E0B");
    await notifyUser("BSS Pairing Needed", msg);
    await sendTabToast(meta.tabId, msg, "warn");
    await appendHistory({ status: "unpaired", filename: "", message: msg });
    return;
  }

  let results = [];
  try {
    results = await chrome.downloads.search({ id: downloadId });
  } catch {
    return;
  }
  const item = results && results[0];
  if (!item || !item.filename || (item.state && item.state !== "complete")) {
    return;
  }

  const body = {
    file_path: item.filename,
    source_url: meta.source_url || item.finalUrl || item.url || "",
    org_unit_id: meta.org_unit_id || "",
    course_code: meta.course_code || "",
    course_title: meta.course_title || "",
    module_title: meta.module_title || "",
    topic_title: meta.topic_title || "",
  };

  if (isBlockedAssessment(body.source_url, `${body.module_title} ${body.topic_title} ${item.filename}`)) {
    const msg = "Skipped excluded assessment download.";
    await sendTabToast(meta.tabId, msg, "warn");
    await appendHistory({ status: "blocked", filename: item.filename, message: msg });
    return;
  }

  if (
    isBrightspaceHtmlWrapperDownload(
      item.filename,
      body.source_url,
      item.finalUrl || item.url || "",
      item.mime || ""
    )
  ) {
    const msg =
      "Skipped Brightspace HTML page (not a course file). Open the course -> Content -> Table of Contents -> Download.";
    await setBadge("!", "#EF4444");
    await notifyUser("BSS Sync Skipped", msg);
    await sendTabToast(meta.tabId, msg, "warn");
    await appendHistory({ status: "error", filename: item.filename, message: msg });
    return;
  }

  const endpoint = `http://127.0.0.1:${cfg.port}/api/extension/import`;
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), IMPORT_TIMEOUT_MS);
  try {
    const resp = await fetch(endpoint, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-BSS-Extension-Token": cfg.pairToken,
      },
      body: JSON.stringify(body),
      signal: controller.signal,
    });

    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) {
      const errMsg = data.error || `Study Panel rejected import (HTTP ${resp.status}).`;
      await setBadge("!", "#EF4444");
      await notifyUser("BSS Sync Rejected", errMsg);
      await sendTabToast(meta.tabId, errMsg, "err");
      await appendHistory({ status: "error", filename: item.filename, message: errMsg });
      return;
    }

    const shortName = item.filename.split(/[\\/]/).pop() || item.filename;
    const isExplicit = Boolean(meta && meta.explicit);
    const shouldCleanup = isExplicit ? cfg.cleanupExplicitSync : cfg.cleanupNativeDownload;
    let cleaned = false;
    if (shouldCleanup) {
      cleaned = await cleanupSyncedDownload(downloadId);
    }
    const cleanSuffix = cleaned ? " (removed from Downloads)" : "";

    if (data.status === "duplicate_skipped") {
      const msg = `Already synced (SHA-256 duplicate): ${shortName}${cleanSuffix}`;
      await setBadge("DUP", "#6B7280");
      await notifyUser("BSS Duplicate Skipped", msg);
      await sendTabToast(meta.tabId, msg, "ok");
      await appendHistory({ status: "duplicate_skipped", filename: shortName, course: data.course_code || "", message: msg });
    } else {
      const dest = data.category ? `${data.course_code || "course"}/${data.category}` : (data.course_code || "Study Panel");
      const msg = `Synced ${shortName} to ${dest}.${cleanSuffix}`;
      await setBadge("OK", "#22C55E");
      await notifyUser("Synced to BSS", msg);
      await sendTabToast(meta.tabId, msg, "ok");
      await appendHistory({ status: "imported", filename: shortName, course: data.course_code || "", message: msg });
    }
  } catch {
    const msg = `Study Panel offline on 127.0.0.1:${cfg.port}. Open the Study Panel and try again.`;
    await setBadge("OFF", "#6B7280");
    await notifyUser("BSS Study Panel Offline", msg);
    await sendTabToast(meta.tabId, msg, "warn");
    await appendHistory({ status: "offline", filename: item.filename, message: msg });
  } finally {
    clearTimeout(timeoutId);
  }
}

async function testConnection() {
  const cfg = await getConfig();
  if (!cfg.pairToken) {
    return { ok: false, error: "No pair token saved yet." };
  }
  const url = `http://127.0.0.1:${cfg.port}/api/extension/status`;
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), STATUS_TIMEOUT_MS);
  try {
    const resp = await fetch(url, {
      method: "GET",
      headers: { "X-BSS-Extension-Token": cfg.pairToken },
      signal: controller.signal,
    });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) {
      return { ok: false, error: data.error || `HTTP ${resp.status}` };
    }
    return { ok: true, data };
  } catch {
    return { ok: false, error: `Panel offline on 127.0.0.1:${cfg.port}` };
  } finally {
    clearTimeout(timeoutId);
  }
}

chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.removeAll(() => {
    chrome.contextMenus.create({
      id: MENU_ID,
      title: "Sync link to Brightspace Study Sync",
      contexts: ["link"],
    });
  });
});

chrome.contextMenus.onClicked.addListener(async (info, tab) => {
  if (info.menuItemId !== MENU_ID || !info.linkUrl) {
    return;
  }
  const tabId = tab && Number.isInteger(tab.id) ? tab.id : -1;
  const ctxKey = `tab_ctx_${tabId}`;
  const targetKey = `ctx_target_${tabId}`;
  const stored = tabId >= 0 ? await chrome.storage.session.get([ctxKey, targetKey]) : {};
  const ctx = (stored && stored[ctxKey]) || {};
  const rawTarget = (stored && stored[targetKey]) || null;

  const linkInfo = isCourseHomepageUrl(info.linkUrl);
  if (linkInfo.isHomepage) {
    const msg =
      "Course homepage links cannot be downloaded directly. Open the course -> Content -> Table of Contents, then click Sync to BSS next to Download.";
    await notifyUser("BSS Sync Skipped", msg);
    await sendTabToast(tabId, msg, "warn");
    return;
  }

  const targetFresh = Boolean(rawTarget && Date.now() - Number(rawTarget.ts || 0) <= ARM_TTL_MS);
  const matchedTarget =
    targetFresh &&
    (rawTarget.url === info.linkUrl ||
      (linkInfo.orgUnitId && rawTarget.org_unit_id && rawTarget.org_unit_id === linkInfo.orgUnitId))
      ? rawTarget
      : null;

  const linkOu = linkInfo.orgUnitId || (matchedTarget && matchedTarget.org_unit_id) || "";
  const tabMatchesLink = Boolean(linkOu && ctx.org_unit_id && ctx.org_unit_id === linkOu);

  const payload = linkOu
    ? {
        url: info.linkUrl,
        source_url: info.linkUrl,
        page_url: info.pageUrl || ctx.url || "",
        org_unit_id: linkOu,
        course_code: (matchedTarget && matchedTarget.course_code) || (tabMatchesLink ? ctx.course_code : "") || "",
        course_title: (matchedTarget && matchedTarget.course_title) || (tabMatchesLink ? ctx.course_title : "") || "",
        module_title: tabMatchesLink ? (ctx.module_title || "") : "",
        topic_title: (matchedTarget && matchedTarget.label) || info.selectionText || (tabMatchesLink ? ctx.topic_title : "") || "",
      }
    : {
        url: info.linkUrl,
        source_url: info.linkUrl,
        page_url: info.pageUrl || ctx.url || "",
        org_unit_id: (matchedTarget && matchedTarget.org_unit_id) || ctx.org_unit_id || "",
        course_code: (matchedTarget && matchedTarget.course_code) || ctx.course_code || "",
        course_title: (matchedTarget && matchedTarget.course_title) || ctx.course_title || "",
        module_title: ctx.module_title || "",
        topic_title: (matchedTarget && matchedTarget.label) || info.selectionText || ctx.topic_title || "",
      };

  const res = await queueSyncDownload(payload, tabId);
  if (res.ok) {
    await notifyUser("BSS Sync Queued", res.message);
    await sendTabToast(tabId, res.message, "ok");
  } else {
    await notifyUser("BSS Sync Blocked", res.error);
    await sendTabToast(tabId, res.error, "warn");
  }
});

async function consumeArmedTabIntent(activeTabId, nowMs, urlOu = "") {
  const all = await chrome.storage.session.get(null);
  if (!all || typeof all !== "object") {
    return null;
  }
  const expiredKeys = [];
  let chosenKey = "";
  let chosenMeta = null;
  const preferredKey = Number.isInteger(activeTabId) && activeTabId >= 0 ? `pending_tab_${activeTabId}` : "";
  const targetOu = String(urlOu || "").trim();

  for (const [k, v] of Object.entries(all)) {
    if (!k.startsWith("pending_tab_")) {
      continue;
    }
    const expiresAt = v && typeof v.expiresAt === "number" ? v.expiresAt : 0;
    if (!v || expiresAt < nowMs) {
      expiredKeys.push(k);
      continue;
    }
    const entryOu = String(v.org_unit_id || "").trim();
    if (k === preferredKey) {
      if (!targetOu || !entryOu || entryOu === targetOu) {
        chosenKey = k;
        chosenMeta = v;
      }
    } else if (targetOu && entryOu && entryOu === targetOu && !chosenMeta) {
      chosenKey = k;
      chosenMeta = v;
    }
  }
  if (expiredKeys.length > 0) {
    await chrome.storage.session.remove(expiredKeys);
  }
  if (!chosenKey || !chosenMeta) {
    return null;
  }
  await chrome.storage.session.remove(chosenKey);
  return chosenMeta;
}

chrome.downloads.onCreated.addListener(async (item) => {
  const cfg = await getConfig();
  const key = `pending_dl_${item.id}`;
  const rawUrl = item.url || "";
  const finalUrl = item.finalUrl || "";
  const srcUrl = finalUrl || rawUrl;
  const rawGuardKey = rawUrl ? pendingUrlKey(rawUrl) : "";
  const finalGuardKey = finalUrl && finalUrl !== rawUrl ? pendingUrlKey(finalUrl) : "";
  const lookupKeys = [key];
  if (rawGuardKey) lookupKeys.push(rawGuardKey);
  if (finalGuardKey) lookupKeys.push(finalGuardKey);
  const existing = await chrome.storage.session.get(lookupKeys);
  const matchedGuard = existing && ((rawGuardKey && existing[rawGuardKey]) || (finalGuardKey && existing[finalGuardKey]));
  if (existing && (existing[key] || matchedGuard)) {
    if (!existing[key] && matchedGuard) {
      await chrome.storage.session.set({ [key]: matchedGuard });
      await syncIfAlreadyComplete(item.id, key);
    }
    return;
  }

  let matchedCtx = {};
  let matchedTabId = -1;
  try {
    const [activeTab] = await chrome.tabs.query({ active: true, lastFocusedWindow: true });
    if (activeTab && Number.isInteger(activeTab.id)) {
      matchedTabId = activeTab.id;
    }
  } catch {
    // Ignore tab query errors.
  }

  const refUrl = item.referrer || "";
  const urlOu = extractOrgUnitId(srcUrl) || extractOrgUnitId(refUrl);
  const fromBrightspace =
    isBrightspaceHost(srcUrl, cfg.customOrigins) || isBrightspaceHost(refUrl, cfg.customOrigins);

  const armedMeta = fromBrightspace ? await consumeArmedTabIntent(matchedTabId, Date.now(), urlOu) : null;
  if (armedMeta) {
    const armedTitle = `${armedMeta.module_title || ""} ${armedMeta.topic_title || ""} ${item.filename || ""}`.trim();
    if (
      isBlockedAssessment(srcUrl, item.filename || "") ||
      isBlockedAssessment(armedMeta.page_url || "", armedTitle)
    ) {
      return;
    }
    const armedMismatch = Boolean(urlOu && armedMeta.org_unit_id && armedMeta.org_unit_id !== urlOu);
    await chrome.storage.session.set({
      [key]: {
        explicit: true,
        tabId: Number.isInteger(armedMeta.tabId) ? armedMeta.tabId : matchedTabId,
        source_url: srcUrl,
        page_url: refUrl || armedMeta.page_url || "",
        org_unit_id: urlOu || armedMeta.org_unit_id || "",
        course_code: armedMismatch ? "" : (armedMeta.course_code || ""),
        course_title: armedMismatch ? "" : (armedMeta.course_title || ""),
        module_title: armedMismatch ? "" : (armedMeta.module_title || ""),
        topic_title: armedMismatch ? "" : (armedMeta.topic_title || ""),
      },
    });
    await syncIfAlreadyComplete(item.id, key);
    return;
  }

  if (!cfg.autoSortEnabled) {
    return;
  }
  if (!fromBrightspace) {
    return;
  }
  if (isBlockedAssessment(srcUrl, item.filename || "")) {
    return;
  }

  if (matchedTabId >= 0) {
    try {
      const ctxKey = `tab_ctx_${matchedTabId}`;
      const stored = await chrome.storage.session.get(ctxKey);
      if (stored && stored[ctxKey]) {
        matchedCtx = stored[ctxKey];
      }
    } catch {
      // Ignore session read errors.
    }
  }

  const ctxMismatch = Boolean(urlOu && matchedCtx.org_unit_id && matchedCtx.org_unit_id !== urlOu);
  await chrome.storage.session.set({
    [key]: {
      tabId: matchedTabId,
      source_url: srcUrl,
      page_url: refUrl || matchedCtx.url || "",
      org_unit_id: urlOu || matchedCtx.org_unit_id || "",
      course_code: ctxMismatch ? "" : (matchedCtx.course_code || ""),
      course_title: ctxMismatch ? "" : (matchedCtx.course_title || ""),
      module_title: ctxMismatch ? "" : (matchedCtx.module_title || ""),
      topic_title: ctxMismatch ? "" : (matchedCtx.topic_title || ""),
    },
  });
  await syncIfAlreadyComplete(item.id, key);
});

chrome.downloads.onChanged.addListener(async (delta) => {
  if (!delta || !delta.state || !delta.state.current) {
    return;
  }
  const key = `pending_dl_${delta.id}`;
  if (delta.state.current === "interrupted") {
    const stored = await chrome.storage.session.get(key);
    const meta = stored && stored[key];
    await chrome.storage.session.remove(key);
    if (meta) {
      const msg =
        "Download failed on Brightspace (file not available at that link). Open the course and use Sync to BSS next to Download.";
      await setBadge("!", "#EF4444");
      await sendTabToast(meta.tabId, msg, "warn");
      await appendHistory({ status: "error", filename: "", message: msg });
    }
    return;
  }
  if (delta.state.current !== "complete") {
    return;
  }
  await claimAndSyncCompletedDownload(delta.id, key);
});

chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (!msg || typeof msg !== "object") {
    return false;
  }
  if (sender && sender.id && sender.id !== chrome.runtime.id) {
    return false;
  }

  if (msg.type === "BSS_CONTEXT_TARGET") {
    const tabId = sender && sender.tab && Number.isInteger(sender.tab.id) ? sender.tab.id : -1;
    if (tabId >= 0 && msg.target && typeof msg.target === "object") {
      const targetKey = `ctx_target_${tabId}`;
      const t = msg.target;
      chrome.storage.session
        .set({
          [targetKey]: {
            url: String(t.url || ""),
            org_unit_id: String(t.org_unit_id || "") || extractOrgUnitId(t.url || ""),
            course_code: String(t.course_code || ""),
            course_title: String(t.course_title || ""),
            label: String(t.label || ""),
            ts: Date.now(),
          },
        })
        .then(() => sendResponse({ ok: true }));
      return true;
    }
    sendResponse({ ok: false });
    return false;
  }

  if (msg.type === "BSS_TAB_CONTEXT") {
    const tabId = sender && sender.tab && Number.isInteger(sender.tab.id) ? sender.tab.id : -1;
    if (tabId >= 0 && msg.context && typeof msg.context === "object") {
      const ctxKey = `tab_ctx_${tabId}`;
      const isSubframe = Boolean(sender && Number.isInteger(sender.frameId) && sender.frameId > 0);
      chrome.storage.session.get(ctxKey).then((stored) => {
        const prev = (stored && stored[ctxKey] && typeof stored[ctxKey] === "object") ? stored[ctxKey] : {};
        const incoming = msg.context;
        const incomingOu = String(incoming.org_unit_id || "") || extractOrgUnitId(incoming.url || "");
        const replaceCourse = !isSubframe && (!incomingOu || (Boolean(prev.org_unit_id) && prev.org_unit_id !== incomingOu));
        const merged = isSubframe
          ? {
              url: prev.url || incoming.url || "",
              org_unit_id: prev.org_unit_id || incomingOu || "",
              course_code: prev.course_code || incoming.course_code || "",
              course_title: prev.course_title || incoming.course_title || "",
              module_title: incoming.module_title || prev.module_title || "",
              topic_title: incoming.topic_title || prev.topic_title || "",
            }
          : replaceCourse
            ? {
                url: incoming.url || "",
                org_unit_id: incomingOu,
                course_code: incomingOu ? (incoming.course_code || "") : "",
                course_title: incomingOu ? (incoming.course_title || "") : "",
                module_title: incoming.module_title || "",
                topic_title: incoming.topic_title || "",
              }
            : {
                url: incoming.url || prev.url || "",
                org_unit_id: incomingOu || prev.org_unit_id || "",
                course_code: incoming.course_code || prev.course_code || "",
                course_title: incoming.course_title || prev.course_title || "",
                module_title: incoming.module_title || prev.module_title || "",
                topic_title: incoming.topic_title || prev.topic_title || "",
              };
        return chrome.storage.session.set({ [ctxKey]: merged });
      }).then(() => {
        sendResponse({ ok: true });
      });
      return true;
    }
    sendResponse({ ok: false });
    return false;
  }

  if (msg.type === "BSS_ARM_NEXT_DOWNLOAD") {
    const tabId = sender && sender.tab && Number.isInteger(sender.tab.id) ? sender.tab.id : -1;
    if (tabId < 0) {
      sendResponse({ ok: false, error: "Invalid tab context." });
      return false;
    }
    const payload = msg.payload && typeof msg.payload === "object" ? msg.payload : {};
    const pageUrl = String(payload.page_url || payload.url || (sender.tab && sender.tab.url) || "");
    const titleHint = `${payload.module_title || ""} ${payload.topic_title || ""}`.trim();
    if (isBlockedAssessment(pageUrl, titleHint)) {
      sendResponse({ ok: false, error: "Blocked: quizzes, exams, surveys, and graded LTI links are excluded." });
      return false;
    }
    const ctxKey = `tab_ctx_${tabId}`;
    chrome.storage.session
      .get(ctxKey)
      .then((stored) => {
        const tabCtx = (stored && stored[ctxKey] && typeof stored[ctxKey] === "object") ? stored[ctxKey] : {};
        return chrome.storage.session.set({
          [`pending_tab_${tabId}`]: {
            armed: true,
            expiresAt: Date.now() + ARM_TTL_MS,
            tabId,
            page_url: pageUrl,
            org_unit_id: String(payload.org_unit_id || tabCtx.org_unit_id || ""),
            course_code: String(payload.course_code || tabCtx.course_code || ""),
            course_title: String(payload.course_title || tabCtx.course_title || ""),
            module_title: String(payload.module_title || tabCtx.module_title || ""),
            topic_title: String(payload.topic_title || tabCtx.topic_title || ""),
          },
        });
      })
      .then(() => sendResponse({ ok: true, expiresInMs: ARM_TTL_MS }))
      .catch((err) => sendResponse({ ok: false, error: err && err.message ? err.message : String(err) }));
    return true;
  }

  if (msg.type === "BSS_SYNC_DOWNLOAD") {
    const tabId = sender && sender.tab && Number.isInteger(sender.tab.id) ? sender.tab.id : -1;
    queueSyncDownload(msg.payload || {}, tabId).then(sendResponse);
    return true;
  }

  if (msg.type === "BSS_TEST_CONNECTION") {
    if (sender && sender.tab) {
      sendResponse({ ok: false, error: "Forbidden sender context." });
      return false;
    }
    testConnection().then(sendResponse);
    return true;
  }

  if (msg.type === "BSS_REGISTER_ORIGIN") {
    if (sender && sender.tab) {
      sendResponse({ ok: false, error: "Forbidden sender context." });
      return false;
    }
    (async () => {
      const origin = String(msg.origin || "").trim();
      if (!isValidHttpsOrigin(origin)) {
        sendResponse({ ok: false, error: "Invalid HTTPS origin." });
        return;
      }
      const matchPattern = `${origin}/*`;
      const scriptId = `bss-custom-${origin.replace(/[^a-z0-9]/gi, "-").toLowerCase().slice(0, 40)}`;
      try {
        const existing = await chrome.scripting.getRegisteredContentScripts({ ids: [scriptId] });
        if (!existing || existing.length === 0) {
          await chrome.scripting.registerContentScripts([
            {
              id: scriptId,
              matches: [matchPattern],
              js: ["content.js"],
              allFrames: true,
              runAt: "document_idle",
              persistAcrossSessions: true,
            },
          ]);
        }
        const cfg = await getConfig();
        const origins = Array.from(new Set([...cfg.customOrigins, origin]));
        await chrome.storage.local.set({ customOrigins: origins });
        sendResponse({ ok: true, origin });
      } catch (err) {
        sendResponse({ ok: false, error: err && err.message ? err.message : String(err) });
      }
    })();
    return true;
  }

  return false;
});
