(() => {
  "use strict";

  if (window.__bssBridgeInjected) {
    return;
  }
  window.__bssBridgeInjected = true;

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

  const INJECTED_ATTR = "data-bss-bridge-attached";
  const BRIDGE_UI_ATTR = "data-bss-bridge-ui";
  const ANCHOR_SELECTOR =
    "a[href*='/content/'][href*='download'], a[href*='Download'], a[href*='/d2l/le/content/'][download], a.d2l-link[href$='.zip'], a.d2l-link[href$='.pdf'], a.d2l-link[href$='.pptx'], a.d2l-link[href$='.docx'], a.d2l-link[href$='.xlsx']";
  const BUTTON_SELECTOR = "button, d2l-button, d2l-button-subtle, d2l-button-icon";
  const observedRoots = new WeakSet();
  let mutationObserver = null;
  let lastReportedUrl = "";
  let toastHost = null;
  let toastRoot = null;
  let toastTimer = null;
  let rafPending = false;
  let observerTimer = null;

  function isBlockedUrl(urlStr, labelText) {
    const raw = String(urlStr || "").trim();
    const low = raw.toLowerCase();
    const label = String(labelText || "").toLowerCase();

    if (BLOCKED_PATH_PATTERNS.some((re) => re.test(raw))) {
      return true;
    }
    if (BLOCKED_DOMAINS.some((dom) => low.includes(dom))) {
      return true;
    }
    if (low.includes("/lti/")) {
      const combined = `${low} ${label}`;
      if (!LECTURE_MEDIA_KEYWORDS.test(combined)) {
        return true;
      }
    }
    if (ASSESSMENT_KEYWORDS.test(label) && (low.includes("/d2l/lms/") || low.includes("/lti/"))) {
      return true;
    }
    return false;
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

  function extractCourseCodeFromText(text) {
    const m = String(text || "").match(/\b([A-Z]{2,5}\s*-?\s*\d{3,5}[A-Z]?)\b/);
    return m ? m[1].replace(/\s+/g, "") : "";
  }

  function extractCourseInfo() {
    const url = window.location.href;
    const orgUnitId = extractOrgUnitId(url);
    const navLink =
      document.querySelector(".d2l-navigation-s-link[href*='/d2l/home/']") ||
      document.querySelector("header a[href*='/d2l/home/']");
    const courseTitleRaw = (
      (navLink && navLink.textContent) ||
      document.title.split(" - ")[0] ||
      ""
    ).replace(/\s+/g, " ").trim();

    const courseCode = extractCourseCodeFromText(courseTitleRaw);

    const headingEl =
      document.querySelector(".d2l-page-title") ||
      document.querySelector("h1.d2l-heading") ||
      document.querySelector("main h1");
    const moduleTitle = (headingEl && headingEl.textContent || "").replace(/\s+/g, " ").trim();

    const breadcrumbEls = Array.from(
      document.querySelectorAll(".d2l-breadcrumbs-item, [role='navigation'] ol li")
    );
    const topicTitle = breadcrumbEls.length
      ? breadcrumbEls[breadcrumbEls.length - 1].textContent.replace(/\s+/g, " ").trim()
      : moduleTitle;

    return {
      url,
      org_unit_id: orgUnitId,
      course_code: courseCode,
      course_title: courseTitleRaw.slice(0, 160),
      module_title: moduleTitle.slice(0, 160),
      topic_title: topicTitle.slice(0, 160),
    };
  }

  function isTopFrame() {
    try {
      return window === window.top;
    } catch {
      return false;
    }
  }

  function reportTabContext() {
    try {
      const ctx = extractCourseInfo();
      lastReportedUrl = ctx.url;
      if (!isTopFrame() && !ctx.org_unit_id && !ctx.course_code && !ctx.module_title && !ctx.topic_title) {
        return;
      }
      if (isTopFrame() && !ctx.url) {
        return;
      }
      chrome.runtime.sendMessage({ type: "BSS_TAB_CONTEXT", context: ctx }, () => {
        void chrome.runtime.lastError;
      });
    } catch {
      // Ignore extension context invalidation after reload.
    }
  }

  function findContextAnchor(evt) {
    if (evt && typeof evt.composedPath === "function") {
      for (const node of evt.composedPath()) {
        if (node && node.nodeType === 1 && String(node.tagName || "").toUpperCase() === "A") {
          const href = node.getAttribute && node.getAttribute("href");
          if (href) {
            return node;
          }
        }
      }
    }
    return evt && evt.target ? closestDeep(evt.target, "a[href]") : null;
  }

  function cleanElementText(el) {
    if (!el) {
      return "";
    }
    const parts = [
      el.getAttribute && el.getAttribute("aria-label"),
      el.getAttribute && el.getAttribute("title"),
      el.getAttribute && el.getAttribute("text"),
      el.textContent,
    ];
    for (const raw of parts) {
      const cleaned = String(raw || "").replace(/\s+/g, " ").trim();
      if (cleaned) {
        return cleaned;
      }
    }
    return "";
  }

  if (typeof document.addEventListener === "function") {
    document.addEventListener(
      "contextmenu",
      (evt) => {
        try {
          const anchor = findContextAnchor(evt);
          if (!anchor) {
            return;
          }
          const absUrl = resolveUrl(anchor.getAttribute("href") || "");
          if (!absUrl) {
            return;
          }
          const orgUnitId = extractOrgUnitId(absUrl);
          const anchorText = cleanElementText(anchor);
          let courseCode = extractCourseCodeFromText(anchorText);
          let courseTitle = anchorText;
          if (!courseCode) {
            const card = closestDeep(
              anchor,
              "d2l-enrollment-card, d2l-card, [class*='course-card'], [class*='enrollment'], li, article"
            );
            const cardText = cleanElementText(card);
            if (cardText) {
              courseCode = extractCourseCodeFromText(cardText);
              courseTitle = cardText;
            }
          }
          chrome.runtime.sendMessage(
            {
              type: "BSS_CONTEXT_TARGET",
              target: {
                url: absUrl,
                org_unit_id: orgUnitId,
                course_code: courseCode,
                course_title: String(courseTitle || "").slice(0, 160),
                label: String(anchorText || "").slice(0, 160),
                ts: Date.now(),
              },
            },
            () => {
              void chrome.runtime.lastError;
            }
          );
        } catch {
          // Ignore extension context invalidation after reload.
        }
      },
      true
    );
  }

  function ensureToast() {
    if (toastHost && toastRoot && document.body && document.body.contains(toastHost)) {
      return toastRoot;
    }
    if (!document.body) {
      return null;
    }
    toastHost = document.createElement("div");
    toastHost.id = "bss-bridge-toast-host";
    toastHost.setAttribute(BRIDGE_UI_ATTR, "1");
    toastHost.style.position = "fixed";
    toastHost.style.bottom = "18px";
    toastHost.style.right = "18px";
    toastHost.style.zIndex = "2147483646";
    toastHost.style.pointerEvents = "none";
    toastRoot = toastHost.attachShadow({ mode: "open" });

    const style = document.createElement("style");
    style.textContent = [
      ".toast{",
      "font-family:system-ui,-apple-system,Segoe UI,Roboto,Arial,sans-serif;",
      "font-size:12px;line-height:1.4;font-weight:500;",
      "padding:8px 12px;border-radius:8px;",
      "background:#16181d;color:#f8fafc;",
      "border:1px solid rgba(255,255,255,0.16);",
      "box-shadow:0 8px 24px rgba(0,0,0,0.35);",
      "opacity:0;transform:translateY(6px);",
      "transition:opacity 160ms ease,transform 160ms ease;",
      "max-width:320px;",
      "}",
      ".toast.show{opacity:1;transform:translateY(0);}",
      ".toast.ok{border-color:#22c55e;}",
      ".toast.warn{border-color:#f59e0b;}",
      ".toast.err{border-color:#ef4444;}",
    ].join("");
    const box = document.createElement("div");
    box.className = "toast";
    toastRoot.append(style, box);
    document.body.appendChild(toastHost);
    return toastRoot;
  }

  function showToast(message, tone = "ok") {
    const root = ensureToast();
    if (!root) {
      return;
    }
    const box = root.querySelector(".toast");
    if (!box) {
      return;
    }
    box.textContent = String(message || "");
    box.className = `toast show ${tone}`;
    if (toastTimer) {
      clearTimeout(toastTimer);
    }
    toastTimer = setTimeout(() => {
      box.className = "toast";
    }, 3600);
  }

  function createSyncButton(getPayload, options = {}) {
    const nativeButton = options && options.nativeButton ? options.nativeButton : null;
    const host = document.createElement("span");
    host.setAttribute(BRIDGE_UI_ATTR, "1");
    host.style.display = "inline-flex";
    host.style.alignItems = "center";
    host.style.marginLeft = "6px";
    host.style.verticalAlign = "middle";

    const shadow = host.attachShadow({ mode: "open" });
    const style = document.createElement("style");
    style.textContent = [
      "button{",
      "appearance:none;cursor:pointer;",
      "font-family:system-ui,-apple-system,Segoe UI,Roboto,Arial,sans-serif;",
      "font-size:11px;font-weight:600;line-height:1;",
      "padding:4px 8px;border-radius:6px;",
      "border:1px solid #1a73e8;",
      "background:#ffffff;color:#1a73e8;",
      "transition:background 120ms ease,color 120ms ease,opacity 120ms ease;",
      "white-space:nowrap;",
      "}",
      "button:hover{background:#1a73e8;color:#ffffff;}",
      "button:disabled{opacity:0.6;cursor:default;}",
    ].join("");

    const btn = document.createElement("button");
    btn.type = "button";
    btn.textContent = "Sync to BSS";
    btn.title = "Download and sync this file to Brightspace Study Sync";

    btn.addEventListener("click", (evt) => {
      evt.preventDefault();
      evt.stopPropagation();
      const payload = getPayload() || {};

      if (nativeButton) {
        const pageUrl = String(payload.page_url || payload.url || window.location.href);
        if (isBlockedUrl(pageUrl, `${payload.module_title || ""} ${payload.topic_title || ""}`)) {
          showToast("Blocked: assessments and graded LTI links are excluded.", "warn");
          return;
        }
        btn.disabled = true;
        btn.textContent = "Arming...";
        showToast("Arming download sync for Brightspace Study Sync...", "ok");
        try {
          chrome.runtime.sendMessage(
            {
              type: "BSS_ARM_NEXT_DOWNLOAD",
              payload: {
                page_url: pageUrl,
                org_unit_id: payload.org_unit_id || "",
                course_code: payload.course_code || "",
                course_title: payload.course_title || "",
                module_title: payload.module_title || "",
                topic_title: payload.topic_title || "",
              },
            },
            (resp) => {
              btn.disabled = false;
              btn.textContent = "Sync to BSS";
              if (chrome.runtime.lastError || !resp) {
                showToast("Extension unavailable. Reload the tab after updating.", "err");
                return;
              }
              if (!resp.ok) {
                showToast(resp.error || "Sync request rejected.", "warn");
                return;
              }
              showToast("Armed sync. Starting Brightspace download...", "ok");
              if (typeof nativeButton.click === "function") {
                nativeButton.click();
              }
            }
          );
        } catch {
          btn.disabled = false;
          btn.textContent = "Sync to BSS";
          showToast("Unable to reach background worker.", "err");
        }
        return;
      }

      if (!payload.url) {
        showToast("Could not resolve a download URL for this item.", "warn");
        return;
      }
      if (isBlockedUrl(payload.url, payload.topic_title)) {
        showToast("Blocked: assessments and graded LTI links are excluded.", "warn");
        return;
      }
      btn.disabled = true;
      btn.textContent = "Queuing...";
      showToast("Queuing download for Brightspace Study Sync...", "ok");

      try {
        chrome.runtime.sendMessage({ type: "BSS_SYNC_DOWNLOAD", payload }, (resp) => {
          btn.disabled = false;
          btn.textContent = "Sync to BSS";
          if (chrome.runtime.lastError || !resp) {
            showToast("Extension unavailable. Reload the tab after updating.", "err");
            return;
          }
          if (!resp.ok) {
            showToast(resp.error || "Sync request rejected.", "warn");
            return;
          }
          showToast(resp.message || "Download queued. Sorting automatically on completion.", "ok");
        });
      } catch {
        btn.disabled = false;
        btn.textContent = "Sync to BSS";
        showToast("Unable to reach background worker.", "err");
      }
    });

    shadow.append(style, btn);
    return host;
  }

  function resolveUrl(href) {
    try {
      return new URL(href, window.location.href).href;
    } catch {
      return "";
    }
  }

  function observeRoot(root) {
    if (!root || !mutationObserver || observedRoots.has(root)) {
      return;
    }
    observedRoots.add(root);
    try {
      mutationObserver.observe(root, { childList: true, subtree: true });
    } catch {
      // Ignore roots that cannot be observed in limited environments.
    }
  }

  function collectOpenRoots(startRoot) {
    const roots = [];
    const seen = new Set();
    const queue = [startRoot];
    while (queue.length > 0) {
      const root = queue.shift();
      if (!root || seen.has(root)) {
        continue;
      }
      seen.add(root);
      roots.push(root);
      if (root !== document) {
        observeRoot(root);
      }
      if (typeof root.querySelectorAll !== "function") {
        continue;
      }
      const all = Array.from(root.querySelectorAll("*"));
      for (const el of all) {
        if (isBridgeUiNode(el)) {
          continue;
        }
        if (el.shadowRoot && !seen.has(el.shadowRoot)) {
          queue.push(el.shadowRoot);
        }
      }
    }
    return roots;
  }

  function closestDeep(el, selector) {
    let curr = el;
    while (curr && curr.nodeType === 1) {
      if (typeof curr.closest === "function") {
        const hit = curr.closest(selector);
        if (hit) {
          return hit;
        }
      }
      const root = typeof curr.getRootNode === "function" ? curr.getRootNode() : null;
      curr = root && root.host ? root.host : null;
    }
    return null;
  }

  function getButtonLabel(el) {
    const parts = [
      el.getAttribute && el.getAttribute("aria-label"),
      el.getAttribute && el.getAttribute("title"),
      el.getAttribute && el.getAttribute("text"),
      el.textContent,
    ];
    for (const raw of parts) {
      const cleaned = String(raw || "").replace(/\s+/g, " ").trim();
      if (cleaned) {
        return cleaned;
      }
    }
    return "";
  }

  function isDownloadButton(el) {
    const icon = String((el.getAttribute && el.getAttribute("icon")) || "");
    if (/download/i.test(icon)) {
      return true;
    }
    const candidates = [
      el.getAttribute && el.getAttribute("aria-label"),
      el.getAttribute && el.getAttribute("title"),
      el.getAttribute && el.getAttribute("text"),
      el.textContent,
    ];
    for (const raw of candidates) {
      const txt = String(raw || "").replace(/\s+/g, " ").trim();
      if (!txt) {
        continue;
      }
      if (/^download(?:\s+(?:all|zip|file|this|as|pdf|document|table of contents))?$/i.test(txt)) {
        return true;
      }
      if (/\bdownload\b/i.test(txt) && txt.length <= 40) {
        return true;
      }
    }
    return false;
  }

  function insertAfterElement(target, node) {
    if (typeof target.insertAdjacentElement === "function") {
      target.insertAdjacentElement("afterend", node);
      return;
    }
    if (target.parentNode && typeof target.parentNode.insertBefore === "function") {
      target.parentNode.insertBefore(node, target.nextSibling || null);
    }
  }

  function scanAndInject() {
    if (window.location.href !== lastReportedUrl) {
      reportTabContext();
    }
    if (isBlockedUrl(window.location.href, document.title)) {
      return;
    }

    const baseCtx = extractCourseInfo();
    const roots = collectOpenRoots(document);

    for (const root of roots) {
      if (typeof root.querySelectorAll !== "function") {
        continue;
      }
      if (root.host && (isBridgeUiNode(root.host) || (root.host.hasAttribute && root.host.hasAttribute(INJECTED_ATTR)))) {
        continue;
      }

      // 1. Download links & TOC ZIP anchors
      const anchors = Array.from(root.querySelectorAll(ANCHOR_SELECTOR));
      for (const anchor of anchors) {
        if (isBridgeUiNode(anchor) || anchor.hasAttribute(INJECTED_ATTR)) {
          continue;
        }
        const absUrl = resolveUrl(anchor.getAttribute("href") || "");
        const label = (anchor.textContent || anchor.getAttribute("title") || "").replace(/\s+/g, " ").trim();
        if (!absUrl || isBlockedUrl(absUrl, label)) {
          continue;
        }
        anchor.setAttribute(INJECTED_ATTR, "1");
        const btnHost = createSyncButton(() => {
          const freshCtx = extractCourseInfo();
          return {
            url: absUrl,
            source_url: absUrl,
            page_url: window.location.href,
            org_unit_id: freshCtx.org_unit_id,
            course_code: freshCtx.course_code,
            course_title: freshCtx.course_title,
            module_title: freshCtx.module_title,
            topic_title: label || freshCtx.topic_title,
          };
        });
        insertAfterElement(anchor, btnHost);
      }

      // 2. Native Brightspace Download buttons (light DOM and open Shadow DOM D2L web components)
      const buttons = Array.from(root.querySelectorAll(BUTTON_SELECTOR));
      for (const el of buttons) {
        if (isBridgeUiNode(el) || el.hasAttribute(INJECTED_ATTR)) {
          continue;
        }
        if (!isDownloadButton(el)) {
          continue;
        }
        const txt = getButtonLabel(el) || "Download";
        const container = closestDeep(
          el,
          "[data-d2l-download-url], .d2l-le-TreeAccordionItem, .d2l-datalist-item, main, body"
        );
        const urlAttr =
          el.getAttribute("data-d2l-download-url") ||
          (container && container.getAttribute && container.getAttribute("data-d2l-download-url")) ||
          "";
        let resolved = urlAttr ? resolveUrl(urlAttr) : "";
        if (!resolved && container && container !== document.body && typeof container.querySelector === "function") {
          const innerLink = container.querySelector("a[href*='download'], a[href*='/content/']");
          if (innerLink) {
            resolved = resolveUrl(innerLink.getAttribute("href") || "");
          }
        }

        if (resolved) {
          if (isBlockedUrl(resolved, `${baseCtx.module_title} ${txt}`)) {
            continue;
          }
          el.setAttribute(INJECTED_ATTR, "1");
          const btnHost = createSyncButton(() => {
            const freshCtx = extractCourseInfo();
            return {
              url: resolved,
              source_url: resolved,
              page_url: window.location.href,
              org_unit_id: freshCtx.org_unit_id,
              course_code: freshCtx.course_code,
              course_title: freshCtx.course_title,
              module_title: freshCtx.module_title,
              topic_title: freshCtx.topic_title || txt,
            };
          });
          insertAfterElement(el, btnHost);
        } else {
          // JS-driven viewer button (no static href): arm next download and trigger native button click.
          if (isBlockedUrl(window.location.href, `${baseCtx.module_title} ${baseCtx.topic_title} ${txt}`)) {
            continue;
          }
          el.setAttribute(INJECTED_ATTR, "1");
          const btnHost = createSyncButton(
            () => {
              const freshCtx = extractCourseInfo();
              return {
                page_url: window.location.href,
                org_unit_id: freshCtx.org_unit_id,
                course_code: freshCtx.course_code,
                course_title: freshCtx.course_title,
                module_title: freshCtx.module_title,
                topic_title: freshCtx.topic_title || txt,
              };
            },
            { nativeButton: el }
          );
          insertAfterElement(el, btnHost);
        }
      }
    }
  }

  function scheduleScan() {
    if (observerTimer) {
      clearTimeout(observerTimer);
    }
    observerTimer = setTimeout(() => {
      observerTimer = null;
      if (rafPending) {
        return;
      }
      rafPending = true;
      requestAnimationFrame(() => {
        rafPending = false;
        scanAndInject();
      });
    }, 200);
  }

  chrome.runtime.onMessage.addListener((msg) => {
    if (msg && msg.type === "BSS_TOAST" && isTopFrame()) {
      showToast(msg.message || "", msg.tone || "ok");
    }
  });

  if (document.body && typeof MutationObserver === "function") {
    mutationObserver = new MutationObserver((mutations) => {
      if (hasNonBridgeMutation(mutations)) {
        scheduleScan();
      }
    });
    observeRoot(document.body);
  }

  reportTabContext();
  scheduleScan();

  function isBridgeUiNode(node) {
    return Boolean(node && node.nodeType === 1 && node.hasAttribute && node.hasAttribute(BRIDGE_UI_ATTR));
  }

  function hasNonBridgeMutation(mutations) {
    if (!Array.isArray(mutations) || mutations.length === 0) {
      return false;
    }
    for (const mut of mutations) {
      const nodes = [...Array.from(mut.addedNodes || []), ...Array.from(mut.removedNodes || [])];
      if (nodes.length === 0) {
        return true;
      }
      if (nodes.some((n) => !isBridgeUiNode(n))) {
        return true;
      }
    }
    return false;
  }

  window.addEventListener("popstate", () => {
    reportTabContext();
    scheduleScan();
  });
  window.addEventListener("hashchange", () => {
    reportTabContext();
    scheduleScan();
  });
})();
