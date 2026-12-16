export const CATEGORY_ORDER = [
  "Project Context",
  "00-Course-Info",
  "01-Base-Papers",
  "02-Secondary-Sources",
  "01-Lectures",
  "02-Tutorials-Labs",
  "03-Assignments-Projects",
  "04-Readings-References",
  "05-Review",
  "pages",
  "99-Unsorted",
  "03-Discovery-Reports",
];

export const CATEGORY_LABELS = {
  "Project Context": "Project Context (Out of NLM Sources)",
  "00-Course-Info": "Course Info",
  "01-Base-Papers": "Base Papers (Primary)",
  "02-Secondary-Sources": "Secondary Sources (Refereed)",
  "01-Lectures": "Lectures",
  "02-Tutorials-Labs": "Tutorials & Labs",
  "03-Assignments-Projects": "Assignments & Projects",
  "04-Readings-References": "Readings & References",
  "05-Review": "Review",
  pages: "Course Pages",
  "99-Unsorted": "Other Sources",
  "03-Discovery-Reports": "Discovery Reports (Quarantined)",
};

export const STRICTNESS_LEVELS = {
  level_1_open: { lockMode: "local_only", label: "Level 1: Open / Local" },
  level_2_research: { lockMode: "local_and_notebooklm", label: "Level 2: Research + Full-Text Lock" },
  level_3_locked: { lockMode: "strict_notebooklm", label: "Level 3: Strict Rubric Lock" },
};

