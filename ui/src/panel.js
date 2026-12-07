import {
  App,
  applyDocumentTheme,
  applyHostStyleVariables,
} from "@modelcontextprotocol/ext-apps";

const CATEGORY_ORDER = [
  "00-Course-Info",
  "01-Lectures",
  "02-Tutorials-Labs",
  "03-Assignments-Projects",
  "04-Readings-References",
  "05-Review",
  "99-Unsorted",
  "pages",
];

const PASSTHROUGH_SCHEMA = {
  safeParse(data) {
    return { success: true, data };
  },
};

const NLM_ALLOWED_EXTS = new Set([
  ".pdf",
  ".md",
  ".txt",
  ".docx",
  ".pptx",
  ".mp3",
  ".m4a",
  ".jpg",
  ".png",
]);

const els = {
  lockBadge: document.getElementById("lock-badge"),
  poolBadge: document.getElementById("pool-badge"),
  quotaBadge: document.getElementById("quota-badge"),
  screensBadge: document.getElementById("screens-badge"),
  activeCount: document.getElementById("active-count"),
  controls: document.getElementById("controls"),
  courseSelect: document.getElementById("course-select"),
  lockModeSelect: document.getElementById("lock-mode-select"),
  refreshBtn: document.getElementById("refresh-btn"),
  nlmEnabled: document.getElementById("nlm-enabled"),
  nlmUrl: document.getElementById("nlm-url"),
  nlmSaveBtn: document.getElementById("nlm-save-btn"),
  violationsBox: document.getElementById("violations-box"),
  chatResetBanner: document.getElementById("chat-reset-banner"),
  clearResetFlagBtn: document.getElementById("clear-reset-flag-btn"),
  noticeBar: document.getElementById("notice-bar"),
  sourcesContainer: document.getElementById("sources-container"),
  emptyState: document.getElementById("empty-state"),
  instructionsDrawer: document.getElementById("instructions-drawer"),
  instructionsChars: document.getElementById("instructions-chars"),
  instructionsText: document.getElementById("instructions-text"),
  copyInstructionsBtn: document.getElementById("copy-instructions-btn"),
  closeInstructionsBtn: document.getElementById("close-instructions-btn"),
  pinContextBtn: document.getElementById("pin-context-btn"),
  queryNlmBtn: document.getElementById("query-nlm-btn"),
  syncNlmBtn: document.getElementById("sync-nlm-btn"),
  openIndexBtn: document.getElementById("open-index-btn"),
  instructionsBtn: document.getElementById("instructions-btn"),
  customChatBar: document.getElementById("custom-chat-bar"),
  customChatInput: document.getElementById("custom-chat-input"),
  sendChatBtn: document.getElementById("send-chat-btn"),
  studioBtn: document.getElementById("studio-btn"),
  studioDrawer: document.getElementById("studio-drawer"),
  closeStudioBtn: document.getElementById("close-studio-btn"),
  studioType: document.getElementById("studio-type"),
  studioLanguage: document.getElementById("studio-language"),
  studioStyleRow: document.getElementById("studio-style-row"),
  studioVideoStyle: document.getElementById("studio-video-style"),
  studioFocus: document.getElementById("studio-focus"),
  studioGenerateBtn: document.getElementById("studio-generate-btn"),
};

let currentState = null;
let hostCaps = {};
let noticeTimer = null;

function showNotice(text) {
  els.noticeBar.textContent = text;
  els.noticeBar.classList.remove("hidden");
  if (noticeTimer) clearTimeout(noticeTimer);
  noticeTimer = setTimeout(() => {
    els.noticeBar.classList.add("hidden");
  }, 5000);
}

function applyThemeContext(ctx) {
  if (!ctx) return;
  if (ctx.theme) applyDocumentTheme(ctx.theme);
  if (ctx.styles?.variables) applyHostStyleVariables(ctx.styles.variables);
}

