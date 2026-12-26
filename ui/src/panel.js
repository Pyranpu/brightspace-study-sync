import {
  App,
  applyDocumentTheme,
  applyHostStyleVariables,
} from "@modelcontextprotocol/ext-apps";
import {
  CATEGORY_ORDER,
  CHEAT_SHEET_MODES,
  DEFAULT_AF3_THRESHOLD,
  RIBBON_ACTIONS,
  STRICTNESS_LEVELS,
  STUDIO_PRESETS,
  STUDIO_PROMPT_MAX_CHARS,
  TUTORIAL_STEPS,
  WORKSPACE_MODULES,
  applyPanelStyle,
  buildStudioCommandPreview,
  buildStudioPresetPrompt,
  categoryDisplayName,
  collectEnabledExtensionCards,
  countSourcesByLocation,
  describeDrivePill,
  describeHostMode,
  driveFileUrl,
  driveFolderUrl,
  evaluateAf3TrustBar,
  evaluateStyleMatch,
  extractCourseSemester,
  fileTypeBadge,
  formatExtensionTierLabel,
  formatPinContext,
  formatStyleFindingPreview,
  humanizeSourceTitle,
  isEligiblePrimary,
  itemCategory,
  normalizeRibbonConfig,
  normalizeWorkspaceModules,
  matchesLocationMode,
  needsProvenanceConfirmation,
  parseSemesterCode,
  shouldShowNotebookLmSetupBanner,
  syncStatusTag,
  toFileUri,
} from "./helpers.js";

const PASSTHROUGH_SCHEMA = {
  safeParse(data) {
    return { success: true, data };
  },
};

const $ = (id) => document.getElementById(id);

function readSessionToken() {
  const meta = document.querySelector('meta[name="bss-session-token"]');
  return meta ? String(meta.getAttribute("content") || "").trim() : "";
}

function detectStandaloneMode() {
  if (readSessionToken()) return true;
  try {
    if (new URLSearchParams(window.location.search).get("standalone") === "1") {
      return true;
    }
  } catch {
    // ignore invalid location
  }
  try {
    return window.self === window.top;
  } catch {
    return false;
  }
}

const isStandalone = detectStandaloneMode();

const els = {
  courseSelect: $("course-select"),
  studyMascotBadge: $("study-mascot-badge"),
  themeToggleBtn: $("theme-toggle-btn"),
  appearanceAccentInput: $("appearance-accent-input"),
  appearanceGradientSelect: $("appearance-gradient-select"),
  appearanceThemeBtn: $("appearance-theme-btn"),
  appearanceMascotToggle: $("appearance-mascot-toggle"),
  saveAppearanceBtn: $("save-appearance-btn"),
  quickPresetsRibbon: $("quick-presets-ribbon"),
  customizeRibbonMenu: $("customize-ribbon-menu"),
  customizeRibbonList: $("customize-ribbon-list"),
  tutorialLaunchBtn: $("tutorial-launch-btn"),
  panelHelp: $("panel-help"),
  panelHelpTourBtn: $("panel-help-tour-btn"),
  refreshStateBtn: $("refresh-state-btn"),
  settingsToggleBtn: $("settings-toggle-btn"),
  lockPill: $("lock-pill"),
  drivePill: $("drive-pill"),
  drivePillText: $("drive-pill-text"),
  reconnectBtn: $("reconnect-btn"),
  hostModePill: $("host-mode-pill"),
  hostModePillText: $("host-mode-pill-text"),
  quotaPill: $("quota-pill"),
  activeCount: $("active-count"),
  refreshNotebookBtn: $("refresh-notebook-btn"),
  sourcesNavBtn: $("sources-nav-btn"),
  sourcesView: $("sources-view"),
  studioBtn: $("studio-btn"),
  chatResetBanner: $("chat-reset-banner"),
  clearResetFlagBtn: $("clear-reset-flag-btn"),
  nlmSetupBanner: $("nlm-setup-banner"),
  nlmSetupOpenBtn: $("nlm-setup-open-btn"),
  nlmSetupCopyCmdBtn: $("nlm-setup-copy-cmd-btn"),
  nlmSetupDismissBtn: $("nlm-setup-dismiss-btn"),
  violationsBox: $("violations-box"),
  noticeBar: $("notice-bar"),
  settingsDrawer: $("settings-drawer"),
  closeSettingsBtn: $("close-settings-btn"),
  strictnessSelect: $("strictness-level-select"),
  lengthModeSelect: $("length-mode-select"),
  quotaMinBase: $("quota-min-base"),
  quotaMinSecondary: $("quota-min-secondary"),
  quotaMinTotal: $("quota-min-total"),
  provenanceConfirmBox: $("provenance-confirm-box"),
  confirmDowngradeBtn: $("confirm-downgrade-btn"),
  cancelDowngradeBtn: $("cancel-downgrade-btn"),
  gdriveFolderId: $("gdrive-folder-id"),
  gdriveEnabled: $("gdrive-enabled"),
  nlmEnabled: $("nlm-enabled"),
  nlmUrl: $("nlm-url"),
  saveSettingsBtn: $("save-settings-btn"),
  openIndexBtn: $("open-index-btn"),
  instructionsBtn: $("instructions-btn"),
  pinContextBtn: $("pin-context-btn"),
  instructionsDrawer: $("instructions-drawer"),
  instructionsChars: $("instructions-chars"),
  instructionsDriftBadge: $("instructions-drift-badge"),
  instructionsText: $("instructions-text"),
  copyInstructionsBtn: $("copy-instructions-btn"),
  closeInstructionsBtn: $("close-instructions-btn"),
  courseViewNav: $("course-view-nav"),
  studioDrawer: $("studio-drawer"),
  closeStudioBtn: $("close-studio-btn"),
  studioContextStatus: $("studio-context-status"),
  studioCapacityLabel: $("studio-capacity-label"),
  studioCapacityCount: $("studio-capacity-count"),
  studioCapacityFill: $("studio-capacity-fill"),
  studioTargetNlm: $("studio-target-nlm"),
  studioTargetGemini: $("studio-target-gemini"),
  studioDrawerPresets: $("studio-drawer-presets"),
  studioType: $("studio-type"),
  studioCheatSheetRow: $("studio-cheat-sheet-row"),
  studioCheatSheetMode: $("studio-cheat-sheet-mode"),
  studioLanguage: $("studio-language"),
  studioStyleRow: $("studio-style-row"),
  studioVideoStyle: $("studio-video-style"),
  studioFocus: $("studio-focus"),
  studioFocusCount: $("studio-focus-count"),
  studioCommandPreview: $("studio-command-preview"),
  studioGenerateBtn: $("studio-generate-btn"),
  viewerDrawer: $("viewer-drawer"),
  viewerKind: $("viewer-kind"),
  viewerTitle: $("viewer-title"),
  viewerCopyBtn: $("viewer-copy-btn"),
  viewerRevealBtn: $("viewer-reveal-btn"),
  viewerOpenPaneBtn: $("viewer-open-pane-btn"),
  viewerCloseBtn: $("viewer-close-btn"),
  viewerBody: $("viewer-body"),
  courseLibraryView: $("course-library-view"),
  libraryCourseCount: $("library-course-count"),
  newFolderBtn: $("new-folder-btn"),
  newFolderForm: $("new-folder-form"),
  newFolderInput: $("new-folder-input"),
  newFolderSubmit: $("new-folder-submit"),
  newFolderCancel: $("new-folder-cancel"),
  semesterTabs: $("semester-tabs"),
  zipImportZone: $("zip-import-zone"),
  zipImportInput: $("zip-import-input"),
  zipImportStatus: $("zip-import-status"),
  courseTilesGrid: $("course-tiles-grid"),
  courseAppLauncher: $("course-app-launcher"),
  courseWorkspaceModules: $("course-workspace-modules"),
  moduleQueueStudio: $("module-queue-studio"),
  moduleSyncStatus: $("module-sync-status"),
  customizeModulesMenu: $("customize-modules-menu"),
  customizeModulesList: $("customize-modules-list"),
  backToCoursesBtn: $("back-to-courses-btn"),
  launcherCourseCode: $("launcher-course-code"),
  launcherCourseTitle: $("launcher-course-title"),
  launcherSemesterBadge: $("launcher-semester-badge"),
  standaloneBridgePill: $("standalone-bridge-pill"),
  localBridgeBadge: $("local-bridge-badge"),
  copySummaryBtn: $("copy-summary-btn"),
  copyNeonPacketBtn: $("copy-neon-packet-btn"),
  openStudioShortcutBtn: $("open-studio-shortcut-btn"),
  appSyncHandoffBtn: $("app-sync-handoff-btn"),
  appDriveLibraryBtn: $("app-drive-library-btn"),
  appAnkiBtn: $("app-anki-btn"),
  appScopusZoteroBtn: $("app-scopus-zotero-btn"),
  appAiDisclosureBtn: $("app-ai-disclosure-btn"),
  launcherActionPreview: $("launcher-action-preview"),
  launcherPreviewTitle: $("launcher-preview-title"),
  launcherPreviewText: $("launcher-preview-text"),
  launcherPreviewRunBtn: $("launcher-preview-run-btn"),
  launcherPreviewCancelBtn: $("launcher-preview-cancel-btn"),
  workspaceLayoutBar: $("workspace-layout-bar"),
  sourcesMixBar: $("sources-mix-bar"),
  sourcesMixCount: $("sources-mix-count"),
  sourcesMixFill: $("sources-mix-fill"),
  compileDropZone: $("compile-drop-zone"),
  compileFileInput: $("compile-file-input"),
  compileDropStatus: $("compile-drop-status"),
  downloadsWatchdogToggle: $("downloads-watchdog-toggle"),
  af3TrustBar: $("af3-trust-bar"),
  af3ThresholdSlider: $("af3-threshold-slider"),
  af3ThresholdValue: $("af3-threshold-value"),
  af3TrustReadout: $("af3-trust-readout"),
  styleMatchBar: $("style-match-bar"),
  styleScoreBadge: $("style-score-badge"),
  styleMatchReadout: $("style-match-readout"),
  styleFindingsDetails: $("style-findings-details"),
  styleFindingsSummary: $("style-findings-summary"),
  styleFindingsList: $("style-findings-list"),
  copyStyleFixBtn: $("copy-style-fix-btn"),
  extensionBridgeRow: $("extension-bridge-row"),
  extensionBridgeStatus: $("extension-bridge-status"),
  extensionBridgeHint: $("extension-bridge-hint"),
  copyPairCodeBtn: $("copy-pair-code-btn"),
  extensionPairCodeFallback: $("extension-pair-code-fallback"),
  extensionPairCodeInput: $("extension-pair-code-input"),
  extensionsManager: $("extensions-manager"),
  extensionsCount: $("extensions-count"),
  extensionsList: $("extensions-list"),
  extensionCardsWrap: $("extension-cards-wrap"),
  extensionCardsGrid: $("extension-cards-grid"),
  driveSourcesPanel: $("drive-sources-panel"),
  sourceModeLocal: $("source-mode-local"),
  sourceModeDrive: $("source-mode-drive"),
  sourceContextBar: $("source-context-bar"),
  sourceContextPath: $("source-context-path"),
  sourceContextActionBtn: $("source-context-action-btn"),
  sourceFilter: $("source-filter"),
  sourcesContainer: $("sources-container"),
  emptyState: $("empty-state"),
  studioOutputsSection: $("studio-outputs-section"),
  outputsCount: $("outputs-count"),
  outputsList: $("outputs-list"),
  customChatBar: $("custom-chat-bar"),
  customChatInput: $("custom-chat-input"),
  sendChatBtn: $("send-chat-btn"),
  tutorialOverlay: $("tutorial-overlay"),
  tutorialStepCounter: $("tutorial-step-counter"),
  tutorialStepTitle: $("tutorial-step-title"),
  tutorialStepBody: $("tutorial-step-body"),
  tutorialBackBtn: $("tutorial-back-btn"),
  tutorialNextBtn: $("tutorial-next-btn"),
  tutorialCloseBtn: $("tutorial-close-btn"),
};

let currentState = null;
let hostCaps = {};
let noticeTimer = null;
let drivePollTimer = null;
let chatResetPollTimer = null;
let lastChatResetState = { courseDir: null, dirty: false };
let autoIndexedCourses = new Set();
let collapsedGroups = new Set();
const dismissedNlmBanners = new Set();
let activeViewer = { relPath: "", rawContent: "" };
let activeView = "sources";
let selectedSemester = "All";
let lastStyleFixPrompt = "";
let sourcesSubView = "library";
let driveLibraryOpen = true;
let sourceViewMode = "local";
let tutorialIndex = -1;
let tutorialRevealedNodes = [];
let studioTarget = "notebooklm";
let pendingLauncherAction = null;

function getHostMode() {
  if (isStandalone) return "standalone";
  if (hostCaps?.message) return "chat";
  return "sidebar_readonly";
}

function getBridgePort() {
  return Number(currentState?.extension_bridge?.port) || 9495;
}

function renderHostModePill() {
  if (!els.hostModePill) return;
  const info = describeHostMode(getHostMode(), getBridgePort());
  els.hostModePill.className = `status-pill ${info.cls}`;
  if (els.hostModePillText) els.hostModePillText.textContent = info.text;
  els.hostModePill.title = info.tooltip;
  els.hostModePill.setAttribute("aria-label", `${info.text}: ${info.tooltip}`);
}

function setActiveView(view) {
  const target = view || "sources";
  activeView = target;
  const views = {
    sources: els.sourcesView,
    studio: els.studioDrawer,
    settings: els.settingsDrawer,
    instructions: els.instructionsDrawer,
    viewer: els.viewerDrawer,
  };
  for (const [name, el] of Object.entries(views)) {
    if (el) el.classList.toggle("hidden", name !== target);
  }
  const tabs = [
    [els.sourcesNavBtn, target === "sources" || target === "viewer"],
    [els.studioBtn, target === "studio"],
  ];
  for (const [btn, isActive] of tabs) {
    if (!btn) continue;
    btn.classList.toggle("is-active", isActive);
    btn.setAttribute("aria-selected", isActive ? "true" : "false");
  }
  if (els.settingsToggleBtn) {
    const settingsActive = target === "settings" || target === "instructions";
    els.settingsToggleBtn.classList.toggle("is-active", settingsActive);
    els.settingsToggleBtn.setAttribute("aria-pressed", settingsActive ? "true" : "false");
  }
}

function showNotice(text) {
  els.noticeBar.textContent = text;
  els.noticeBar.classList.remove("hidden");
  if (noticeTimer) clearTimeout(noticeTimer);
  noticeTimer = setTimeout(() => els.noticeBar.classList.add("hidden"), 4500);
}

