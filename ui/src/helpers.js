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