function toFileUri(courseDir, localPath) {
  const base = String(courseDir || "").replace(/\\/g, "/").replace(/\/+$/, "");
  const rel = String(localPath || "").replace(/\\/g, "/").replace(/^\/+/, "");
  const full = rel ? `${base}/${rel}` : base;
  const encoded = full
    .split("/")
    .map((seg, idx) => (idx === 0 && /^[A-Za-z]:$/.test(seg) ? seg : encodeURIComponent(seg)))
    .join("/");
  return encoded.startsWith("/") ? `file://${encoded}` : `file:///${encoded}`;
}

function normalizePath(p) {
  return String(p || "").replace(/\\/g, "/").replace(/^\.\//, "");
}

function fileExt(p) {
  const b = basename(p);
  const idx = b.lastIndexOf(".");
  return idx >= 0 ? b.slice(idx).toLowerCase() : "";
}

function isEligiblePrimary(item) {
  if (!item || item.status === "excluded_assessment") return false;
  if (item.is_primary_source !== true) return false;
  const norm = normalizePath(item.local_path);
  return (
    norm.length > 0 &&
    !norm.split("/").includes("..") &&
    (norm.startsWith("sources/") || norm.startsWith("pages/")) &&
    NLM_ALLOWED_EXTS.has(fileExt(norm))
  );
}

function itemCategory(item) {
  const norm = normalizePath(item.local_path);
  if (norm.startsWith("pages/") || item.category === "pages") return "pages";
  return item.category || "99-Unsorted";
}

function basename(p) {
  const norm = normalizePath(p);
  const parts = norm.split("/").filter(Boolean);
  return parts.length ? parts[parts.length - 1] : "";
}

function quotaPoolFallback(lockMode) {
  if (lockMode === "strict_notebooklm") return "NotebookLM API Pool";
  if (lockMode === "local_and_notebooklm") return "Hybrid Pool";
  return "Antigravity Local";
}

function renderStatusStrip(state) {
  if (!state || !state.course_dir || !state.lock_status) {
    els.lockBadge.className = "badge badge-neutral";
    els.lockBadge.textContent = "UNLOCKED · No Course";
    els.poolBadge.textContent = "Antigravity Local";
    els.quotaBadge.classList.add("hidden");
    els.screensBadge.classList.add("hidden");
    els.activeCount.textContent = "0 / 0 sources";
    return;
  }

  const lock = state.lock_status;
  const pending = Number(lock.pending_nlm_sync_count || 0);
  if (lock.is_securely_locked) {
    if (pending > 0) {
      els.lockBadge.className = "badge badge-warning";
      els.lockBadge.textContent = `LOCKED · Sync Pending (${pending})`;
    } else {
      els.lockBadge.className = "badge badge-success";
      els.lockBadge.textContent = "LOCKED · NotebookLM Primary Sources";
    }
  } else {
    els.lockBadge.className = "badge badge-warning";
    els.lockBadge.textContent = "UNLOCKED · Local / Mixed";
  }

  const mode = state.config?.source_lock_mode || lock.lock_mode || "local_only";
  els.poolBadge.textContent = lock.quota_pool_label || quotaPoolFallback(mode);

  const usage = lock.last_usage;
  if (usage && (usage.five_hour_used_pct != null || usage.weekly_used_pct != null)) {
    const fh = Math.round(Number(usage.five_hour_used_pct || 0));
    const wk = Math.round(Number(usage.weekly_used_pct || 0));
    els.quotaBadge.classList.remove("hidden");
    els.quotaBadge.className = `badge ${fh >= 80 || wk >= 80 ? "badge-warning" : "badge-neutral"}`;
    els.quotaBadge.textContent = `NLM 5h: ${fh}% · Wk: ${wk}%`;
  } else {
    els.quotaBadge.classList.add("hidden");
  }

  const screen = lock.screen_summary || state.manifest?.screen_summary || {};
  if (Object.keys(screen).length > 0) {
    els.screensBadge.classList.remove("hidden");
    const fails = Number(screen.screen2_integrity_failures || 0);
    if (fails > 0) {
      els.screensBadge.className = "badge badge-warning";
      els.screensBadge.textContent = `Screens: ${fails} rejected`;
    } else if (screen.screen3_over_nlm_cap || lock.over_nlm_cap) {
      els.screensBadge.className = "badge badge-warning";
      els.screensBadge.textContent = "3/3 Screens · Over 45 Cap";
    } else {
      els.screensBadge.className = "badge badge-success";
      els.screensBadge.textContent = "3/3 Screens OK";
    }
  } else {
    els.screensBadge.classList.add("hidden");
  }

  els.activeCount.textContent = `${lock.active_count || 0} / ${lock.total_primary_count || 0} sources`;
}

function renderControls(state) {
  if (!state || !state.course_dir || !state.config) {
    els.controls.classList.add("hidden");
    return;
  }
  els.controls.classList.remove("hidden");

  els.courseSelect.innerHTML = "";
  const courses = state.courses || [];
  for (const c of courses) {
    const opt = document.createElement("option");
    opt.value = c.course_dir;
    opt.textContent = c.course_title ? `${c.course_code} - ${c.course_title}` : c.course_code;
    if (c.course_dir === state.course_dir) opt.selected = true;
    els.courseSelect.appendChild(opt);
  }

  const cfg = state.config;
  const nlm = cfg.sync?.notebooklm || {};
  els.lockModeSelect.value = cfg.source_lock_mode || "local_only";
  els.nlmEnabled.checked = Boolean(nlm.enabled);
  els.nlmUrl.value = nlm.notebook_url || "";

  const violations = state.lock_status?.violations || [];
  if (!state.lock_status?.is_securely_locked && violations.length > 0) {
    els.violationsBox.textContent = `Lock status: ${violations.join("; ")}`;
    els.violationsBox.classList.remove("hidden");
  } else {
    els.violationsBox.classList.add("hidden");
  }

  if (nlm.sources_dirty_chat_reset_needed) {
    els.chatResetBanner.classList.remove("hidden");
  } else {
    els.chatResetBanner.classList.add("hidden");
  }
}

function makePill(text, tone) {
  const span = document.createElement("span");
  span.className = `pill${tone ? ` pill-${tone}` : ""}`;
  span.textContent = text;
  return span;
}

function renderSources(state) {
  els.sourcesContainer.innerHTML = "";
  if (!state || !state.course_dir || !state.manifest) {
    els.sourcesContainer.appendChild(els.emptyState);
    els.emptyState.classList.remove("hidden");
    return;
  }

  const items = Object.entries(state.manifest.items || {});
  if (items.length === 0) {
    const empty = document.createElement("div");
    empty.className = "empty-state";
    empty.innerHTML =
      '<p class="empty-title">No manifest items yet.</p><p class="empty-sub">Run ingest to populate course sources.</p>';
    els.sourcesContainer.appendChild(empty);
    return;
  }

  const grouped = new Map();
  for (const cat of CATEGORY_ORDER) grouped.set(cat, []);
  for (const [tid, item] of items) {
    const cat = itemCategory(item);
    if (!grouped.has(cat)) grouped.set(cat, []);
    grouped.get(cat).push([tid, item]);
  }

  const nlmEnabled = Boolean(state.config?.sync?.notebooklm?.enabled);

  for (const [cat, entries] of grouped.entries()) {
    if (entries.length === 0) continue;
    entries.sort((a, b) => {
      const na = basename(a[1].local_path) || a[1].title || a[0];
      const nb = basename(b[1].local_path) || b[1].title || b[0];
      return na.localeCompare(nb);
    });

    const eligible = entries.filter(([, it]) => isEligiblePrimary(it));
    const activeInCat = eligible.filter(([, it]) => Boolean(it.active_for_query)).length;

    const section = document.createElement("section");
    section.className = "category-group";

    const head = document.createElement("div");
    head.className = "category-head";

    const title = document.createElement("span");
    title.className = "category-title";
    title.textContent = cat;

    const meta = document.createElement("div");
    meta.className = "category-meta";

    const count = document.createElement("span");
    count.className = "category-count";
    count.textContent = `${activeInCat}/${eligible.length} active`;
    meta.appendChild(count);

    if (eligible.length > 0) {
      const selAll = document.createElement("button");
      selAll.type = "button";
      selAll.className = "btn btn-ghost btn-sm";
      selAll.textContent = "Select All";
      selAll.addEventListener("click", () => bulkToggleCategory(cat, true));

      const clearBtn = document.createElement("button");
      clearBtn.type = "button";
      clearBtn.className = "btn btn-ghost btn-sm";
      clearBtn.textContent = "Clear";
      clearBtn.addEventListener("click", () => bulkToggleCategory(cat, false));

      meta.append(selAll, clearBtn);
    }

    head.append(title, meta);
    section.appendChild(head);

    const list = document.createElement("div");
    list.className = "source-list";

    for (const [tid, item] of entries) {
      const row = document.createElement("div");
      const canToggle = isEligiblePrimary(item);
      row.className = `source-row${canToggle ? "" : " is-disabled"}`;

      const main = document.createElement("div");
      main.className = "source-main";

      const checkbox = document.createElement("input");
      checkbox.type = "checkbox";
      checkbox.checked = Boolean(item.active_for_query);
      checkbox.disabled = !canToggle;
      checkbox.setAttribute("aria-label", `Toggle ${item.title || tid}`);
      checkbox.addEventListener("change", () => toggleSource(tid, checkbox.checked));

      const names = document.createElement("div");
      names.className = "source-names";

      const cleanName = basename(item.local_path) || item.title || tid;
      if (item.local_path && item.status !== "excluded_assessment") {
        const fileBtn = document.createElement("button");
        fileBtn.type = "button";
        fileBtn.className = "file-link";
        fileBtn.textContent = cleanName;
        fileBtn.title = item.local_path;
        fileBtn.addEventListener("click", () => openCourseFile(state.course_dir, item.local_path));
        names.appendChild(fileBtn);
      } else {
        const plain = document.createElement("span");
        plain.className = "file-plain";
        plain.textContent = cleanName;
        names.appendChild(plain);
      }

      const orig = item.original_filename || item.title || "";
      if (orig && orig !== cleanName) {
        const sub = document.createElement("span");
        sub.className = "orig-name";
        sub.textContent = orig;
        names.appendChild(sub);
      }

      main.append(checkbox, names);

      const pills = document.createElement("div");
      pills.className = "source-pills";

      if (item.status === "excluded_assessment") {
        pills.appendChild(makePill("Excluded", "danger"));
      } else if (item.status === "needs_manual_action") {
        pills.appendChild(makePill("Manual", "warn"));
      } else if (item.status === "external_link_logged") {
        pills.appendChild(makePill("Link", ""));
      } else if (item.local_path) {
        pills.appendChild(makePill("Local", "ok"));
        if (item.is_primary_source && !NLM_ALLOWED_EXTS.has(fileExt(item.local_path))) {
          pills.appendChild(makePill("Non-NLM", ""));
        }
      }

      if (item.drive_file_id) {
        const synced = item.sha256 && item.drive_synced_sha256 === item.sha256;
        pills.appendChild(makePill(synced ? "Drive" : "Drive Pending", synced ? "ok" : "warn"));
      }

      if (nlmEnabled && canToggle && item.active_for_query) {
        const nlmSynced = item.sha256 && item.notebooklm_synced_sha256 === item.sha256;
        pills.appendChild(makePill(nlmSynced ? "NLM" : "NLM Pending", nlmSynced ? "ok" : "warn"));
      } else if (nlmEnabled && item.notebooklm_synced_sha256 && !item.active_for_query) {
        pills.appendChild(makePill("NLM Remove", "warn"));
      }

      row.append(main, pills);
      list.appendChild(row);
    }

    section.appendChild(list);
    els.sourcesContainer.appendChild(section);
  }
}

function renderFooter(state) {
  const hasCourse = Boolean(state && state.course_dir && state.config);
  const canMessage = Boolean(hostCaps?.message);
  const canContext = Boolean(hostCaps?.updateModelContext);
  const pending = Number(state?.lock_status?.pending_nlm_sync_count || 0);
  const nlmEnabled = Boolean(state?.config?.sync?.notebooklm?.enabled);

  els.pinContextBtn.classList.toggle("hidden", !canContext);
  els.queryNlmBtn.classList.toggle("hidden", !canMessage);
  els.syncNlmBtn.classList.toggle("hidden", !(canMessage && (nlmEnabled || pending > 0)));
  els.studioBtn.classList.toggle("hidden", !canMessage);
  els.customChatBar.classList.toggle("hidden", !(canMessage && hasCourse));

  els.pinContextBtn.disabled = !hasCourse;
  els.queryNlmBtn.disabled = !hasCourse;
  els.syncNlmBtn.disabled = !hasCourse;
  els.studioBtn.disabled = !hasCourse;
  els.sendChatBtn.disabled = !hasCourse;
  els.openIndexBtn.disabled = !hasCourse;
  els.instructionsBtn.disabled = !hasCourse;
}

function renderState(state) {
  currentState = state;
  renderStatusStrip(state);
  renderControls(state);
  renderSources(state);
  renderFooter(state);
}

async function callAppTool(name, args) {
  const res = await app.callServerTool({ name, arguments: args });
  if (res.isError) {
    const msg = res.content?.[0]?.text || res.structuredContent?.error || "Tool error";
    showNotice(msg);
    return null;
  }
  if (res.structuredContent) {
    return res.structuredContent;
  }
  const txt = res.content?.[0]?.text;
  if (txt) {
    try {
      return JSON.parse(txt);
    } catch {
      return null;
    }
  }
  return null;
}

async function refreshState(courseDir) {
  const next = await callAppTool("app_get_state", courseDir ? { course_dir: courseDir } : {});
  if (next) renderState(next);
}

async function saveLockSettings(overrides = {}) {
  if (!currentState?.course_dir) return;
  const payload = {
    course_dir: currentState.course_dir,
    lock_mode: overrides.lock_mode ?? els.lockModeSelect.value,
    notebooklm_enabled: overrides.notebooklm_enabled ?? els.nlmEnabled.checked,
    notebook_url: overrides.notebook_url ?? els.nlmUrl.value.trim(),
  };
  if (typeof overrides.sources_dirty_chat_reset_needed === "boolean") {
    payload.sources_dirty_chat_reset_needed = overrides.sources_dirty_chat_reset_needed;
  }
  const next = await callAppTool("app_set_lock_mode", payload);
  if (next) renderState(next);
}

async function toggleSource(topicId, active) {
  if (!currentState?.course_dir) return;
  const next = await callAppTool("app_toggle_source", {
    course_dir: currentState.course_dir,
    topic_id: topicId,
    active,
  });
  if (next) {
    renderState(next);
  } else {
    await refreshState(currentState.course_dir);
  }
}

async function bulkToggleCategory(category, active) {
  if (!currentState?.course_dir) return;
  const next = await callAppTool("app_bulk_toggle_sources", {
    course_dir: currentState.course_dir,
    category,
    active,
  });
  if (next) renderState(next);
}

async function openCourseFile(courseDir, localPath) {
  const uri = toFileUri(courseDir, localPath);
  try {
    const res = await app.request(
      {
        method: "com.google.antigravity/toggle-aux-pane",
        params: { tabType: "fileView", uri },
      },
      PASSTHROUGH_SCHEMA,
    );
    if (res?.isError) {
      showNotice(`Cannot open ${localPath} in side pane on this view.`);
    }
  } catch (err) {
    const code = err?.code;
    if (code === -32601) {
      showNotice(`File path: ${courseDir}/${localPath}`);
    } else {
      showNotice(`Unable to open file: ${err?.message || "host rejected request"}`);
    }
  }
}

async function pinLockToChat() {
  if (!currentState?.course_dir || !currentState?.config) return;
  const cfg = currentState.config;
  const lock = currentState.lock_status || {};
  const activeItems = Object.values(currentState.manifest?.items || {})
    .filter((it) => it.active_for_query && isEligiblePrimary(it))
    .map((it) => `- ${it.local_path} (${it.title || basename(it.local_path)})`);

  const summary = [
    `Course: ${cfg.course_code} (${cfg.course_title || ""})`,
    `Course Dir: ${currentState.course_dir}`,
    `Source Lock Mode: ${cfg.source_lock_mode}`,
    `Lock Status: ${lock.status_label || "UNKNOWN"}`,
    `NotebookLM URL: ${cfg.sync?.notebooklm?.notebook_url || "(not set)"}`,
    `Active Primary Sources (${activeItems.length}):`,
    ...activeItems.slice(0, 60),
  ].join("\n");

  await app.updateModelContext({
    content: [{ type: "text", text: summary }],
  });
  showNotice("Pinned current source lock context to chat.");
}

async function queryLockedNotebookLM() {
  if (!currentState?.config) return;
  const code = currentState.config.course_code || "course";
  const url = currentState.config.sync?.notebooklm?.notebook_url || "";
  const prompt = url
    ? `Using the locked NotebookLM notebook (${url}) for ${code}, answer my next question strictly from its primary course sources via notebook_ask.`
    : `Check the NotebookLM lock status for ${code} and help me connect or query its primary sources.`;
  const res = await app.sendMessage({
    role: "user",
    content: [{ type: "text", text: prompt }],
  });
  if (res?.isError) showNotice("Host rejected chat message.");
}

async function syncPendingToNotebookLM() {
  if (!currentState?.course_dir || !currentState?.config) return;
  const code = currentState.config.course_code || "course";
  const prompt = `Run course-cloud-sync for ${code} at "${currentState.course_dir}" to sync NotebookLM additions and removals, refresh custom instructions, and clear stale chat history.`;
  const res = await app.sendMessage({
    role: "user",
    content: [{ type: "text", text: prompt }],
  });
  if (res?.isError) showNotice("Host rejected sync message.");
}

async function sendCustomNotebookPrompt() {
  if (!currentState?.config) return;
  const q = els.customChatInput.value.trim();
  if (!q) return;
  const code = currentState.config.course_code || "course";
  const url = currentState.config.sync?.notebooklm?.notebook_url || "";
  const prompt = url
    ? `Using the locked NotebookLM notebook (${url}) for ${code}, answer this strictly from primary sources via notebook_ask: ${q}`
    : `Answer this for ${code} using COURSE_INDEX.md and primary sources: ${q}`;
  const res = await app.sendMessage({
    role: "user",
    content: [{ type: "text", text: prompt }],
  });
  if (res?.isError) {
    showNotice("Host rejected chat message.");
  } else {
    els.customChatInput.value = "";
  }
}

async function generateStudioArtifact() {
  if (!currentState?.course_dir || !currentState?.config) return;
  const code = currentState.config.course_code || "course";
  const url = currentState.config.sync?.notebooklm?.notebook_url || "(create or configure notebook first)";
  const kind = els.studioType.value;
  const lang = els.studioLanguage.value.trim() || "English";
  const style = els.studioVideoStyle.value;
  const focus = els.studioFocus.value.trim();
  const extras = [
    `content_type=${kind}`,
    `language=${lang}`,
    kind === "video" ? `video_style=${style}` : "",
    focus ? `focus="${focus}"` : "",
  ].filter(Boolean).join(", ");
  const prompt = `Run notebook-studio for ${code} at "${currentState.course_dir}" using notebook ${url} with options: ${extras}. Save outputs under notes/study-sets/ and refresh record-nlm-usage.`;
  const res = await app.sendMessage({
    role: "user",
    content: [{ type: "text", text: prompt }],
  });
  if (res?.isError) {
    showNotice("Host rejected Studio command.");
  } else {
    els.studioDrawer.classList.add("hidden");
  }
}

async function openInstructionsDrawer() {
  if (!currentState?.course_dir) return;
  const res = await callAppTool("app_get_custom_instructions", {
    course_dir: currentState.course_dir,
  });
  if (!res) return;
  els.instructionsText.value = res.instructions || "";
  els.instructionsChars.textContent = String(res.char_count || 0);
  els.instructionsDrawer.classList.remove("hidden");
}

els.courseSelect.addEventListener("change", () => refreshState(els.courseSelect.value));
els.refreshBtn.addEventListener("click", () => refreshState(currentState?.course_dir));
els.lockModeSelect.addEventListener("change", () => saveLockSettings());
els.nlmEnabled.addEventListener("change", () => saveLockSettings());
els.nlmSaveBtn.addEventListener("click", () => saveLockSettings());
els.nlmUrl.addEventListener("keydown", (e) => {
  if (e.key === "Enter") saveLockSettings();
});
els.clearResetFlagBtn.addEventListener("click", () =>
  saveLockSettings({ sources_dirty_chat_reset_needed: false }),
);
els.pinContextBtn.addEventListener("click", pinLockToChat);
els.queryNlmBtn.addEventListener("click", queryLockedNotebookLM);
els.syncNlmBtn.addEventListener("click", syncPendingToNotebookLM);
els.openIndexBtn.addEventListener("click", () => {
  if (currentState?.course_dir) {
    openCourseFile(currentState.course_dir, "COURSE_INDEX.md");
  }
});
els.instructionsBtn.addEventListener("click", openInstructionsDrawer);
els.sendChatBtn.addEventListener("click", sendCustomNotebookPrompt);
els.customChatInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter") sendCustomNotebookPrompt();
});
els.studioBtn.addEventListener("click", () => els.studioDrawer.classList.toggle("hidden"));
els.closeStudioBtn.addEventListener("click", () => els.studioDrawer.classList.add("hidden"));
els.studioType.addEventListener("change", () => {
  els.studioStyleRow.classList.toggle("hidden", els.studioType.value !== "video");
});
els.studioGenerateBtn.addEventListener("click", generateStudioArtifact);
els.closeInstructionsBtn.addEventListener("click", () =>
  els.instructionsDrawer.classList.add("hidden"),
);
els.copyInstructionsBtn.addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(els.instructionsText.value);
    showNotice("Copied custom instructions to clipboard.");
  } catch {
    els.instructionsText.select();
    showNotice("Select all and copy from the text box.");
  }
});

const app = new App({ name: "Study Sources", version: "0.3.0" }, {});

app.ontoolinput = () => {
  els.lockBadge.textContent = "Loading course...";
};

app.ontoolresult = (result) => {
  if (result?.structuredContent && "course_dir" in result.structuredContent) {
    renderState(result.structuredContent);
  }
};

app.ontoolcancelled = () => {
  showNotice("Tool call cancelled.");
};

app.onhostcontextchanged = (ctx) => {
  applyThemeContext(ctx);
};

async function init() {
  try {
    await app.connect();
    hostCaps = app.getHostCapabilities() || {};
    applyThemeContext(app.getHostContext());
    renderFooter(currentState);
    if (!currentState) {
      await refreshState();
    }
  } catch (err) {
    showNotice(`Connection error: ${err?.message || String(err)}`);
  }
}

init();