function applyThemeContext(ctx) {
  if (!ctx) return;
  if (ctx.theme) {
    applyDocumentTheme(ctx.theme);
    document.documentElement.setAttribute("data-color-scheme", ctx.theme);
  }
  if (ctx.styles?.variables) applyHostStyleVariables(ctx.styles.variables);
  applyPanelStyle(document.documentElement, getEffectivePanelStyle(currentState), ctx.theme);
}

function makeToggleSwitch(checked, disabled, ariaLabel, onChange) {
  const wrap = document.createElement("label");
  wrap.className = "switch";
  wrap.addEventListener("click", (e) => e.stopPropagation());

  const input = document.createElement("input");
  input.type = "checkbox";
  input.checked = Boolean(checked);
  input.disabled = Boolean(disabled);
  input.setAttribute("aria-label", ariaLabel);
  input.addEventListener("change", () => onChange(input.checked, input));

  const track = document.createElement("span");
  track.className = "switch-track";
  wrap.append(input, track);
  return wrap;
}

function setPill(el, cls, text) {
  el.className = `status-pill ${cls}`;
  const spans = el.querySelectorAll("span");
  if (spans.length >= 2) {
    spans[1].textContent = text;
  } else {
    el.textContent = text;
  }
}

function renderHeader(state) {
  const hasCourse = Boolean(state && state.course_dir && state.config);
  els.courseSelect.replaceChildren();
  const courses = state?.courses || [];

  if (!courses.length) {
    const opt = document.createElement("option");
    opt.textContent = "No courses found";
    els.courseSelect.appendChild(opt);
    els.courseSelect.disabled = true;
  } else {
    els.courseSelect.disabled = false;
    for (const c of courses) {
      const opt = document.createElement("option");
      opt.value = c.course_dir;
      opt.textContent = c.course_title ? `${c.course_code} · ${c.course_title}` : c.course_code;
      if (c.course_dir === state.course_dir) opt.selected = true;
      els.courseSelect.appendChild(opt);
    }
  }

  renderHostModePill();

  if (!hasCourse || !state.lock_status) {
    setPill(els.lockPill, "pill-neutral", "No Course");
    els.drivePill.classList.add("hidden");
    els.reconnectBtn.classList.add("hidden");
    els.quotaPill.classList.add("hidden");
    els.chatResetBanner?.classList.add("hidden");
    els.nlmSetupBanner?.classList.add("hidden");
    els.violationsBox?.classList.add("hidden");
    els.activeCount.textContent = "0 / 0 active";
    els.refreshNotebookBtn.disabled = true;
    els.studioBtn.disabled = true;
    els.customChatBar.classList.add("hidden");
    return;
  }

  const lock = state.lock_status;
  const pending = Number(lock.pending_nlm_sync_count || 0);
  if (lock.is_securely_locked) {
    if (pending > 0) {
      setPill(els.lockPill, "pill-warn", `${pending} Pending Sync`);
    } else {
      setPill(els.lockPill, "pill-ok", "Notebook Locked");
    }
  } else {
    setPill(els.lockPill, "pill-neutral", "Local Draft");
  }

  const driveEnabled = Boolean(state.config?.sync?.google_drive?.enabled);
  const driveSync = state.drive_sync || { status: "idle", message: "" };
  if (driveEnabled || driveSync.status !== "idle") {
    const pill = describeDrivePill(driveSync, state.config?.sync?.google_drive);
    els.drivePill.classList.remove("hidden");
    els.drivePill.className = `status-pill ${pill.cls}`;
    els.drivePillText.textContent = pill.text;
    els.drivePill.title = pill.tooltip;
    els.drivePill.setAttribute("aria-label", `${pill.text}: ${pill.tooltip}`);
    els.reconnectBtn.classList.toggle("hidden", !pill.showReconnect);
  } else {
    els.drivePill.classList.add("hidden");
    els.drivePill.removeAttribute("title");
    els.drivePill.removeAttribute("aria-label");
    els.reconnectBtn.classList.add("hidden");
  }

  const usage = lock.last_usage;
  if (usage && (usage.five_hour_used_pct != null || usage.weekly_used_pct != null)) {
    const fh = Math.round(Number(usage.five_hour_used_pct || 0));
    els.quotaPill.classList.remove("hidden");
    els.quotaPill.className = `status-pill ${fh >= 80 ? "pill-warn" : "pill-neutral"}`;
    els.quotaPill.textContent = `5h ${fh}%`;
  } else {
    els.quotaPill.classList.add("hidden");
  }

  els.activeCount.textContent = `${lock.active_count || 0} / ${lock.total_primary_count || 0} active`;
  els.refreshNotebookBtn.disabled = false;
  els.studioBtn.disabled = false;
  if (isStandalone) {
    els.refreshNotebookBtn.textContent = "Open NotebookLM";
  } else {
    els.refreshNotebookBtn.textContent = "Refresh Notebook";
  }
  if (els.standaloneBridgePill) els.standaloneBridgePill.classList.toggle("hidden", !isStandalone);

  const nlm = state.config.sync?.notebooklm || {};
  const gdrive = state.config.sync?.google_drive || {};
  const level = state.strictness_level || state.config.strictness_level || "level_1_open";
  const quotas = state.rubric_quotas || state.config.rubric_quotas || {};
  els.strictnessSelect.value = level;
  els.lengthModeSelect.value =
    state.custom_instructions_meta?.length_mode || state.config.custom_instructions_length_mode || "Default";
  els.quotaMinBase.value = String(quotas.min_base_papers ?? 1);
  els.quotaMinSecondary.value = String(quotas.min_secondary_refereed ?? 2);
  els.quotaMinTotal.value = String(quotas.min_total_primary ?? 3);
  els.provenanceConfirmBox.classList.add("hidden");
  els.gdriveEnabled.checked = Boolean(gdrive.enabled);
  els.gdriveFolderId.value = gdrive.folder_id || "";
  els.nlmEnabled.checked = Boolean(nlm.enabled);
  els.nlmUrl.value = nlm.notebook_url || "";

  if (els.instructionsDriftBadge && state.custom_instructions_meta) {
    const drift = Boolean(state.custom_instructions_meta.drift_detected);
    els.instructionsDriftBadge.textContent = drift ? "Needs Push" : "Synced";
    els.instructionsDriftBadge.className = `sync-tag ${drift ? "warn" : "ok"}`;
  }

  els.chatResetBanner.classList.toggle("hidden", !nlm.sources_dirty_chat_reset_needed);
  if (els.nlmSetupBanner) {
    const showNlmSetup = shouldShowNotebookLmSetupBanner(
      state,
      isNlmBannerDismissed(state.course_dir),
    );
    els.nlmSetupBanner.classList.toggle("hidden", !showNlmSetup);
  }
  const violations = lock.violations || [];
  if (!lock.is_securely_locked && violations.length > 0 && state.config.source_lock_mode === "strict_notebooklm") {
    els.violationsBox.textContent = violations.join(" ");
    els.violationsBox.classList.remove("hidden");
  } else {
    els.violationsBox.classList.add("hidden");
  }

  const canMessage = !isStandalone && Boolean(hostCaps?.message);
  els.customChatBar.classList.toggle("hidden", !canMessage);
  els.pinContextBtn.classList.toggle("hidden", isStandalone || !hostCaps?.updateModelContext);
}

function renderSourceContextBar(state) {
  if (!els.sourceContextBar || !els.sourceContextPath || !els.sourceContextActionBtn) return;
  if (!state?.course_dir) {
    els.sourceContextBar.classList.add("hidden");
    return;
  }
  els.sourceContextBar.classList.remove("hidden");
  if (sourceViewMode === "drive") {
    const folderId = String(state.config?.sync?.google_drive?.folder_id || "").trim();
    if (folderId) {
      els.sourceContextPath.textContent = `Drive Folder ID: ${folderId}`;
      els.sourceContextPath.title = driveFolderUrl(folderId);
      els.sourceContextActionBtn.textContent = "Open Drive Folder";
      els.sourceContextActionBtn.onclick = () => {
        if (isStandalone) {
          window.open(driveFolderUrl(folderId), "_blank", "noopener");
        } else {
          revealSourceFile(state.course_dir, "drive", { drive_folder_id: folderId });
        }
      };
    } else {
      els.sourceContextPath.textContent = "No Google Drive folder linked yet";
      els.sourceContextPath.title = "";
      els.sourceContextActionBtn.textContent = "Open Settings";
      els.sourceContextActionBtn.onclick = () => setActiveView("settings");
    }
    return;
  }
  els.sourceContextPath.textContent = state.course_dir;
  els.sourceContextPath.title = state.course_dir;
  els.sourceContextActionBtn.textContent = "Open Folder";
  els.sourceContextActionBtn.onclick = () =>
    revealSourceFile(state.course_dir, "local", { local_path: "." });
}

function renderSources(state) {
  els.sourcesContainer.replaceChildren();
  const counts = countSourcesByLocation(state?.manifest?.items || {});
  if (els.sourceModeLocal) els.sourceModeLocal.textContent = `Local (${counts.localCount})`;
  if (els.sourceModeDrive) els.sourceModeDrive.textContent = `Drive (${counts.driveCount})`;
  renderSourceContextBar(state);

  if (!state || !state.course_dir || !state.manifest) {
    els.sourcesContainer.appendChild(els.emptyState);
    els.emptyState.classList.remove("hidden");
    return;
  }

  const filterQ = els.sourceFilter.value.trim().toLowerCase();
  const allItems = Object.entries(state.manifest.items || {});
  if (allItems.length === 0) {
    const empty = document.createElement("div");
    empty.className = "empty-state";
    empty.innerHTML =
      '<p class="empty-title">No sources indexed yet</p><p class="empty-sub">Connect a Google Drive folder or sync Brightspace files to populate this hub.</p>';
    els.sourcesContainer.appendChild(empty);
    return;
  }

  const items = allItems.filter(([, item]) => matchesLocationMode(item, sourceViewMode));
  if (items.length === 0) {
    const empty = document.createElement("div");
    empty.className = "empty-state";
    empty.innerHTML =
      sourceViewMode === "drive"
        ? '<p class="empty-title">No Google Drive files indexed yet</p><p class="empty-sub">Sync a Google Drive folder or switch to Local to view workspace files.</p>'
        : '<p class="empty-title">No local files in this workspace</p><p class="empty-sub">Sync course files locally or switch to Drive to view Google Drive files.</p>';
    els.sourcesContainer.appendChild(empty);
    return;
  }

  const grouped = new Map();
  for (const cat of CATEGORY_ORDER) grouped.set(cat, []);
  for (const [tid, item] of items) {
    const titleText = humanizeSourceTitle(item, tid);
    if (filterQ && !titleText.toLowerCase().includes(filterQ) && !categoryDisplayName(itemCategory(item)).toLowerCase().includes(filterQ)) {
      continue;
    }
    const cat = itemCategory(item);
    if (!grouped.has(cat)) grouped.set(cat, []);
    grouped.get(cat).push([tid, item, titleText]);
  }

  const nlmEnabled = Boolean(state.config?.sync?.notebooklm?.enabled);
  let renderedGroups = 0;

  for (const [cat, entries] of grouped.entries()) {
    if (entries.length === 0) continue;
    renderedGroups++;
    entries.sort((a, b) => a[2].localeCompare(b[2]));

    const eligible = entries.filter(([, it]) => isEligiblePrimary(it));
    const activeInCat = eligible.filter(([, it]) => Boolean(it.active_for_query)).length;
    const allGroupActive = eligible.length > 0 && activeInCat === eligible.length;

    const section = document.createElement("section");
    section.className = `group-block${collapsedGroups.has(cat) ? " is-collapsed" : ""}`;

    const head = document.createElement("div");
    head.className = "group-head";
    head.addEventListener("click", () => {
      if (collapsedGroups.has(cat)) collapsedGroups.delete(cat);
      else collapsedGroups.add(cat);
      section.classList.toggle("is-collapsed");
    });

    const headLeft = document.createElement("div");
    headLeft.className = "group-head-left";
    const chev = document.createElement("span");
    chev.className = "chevron";
    chev.textContent = "▾";
    const title = document.createElement("span");
    title.className = "group-title";
    title.textContent = categoryDisplayName(cat);
    headLeft.append(chev, title);

    const headRight = document.createElement("div");
    headRight.className = "group-head-right";
    const count = document.createElement("span");
    count.className = "group-count";
    count.textContent = `${activeInCat}/${eligible.length}`;
    headRight.appendChild(count);

    if (eligible.length > 0) {
      headRight.appendChild(
        makeToggleSwitch(
          allGroupActive,
          false,
          `Toggle all in ${categoryDisplayName(cat)}`,
          (checked) => bulkToggleCategory(cat, checked),
        ),
      );
    }

    head.append(headLeft, headRight);
    section.appendChild(head);

    const list = document.createElement("div");
    list.className = "source-list";

    for (const [tid, item, cleanTitle] of entries) {
      const canToggle = isEligiblePrimary(item);
      const row = document.createElement("div");
      row.className = `source-row${canToggle ? "" : " is-disabled"}`;

      const info = document.createElement("div");
      info.className = "source-info";

      const badge = document.createElement("span");
      badge.className = "type-badge";
      badge.textContent = fileTypeBadge(item);
      info.appendChild(badge);

      const canRevealLocal = sourceViewMode === "local" && Boolean(item.local_path);
      const canRevealDrive = sourceViewMode === "drive" && Boolean(item.drive_file_id);
      if ((canRevealLocal || canRevealDrive) && item.status !== "excluded_assessment") {
        const openHandler = () => {
          if (canRevealDrive) {
            if (isStandalone) window.open(driveFileUrl(item.drive_file_id), "_blank", "noopener");
            else revealSourceFile(state.course_dir, "drive", { drive_file_id: item.drive_file_id });
          } else {
            revealSourceFile(state.course_dir, "local", { local_path: item.local_path });
          }
        };
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "source-title-btn";
        btn.textContent = cleanTitle;
        btn.title = canRevealDrive
          ? `Open in Google Drive: ${cleanTitle}`
          : `Locate in File Explorer: ${item.local_path}`;
        btn.addEventListener("click", openHandler);
        info.appendChild(btn);

        const openBtn = document.createElement("button");
        openBtn.type = "button";
        openBtn.className = "btn btn-ghost btn-sm source-open-btn";
        openBtn.textContent = canRevealDrive ? "Drive" : "Open";
        openBtn.title = btn.title;
        openBtn.addEventListener("click", openHandler);
        info.appendChild(openBtn);
      } else {
        const span = document.createElement("span");
        span.className = "source-title-text";
        span.textContent = cleanTitle;
        span.title = cleanTitle;
        info.appendChild(span);
      }

      const right = document.createElement("div");
      right.className = "source-right";
      const tag = syncStatusTag(item, nlmEnabled, canToggle);
      const tagEl = document.createElement("span");
      tagEl.className = `sync-tag ${tag.cls}`;
      tagEl.textContent = tag.text;
      right.appendChild(tagEl);

      right.appendChild(
        makeToggleSwitch(
          Boolean(item.active_for_query),
          !canToggle,
          `Toggle ${cleanTitle}`,
          (checked, inputEl) => toggleSource(tid, checked, inputEl),
        ),
      );

      row.append(info, right);
      list.appendChild(row);
    }

    section.appendChild(list);
    els.sourcesContainer.appendChild(section);
  }

  if (renderedGroups === 0 && filterQ) {
    const empty = document.createElement("div");
    empty.className = "empty-state";
    empty.innerHTML = '<p class="empty-title">No matching sources</p>';
    els.sourcesContainer.appendChild(empty);
  }
}