export const NLM_ALLOWED_EXTS = new Set([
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

export function normalizePath(p) {
  return String(p || "").replace(/\\/g, "/").replace(/^\.\//, "");
}

export function basename(p) {
  const norm = normalizePath(p);
  const parts = norm.split("/").filter(Boolean);
  return parts.length ? parts[parts.length - 1] : "";
}

export function fileExt(p) {
  const b = basename(p);
  const idx = b.lastIndexOf(".");
  return idx >= 0 ? b.slice(idx).toLowerCase() : "";
}

export function toFileUri(courseDir, localPath) {
  const base = String(courseDir || "").replace(/\\/g, "/").replace(/\/+$/, "");
  const rel = String(localPath || "").replace(/\\/g, "/").replace(/^\/+/, "");
  const full = rel ? `${base}/${rel}` : base;
  const encoded = full
    .split("/")
    .map((seg, idx) => (idx === 0 && /^[A-Za-z]:$/.test(seg) ? seg : encodeURIComponent(seg)))
    .join("/");
  return encoded.startsWith("/") ? `file://${encoded}` : `file:///${encoded}`;
}

export function isDiscoveryQuarantined(item) {
  if (!item) return false;
  if (item.is_discovery_quarantined === true) return true;
  if (item.category === "03-Discovery-Reports" || item.group === "03-Discovery-Reports") return true;
  const norm = normalizePath(item.local_path);
  return norm.startsWith("sources/03-Discovery-Reports/") || norm.includes("/03-Discovery-Reports/");
}

export function isEligiblePrimary(item) {
  if (!item || item.status === "excluded_assessment") return false;
  if (isDiscoveryQuarantined(item)) return false;
  if (item.is_primary_source !== true) return false;
  const norm = normalizePath(item.local_path);
  if (norm) {
    return (
      !norm.split("/").includes("..") &&
      (norm.startsWith("sources/") || norm.startsWith("pages/")) &&
      NLM_ALLOWED_EXTS.has(fileExt(norm))
    );
  }
  if (item.drive_file_id) {
    const ext = fileExt(item.original_filename || item.title || "");
    return !ext || NLM_ALLOWED_EXTS.has(ext);
  }
  return false;
}

export function itemCategory(item) {
  if (item?.group) return item.group;
  if (isDiscoveryQuarantined(item)) return "03-Discovery-Reports";
  const norm = normalizePath(item?.local_path);
  if (norm.startsWith("sources/01-Base-Papers/")) return "01-Base-Papers";
  if (norm.startsWith("sources/02-Secondary-Sources/")) return "02-Secondary-Sources";
  if (norm.startsWith("pages/") || item?.category === "pages") return "pages";
  if (item?.is_primary_source === false) return "Project Context";
  return item?.category || "99-Unsorted";
}

export function categoryDisplayName(cat) {
  if (CATEGORY_LABELS[cat]) return CATEGORY_LABELS[cat];
  return String(cat || "Other Sources")
    .replace(/^\d+-/, "")
    .replace(/[-_]+/g, " ")
    .trim();
}

export function humanizeSourceTitle(item, tid) {
  const rawTitle = String(item?.title || "").trim();
  const fileHint = basename(item?.local_path) || String(item?.original_filename || "").trim();
  const candidate = rawTitle && !/^(works|docs)[._-]/i.test(rawTitle) ? rawTitle : fileHint || tid;
  return (
    String(candidate || "")
      .replace(/^(works|docs)[._-]+/i, "")
      .replace(/^(INFO|L|T|A|R|REV|U)\d+_/i, "")
      .replace(/\.[A-Za-z0-9]{1,5}$/, "")
      .replace(/[_-]+/g, " ")
      .replace(/\s+/g, " ")
      .trim() || "Untitled Source"
  );
}

export function fileTypeBadge(item) {
  const ext = fileExt(item?.local_path || item?.original_filename || item?.title || "");
  if (ext) return ext.slice(1).toUpperCase().slice(0, 5);
  if (item?.status === "external_link_logged") return "LINK";
  if (item?.drive_file_id) return "GDOC";
  return "FILE";
}

export function syncStatusTag(item, nlmEnabled, canToggle) {
  if (isDiscoveryQuarantined(item)) return { text: "Quarantined", cls: "warn" };
  if (item.status === "excluded_assessment") return { text: "Excluded", cls: "danger" };
  if (item.status === "needs_manual_action") return { text: "Manual", cls: "warn" };
  if (item.status === "external_link_logged") return { text: "Link", cls: "" };

  const sha = item.sha256;
  const nlmSynced =
    (sha && item.notebooklm_synced_sha256 === sha) ||
    (!sha && Boolean(item.notebooklm_source_id));

  if (nlmEnabled && canToggle && item.active_for_query) {
    return nlmSynced ? { text: "Synced", cls: "ok" } : { text: "Pending", cls: "warn" };
  }
  if (
    nlmEnabled &&
    (item.notebooklm_synced_sha256 || item.notebooklm_source_id) &&
    !item.active_for_query
  ) {
    return { text: "Will Remove", cls: "warn" };
  }
  if (item.drive_file_id) return { text: "Drive", cls: "ok" };
  if (item.local_path) return { text: "Local", cls: "" };
  return { text: "Indexed", cls: "" };
}

export function sanitizeContextText(value, maxLen = 140) {
  let cleaned = String(value ?? "")
    .replace(/[\x00-\x1f\x7f]/g, " ")
    .replace(/(?:ignore\s+(?:all\s+)?previous\s+instructions|system\s+prompt|<\|im_start\|>|<!--|-->|```)/gi, "")
    .trim()
    .replace(/^[#>\-*`\s]+/, "")
    .replace(/\s+/g, " ")
    .trim();
  return cleaned.slice(0, maxLen);
}

export function formatPinContext(state) {
  const cfg = state?.config || {};
  const level = state?.strictness_level || cfg.strictness_level || "level_1_open";
  const activeItems = Object.entries(state?.manifest?.items || {})
    .filter(([, it]) => it.active_for_query && isEligiblePrimary(it))
    .map(([tid, it]) => `- ${sanitizeContextText(humanizeSourceTitle(it, tid), 120)}`);
  return [
    `Course: ${sanitizeContextText(cfg.course_code, 32)} (${sanitizeContextText(cfg.course_title || "", 80)})`,
    `Strictness: ${sanitizeContextText(level, 32)} | Mode: ${sanitizeContextText(cfg.source_lock_mode || "local_only", 32)}`,
    `Active Primary Sources (${activeItems.length}):`,
    ...activeItems.slice(0, 60),
  ].join("\n");
}

export function needsProvenanceConfirmation(currentLevel, targetLevel) {
  return currentLevel === "level_3_locked" && targetLevel !== "level_3_locked";
}

export function describeDrivePill(driveSync, gdriveCfg) {
  const status = driveSync?.status || "idle";
  const msg = String(driveSync?.message || "").trim();
  if (status === "syncing") {
    return {
      cls: "pill-info",
      text: "Drive Syncing...",
      tooltip: msg || "Syncing Google Drive folder...",
      showReconnect: false,
    };
  }
  if (status === "auth_error") {
    return {
      cls: "pill-danger",
      text: "Drive Auth Expired",
      tooltip: msg || "Google Drive sign-in expired. Click Reconnect to restore the Drive link.",
      showReconnect: true,
    };
  }
  if (status === "offline") {
    return {
      cls: "pill-warn",
      text: "Drive Offline",
      tooltip: msg || "Google Drive link is offline. Local source toggles still work; click Reconnect to retry.",
      showReconnect: true,
    };
  }
  if (status === "ok") {
    return {
      cls: "pill-ok",
      text: "Drive Connected",
      tooltip: msg || "Google Drive link is connected.",
      showReconnect: false,
    };
  }
  const hasFolder = Boolean(gdriveCfg?.folder_id);
  return {
    cls: "pill-neutral",
    text: hasFolder ? "Drive Ready" : "Set Drive Folder",
    tooltip:
      msg ||
      (hasFolder
        ? "Google Drive folder configured and ready to sync."
        : "Set a Google Drive folder ID in Settings to link Drive."),
    showReconnect: false,
  };
}

const TERM_CODE_MAP = {
  "1": "Winter",
  "5": "Summer",
  "9": "Fall",
};

const TERM_CODE_RE = /(?:^|[^0-9])(\d{4})([159])(?=$|[^0-9])/;
const SEASON_YEAR_RE = /\b(Winter|Summer|Fall|Spring)\s+(\d{4})\b/i;

export function parseSemesterCode(raw) {
  const text = String(raw ?? "").trim();
  if (!text || /^all$/i.test(text)) return "All";

  const codeMatch = text.match(TERM_CODE_RE);
  if (codeMatch) {
    const [, year, termDigit] = codeMatch;
    return `${TERM_CODE_MAP[termDigit]} ${year}`;
  }

  const seasonMatch = text.match(SEASON_YEAR_RE);
  if (seasonMatch) {
    const season = seasonMatch[1].charAt(0).toUpperCase() + seasonMatch[1].slice(1).toLowerCase();
    return `${season} ${seasonMatch[2]}`;
  }

  return text;
}

export function extractCourseSemester(course) {
  const candidates = [
    course?.term_code,
    course?.semester,
    course?.term,
    course?.course_title,
    course?.course_dir,
  ];
  for (const candidate of candidates) {
    const text = String(candidate ?? "").trim();
    if (!text) continue;
    if (TERM_CODE_RE.test(text) || SEASON_YEAR_RE.test(text)) {
      return parseSemesterCode(text);
    }
  }
  return "All";
}

export const STUDIO_PROMPT_MAX_CHARS = 5000;

export const CHEAT_SHEET_MODES = {
  print_landscape_zero_redundancy: {
    id: "print_landscape_zero_redundancy",
    label: "Print-Ready 2-Page 3-Col Landscape (Default Zero-Redundancy)",
    shortLabel: "Print 2-Pg 3-Col (Default)",
  },
  digital_portrait: {
    id: "digital_portrait",
    label: "Digital-Only Vertical Portrait",
    shortLabel: "Digital Portrait",
  },
  print_standalone: {
    id: "print_standalone",
    label: "Print-Ready Standalone",
    shortLabel: "Print Standalone",
  },
};

export const STUDIO_PRESETS = {
  exam_cheat_sheet: {
    id: "exam_cheat_sheet",
    label: "Exam Cheat Sheet",
    studioType: "report",
  },
  hard_flashcards_4_archetype: {
    id: "hard_flashcards_4_archetype",
    label: "4-Archetype Hard Flashcards",
    studioType: "flashcards",
  },
  comparison_data_table: {
    id: "comparison_data_table",
    label: "Comparison Data Table",
    studioType: "data_table",
  },
};

export function buildStudioPresetPrompt(presetId, options = {}) {
  const {
    courseCode = "",
    courseTitle = "",
    focus = "",
    cheatSheetMode = "print_landscape_zero_redundancy",
  } = options || {};

  const cleanCode = sanitizeContextText(courseCode, 40);
  const cleanTitle = sanitizeContextText(courseTitle, 100);
  const cleanFocus = sanitizeContextText(focus, 800);
  const courseHeader = [cleanCode, cleanTitle].filter(Boolean).join(" - ") || "this course";
  const focusLine = cleanFocus
    ? `Focus topics: ${cleanFocus}.`
    : "Cover the core examinable topics from the active primary sources.";

  let body = "";

  if (presetId === "exam_cheat_sheet") {
    let modeRules = "";
    if (cheatSheetMode === "digital_portrait") {
      modeRules = [
        "Layout Mode: Digital-Only Vertical Portrait.",
        "Use a single-column vertical portrait layout optimized for screen reading, fast scrolling, and keyword search.",
        "Group sections with clear headings, compact bullet points, and scannable variable definitions.",
      ].join(" ");
    } else if (cheatSheetMode === "print_standalone") {
      modeRules = [
        "Layout Mode: Print-Ready Standalone.",
        "Format as a self-contained print cheat sheet that includes all key formulas, units, sign conventions, and boundary conditions without relying on a separate formula sheet.",
      ].join(" ");
    } else {
      modeRules = [
        "Layout Mode: Print-Ready 2-Page 3-Column Landscape (Default Zero-Redundancy).",
        "Design for a tight 2-page, 3-column landscape print layout with zero redundancy against the official formula sheet.",
        "Do not rewrite formulas already provided on the official formula sheet; instead cite them with (FS Pg. X) cross-references.",
        "Mark every formula, constant, or rule that must be memorized with a [MEM] tag.",
      ].join(" ");
    }

    body = [
      `Create an Exam Cheat Sheet for ${courseHeader}.`,
      modeRules,
      focusLine,
      "Include: decision triggers for choosing the right method, common exam traps, unit checks, and concise step-by-step solve workflows.",
      "Cite active course sources for every technical claim.",
    ].join("\n\n");
  } else if (presetId === "hard_flashcards_4_archetype") {
    body = [
      `Create a set of 4-Archetype Hard Flashcards for ${courseHeader}.`,
      focusLine,
      "Balance cards across all 4 archetypes and label each card with its archetype:",
      "1. Conceptual Traps: test subtle physical or theoretical misconceptions and false assumptions.",
      "2. Formula & Unit Selection: test choosing the valid governing equation, units, and sign convention under given constraints.",
      "3. Multi-Step Calculation Diagnostics: present a partial or flawed solve step and ask to identify the next step or error.",
      "4. Edge-Case / Assumption Checks: test boundary conditions, limiting regimes, and when a standard shortcut breaks down.",
      "Keep each front prompt concise and each back answer direct, quantitative where possible, and grounded in the active sources.",
    ].join("\n\n");
  } else if (presetId === "comparison_data_table") {
    body = [
      `Create a structured Comparison Data Table for ${courseHeader}.`,
      focusLine,
      "Use columns: Method / Concept | Governing Equations | Key Assumptions | Common Failure Modes | Exam Triggers.",
      "Keep cells concise so rows are easy to scan and compare side by side, and cite active course sources.",
    ].join("\n\n");
  } else {
    body = [
      `Create a study deliverable for ${courseHeader}.`,
      focusLine,
      "Ground all content strictly in the active course sources.",
    ].join("\n\n");
  }

  if (body.length <= STUDIO_PROMPT_MAX_CHARS) {
    return body;
  }
  return body.slice(0, STUDIO_PROMPT_MAX_CHARS - 3).trimEnd() + "...";
}

export const DEFAULT_AF3_THRESHOLD = 80;

export function evaluateAf3TrustBar(scorePct, thresholdPct = DEFAULT_AF3_THRESHOLD) {
  const rawScore =
    scorePct !== null && scorePct !== "" && Number.isFinite(Number(scorePct))
      ? Number(scorePct)
      : 0;
  const rawThresh =
    thresholdPct !== null && thresholdPct !== "" && Number.isFinite(Number(thresholdPct))
      ? Number(thresholdPct)
      : DEFAULT_AF3_THRESHOLD;

  const score = Math.max(0, Math.min(100, rawScore));
  const threshold = Math.max(0, Math.min(100, rawThresh));
  const passed = score >= threshold;
  const status = passed ? "ok" : score >= Math.max(0, threshold - 15) ? "warn" : "danger";
  const label = passed
    ? "Verified (" + score + "% >= " + threshold + "%)"
    : "Needs Review (" + score + "% < " + threshold + "%)";

  return { score, threshold, passed, status, label };
}

export const TUTORIAL_STEPS = [
  {
    step: 1,
    anchor: "semester-tabs",
    title: "Filter by Semester",
    body: "Switch between All courses or a specific term tab to focus on your current classes.",
  },
  {
    step: 2,
    anchor: "course-tiles",
    title: "Pick a Course",
    body: "Select any course tile to inspect its synced files, sources, and study settings.",
  },
  {
    step: 3,
    anchor: "app-launcher",
    title: "Open Course Tools",
    body: "Use the app launcher to jump straight to your local folder, Google Drive, or NotebookLM.",
  },
  {
    step: 4,
    anchor: "studio-presets",
    title: "Queue Studio Presets",
    body: "Generate an Exam Cheat Sheet, 4-Archetype Hard Flashcards, or a Comparison Data Table from your active sources.",
  },
  {
    step: 5,
    anchor: "drop-zone",
    title: "Drop New Files",
    body: "Drag and drop PDFs, slides, or notes here to stage them into your course folder.",
  },
  {
    step: 6,
    anchor: "af3-trust-bar",
    title: "Check Source Grounding",
    body: "Review the AF-3 Trust Bar to confirm generated outputs meet your verification threshold.",
  },
];

const HEX_COLOR_RE = /^#[0-9A-Fa-f]{6}$/;
const VALID_DENSITIES = new Set(["compact", "standard", "spacious"]);

export function validateAccentHex(value) {
  const clean = String(value ?? "").trim();
  return HEX_COLOR_RE.test(clean) ? clean : null;
}

export function applyPanelStyle(root, panelStyle) {
  if (!root || !panelStyle || typeof panelStyle !== "object") return false;
  const validHex = validateAccentHex(panelStyle.accentHex);
  if (validHex && root.style && typeof root.style.setProperty === "function") {
    root.style.setProperty("--bss-accent", validHex);
  }
  const density = String(panelStyle.density || "standard").trim().toLowerCase();
  if (root.classList) {
    for (const d of VALID_DENSITIES) {
      root.classList.remove(`density-${d}`);
    }
    if (VALID_DENSITIES.has(density)) {
      root.classList.add(`density-${density}`);
    }
  }
  return Boolean(validHex);
}

export function matchesLocationMode(item, mode) {
  if (mode === "drive") return Boolean(item?.drive_file_id);
  return Boolean(item?.local_path);
}

export function driveFileUrl(driveFileId) {
  return `https://drive.google.com/file/d/${encodeURIComponent(String(driveFileId || "").trim())}/view`;
}

export function buildStudioCommandPreview({
  target = "notebooklm",
  courseCode = "course",
  courseDir = "",
  notebookUrl = "",
  contentType = "report",
  language = "English",
  videoStyle = "classroom",
  focus = "",
  bridgeLive = false,
} = {}) {
  const code = String(courseCode || "course").trim() || "course";
  const dir = String(courseDir || "").trim();
  const kind = String(contentType || "report").trim() || "report";
  const lang = String(language || "English").trim() || "English";
  const cleanFocus = String(focus || "").trim();
  const extras = [
    `content_type=${kind}`,
    `language=${lang}`,
    kind === "video" ? `video_style=${videoStyle || "classroom"}` : "",
    cleanFocus ? `focus="${cleanFocus}"` : "",
  ]
    .filter(Boolean)
    .join(", ");

  if (target === "gemini") {
    const bridgeHint = bridgeLive
      ? "Use the live FxckMcp local bridge to read active primary sources"
      : "Read the synced course sources from the local workspace";
    return `${bridgeHint} for ${code}${dir ? ` (${dir})` : ""} and generate ${kind} (${lang})${cleanFocus ? ` focused on: ${cleanFocus}` : ""}. Save outputs under notes/study-sets/.`;
  }

  const url = notebookUrl || "(create or configure notebook first)";
  return `Run notebook-studio for ${code}${dir ? ` at "${dir}"` : ""} using notebook ${url} with options: ${extras}. Save outputs under notes/study-sets/ and refresh Study Sources so I can view them in the sidebar.`;
}