function renderStudioOutputs(state) {
  const outputs = state?.studio_outputs || [];
  els.outputsList.replaceChildren();
  if (!state?.course_dir || outputs.length === 0) {
    els.studioOutputsSection.classList.add("hidden");
    return;
  }
  els.studioOutputsSection.classList.remove("hidden");
  els.outputsCount.textContent = `${outputs.length} ready`;

  for (const out of outputs) {
    const row = document.createElement("div");
    row.className = "output-row";

    const meta = document.createElement("div");
    meta.className = "output-meta";
    const badge = document.createElement("span");
    badge.className = "type-badge";
    badge.textContent = (out.ext || ".md").slice(1).toUpperCase();
    const title = document.createElement("span");
    title.className = "output-title";
    title.textContent = `${out.title} · ${out.kind}`;
    meta.append(badge, title);

    const viewBtn = document.createElement("button");
    viewBtn.type = "button";
    viewBtn.className = "btn btn-secondary btn-sm";
    viewBtn.textContent = out.viewable ? "View" : "Open";
    viewBtn.addEventListener("click", () => {
      if (out.viewable) openStudioViewer(out);
      else openCourseFile(state.course_dir, out.rel_path);
    });

    row.append(meta, viewBtn);
    els.outputsList.appendChild(row);
  }
}

function parseTableCells(line) {
  const trimmed = line.trim().replace(/^\|/, "").replace(/\|$/, "");
  return trimmed.split("|").map((cell) => cell.trim());
}

function isTableSeparatorRow(line) {
  return /^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|?\s*$/.test(String(line || ""));
}

function renderMarkdownSafe(container, text) {
  container.replaceChildren();
  const lines = String(text || "").split(/\r?\n/);
  let ul = null;
  for (let i = 0; i < lines.length; i += 1) {
    const line = lines[i];
    const trimmed = line.trim();
    if (!trimmed) {
      ul = null;
      continue;
    }
    if (
      trimmed.includes("|") &&
      i + 1 < lines.length &&
      isTableSeparatorRow(lines[i + 1])
    ) {
      ul = null;
      const table = document.createElement("table");
      table.className = "md-table";
      const thead = document.createElement("thead");
      const headRow = document.createElement("tr");
      for (const cellText of parseTableCells(line)) {
        const th = document.createElement("th");
        th.textContent = cellText;
        headRow.appendChild(th);
      }
      thead.appendChild(headRow);
      table.appendChild(thead);
      const tbody = document.createElement("tbody");
      i += 2;
      while (i < lines.length && lines[i].trim().includes("|")) {
        const tr = document.createElement("tr");
        for (const cellText of parseTableCells(lines[i])) {
          const td = document.createElement("td");
          td.textContent = cellText;
          tr.appendChild(td);
        }
        tbody.appendChild(tr);
        i += 1;
      }
      i -= 1;
      table.appendChild(tbody);
      container.appendChild(table);
      continue;
    }
    const heading = trimmed.match(/^(#{1,3})\s+(.*)$/);
    if (heading) {
      ul = null;
      const h = document.createElement(`h${heading[1].length}`);
      h.textContent = heading[2];
      container.appendChild(h);
      continue;
    }
    if (/^[-*]\s+/.test(trimmed)) {
      if (!ul) {
        ul = document.createElement("ul");
        container.appendChild(ul);
      }
      const li = document.createElement("li");
      li.textContent = trimmed.replace(/^[-*]\s+/, "");
      ul.appendChild(li);
      continue;
    }
    ul = null;
    const p = document.createElement("p");
    p.textContent = line;
    container.appendChild(p);
  }
}

function scheduleDrivePollIfSyncing(state) {
  if (drivePollTimer) {
    clearTimeout(drivePollTimer);
    drivePollTimer = null;
  }
  if (state?.drive_sync?.status === "syncing" && state.course_dir) {
    drivePollTimer = setTimeout(() => refreshState(state.course_dir), 1800);
  }
}

function scheduleChatResetWatch(state) {
  if (chatResetPollTimer) {
    clearTimeout(chatResetPollTimer);
    chatResetPollTimer = null;
  }
  const courseDir = state?.course_dir || null;
  const dirty = Boolean(state?.config?.sync?.notebooklm?.sources_dirty_chat_reset_needed);
  if (
    courseDir &&
    lastChatResetState.courseDir === courseDir &&
    lastChatResetState.dirty &&
    !dirty
  ) {
    showNotice("NotebookLM chat history cleared.");
  }
  lastChatResetState = { courseDir, dirty };
  if (courseDir && dirty) {
    chatResetPollTimer = setTimeout(() => {
      if (!document.hidden && currentState?.course_dir === courseDir) {
        refreshState(courseDir);
      }
    }, 4000);
  }
}

function getCourseSemesterLabel(course) {
  if (!course) return "Other";
  const fromCourse =
    typeof extractCourseSemester === "function" ? extractCourseSemester(course) : "";
  if (fromCourse) return fromCourse;
  const fallback =
    typeof parseSemesterCode === "function"
      ? parseSemesterCode(course.semester || course.course_dir || course.course_code || "")
      : "";
  return fallback || "Other";
}

function renderSourcesSubView() {
  const showLauncher = sourcesSubView === "launcher" && Boolean(currentState?.course_dir);
  if (els.courseViewNav) {
    els.courseViewNav.classList.toggle("hidden", !showLauncher);
  }
  if (els.courseLibraryView) {
    els.courseLibraryView.classList.toggle("hidden", showLauncher);
  }
  if (els.courseAppLauncher) {
    els.courseAppLauncher.classList.toggle("hidden", !showLauncher);
  }
  if (els.customizeModulesMenu) {
    els.customizeModulesMenu.classList.toggle("hidden", !showLauncher);
  }
  if (els.moduleQueueStudio) {
    els.moduleQueueStudio.classList.toggle("hidden", !showLauncher);
  }
  if (els.moduleSyncStatus) {
    els.moduleSyncStatus.classList.toggle("hidden", !showLauncher);
  }
  if (els.driveSourcesPanel) {
    els.driveSourcesPanel.classList.toggle("hidden", !showLauncher || !driveLibraryOpen);
  }
  if (els.appDriveLibraryBtn) {
    els.appDriveLibraryBtn.setAttribute("aria-expanded", String(showLauncher && driveLibraryOpen));
  }
  renderWorkspaceModules(currentState);
}

function getCourseGroupLabel(course) {
  if (course?.folder) return String(course.folder);
  return getCourseSemesterLabel(course);
}

function getWritableCourseFolders(state) {
  const folders = Array.isArray(state?.course_folders) ? state.course_folders : [];
  const hasExternalProjects = (state?.courses || []).some(
    (c) => c.folder === "Projects" && c.in_courses_root === false,
  );
  return folders.filter((f) => !(f === "Projects" && hasExternalProjects));
}

function renderCourseLibrary(state) {
  if (!els.semesterTabs || !els.courseTilesGrid) return;
  const courses = state?.courses || [];
  const diskFolders = Array.isArray(state?.course_folders) ? state.course_folders : [];
  const writableFolders = getWritableCourseFolders(state);
  const semesters = [];
  for (const f of diskFolders) {
    if (f && f !== "All" && !semesters.includes(f)) semesters.push(f);
  }
  for (const c of courses) {
    const label = getCourseGroupLabel(c);
    if (label && label !== "All" && !semesters.includes(label)) semesters.push(label);
  }
  if (selectedSemester !== "All" && !semesters.includes(selectedSemester)) {
    selectedSemester = "All";
  }

  els.semesterTabs.replaceChildren();
  for (const sem of ["All", ...semesters]) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `semester-tab${selectedSemester === sem ? " is-active" : ""}`;
    btn.setAttribute("role", "tab");
    btn.setAttribute("aria-selected", selectedSemester === sem ? "true" : "false");
    btn.textContent = sem;
    btn.addEventListener("click", () => {
      selectedSemester = sem;
      renderCourseLibrary(currentState);
    });
    els.semesterTabs.appendChild(btn);
  }

  if (els.zipImportStatus) {
    const hostMode = getHostMode();
    if (hostMode !== "standalone") {
      els.zipImportStatus.textContent =
        `Direct ZIP upload runs in Standalone Dashboard (127.0.0.1:${getBridgePort()}). Click to send or copy TOC ZIP Handoff.`;
    } else if (writableFolders.includes(selectedSemester)) {
      els.zipImportStatus.textContent = `Drop a Brightspace .zip here to import into "${selectedSemester}"`;
    } else {
      els.zipImportStatus.textContent = "Drop a Brightspace Table of Contents .zip here or click to choose";
    }
  }

  const filtered =
    selectedSemester === "All"
      ? courses
      : courses.filter((c) => getCourseGroupLabel(c) === selectedSemester);

  if (els.libraryCourseCount) {
    els.libraryCourseCount.textContent = `${filtered.length} ${filtered.length === 1 ? "course" : "courses"}`;
  }

  els.courseTilesGrid.replaceChildren();
  if (filtered.length === 0) {
    const empty = document.createElement("div");
    empty.className = "empty-state";
    const isFolderEmpty = selectedSemester !== "All" && diskFolders.includes(selectedSemester);
    const emptyTitle = document.createElement("p");
    emptyTitle.className = "empty-title";
    emptyTitle.textContent = isFolderEmpty ? `Folder "${selectedSemester}" is empty` : "No courses found";
    const emptySub = document.createElement("p");
    emptySub.className = "empty-sub";
    emptySub.textContent = isFolderEmpty
      ? "Import a Brightspace ZIP or move a course into this folder."
      : "Sync a Brightspace course or import a Table of Contents ZIP to see course tiles here.";
    empty.append(emptyTitle, emptySub);
    els.courseTilesGrid.appendChild(empty);
    return;
  }

  for (const c of filtered) {
    const semLabel = getCourseGroupLabel(c);
    const isCurrent = c.course_dir === state?.course_dir;
    const tile = document.createElement("div");
    tile.className = `course-tile${isCurrent ? " is-current" : ""}`;
    tile.setAttribute("role", "button");
    tile.tabIndex = 0;

    const top = document.createElement("div");
    top.className = "course-tile-top";
    const code = document.createElement("span");
    code.className = "course-tile-code";
    code.textContent = c.course_code || "COURSE";
    const sem = document.createElement("span");
    sem.className = "sync-tag";
    sem.textContent = semLabel;
    top.append(code, sem);

    const title = document.createElement("span");
    title.className = "course-tile-title";
    title.textContent = c.course_title || c.course_dir || "Course Workspace";

    const footer = document.createElement("div");
    footer.className = "course-tile-footer";

    const meta = document.createElement("span");
    meta.className = "course-tile-meta";
    if (isCurrent && state?.lock_status) {
      meta.textContent = `${state.lock_status.active_count || 0} / ${state.lock_status.total_primary_count || 0} active`;
    } else if (c.active_count != null || c.total_primary_count != null) {
      meta.textContent = `${c.active_count || 0} / ${c.total_primary_count || 0} active`;
    } else if (c.source_count != null) {
      meta.textContent = `${c.source_count} sources`;
    } else {
      meta.textContent = "Open course tools";
    }
    footer.appendChild(meta);

    if (c.in_courses_root === false) {
      const projBadge = document.createElement("span");
      projBadge.className = "sync-tag";
      projBadge.title = "Sibling Projects folder outside courses_root (read-only)";
      projBadge.textContent = c.folder || "Projects";
      footer.appendChild(projBadge);
    } else {
      const moveSelect = document.createElement("select");
      moveSelect.className = "course-tile-move";
      moveSelect.setAttribute("aria-label", `Move ${c.course_code || "course"} to folder`);
      moveSelect.title = "Move course to folder";

      const rootOpt = document.createElement("option");
      rootOpt.value = "";
      rootOpt.textContent = "(Unfiled)";
      if (!c.folder) rootOpt.selected = true;
      moveSelect.appendChild(rootOpt);

      for (const folderName of writableFolders) {
        const opt = document.createElement("option");
        opt.value = folderName;
        opt.textContent = folderName;
        if (c.folder === folderName) opt.selected = true;
        moveSelect.appendChild(opt);
      }

      moveSelect.addEventListener("click", (e) => e.stopPropagation());
      moveSelect.addEventListener("keydown", (e) => e.stopPropagation());
      moveSelect.addEventListener("change", async (e) => {
        e.stopPropagation();
        const targetFolder = moveSelect.value;
        const next = await callAppTool("app_move_course_folder", {
          course_dir: c.course_dir,
          target_folder: targetFolder,
        });
        if (next) {
          renderState(next);
          showNotice(
            targetFolder
              ? `Moved ${c.course_code || "course"} to "${targetFolder}".`
              : `Moved ${c.course_code || "course"} to Unfiled root.`,
          );
        } else {
          renderCourseLibrary(currentState);
        }
      });
      footer.appendChild(moveSelect);
    }

    const openTile = async () => {
      sourcesSubView = "launcher";
      driveLibraryOpen = true;
      renderSourcesSubView();
      if (c.course_dir && c.course_dir !== currentState?.course_dir) {
        await refreshState(c.course_dir);
      } else {
        renderCourseLauncher(currentState);
      }
    };
    tile.addEventListener("click", openTile);
    tile.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        openTile();
      }
    });

    tile.append(top, title, footer);
    els.courseTilesGrid.appendChild(tile);
  }
}

function renderCourseLauncher(state) {
  const cfg = state?.config || {};
  const activeCourse = (state?.courses || []).find((c) => c.course_dir === state?.course_dir);
  if (els.launcherCourseCode) {
    els.launcherCourseCode.textContent = cfg.course_code || activeCourse?.course_code || "COURSE";
  }
  if (els.launcherCourseTitle) {
    els.launcherCourseTitle.textContent =
      cfg.course_title || activeCourse?.course_title || state?.course_dir || "Select a course";
  }
  if (els.launcherSemesterBadge) {
    els.launcherSemesterBadge.textContent = getCourseSemesterLabel(
      activeCourse || { course_dir: state?.course_dir, course_code: cfg.course_code, semester: cfg.semester },
    );
  }
  if (els.localBridgeBadge) {
    els.localBridgeBadge.classList.toggle("hidden", !state?.local_bridge?.available);
  }
  renderSourcesSubView();
}

function normalizeCheatSheetModes() {
  if (Array.isArray(CHEAT_SHEET_MODES)) {
    return CHEAT_SHEET_MODES.map((m) =>
      typeof m === "string" ? { id: m, label: m } : { id: m.id ?? m.value ?? m.key, label: m.label ?? m.name ?? m.id },
    );
  }
  return Object.entries(CHEAT_SHEET_MODES || {}).map(([id, val]) =>
    typeof val === "string" ? { id, label: val } : { id, label: val?.label ?? val?.name ?? id, ...val },
  );
}

function normalizeStudioPresets() {
  if (Array.isArray(STUDIO_PRESETS)) {
    return STUDIO_PRESETS.map((p) => ({
      id: p.id ?? p.key,
      label: p.label ?? p.title ?? p.name ?? p.id,
      contentType: p.studioType ?? p.contentType ?? p.content_type ?? p.type ?? "report",
    }));
  }
  return Object.entries(STUDIO_PRESETS || {}).map(([id, val]) => ({
    id,
    label: val?.label ?? val?.title ?? val?.name ?? id,
    contentType: val?.studioType ?? val?.contentType ?? val?.content_type ?? val?.type ?? "report",
  }));
}

function updateStudioCharCount() {
  if (!els.studioFocus || !els.studioFocusCount) return;
  const maxChars = Number(STUDIO_PROMPT_MAX_CHARS) || 5000;
  const len = els.studioFocus.value.length;
  els.studioFocusCount.textContent = `${len} / ${maxChars}`;
  els.studioFocusCount.classList.toggle("is-warn", len >= Math.floor(maxChars * 0.9));
  updateStudioPreview();
}

function getSourceMixCounts(state) {
  const items = Object.values(state?.manifest?.items || {});
  const primary = items.filter((item) => isEligiblePrimary(item));
  const active = primary.filter((item) => Boolean(item.active_for_query));
  return { activeCount: active.length, totalCount: primary.length };
}

function updateStudioStatusAndCapacity(state) {
  const { activeCount, totalCount } = getSourceMixCounts(state);
  const pct = totalCount > 0 ? Math.min(100, Math.round((activeCount / totalCount) * 100)) : 0;
  if (els.studioCapacityCount) {
    els.studioCapacityCount.textContent = `${activeCount} / ${totalCount} active`;
  }
  if (els.studioCapacityFill) {
    els.studioCapacityFill.style.width = `${pct}%`;
  }
  if (els.sourcesMixBar && els.sourcesMixCount && els.sourcesMixFill) {
    els.sourcesMixBar.classList.toggle("hidden", totalCount === 0);
    els.sourcesMixCount.textContent = `${activeCount} / ${totalCount} active`;
    els.sourcesMixFill.style.width = `${pct}%`;
  }
  if (els.studioContextStatus) {
    const code = state?.config?.course_code || "No course";
    const nlmUrl = state?.config?.sync?.notebooklm?.notebook_url || "";
    const bridgeLive = Boolean(state?.local_bridge?.available);
    const hasReset = Boolean(state?.config?.sync?.notebooklm?.sources_dirty_chat_reset_needed);
    els.studioContextStatus.className = `context-status-bar ${hasReset ? "is-warn" : activeCount > 0 ? "is-ok" : ""}`;
    if (studioTarget === "gemini") {
      els.studioContextStatus.textContent = bridgeLive
        ? `${code}: Local FxckMcp bridge live with ${activeCount} active sources.`
        : `${code}: Gemini Web handoff mode (${activeCount} active local sources).`;
    } else {
      els.studioContextStatus.textContent = nlmUrl
        ? `${code}: NotebookLM linked (${activeCount} active sources${hasReset ? ", refresh recommended" : ""}).`
        : `${code}: ${activeCount} active sources ready (link a NotebookLM URL in Settings).`;
    }
  }
}

function updateStudioPreview() {
  if (!els.studioCommandPreview) return;
  const code = currentState?.config?.course_code || "course";
  const dir = currentState?.course_dir || "";
  const nlmUrl = currentState?.config?.sync?.notebooklm?.notebook_url || "";
  const bridgeLive = Boolean(currentState?.local_bridge?.available);
  els.studioCommandPreview.textContent = buildStudioCommandPreview({
    target: studioTarget,
    courseCode: code,
    courseDir: dir,
    notebookUrl: nlmUrl,
    contentType: els.studioType?.value || "report",
    language: els.studioLanguage?.value?.trim() || "English",
    videoStyle: els.studioVideoStyle?.value || "classroom",
    focus: els.studioFocus?.value?.trim() || "",
    bridgeLive,
  });
  if (els.studioGenerateBtn) {
    const mode = getHostMode();
    if (studioTarget === "gemini") {
      els.studioGenerateBtn.textContent = "Copy for Gemini Web";
    } else if (mode === "standalone") {
      els.studioGenerateBtn.textContent = "Copy for NotebookLM";
    } else if (mode === "sidebar_readonly") {
      els.studioGenerateBtn.textContent = "Copy Prompt (View-Only Sidebar)";
    } else {
      els.studioGenerateBtn.textContent = "Queue in NotebookLM";
    }
  }
}

function applyWorkspaceLayout(mode) {
  const valid = ["compact", "cozy", "grid"].includes(mode) ? mode : "cozy";
  const shell = document.getElementById("app") || document.querySelector(".hub-shell");
  if (shell) {
    shell.classList.remove("layout-compact", "layout-cozy", "layout-grid");
    shell.classList.add(`layout-${valid}`);
  }
  if (els.workspaceLayoutBar) {
    for (const btn of els.workspaceLayoutBar.querySelectorAll(".layout-pill")) {
      btn.classList.toggle("is-active", btn.dataset.layout === valid);
    }
  }
  try {
    localStorage.setItem("bss_workspace_layout", valid);
  } catch {
    // ignore storage restriction
  }
}

let activeStudioPresetId = "";

function syncStudioFieldVisibility() {
  els.studioStyleRow?.classList.toggle("hidden", els.studioType?.value !== "video");
  els.studioCheatSheetRow?.classList.toggle("hidden", activeStudioPresetId !== "exam_cheat_sheet");
  if (els.studioDrawerPresets) {
    for (const btn of els.studioDrawerPresets.querySelectorAll(".preset-btn")) {
      btn.classList.toggle("is-active", btn.dataset.presetId === activeStudioPresetId);
    }
  }
}

function applyStudioPreset(preset) {
  activeStudioPresetId = preset?.id || "";
  const modeId = els.studioCheatSheetMode?.value || "";
  const courseCode = currentState?.config?.course_code || "";
  let promptText = "";
  if (typeof buildStudioPresetPrompt === "function") {
    const built = buildStudioPresetPrompt(preset.id, {
      cheatSheetMode: modeId,
      courseCode,
      courseTitle: currentState?.config?.course_title || "",
    });
    promptText = typeof built === "string" ? built : built?.prompt || "";
  }
  const maxChars = Number(STUDIO_PROMPT_MAX_CHARS) || 5000;
  if (els.studioType && preset.contentType) {
    const hasOpt = Array.from(els.studioType.options).some((o) => o.value === preset.contentType);
    if (hasOpt) {
      els.studioType.value = preset.contentType;
    }
  }
  syncStudioFieldVisibility();
  if (els.studioFocus) {
    els.studioFocus.value = String(promptText || "").slice(0, maxChars);
    updateStudioCharCount();
  }
  setActiveView("studio");
}

function initPresetsAndModes() {
  const modes = normalizeCheatSheetModes();
  if (els.studioCheatSheetMode) {
    els.studioCheatSheetMode.replaceChildren();
    for (const m of modes) {
      const opt = document.createElement("option");
      opt.value = m.id;
      opt.textContent = m.label;
      els.studioCheatSheetMode.appendChild(opt);
    }
  }

  const presets = normalizeStudioPresets();
  if (els.studioDrawerPresets) {
    els.studioDrawerPresets.replaceChildren();
    for (const preset of presets) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "preset-btn";
      btn.dataset.presetId = preset.id;
      btn.textContent = preset.label;
      btn.addEventListener("click", () => applyStudioPreset(preset));
      els.studioDrawerPresets.appendChild(btn);
    }
  }
  updateStudioCharCount();
}

function renderAf3TrustBar() {
  if (!els.af3ThresholdSlider) return;
  const threshold = Number(els.af3ThresholdSlider.value ?? DEFAULT_AF3_THRESHOLD ?? 80);
  if (els.af3ThresholdValue) {
    els.af3ThresholdValue.textContent = `${threshold}%`;
  }
  if (typeof evaluateAf3TrustBar === "function") {
    const rawScore = currentState?.last_af3_score ?? currentState?.config?.af3_score;
    const score = Number.isFinite(Number(rawScore)) ? Number(rawScore) : threshold;
    const res = evaluateAf3TrustBar(score, threshold);
    if (els.af3ThresholdValue && res?.status) {
      els.af3ThresholdValue.className = `sync-tag ${res.status}`;
    }
    if (els.af3TrustReadout) {
      const label = res?.label || res?.status || res?.text || "";
      const detail = res?.message || res?.description || "";
      els.af3TrustReadout.textContent = [label, detail].filter(Boolean).join(": ");
    }
  }
}

function renderStyleMatchBar(report = null) {
  if (!els.styleMatchBar) return;
  const data = report || currentState?.last_style_report || null;
  if (!data || typeof data.style_score !== "number") {
    lastStyleFixPrompt = "";
    if (els.styleScoreBadge) {
      els.styleScoreBadge.textContent = currentState?.voice_card?.active ? "Voice Card" : "Ready";
      els.styleScoreBadge.className = "sync-tag ok";
    }
    if (els.styleMatchReadout) {
      const vcNote = currentState?.voice_card?.active
        ? `Active voice card (${currentState.voice_card.scope}). Drop a .md or .tex file to check style.`
        : "Drop a .md or .tex file to run transparent style checks.";
      els.styleMatchReadout.textContent = vcNote;
    }
    if (els.styleFindingsDetails) els.styleFindingsDetails.classList.add("hidden");
    if (els.styleFindingsList) els.styleFindingsList.replaceChildren();
    if (els.copyStyleFixBtn) els.copyStyleFixBtn.classList.add("hidden");
    return;
  }
  const findingsCount = Number(data.style_findings_count ?? data.findings_count ?? (data.style_findings?.length || 0));
  const res = evaluateStyleMatch(data.style_score, findingsCount);
  if (els.styleScoreBadge) {
    els.styleScoreBadge.textContent = `${res.score}%`;
    els.styleScoreBadge.className = `sync-tag ${res.status}`;
  }
  if (els.styleMatchReadout) {
    const scopeTag = data.voice_card_active ? `Voice Card (${data.voice_card_scope || "custom"})` : "Default Style";
    els.styleMatchReadout.textContent = `${res.label} | ${scopeTag}`;
  }
  const previewItems = formatStyleFindingPreview(data.style_findings || data.findings || [], 6);
  if (els.styleFindingsDetails && els.styleFindingsList) {
    els.styleFindingsList.replaceChildren();
    if (previewItems.length > 0) {
      if (els.styleFindingsSummary) {
        const suffix = findingsCount > previewItems.length ? ` (showing ${previewItems.length} of ${findingsCount})` : "";
        els.styleFindingsSummary.textContent = `View flagged lines${suffix}`;
      }
      for (const item of previewItems) {
        const li = document.createElement("li");
        const head = document.createElement("span");
        head.textContent = `[${item.loc}] ${item.rule}: ${item.suggestion}`;
        li.appendChild(head);
        if (item.quote) {
          const q = document.createElement("span");
          q.className = "style-finding-quote";
          q.textContent = `"${item.quote}"`;
          li.appendChild(q);
        }
        els.styleFindingsList.appendChild(li);
      }
      els.styleFindingsDetails.classList.remove("hidden");
    } else {
      els.styleFindingsDetails.classList.add("hidden");
      els.styleFindingsDetails.removeAttribute("open");
    }
  }
  lastStyleFixPrompt = String(data.style_fix_prompt || "").trim();
  if (els.copyStyleFixBtn) {
    els.copyStyleFixBtn.classList.toggle("hidden", !lastStyleFixPrompt);
  }
}

function renderExtensionBridge(state) {
  const bridge = state?.extension_bridge;
  if (!els.extensionBridgeRow) return;
  if (!bridge || typeof bridge !== "object") {
    els.extensionBridgeRow.classList.add("hidden");
    return;
  }
  els.extensionBridgeRow.classList.remove("hidden");
  const port = Number(bridge.port) || 9495;
  const hint = bridge.paired_token_hint ? ` (${bridge.paired_token_hint})` : "";
  if (els.extensionBridgeStatus) {
    els.extensionBridgeStatus.textContent = `Ready :${port}`;
  }
  if (els.extensionBridgeHint) {
    els.extensionBridgeHint.textContent = `Token${hint} on 127.0.0.1:${port}`;
  }
}

function renderExtensions(state) {
  const extensions = Array.isArray(state?.extensions) ? state.extensions : [];
  if (els.extensionsCount) {
    const enabledCount = extensions.filter((e) => e && e.enabled).length;
    els.extensionsCount.textContent = `${enabledCount} active`;
  }
  if (els.extensionsList) {
    els.extensionsList.replaceChildren();
    if (extensions.length === 0) {
      const empty = document.createElement("p");
      empty.className = "extension-row-desc";
      empty.textContent = "No extensions discovered.";
      els.extensionsList.appendChild(empty);
    } else {
      for (const ext of extensions) {
        const row = document.createElement("div");
        row.className = "extension-row";

        const meta = document.createElement("div");
        meta.className = "extension-row-meta";

        const titleLine = document.createElement("div");
        titleLine.className = "extension-row-title-line";
        const nameEl = document.createElement("span");
        nameEl.className = "extension-row-name";
        nameEl.textContent = ext.name || ext.id;
        const badge = document.createElement("span");
        badge.className = `sync-tag ${ext.tier === "first_party" ? "ok" : ext.tier === "dev_optional" ? "warn" : ""}`.trim();
        badge.textContent = formatExtensionTierLabel(ext.tier);
        titleLine.append(nameEl, badge);

        const desc = document.createElement("span");
        desc.className = "extension-row-desc";
        desc.textContent = ext.valid === false ? "Invalid extension.json manifest" : (ext.description || "");
        meta.append(titleLine, desc);

        const toggle = makeToggleSwitch(
          Boolean(ext.enabled),
          ext.valid === false,
          `Toggle ${ext.name || ext.id}`,
          async (nextChecked, inputEl) => {
            try {
              const updated = await callAppTool("app_toggle_extension", {
                ext_id: ext.id,
                enabled: nextChecked,
                course_dir: currentState?.course_dir || undefined,
              });
              if (updated) renderState(updated);
              else if (inputEl) inputEl.checked = !nextChecked;
            } catch {
              if (inputEl) inputEl.checked = !nextChecked;
            }
          },
        );

        row.append(meta, toggle);
        els.extensionsList.appendChild(row);
      }
    }
  }

  if (els.extensionCardsWrap && els.extensionCardsGrid) {
    const cards = collectEnabledExtensionCards(extensions);
    els.extensionCardsGrid.replaceChildren();
    if (cards.length === 0) {
      els.extensionCardsWrap.classList.add("hidden");
      return;
    }
    for (const card of cards) {
      const box = document.createElement("div");
      box.className = "extension-card";

      const head = document.createElement("div");
      head.className = "extension-card-head";
      const title = document.createElement("span");
      title.className = "extension-card-title";
      title.textContent = card.title;
      const badge = document.createElement("span");
      badge.className = `sync-tag ${card.tier === "first_party" ? "ok" : ""}`.trim();
      badge.textContent = formatExtensionTierLabel(card.tier);
      head.append(title, badge);
      box.appendChild(head);

      if (card.subtitle) {
        const sub = document.createElement("p");
        sub.className = "extension-card-sub";
        sub.textContent = card.subtitle;
        box.appendChild(sub);
      }

      const actions = Array.isArray(card.actions) ? card.actions : [];
      if (actions.length > 0) {
        const row = document.createElement("div");
        row.className = "extension-card-actions";
        for (const action of actions) {
          if (!action || !action.label) continue;
          const btn = document.createElement("button");
          btn.type = "button";
          btn.className = "btn btn-ghost btn-sm";
          btn.textContent = action.label;
          btn.addEventListener("click", async () => {
            if (action.kind === "tool" && action.tool) {
              const out = await callAppTool(action.tool, {
                course_dir: currentState?.course_dir || undefined,
              });
              if (out) showNotice(`Ran ${action.label}.`);
            } else if (action.kind === "prompt" && action.prompt) {
              showLauncherActionPreview(card.title, action.prompt, `Ready: ${action.label}`);
            } else if (action.kind === "command" && action.command) {
              const cli = `python scripts/course_sync.py extensions run ${card.extension_id} ${action.command}`;
              await copyTextWithNotice(cli, `Copied command: ${action.command}`, "Unable to copy command.");
            }
          });
          row.appendChild(btn);
        }
        box.appendChild(row);
      }
      els.extensionCardsGrid.appendChild(box);
    }
    els.extensionCardsWrap.classList.remove("hidden");
  }
}

function loadLocalAppearance() {
  try {
    const raw = localStorage.getItem("bss-appearance");
    return raw ? JSON.parse(raw) : {};
  } catch {
    return {};
  }
}

function getEffectivePanelStyle(state) {
  const serverStyle = state?.style?.panel || {};
  const local = loadLocalAppearance();
  return {
    ...serverStyle,
    ...(local && typeof local === "object" ? local : {}),
  };
}

function syncAppearanceControls(panelStyle) {
  if (els.appearanceAccentInput && panelStyle.accentHex) {
    els.appearanceAccentInput.value = panelStyle.accentHex;
  }
  if (els.appearanceGradientSelect && panelStyle.gradientPreset) {
    els.appearanceGradientSelect.value = panelStyle.gradientPreset;
  }
  if (els.appearanceMascotToggle) {
    els.appearanceMascotToggle.checked = panelStyle.showMascotBadge !== false;
  }
}

let inMemoryRibbonConfig = null;

function loadRibbonConfig() {
  try {
    const raw = localStorage.getItem("bss-ribbon-config");
    return normalizeRibbonConfig(raw ? JSON.parse(raw) : inMemoryRibbonConfig);
  } catch {
    return normalizeRibbonConfig(inMemoryRibbonConfig);
  }
}

function saveRibbonConfig(cfg) {
  const normalized = normalizeRibbonConfig(cfg);
  inMemoryRibbonConfig = normalized;
  try {
    localStorage.setItem("bss-ribbon-config", JSON.stringify(normalized));
  } catch {
    // ignore storage restriction
  }
}

function triggerRibbonAction(action) {
  if (action.kind === "preset") {
    const preset = normalizeStudioPresets().find((p) => p.id === action.presetId);
    if (preset) applyStudioPreset(preset);
    else setActiveView("studio");
    return;
  }
  if (action.kind === "action") {
    const target = $(action.targetId);
    if (target) target.click();
  }
}

function loadWorkspaceModules(state) {
  let localSaved = null;
  try {
    const raw = localStorage.getItem("bss-workspace-modules");
    localSaved = raw ? JSON.parse(raw) : null;
  } catch {
    localSaved = null;
  }
  const serverSaved = state?.style?.panel?.workspaceModules || null;
  return normalizeWorkspaceModules(localSaved || serverSaved);
}

async function saveWorkspaceModules(cfg) {
  if (currentState) {
    currentState.style = currentState.style || {};
    currentState.style.panel = currentState.style.panel || {};
    currentState.style.panel.workspaceModules = cfg;
  }
  try {
    localStorage.setItem("bss-workspace-modules", JSON.stringify(cfg));
  } catch {
    // ignore storage restriction
  }
  try {
    await callAppTool("app_save_appearance", { workspaceModules: cfg });
  } catch {
    // keep local setting even if server is unavailable
  }
}

function renderWorkspaceModules(state) {
  const showLauncher = sourcesSubView === "launcher" && Boolean(state?.course_dir);
  const cfg = loadWorkspaceModules(state);
  const hiddenSet = new Set(cfg.hidden);

  if (els.courseWorkspaceModules) {
    const orderMap = new Map(cfg.order.map((id, idx) => [id, idx]));
    for (const el of els.courseWorkspaceModules.querySelectorAll("[data-module-id]")) {
      const modId = el.getAttribute("data-module-id");
      const orderIdx = orderMap.has(modId) ? orderMap.get(modId) : 99;
      el.style.order = String(orderIdx);
      if (modId === "quick-presets") {
        el.classList.toggle("hidden", showLauncher && hiddenSet.has(modId));
      } else if (modId === "course-sources") {
        el.classList.toggle("hidden", !showLauncher || !driveLibraryOpen || hiddenSet.has(modId));
      } else if (modId === "studio-outputs") {
        const hasOutputs = Boolean(state?.course_dir && (state?.studio_outputs || []).length > 0);
        el.classList.toggle("hidden", !showLauncher || !hasOutputs || hiddenSet.has(modId));
      } else {
        el.classList.toggle("hidden", !showLauncher || hiddenSet.has(modId));
      }
    }
  }

  if (els.customizeModulesList) {
    els.customizeModulesList.replaceChildren();
    cfg.order.forEach((id, idx) => {
      const mod = WORKSPACE_MODULES.find((m) => m.id === id);
      if (!mod) return;
      const row = document.createElement("div");
      row.className = "ribbon-menu-row";

      const label = document.createElement("label");
      label.className = "inline-check";
      const cb = document.createElement("input");
      cb.type = "checkbox";
      cb.checked = !hiddenSet.has(id);
      cb.addEventListener("change", () => {
        const next = loadWorkspaceModules(currentState);
        const set = new Set(next.hidden);
        if (cb.checked) set.delete(id);
        else set.add(id);
        next.hidden = Array.from(set);
        saveWorkspaceModules(next);
        renderWorkspaceModules(currentState);
      });
      const span = document.createElement("span");
      span.textContent = mod.label;
      label.append(cb, span);

      const moveWrap = document.createElement("div");
      moveWrap.className = "ribbon-menu-move";
      const upBtn = document.createElement("button");
      upBtn.type = "button";
      upBtn.className = "btn btn-ghost btn-sm";
      upBtn.textContent = "↑";
      upBtn.disabled = idx === 0;
      upBtn.addEventListener("click", () => {
        const next = loadWorkspaceModules(currentState);
        if (idx > 0) {
          [next.order[idx - 1], next.order[idx]] = [next.order[idx], next.order[idx - 1]];
          saveWorkspaceModules(next);
          renderWorkspaceModules(currentState);
        }
      });
      const dnBtn = document.createElement("button");
      dnBtn.type = "button";
      dnBtn.className = "btn btn-ghost btn-sm";
      dnBtn.textContent = "↓";
      dnBtn.disabled = idx === cfg.order.length - 1;
      dnBtn.addEventListener("click", () => {
        const next = loadWorkspaceModules(currentState);
        if (idx < next.order.length - 1) {
          [next.order[idx + 1], next.order[idx]] = [next.order[idx], next.order[idx + 1]];
          saveWorkspaceModules(next);
          renderWorkspaceModules(currentState);
        }
      });
      moveWrap.append(upBtn, dnBtn);
      row.append(label, moveWrap);
      els.customizeModulesList.appendChild(row);
    });
  }
}

function renderQuickPresetsRibbon() {
  if (!els.quickPresetsRibbon) return;
  const cfg = loadRibbonConfig();
  const pinnedSet = new Set(cfg.pinned);
  els.quickPresetsRibbon.innerHTML = "";
  for (const id of cfg.order) {
    if (!pinnedSet.has(id)) continue;
    const action = RIBBON_ACTIONS.find((a) => a.id === id);
    if (!action) continue;
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "preset-btn";
    btn.textContent = action.label;
    btn.addEventListener("click", () => triggerRibbonAction(action));
    els.quickPresetsRibbon.appendChild(btn);
  }
  if (els.customizeRibbonList) {
    els.customizeRibbonList.innerHTML = "";
    cfg.order.forEach((id, idx) => {
      const action = RIBBON_ACTIONS.find((a) => a.id === id);
      if (!action) return;
      const row = document.createElement("div");
      row.className = "ribbon-menu-row";
      const label = document.createElement("label");
      label.className = "inline-check";
      const cb = document.createElement("input");
      cb.type = "checkbox";
      cb.checked = pinnedSet.has(id);
      cb.addEventListener("change", () => {
        const next = loadRibbonConfig();
        const set = new Set(next.pinned);
        if (cb.checked) set.add(id);
        else set.delete(id);
        next.pinned = next.order.filter((x) => set.has(x));
        saveRibbonConfig(next);
        renderQuickPresetsRibbon();
      });
      const span = document.createElement("span");
      span.textContent = action.label;
      label.append(cb, span);

      const moveWrap = document.createElement("div");
      moveWrap.className = "ribbon-menu-move";
      const upBtn = document.createElement("button");
      upBtn.type = "button";
      upBtn.className = "btn btn-ghost btn-sm";
      upBtn.textContent = "↑";
      upBtn.disabled = idx === 0;
      upBtn.addEventListener("click", () => {
        const next = loadRibbonConfig();
        if (idx > 0) {
          [next.order[idx - 1], next.order[idx]] = [next.order[idx], next.order[idx - 1]];
          saveRibbonConfig(next);
          renderQuickPresetsRibbon();
        }
      });
      const dnBtn = document.createElement("button");
      dnBtn.type = "button";
      dnBtn.className = "btn btn-ghost btn-sm";
      dnBtn.textContent = "↓";
      dnBtn.disabled = idx === cfg.order.length - 1;
      dnBtn.addEventListener("click", () => {
        const next = loadRibbonConfig();
        if (idx < next.order.length - 1) {
          [next.order[idx + 1], next.order[idx]] = [next.order[idx], next.order[idx + 1]];
          saveRibbonConfig(next);
          renderQuickPresetsRibbon();
        }
      });
      moveWrap.append(upBtn, dnBtn);
      row.append(label, moveWrap);
      els.customizeRibbonList.appendChild(row);
    });
  }
}

function renderState(state) {
  currentState = state;
  const effectiveStyle = getEffectivePanelStyle(state);
  applyPanelStyle(document.documentElement, effectiveStyle);
  syncAppearanceControls(effectiveStyle);
  renderQuickPresetsRibbon();
  renderHeader(state);
  renderCourseLibrary(state);
  renderCourseLauncher(state);
  renderSources(state);
  renderStudioOutputs(state);
  renderWorkspaceModules(state);
  renderExtensionBridge(state);
  renderExtensions(state);
  updateStudioStatusAndCapacity(state);
  updateStudioPreview();
  scheduleDrivePollIfSyncing(state);
  scheduleChatResetWatch(state);

  if (
    state?.course_dir &&
    state?.config?.sync?.google_drive?.enabled &&
    state?.config?.sync?.google_drive?.folder_id &&
    !autoIndexedCourses.has(state.course_dir)
  ) {
    autoIndexedCourses.add(state.course_dir);
    triggerBackgroundDriveSync(state.course_dir);
  }
}

async function parseStandaloneResponse(resp, fallbackMsg) {
  const ct = String(resp.headers?.get("content-type") || "").toLowerCase();
  const isJson = ct.includes("application/json");
  let data = null;
  let snippet = "";
  if (isJson) {
    try {
      data = await resp.json();
    } catch {
      snippet = "invalid JSON body";
    }
  } else {
    try {
      snippet = (await resp.text()).replace(/\s+/g, " ").trim().slice(0, 120);
    } catch {
      snippet = "";
    }
  }
  if (!resp.ok) {
    const errText =
      (data && (data.error || data.content?.[0]?.text || data.structuredContent?.error)) ||
      `HTTP ${resp.status}${snippet ? `: ${snippet}` : resp.statusText ? `: ${resp.statusText}` : ""}`;
    showNotice(errText || fallbackMsg);
    return null;
  }
  if (!isJson || data === null) {
    showNotice(`HTTP ${resp.status}: Expected JSON response${snippet ? ` (${snippet})` : ""}`);
    return null;
  }
  return data;
}

async function callAppTool(name, args) {
  let res;
  if (isStandalone) {
    const token = readSessionToken();
    const resp = await fetch("/api/tool", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-BSS-Token": token,
      },
      body: JSON.stringify({ name, arguments: args || {} }),
    });
    res = await parseStandaloneResponse(resp, `Server error (${resp.status})`);
    if (!res) return null;
  } else {
    res = await app.callServerTool({ name, arguments: args });
  }
  if (res.isError) {
    const msg = res.content?.[0]?.text || res.structuredContent?.error || "Tool error";
    showNotice(msg);
    return null;
  }
  if (res.structuredContent) return res.structuredContent;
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

async function uploadStandaloneFile(action, file, extraHeaders = {}) {
  const token = readSessionToken();
  const resp = await fetch("/api/upload", {
    method: "POST",
    headers: {
      "X-BSS-Token": token,
      "X-BSS-Action": action,
      "X-BSS-Filename": file.name || "upload.bin",
      ...extraHeaders,
    },
    body: file,
  });
  const res = await parseStandaloneResponse(resp, "Upload failed");
  if (!res) return null;
  if (res.isError) {
    const msg = res.error || res.content?.[0]?.text || res.structuredContent?.error || "Upload failed";
    showNotice(msg);
    return null;
  }
  return res.structuredContent || res;
}

async function refreshState(courseDir) {
  const next = await callAppTool("app_get_state", courseDir ? { course_dir: courseDir } : {});
  if (next) renderState(next);
}

async function triggerBackgroundDriveSync(courseDir) {
  if (!courseDir) return;
  const next = await callAppTool("app_sync_drive_background", { course_dir: courseDir });
  if (next) renderState(next);
}

function readQuotaInputs() {
  return {
    min_base_papers: Math.max(0, Number.parseInt(els.quotaMinBase.value || "1", 10) || 0),
    min_secondary_refereed: Math.max(0, Number.parseInt(els.quotaMinSecondary.value || "2", 10) || 0),
    min_total_primary: Math.max(0, Number.parseInt(els.quotaMinTotal.value || "3", 10) || 0),
  };
}

async function saveSettings(overrides = {}) {
  if (!currentState?.course_dir) return;
  const curLevel = currentState.strictness_level || currentState.config?.strictness_level || "level_1_open";
  const targetLevel = overrides.strictness_level ?? els.strictnessSelect.value;
  if (
    needsProvenanceConfirmation(curLevel, targetLevel) &&
    overrides.provenance_loss_confirmed !== true
  ) {
    els.provenanceConfirmBox.classList.remove("hidden");
    return;
  }
  const levelSpec = STRICTNESS_LEVELS[targetLevel] || STRICTNESS_LEVELS.level_1_open;
  const payload = {
    course_dir: currentState.course_dir,
    strictness_level: targetLevel,
    lock_mode: overrides.lock_mode ?? levelSpec.lockMode,
    provenance_loss_confirmed: Boolean(overrides.provenance_loss_confirmed),
    rubric_quotas: overrides.rubric_quotas ?? readQuotaInputs(),
    custom_instructions_length_mode: overrides.custom_instructions_length_mode ?? els.lengthModeSelect.value,
    google_drive_enabled: overrides.google_drive_enabled ?? els.gdriveEnabled.checked,
    google_drive_folder_id: overrides.google_drive_folder_id ?? els.gdriveFolderId.value.trim(),
    notebooklm_enabled: overrides.notebooklm_enabled ?? els.nlmEnabled.checked,
    notebook_url: overrides.notebook_url ?? els.nlmUrl.value.trim(),
  };
  if (typeof overrides.sources_dirty_chat_reset_needed === "boolean") {
    payload.sources_dirty_chat_reset_needed = overrides.sources_dirty_chat_reset_needed;
  }
  const next = await callAppTool("app_set_lock_mode", payload);
  if (next) {
    els.provenanceConfirmBox.classList.add("hidden");
    renderState(next);
    showNotice("Settings saved.");
  }
}

async function toggleSource(topicId, active, inputEl) {
  if (!currentState?.course_dir) return;
  const next = await callAppTool("app_toggle_source", {
    course_dir: currentState.course_dir,
    topic_id: topicId,
    active,
  });
  if (next) {
    renderState(next);
  } else {
    if (inputEl) inputEl.checked = !active;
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

async function refreshNotebookFlow() {
  if (!currentState?.course_dir || !currentState?.config) return;
  if (currentState.config.sync?.google_drive?.enabled) {
    await triggerBackgroundDriveSync(currentState.course_dir);
  }
  const nlm = currentState.config.sync?.notebooklm || {};
  if (!nlm.enabled) {
    showNotice("Drive refresh queued. Enable NotebookLM Sync in Settings to push sources.");
    return;
  }
  const mode = getHostMode();
  if (mode === "standalone") {
    const targetUrl = nlm.notebook_url || "https://notebooklm.google.com/";
    window.open(targetUrl, "_blank", "noopener");
    showNotice("Opened NotebookLM. Paste Custom Instructions or sync Drive sources.");
    return;
  }
  if (mode === "sidebar_readonly") {
    showNotice(
      "Sidebar is view-only and cannot send chat commands. Open Study Sources inside an Antigravity chat to refresh NotebookLM, or copy Custom Instructions in Settings.",
    );
    return;
  }
  const code = currentState.config.course_code || "course";
  const prompt = `Run course-cloud-sync for ${code} at "${currentState.course_dir}" using NotebookLM's Upload source from Google Drive flow for enabled sources, remove unchecked sources, and clear stale chat history.`;
  const res = await app.sendMessage({
    role: "user",
    content: [{ type: "text", text: prompt }],
  });
  if (res?.isError) showNotice("Host rejected Notebook refresh request.");
  else showNotice("Refreshing NotebookLM from enabled Drive sources...");
}

async function reconnectAuth() {
  const mode = getHostMode();
  if (mode === "standalone") {
    showNotice("Standalone mode uses your local folder directly. Open Google Drive or NotebookLM in a browser tab to sync files.");
    return;
  }
  if (mode === "sidebar_readonly") {
    showNotice("Sidebar is view-only. Open an Antigravity chat and ask to check Google Drive / NotebookLM auth, or run gdrive auth in your terminal.");
    return;
  }
  const res = await app.sendMessage({
    role: "user",
    content: [
      {
        type: "text",
        text: "Check Google Drive and NotebookLM authentication status and guide me to reconnect if needed, then refresh Study Sources.",
      },
    ],
  });
  if (res?.isError) showNotice("Host rejected reconnect request.");
}

async function openStudioViewer(out) {
  if (!currentState?.course_dir) return;
  const res = await callAppTool("app_read_studio_output", {
    course_dir: currentState.course_dir,
    rel_path: out.rel_path,
  });
  if (!res) return;
  activeViewer = { relPath: out.rel_path, rawContent: res.content || "" };
  els.viewerKind.textContent = (out.ext || ".md").slice(1).toUpperCase();
  els.viewerTitle.textContent = res.title || out.title;
  if (out.ext === ".md") {
    renderMarkdownSafe(els.viewerBody, res.content || "");
  } else {
    els.viewerBody.textContent = res.content || "";
  }
  if (res.truncated) {
    showNotice("Showing preview (truncated at 120 KB). Click Open File for full view.");
  }
  setActiveView("viewer");
}

async function revealSourceFile(courseDir, mode, payload) {
  if (!courseDir) return;
  try {
    await callAppTool("app_reveal_source", { course_dir: courseDir, mode, ...payload });
  } catch (err) {
    showNotice(err?.message || "Unable to open source location.");
  }
}

function setSourceViewMode(mode) {
  sourceViewMode = mode === "drive" ? "drive" : "local";
  els.sourceModeLocal?.classList.toggle("is-active", sourceViewMode === "local");
  els.sourceModeDrive?.classList.toggle("is-active", sourceViewMode === "drive");
  els.sourceModeLocal?.setAttribute("aria-selected", String(sourceViewMode === "local"));
  els.sourceModeDrive?.setAttribute("aria-selected", String(sourceViewMode === "drive"));
  renderSources(currentState);
}

async function openCourseFile(courseDir, localPath) {
  if (isStandalone) {
    await revealSourceFile(courseDir, "local", { local_path: localPath, open_file: true });
    return;
  }
  const uri = toFileUri(courseDir, localPath);
  try {
    const res = await app.request(
      { method: "com.google.antigravity/toggle-aux-pane", params: { tabType: "fileView", uri } },
      PASSTHROUGH_SCHEMA,
    );
    if (res?.isError) {
      await revealSourceFile(courseDir, "local", { local_path: localPath, open_file: true });
    }
  } catch (err) {
    await revealSourceFile(courseDir, "local", { local_path: localPath, open_file: true });
  }
}

async function openInstructionsDrawer() {
  if (!currentState?.course_dir) return;
  const res = await callAppTool("app_get_custom_instructions", {
    course_dir: currentState.course_dir,
    length_mode: els.lengthModeSelect?.value || "Default",
  });
  if (!res) return;
  els.instructionsText.value = res.instructions || "";
  els.instructionsChars.textContent = String(res.char_count || 0);
  if (els.instructionsDriftBadge) {
    const drift = Boolean(res.drift_detected);
    els.instructionsDriftBadge.textContent = drift ? "Needs Push" : "Synced";
    els.instructionsDriftBadge.className = `sync-tag ${drift ? "warn" : "ok"}`;
  }
  setActiveView("instructions");
}

async function generateStudioArtifact() {
  if (!currentState?.course_dir || !currentState?.config) return;
  const code = currentState.config.course_code || "course";
  const url = currentState.config.sync?.notebooklm?.notebook_url || "(create or configure notebook first)";
  const kind = els.studioType.value;
  const lang = els.studioLanguage.value.trim() || "English";
  const style = els.studioVideoStyle.value;
  const focus = els.studioFocus.value.trim();
  const prompt = buildStudioCommandPreview({
    target: studioTarget,
    courseCode: code,
    courseDir: currentState.course_dir,
    notebookUrl: url,
    contentType: kind,
    language: lang,
    videoStyle: style,
    focus,
    bridgeLive: Boolean(currentState?.local_bridge?.available),
  });
  const mode = getHostMode();
  if (studioTarget === "gemini" || mode !== "chat") {
    const ok = await copyTextToClipboard(prompt);
    if (ok) {
      if (studioTarget === "gemini") {
        showNotice("Copied Studio prompt for Gemini Web.");
      } else if (mode === "standalone") {
        showNotice("Copied Studio prompt. Paste into NotebookLM Studio.");
      } else {
        showNotice("Copied prompt. Paste it into an Antigravity chat (or open Study Sources inside a chat to run in 1 click).");
      }
    } else {
      showNotice("Select and copy the Command Preview above.");
    }
    return;
  }
  const res = await app.sendMessage({ role: "user", content: [{ type: "text", text: prompt }] });
  if (res?.isError) {
    showNotice("Host rejected Studio command.");
  } else {
    setActiveView("sources");
    showNotice("Studio output queued in NotebookLM.");
  }
}

async function sendCustomNotebookPrompt() {
  if (!currentState?.config) return;
  const q = els.customChatInput.value.trim();
  if (!q) return;
  const code = currentState.config.course_code || "course";
  const url = currentState.config.sync?.notebooklm?.notebook_url || "";
  const prompt = url
    ? `Using the locked NotebookLM notebook (${url}) for ${code}, answer strictly from primary sources via notebook_ask: ${q}`
    : `Answer for ${code} using COURSE_INDEX.md and primary sources: ${q}`;
  const res = await app.sendMessage({ role: "user", content: [{ type: "text", text: prompt }] });
  if (res?.isError) showNotice("Host rejected chat message.");
  else els.customChatInput.value = "";
}

async function pinLockToChat() {
  if (!currentState?.course_dir || !currentState?.config) return;
  const summary = formatPinContext(currentState);
  await app.updateModelContext({ content: [{ type: "text", text: summary }] });
  showNotice("Pinned active source lock to chat.");
}

async function copyTextToClipboard(text) {
  const value = String(text ?? "");
  if (!value) return false;
  try {
    if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
      await navigator.clipboard.writeText(value);
      return true;
    }
  } catch {
    // Fall through to execCommand fallback inside sandboxed webviews/iframes.
  }
  let ta = null;
  try {
    ta = document.createElement("textarea");
    ta.value = value;
    ta.setAttribute("readonly", "");
    ta.style.position = "fixed";
    ta.style.top = "-9999px";
    ta.style.left = "-9999px";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.focus();
    ta.select();
    return Boolean(typeof document.execCommand === "function" && document.execCommand("copy"));
  } catch {
    return false;
  } finally {
    if (ta && typeof ta.remove === "function") ta.remove();
  }
}

async function copyTextWithNotice(text, okMsg, failMsg) {
  const ok = await copyTextToClipboard(text);
  showNotice(ok ? okMsg : failMsg);
  return ok;
}

async function sendLauncherPrompt(prompt, okNotice) {
  if (getHostMode() !== "chat") {
    await copyTextWithNotice(
      prompt,
      "Copied prompt. Paste it into an Antigravity chat (or open Study Sources inside a chat to run in 1 click).",
      "Sidebar is view-only. Open Study Sources inside an Antigravity chat to run this command.",
    );
    return;
  }
  const res = await app.sendMessage({ role: "user", content: [{ type: "text", text: prompt }] });
  if (res?.isError) showNotice("Host rejected command.");
  else showNotice(okNotice);
}

async function handleCompileFile(file) {
  if (!file) return;
  const name = String(file.name || "");
  const lower = name.toLowerCase();
  if (![".md", ".tex", ".xlsx"].some((ext) => lower.endsWith(ext))) {
    showNotice("Only .md, .tex, or .xlsx files are supported.");
    return;
  }
  if (els.compileDropStatus) {
    els.compileDropStatus.textContent = `Selected: ${name}`;
  }
  const code = currentState?.config?.course_code || "course";
  const dir = currentState?.course_dir || "";
  const threshold = Number(els.af3ThresholdSlider?.value ?? DEFAULT_AF3_THRESHOLD ?? 80);
  if (isStandalone) {
    if (els.compileDropStatus) {
      els.compileDropStatus.textContent = `Compiling & verifying ${name}...`;
    }
    const result = await uploadStandaloneFile("compile_verify", file, {
      "X-BSS-Course-Dir": dir,
      "X-BSS-Threshold": String(threshold),
    });
    if (result) {
      const score = result.af3_score ?? 100;
      const outPath = result.output_path || name;
      if (currentState) {
        currentState.last_af3_score = score;
        if (typeof result.style_score === "number") {
          currentState.last_style_report = result;
        }
      }
      renderAf3TrustBar();
      renderStyleMatchBar(result);
      const stylePart = typeof result.style_score === "number" ? ` | Style: ${result.style_score}%` : "";
      if (els.compileDropStatus) {
        els.compileDropStatus.textContent = `AF-3: ${score}%${stylePart} (${result.status || "verified"}) -> ${outPath}`;
      }
      showNotice(`Compiled ${name} (AF-3: ${score}%${stylePart}).`);
    }
    return;
  }
  sendLauncherPrompt(
    `Compile and verify "${name}" for ${code} at "${dir}" using AF-3 grounding threshold ${threshold}%.`,
    `Queued compile & verify for ${name}.`,
  );
}

async function handleZipImportFile(file) {
  if (!file) return;
  const name = String(file.name || "");
  if (!name.toLowerCase().endsWith(".zip")) {
    showNotice("Only .zip Brightspace Table of Contents exports are supported.");
    return;
  }
  if (!isStandalone) {
    const rootHint = currentState?.courses_root || "Brightspace-Courses";
    await sendLauncherPrompt(
      `Run brightspace-sync TOC ZIP handoff for "${name}" into "${rootHint}".`,
      `Queued TOC ZIP handoff for ${name}.`,
    );
    return;
  }
  if (els.zipImportStatus) {
    els.zipImportStatus.textContent = `Importing ${name}...`;
  }
  const writableFolders = getWritableCourseFolders(currentState);
  const extraHeaders = writableFolders.includes(selectedSemester)
    ? { "X-BSS-Target-Folder": selectedSemester }
    : {};
  const next = await uploadStandaloneFile("import_zip", file, extraHeaders);
  if (next) {
    const summary = next.import_summary || {};
    if (els.zipImportStatus) {
      els.zipImportStatus.textContent = `Imported ${summary.course_code || "course"} (${summary.extracted_count ?? 0} files)`;
    }
    renderState(next);
    showNotice(`Imported ${summary.course_code || name}.`);
  } else if (els.zipImportStatus) {
    els.zipImportStatus.textContent = "Drop a Brightspace Table of Contents .zip here or click to choose";
  }
}

function clearTutorialHighlight() {
  for (const el of document.querySelectorAll(".tutorial-highlight")) {
    el.classList.remove("tutorial-highlight");
  }
  while (tutorialRevealedNodes.length > 0) {
    const entry = tutorialRevealedNodes.pop();
    if (!entry || !entry.el) continue;
    if (entry.hadHidden) entry.el.classList.add("hidden");
  }
}

function renderTutorialStep() {
  const steps = Array.isArray(TUTORIAL_STEPS) ? TUTORIAL_STEPS : [];
  if (!steps.length || tutorialIndex < 0 || tutorialIndex >= steps.length) {
    closeTutorial();
    return;
  }
  clearTutorialHighlight();
  const step = steps[tutorialIndex];
  if (els.tutorialStepCounter) {
    els.tutorialStepCounter.textContent = `STEP ${tutorialIndex + 1} OF ${steps.length}`;
  }
  if (els.tutorialStepTitle) {
    els.tutorialStepTitle.textContent = step.title || "Walkthrough";
  }
  if (els.tutorialStepBody) {
    els.tutorialStepBody.textContent = step.body || step.description || step.text || "";
  }
  if (els.tutorialBackBtn) {
    els.tutorialBackBtn.disabled = tutorialIndex <= 0;
  }
  if (els.tutorialNextBtn) {
    els.tutorialNextBtn.textContent = tutorialIndex === steps.length - 1 ? "Done" : "Next";
  }

  const key = step.anchor || step.target || step.step || step.id || "";
  let target = key ? document.querySelector(`[data-tutorial-step="${key}"]`) : null;
  if (!target && step.selector) {
    target = document.querySelector(step.selector);
  }
  if (target) {
    const inCourseWorkspace = Boolean(
      els.courseAppLauncher?.contains(target) || els.courseWorkspaceModules?.contains(target),
    );
    if (inCourseWorkspace && !currentState?.course_dir) {
      if (els.tutorialStepBody) {
        const baseText = step.body || step.description || step.text || "";
        els.tutorialStepBody.textContent = `${baseText} (Select or import a course first to highlight this control.)`.trim();
      }
      return;
    }
    if (inCourseWorkspace && sourcesSubView !== "launcher" && currentState?.course_dir) {
      sourcesSubView = "launcher";
      renderSourcesSubView();
    } else if (els.courseLibraryView?.contains(target) && sourcesSubView !== "library") {
      sourcesSubView = "library";
      renderSourcesSubView();
    }
    let ancestor = target;
    while (ancestor) {
      if (ancestor !== target && ancestor.tagName === "DETAILS") {
        ancestor.open = true;
      }
      if (ancestor.classList?.contains("ws-module") && ancestor.classList.contains("hidden")) {
        tutorialRevealedNodes.push({ el: ancestor, hadHidden: true });
        ancestor.classList.remove("hidden");
      }
      ancestor = ancestor.parentElement;
    }
    target.classList.add("tutorial-highlight");
    if (typeof target.scrollIntoView === "function") {
      target.scrollIntoView({ block: "nearest", behavior: "smooth" });
    }
  }
}

function openTutorial(startIndex = 0) {
  const steps = Array.isArray(TUTORIAL_STEPS) ? TUTORIAL_STEPS : [];
  if (!steps.length || !els.tutorialOverlay) return;
  setActiveView("sources");
  tutorialIndex = startIndex;
  if (!els.tutorialOverlay.open) els.tutorialOverlay.showModal();
  renderTutorialStep();
}

function closeTutorial() {
  clearTutorialHighlight();
  tutorialIndex = -1;
  if (els.tutorialOverlay?.open) {
    els.tutorialOverlay.close();
  }
}

if (els.tutorialOverlay) {
  els.tutorialOverlay.addEventListener("close", () => {
    clearTutorialHighlight();
    tutorialIndex = -1;
  });
}

els.courseSelect.addEventListener("change", () => refreshState(els.courseSelect.value));
if (els.tutorialLaunchBtn) {
  els.tutorialLaunchBtn.addEventListener("click", () =>
    tutorialIndex >= 0 ? closeTutorial() : openTutorial(0),
  );
}
if (els.panelHelpTourBtn) {
  els.panelHelpTourBtn.addEventListener("click", () => {
    els.panelHelp?.removeAttribute("open");
    openTutorial(0);
  });
}
if (els.tutorialCloseBtn) els.tutorialCloseBtn.addEventListener("click", closeTutorial);
if (els.tutorialBackBtn) {
  els.tutorialBackBtn.addEventListener("click", () => {
    if (tutorialIndex > 0) {
      tutorialIndex--;
      renderTutorialStep();
    }
  });
}
if (els.tutorialNextBtn) {
  els.tutorialNextBtn.addEventListener("click", () => {
    const steps = Array.isArray(TUTORIAL_STEPS) ? TUTORIAL_STEPS : [];
    if (tutorialIndex < steps.length - 1) {
      tutorialIndex++;
      renderTutorialStep();
    } else {
      closeTutorial();
    }
  });
}
if (els.backToCoursesBtn) {
  els.backToCoursesBtn.addEventListener("click", () => {
    sourcesSubView = "library";
    renderSourcesSubView();
  });
}
if (els.copySummaryBtn) {
  els.copySummaryBtn.addEventListener("click", () => {
    if (!currentState?.config) return;
    const cfg = currentState.config;
    const lock = currentState.lock_status || {};
    const sem = getCourseSemesterLabel({
      course_dir: currentState.course_dir,
      course_code: cfg.course_code,
      semester: cfg.semester,
    });
    const text = [
      `${cfg.course_code || "Course"}: ${cfg.course_title || ""} (${sem})`,
      `Sources: ${lock.active_count || 0} / ${lock.total_primary_count || 0} active`,
      `Strictness: ${currentState.strictness_level || cfg.strictness_level || "level_1_open"}`,
      `NotebookLM URL: ${cfg.sync?.notebooklm?.notebook_url || "Not set"}`,
    ].join("\n");
    copyTextWithNotice(text, "Copied course summary.", "Unable to copy summary.");
  });
}
if (els.copyNeonPacketBtn) {
  els.copyNeonPacketBtn.addEventListener("click", () => {
    if (!currentState?.config) return;
    const lines = [
      formatPinContext(currentState),
      `Cheat Sheet Mode: ${els.studioCheatSheetMode?.value || "default"}`,
      `AF-3 Threshold: ${els.af3ThresholdSlider?.value || DEFAULT_AF3_THRESHOLD || 80}%`,
    ];
    if (currentState.voice_card?.summary) {
      lines.push(`Voice Card (${currentState.voice_card.scope || "default"}): ${currentState.voice_card.summary}`);
    }
    copyTextWithNotice(lines.join("\n"), "Copied Context Packet.", "Unable to copy Context Packet.");
  });
}
if (els.copyStyleFixBtn) {
  els.copyStyleFixBtn.addEventListener("click", () => {
    if (!lastStyleFixPrompt) return;
    copyTextWithNotice(lastStyleFixPrompt, "Copied Style-Fix prompt.", "Unable to copy Style-Fix prompt.");
  });
}
function showLauncherActionPreview(title, prompt, okNotice) {
  pendingLauncherAction = { prompt, okNotice };
  if (els.launcherPreviewTitle) els.launcherPreviewTitle.textContent = title;
  if (els.launcherPreviewText) els.launcherPreviewText.textContent = prompt;
  if (els.launcherPreviewRunBtn) {
    els.launcherPreviewRunBtn.textContent = getHostMode() === "chat" ? "Run Prompt" : "Copy Prompt";
  }
  if (els.launcherActionPreview) els.launcherActionPreview.classList.remove("hidden");
}

function hideLauncherActionPreview() {
  pendingLauncherAction = null;
  if (els.launcherActionPreview) els.launcherActionPreview.classList.add("hidden");
}

if (els.studioFocus) {
  els.studioFocus.addEventListener("input", updateStudioCharCount);
}
if (els.studioLanguage) {
  els.studioLanguage.addEventListener("change", updateStudioPreview);
}
if (els.studioVideoStyle) {
  els.studioVideoStyle.addEventListener("change", updateStudioPreview);
}
if (els.studioCheatSheetMode) {
  els.studioCheatSheetMode.addEventListener("change", () => {
    if (activeStudioPresetId === "exam_cheat_sheet") {
      const preset = normalizeStudioPresets().find((p) => p.id === "exam_cheat_sheet");
      if (preset) applyStudioPreset(preset);
    }
    updateStudioPreview();
  });
}
for (const btn of [els.studioTargetNlm, els.studioTargetGemini]) {
  if (!btn) continue;
  btn.addEventListener("click", () => {
    studioTarget = btn.dataset.target || "notebooklm";
    els.studioTargetNlm?.classList.toggle("is-active", studioTarget === "notebooklm");
    els.studioTargetGemini?.classList.toggle("is-active", studioTarget === "gemini");
    updateStudioStatusAndCapacity(currentState);
    updateStudioPreview();
  });
}
if (els.openStudioShortcutBtn) {
  els.openStudioShortcutBtn.addEventListener("click", () => setActiveView("studio"));
}
if (els.workspaceLayoutBar) {
  try {
    const savedLayout = localStorage.getItem("bss_workspace_layout");
    if (savedLayout) applyWorkspaceLayout(savedLayout);
  } catch {
    // ignore storage restriction
  }
  for (const btn of els.workspaceLayoutBar.querySelectorAll(".layout-pill")) {
    btn.addEventListener("click", () => applyWorkspaceLayout(btn.dataset.layout || "cozy"));
  }
}
if (els.launcherPreviewCancelBtn) {
  els.launcherPreviewCancelBtn.addEventListener("click", hideLauncherActionPreview);
}
if (els.launcherPreviewRunBtn) {
  els.launcherPreviewRunBtn.addEventListener("click", async () => {
    if (!pendingLauncherAction) return;
    const { prompt, okNotice } = pendingLauncherAction;
    hideLauncherActionPreview();
    await sendLauncherPrompt(prompt, okNotice);
  });
}
if (els.appSyncHandoffBtn) {
  els.appSyncHandoffBtn.addEventListener("click", () => {
    if (isStandalone && els.zipImportInput) {
      els.zipImportInput.click();
      return;
    }
    const code = currentState?.config?.course_code || "course";
    const dir = currentState?.course_dir || "";
    showLauncherActionPreview(
      "1-Click Sync & TOC ZIP Handoff",
      `Run Brightspace 1-Click Sync and TOC ZIP Handoff for ${code} at "${dir}".`,
      "Queued 1-Click Sync & TOC ZIP Handoff.",
    );
  });
}
if (els.appDriveLibraryBtn) {
  els.appDriveLibraryBtn.addEventListener("click", () => {
    driveLibraryOpen = !driveLibraryOpen;
    renderSourcesSubView();
    if (driveLibraryOpen && els.sourceFilter) {
      els.sourceFilter.focus();
    }
  });
}
if (els.appAnkiBtn) {
  els.appAnkiBtn.addEventListener("click", async () => {
    const code = currentState?.config?.course_code || "course";
    const dir = currentState?.course_dir || "";
    if (isStandalone) {
      if (!dir) {
        showNotice("Select a course first.");
        return;
      }
      const res = await callAppTool("app_anki_push", { course_dir: dir, deck: code });
      if (res?.ok) {
        showNotice(`Pushed Anki cards to deck "${res.deck || code}".`);
      }
      return;
    }
    showLauncherActionPreview(
      "Anki & Image Occlusion",
      `Generate Anki deck and Image Occlusion cards for ${code} at "${dir}" from active primary sources.`,
      "Queued Anki & Image Occlusion.",
    );
  });
}
if (els.appScopusZoteroBtn) {
  els.appScopusZoteroBtn.addEventListener("click", () => {
    const code = currentState?.config?.course_code || "course";
    const dir = currentState?.course_dir || "";
    showLauncherActionPreview(
      "Scopus Paper Finder & Zotero",
      `Run Scopus Paper Finder and Zotero sync for ${code} at "${dir}".`,
      "Launched Scopus Paper Finder & Zotero.",
    );
  });
}
if (els.appAiDisclosureBtn) {
  els.appAiDisclosureBtn.addEventListener("click", () => {
    const code = currentState?.config?.course_code || "course";
    const dir = currentState?.course_dir || "";
    showLauncherActionPreview(
      "AI Disclosure Log",
      `Open or update the AI Disclosure Log for ${code} at "${dir}".`,
      "Queued AI Disclosure Log.",
    );
  });
}
if (els.zipImportZone && els.zipImportInput) {
  const triggerZipPickerOrHandoff = () => {
    if (isStandalone) {
      els.zipImportInput.click();
      return;
    }
    const rootHint = currentState?.courses_root || "Brightspace-Courses";
    showLauncherActionPreview(
      "Import Brightspace TOC ZIP",
      `Run brightspace-sync TOC ZIP handoff into "${rootHint}" or open the Standalone Dashboard at http://127.0.0.1:${getBridgePort()} for direct ZIP drag-and-drop.`,
      "Queued TOC ZIP handoff.",
    );
  };
  els.zipImportZone.addEventListener("click", triggerZipPickerOrHandoff);
  els.zipImportZone.addEventListener("keydown", (e) => {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      triggerZipPickerOrHandoff();
    }
  });
  els.zipImportZone.addEventListener("dragover", (e) => {
    e.preventDefault();
    els.zipImportZone.classList.add("is-dragover");
  });
  els.zipImportZone.addEventListener("dragleave", () => {
    els.zipImportZone.classList.remove("is-dragover");
  });
  els.zipImportZone.addEventListener("drop", (e) => {
    e.preventDefault();
    els.zipImportZone.classList.remove("is-dragover");
    const file = e.dataTransfer?.files?.[0];
    if (file) handleZipImportFile(file);
  });
  els.zipImportInput.addEventListener("change", () => {
    const file = els.zipImportInput.files?.[0];
    if (file) handleZipImportFile(file);
    els.zipImportInput.value = "";
  });
}
if (els.newFolderBtn && els.newFolderForm && els.newFolderInput) {
  const closeNewFolderForm = () => {
    els.newFolderForm.classList.add("hidden");
    els.newFolderInput.value = "";
  };
  const submitNewFolder = async () => {
    const folderName = els.newFolderInput.value.trim();
    if (!folderName) {
      els.newFolderInput.focus();
      return;
    }
    const next = await callAppTool("app_create_course_folder", {
      folder_name: folderName,
      ...(currentState?.course_dir ? { course_dir: currentState.course_dir } : {}),
    });
    if (next) {
      selectedSemester = folderName;
      closeNewFolderForm();
      renderState(next);
      showNotice(`Created folder "${folderName}".`);
    }
  };
  els.newFolderBtn.addEventListener("click", () => {
    els.newFolderForm.classList.toggle("hidden");
    if (!els.newFolderForm.classList.contains("hidden")) {
      els.newFolderInput.focus();
    }
  });
  els.newFolderCancel?.addEventListener("click", closeNewFolderForm);
  els.newFolderSubmit?.addEventListener("click", submitNewFolder);
  els.newFolderInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      submitNewFolder();
    } else if (e.key === "Escape") {
      closeNewFolderForm();
    }
  });
}
if (els.compileDropZone && els.compileFileInput) {
  els.compileDropZone.addEventListener("click", () => els.compileFileInput.click());
  els.compileDropZone.addEventListener("keydown", (e) => {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      els.compileFileInput.click();
    }
  });
  els.compileDropZone.addEventListener("dragover", (e) => {
    e.preventDefault();
    els.compileDropZone.classList.add("is-dragover");
  });
  els.compileDropZone.addEventListener("dragleave", () => {
    els.compileDropZone.classList.remove("is-dragover");
  });
  els.compileDropZone.addEventListener("drop", (e) => {
    e.preventDefault();
    els.compileDropZone.classList.remove("is-dragover");
    const file = e.dataTransfer?.files?.[0];
    if (file) handleCompileFile(file);
  });
  els.compileFileInput.addEventListener("change", () => {
    const file = els.compileFileInput.files?.[0];
    if (file) handleCompileFile(file);
    els.compileFileInput.value = "";
  });
}
if (els.downloadsWatchdogToggle) {
  els.downloadsWatchdogToggle.addEventListener("change", () => {
    if (els.downloadsWatchdogToggle.checked) {
      const code = currentState?.config?.course_code || "course";
      const dir = currentState?.course_dir || "";
      sendLauncherPrompt(
        `Enable opt-in Downloads Watchdog check for new ${code} files and stage into "${dir}".`,
        "Downloads Watchdog enabled.",
      );
    } else {
      showNotice("Downloads Watchdog paused.");
    }
  });
}
if (els.af3ThresholdSlider) {
  els.af3ThresholdSlider.value = String(Number(DEFAULT_AF3_THRESHOLD) || 80);
  els.af3ThresholdSlider.addEventListener("input", renderAf3TrustBar);
}
els.refreshStateBtn.addEventListener("click", () => refreshState(currentState?.course_dir));
els.sourcesNavBtn.addEventListener("click", () => setActiveView("sources"));
els.settingsToggleBtn.addEventListener("click", () =>
  setActiveView(activeView === "settings" || activeView === "instructions" ? "sources" : "settings"),
);
els.closeSettingsBtn.addEventListener("click", () => setActiveView("sources"));
els.saveSettingsBtn.addEventListener("click", () => saveSettings());
els.strictnessSelect.addEventListener("change", () => saveSettings());
els.lengthModeSelect.addEventListener("change", () => saveSettings());
els.confirmDowngradeBtn.addEventListener("click", () =>
  saveSettings({ provenance_loss_confirmed: true }),
);
els.cancelDowngradeBtn.addEventListener("click", () => {
  els.provenanceConfirmBox.classList.add("hidden");
  els.strictnessSelect.value =
    currentState?.strictness_level || currentState?.config?.strictness_level || "level_1_open";
});
els.gdriveEnabled.addEventListener("change", () => saveSettings());
els.nlmEnabled.addEventListener("change", () => saveSettings());
els.clearResetFlagBtn.addEventListener("click", () =>
  saveSettings({ sources_dirty_chat_reset_needed: false }),
);
function isNlmBannerDismissed(courseDir) {
  if (!courseDir) return false;
  if (dismissedNlmBanners.has(courseDir)) return true;
  try {
    return localStorage.getItem(`bss_dismissed_nlm_banner:${courseDir}`) === "1";
  } catch {
    return false;
  }
}
function dismissNlmBanner(courseDir) {
  if (!courseDir) return;
  dismissedNlmBanners.add(courseDir);
  try {
    localStorage.setItem(`bss_dismissed_nlm_banner:${courseDir}`, "1");
  } catch {
    // ignore storage errors
  }
}
if (els.nlmSetupOpenBtn) {
  els.nlmSetupOpenBtn.addEventListener("click", () => {
    setActiveView("settings");
    if (els.nlmUrl) {
      els.nlmUrl.focus();
      els.nlmUrl.scrollIntoView?.({ block: "center" });
    }
  });
}
if (els.nlmSetupCopyCmdBtn) {
  els.nlmSetupCopyCmdBtn.addEventListener("click", async () => {
    const copied = await copyTextToClipboard("/setupfull course");
    if (copied) {
      showNotice("Copied '/setupfull course'. Paste it as the first line of a new chat message in Antigravity or Claude Code to finish NotebookLM setup.");
    } else {
      showNotice("Paste /setupfull course as the first line of a new chat message in Antigravity or Claude Code to finish NotebookLM setup.");
    }
  });
}
if (els.nlmSetupDismissBtn) {
  els.nlmSetupDismissBtn.addEventListener("click", () => {
    dismissNlmBanner(currentState?.course_dir);
    els.nlmSetupBanner?.classList.add("hidden");
  });
}
els.refreshNotebookBtn.addEventListener("click", refreshNotebookFlow);
els.reconnectBtn.addEventListener("click", reconnectAuth);
els.studioBtn.addEventListener("click", () =>
  setActiveView(activeView === "studio" ? "sources" : "studio"),
);
els.closeStudioBtn.addEventListener("click", () => setActiveView("sources"));
els.studioType.addEventListener("change", () => {
  activeStudioPresetId = "";
  syncStudioFieldVisibility();
  updateStudioPreview();
});
els.studioGenerateBtn.addEventListener("click", generateStudioArtifact);
els.openIndexBtn.addEventListener("click", () => {
  if (currentState?.course_dir) openCourseFile(currentState.course_dir, "COURSE_INDEX.md");
});
els.instructionsBtn.addEventListener("click", openInstructionsDrawer);
els.pinContextBtn.addEventListener("click", pinLockToChat);
els.closeInstructionsBtn.addEventListener("click", () => setActiveView("settings"));
els.copyInstructionsBtn.addEventListener("click", async () => {
  const ok = await copyTextToClipboard(els.instructionsText.value);
  if (ok) {
    showNotice("Copied custom instructions.");
  } else {
    els.instructionsText.select();
    showNotice("Select all and copy from the box.");
  }
});
if (els.copyPairCodeBtn) {
  els.copyPairCodeBtn.addEventListener("click", async () => {
    try {
      const res = await callAppTool("app_get_extension_pair_code", {});
      const token = String(res?.token || "").trim();
      if (!token) {
        showNotice("Unable to retrieve extension pair code.");
        return;
      }
      let copied = await copyTextToClipboard(token);
      if (!copied) {
        const osRes = await callAppTool("app_get_extension_pair_code", { copy_to_clipboard: true });
        copied = Boolean(osRes?.copied);
      }
      if (copied) {
        els.extensionPairCodeFallback?.classList.add("hidden");
        if (els.extensionPairCodeInput) els.extensionPairCodeInput.value = "";
        showNotice("Copied Chrome Extension pair code.");
        return;
      }
      if (els.extensionPairCodeInput) els.extensionPairCodeInput.value = token;
      els.extensionPairCodeFallback?.classList.remove("hidden");
      if (els.extensionPairCodeInput) {
        els.extensionPairCodeInput.focus();
        els.extensionPairCodeInput.select();
      }
      showNotice("Clipboard blocked. Press Ctrl+C in the pair code box.");
    } catch {
      showNotice("Unable to copy extension pair code.");
    }
  });
}
els.viewerCloseBtn.addEventListener("click", () => setActiveView("sources"));
els.viewerCopyBtn.addEventListener("click", async () => {
  const ok = await copyTextToClipboard(activeViewer.rawContent);
  showNotice(ok ? "Copied Studio output." : "Unable to copy to clipboard.");
});
els.viewerRevealBtn?.addEventListener("click", () => {
  if (currentState?.course_dir && activeViewer.relPath) {
    revealSourceFile(currentState.course_dir, "local", { local_path: activeViewer.relPath });
  }
});
els.viewerOpenPaneBtn.addEventListener("click", () => {
  if (currentState?.course_dir && activeViewer.relPath) {
    openCourseFile(currentState.course_dir, activeViewer.relPath);
  }
});
els.sourceModeLocal?.addEventListener("click", () => setSourceViewMode("local"));
els.sourceModeDrive?.addEventListener("click", () => setSourceViewMode("drive"));
els.sourceFilter.addEventListener("input", () => renderSources(currentState));
els.sendChatBtn.addEventListener("click", sendCustomNotebookPrompt);
els.customChatInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.isComposing && e.keyCode !== 229) sendCustomNotebookPrompt();
});

const app = new App({ name: "Notebook Hub", version: "0.8.1" }, {});

function initStandaloneTheme() {
  let saved = "";
  try {
    saved = localStorage.getItem("bss-theme") || "";
  } catch {
    saved = "";
  }
  const prefersLight =
    typeof window.matchMedia === "function" &&
    window.matchMedia("(prefers-color-scheme: light)").matches;
  const theme = saved === "light" || saved === "dark" ? saved : prefersLight ? "light" : "dark";
  document.documentElement.setAttribute("data-color-scheme", theme);
  applyDocumentTheme(theme);
}

function toggleStandaloneTheme() {
  const current = document.documentElement.getAttribute("data-color-scheme") || "dark";
  const next = current === "light" ? "dark" : "light";
  document.documentElement.setAttribute("data-color-scheme", next);
  applyDocumentTheme(next);
  try {
    localStorage.setItem("bss-theme", next);
  } catch {
    // ignore storage errors
  }
}

if (els.themeToggleBtn) {
  els.themeToggleBtn.addEventListener("click", () => {
    toggleStandaloneTheme();
    applyPanelStyle(document.documentElement, getEffectivePanelStyle(currentState));
  });
}
if (els.appearanceThemeBtn) {
  els.appearanceThemeBtn.addEventListener("click", () => {
    toggleStandaloneTheme();
    applyPanelStyle(document.documentElement, getEffectivePanelStyle(currentState));
  });
}
if (els.saveAppearanceBtn) {
  els.saveAppearanceBtn.addEventListener("click", async () => {
    const next = {
      accentHex: els.appearanceAccentInput?.value || "#1A73E8",
      gradientPreset: els.appearanceGradientSelect?.value || "solid",
      showMascotBadge: Boolean(els.appearanceMascotToggle?.checked),
    };
    try {
      localStorage.setItem("bss-appearance", JSON.stringify(next));
    } catch {
      // ignore storage restriction
    }
    applyPanelStyle(document.documentElement, { ...(currentState?.style?.panel || {}), ...next });
    const res = await callAppTool("app_save_appearance", next);
    if (res?.ok) {
      const targetPath = res.style_path || currentState?.style?.panel?.stylePath || "";
      showNotice(targetPath ? `Appearance saved to ${targetPath}.` : "Appearance saved.");
    } else {
      showNotice("Appearance saved locally.");
    }
  });
}
renderQuickPresetsRibbon();

function refreshIfChatResetPending() {
  if (
    !document.hidden &&
    currentState?.course_dir &&
    currentState?.config?.sync?.notebooklm?.sources_dirty_chat_reset_needed
  ) {
    refreshState(currentState.course_dir);
  }
}

window.addEventListener("focus", refreshIfChatResetPending);
document.addEventListener("visibilitychange", refreshIfChatResetPending);

app.ontoolinput = () => {
  setPill(els.lockPill, "pill-neutral", "Loading...");
};

app.ontoolresult = (result) => {
  if (result?.structuredContent && "course_dir" in result.structuredContent) {
    renderState(result.structuredContent);
  }
};

app.ontoolcancelled = () => showNotice("Tool call cancelled.");
app.onhostcontextchanged = (ctx) => applyThemeContext(ctx);

async function init() {
  if (els.appearanceThemeBtn) {
    els.appearanceThemeBtn.classList.toggle("hidden", !isStandalone);
  }
  if (isStandalone) {
    document.body.classList.add("standalone-mode");
    if (els.themeToggleBtn) els.themeToggleBtn.classList.remove("hidden");
    if (els.standaloneBridgePill) els.standaloneBridgePill.classList.remove("hidden");
    if (els.refreshNotebookBtn) els.refreshNotebookBtn.textContent = "Open NotebookLM";
    initStandaloneTheme();
    renderHostModePill();
    try {
      await refreshState();
    } catch (err) {
      showNotice(`Standalone load error: ${err?.message || String(err)}`);
    }
    return;
  }
  try {
    await app.connect();
    hostCaps = app.getHostCapabilities() || {};
    applyThemeContext(app.getHostContext());
    renderHostModePill();
    if (!currentState) await refreshState();
  } catch (err) {
    showNotice(`Connection error: ${err?.message || String(err)}`);
  }
}

initPresetsAndModes();
renderAf3TrustBar();
renderStyleMatchBar();
init();
