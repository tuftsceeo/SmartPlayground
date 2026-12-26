/**
 * gameName.js — slugify + reserved/duplicate validation for Broadcast Box games.
 * Pure functions; no DOM. Used by the send-confirm flow.
 *
 * A slug is also a MicroPython MODULE NAME on both the Box (/flash/games/<slug>.py)
 * and the wand (/games/<slug>.py, imported with __import__). So it must be a legal
 * Python identifier: underscores, not hyphens, and never leading with a digit.
 */

import { EXAMPLES } from "./examples.js";
import { ROLES as ROLE_TABLE } from "./roles.js";

export const SLUG_MAX = 16;

/** Python keywords + module names a game file must never shadow on either device. */
const PYTHON_RESERVED = [
  "and", "as", "assert", "break", "class", "continue", "def", "del", "elif",
  "else", "except", "finally", "for", "from", "global", "if", "import", "in",
  "is", "lambda", "nonlocal", "not", "or", "pass", "raise", "return", "try",
  "while", "with", "yield", "none", "true", "false",
  "main", "boot", "sys", "os", "time", "gc", "machine", "network", "socket",
  "struct", "json", "math", "random", "hashlib",
];

/**
 * Wand built-in game modules and command tags — a pulled game must not shadow
 * one. Exported because these are also names a pulled game must never ask a
 * teacher to write on a card: MockWand/main.py builds its reader from
 * `GAME_TAGS | CONTROL_TAGS`, so a card saying "jumpin" launches the built-in
 * jumpin, not the teacher's copy (which answers only to its own slug).
 */
export const WAND_RESERVED = [
  "colorquest", "freezedance", "jumpin", "cooking", "melody", "shake",
  "shakerainbow", "rainbow", "jump", "sound", "nfcsound", "simpleicecream",
  "multiicecream", "gestures", "finddevice", "goalrace", "splatecho",
  "lobbytest", "splattag", "relaycolor",
  "echobeat", "movemixer", "colorsays", "picturemoves",
  "start", "stop", "unpair", "erase", "battery", "getcode", "done",
  "buttondown", "buttonup", "whenshake", "playnote",
];

/**
 * The wand's other module names (Wand Module/ and its lib/). `import` finds
 * these before /games/<slug>.py: a game named "Freeze Dance" (freeze_dance.py)
 * would open the built-in one instead.
 */
const WAND_MODULES = [
  "actions", "brightness", "buzzer", "device_cfg", "espnow_code", "espnow_manager",
  "game_slots", "game_store", "game_tags", "hubtype", "leds", "lis2dw12",
  "max17048", "memprobe", "narrator_link", "nfc_reader", "opt3002", "pn532",
  "power_led", "signals", "splat_api", "stdin_drain", "target", "import_bench",
  "color_quest", "freeze_dance", "nfc_sound", "shake_rainbow",
];

/** Box-side names that are not games. */
const BOX_RESERVED = ["payload", "index", "active", "stats"];

/** Icon Display built-in games (IconDisplay/lib/display_tags.py GAME_TAGS). */
const DISPLAY_RESERVED = ["scoreboard", "goalrace"];

export const RESERVED_SLUGS = new Set([
  ...EXAMPLES.map((e) => e.id),
  ...PYTHON_RESERVED,
  ...WAND_RESERVED,
  ...WAND_MODULES,
  ...BOX_RESERVED,
  ...DISPLAY_RESERVED,
]);

/**
 * Every non-wand role's Box/Dial staging suffix (roles.js). A slug ending
 * in one of these would be staged as that role's own file and skipped by
 * the boot-time menu scan (bbox_server.py / bdial_server.py
 * STAGING_SUFFIXES) -- invisible on the device, not merely renamed.
 */
export const RESERVED_SUFFIXES = [
  ...ROLE_TABLE.map((r) => r.designator).filter(Boolean),
  // Retired Splat Companion role: devices still skip `_splat.py` files.
  "_splat",
];

/**
 * Lowercase, non-alphanumerics→underscores, collapse repeats, cap SLUG_MAX.
 * Guarantees the result is a legal Python identifier (or "").
 */
export function slugify(name) {
  if (!name || typeof name !== "string") return "";
  let s = name
    .toLowerCase()
    .trim()
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/_+/g, "_")
    .replace(/^_|_$/g, "");
  if (!s) return "";
  // A module name may not start with a digit.
  if (/^[0-9]/.test(s)) s = "g" + s;
  if (s.length > SLUG_MAX) s = s.slice(0, SLUG_MAX).replace(/_$/, "");
  return s;
}

/** True if `slug` is a legal Python identifier we are willing to write to flash. */
export function isValidSlug(slug) {
  return typeof slug === "string" && /^[a-z][a-z0-9_]*$/.test(slug) && slug.length <= SLUG_MAX;
}

/**
 * @param {string} prettyName
 * @param {{ existingSlugs?: string[], allowReplace?: boolean }} [opts]
 * @returns {{ ok: true, slug: string, pretty: string } | { ok: false, reason: string, slug?: string }}
 */
export function validateGameName(prettyName, opts = {}) {
  const pretty = (prettyName || "").trim();
  if (!pretty) return { ok: false, reason: "Give the game a short name." };
  const slug = slugify(pretty);
  if (!slug) return { ok: false, reason: "That name has no letters or numbers left." };
  if (!isValidSlug(slug)) {
    return { ok: false, reason: `"${pretty}" can't be used as a game name.`, slug };
  }
  if (RESERVED_SLUGS.has(slug)) {
    const my = `My ${pretty}`;
    const hint = RESERVED_SLUGS.has(slugify(my)) ? "Pick another name." : `Try "${my}", or another name.`;
    return { ok: false, reason: `The devices already use the name "${pretty}". ${hint}`, slug };
  }
  const badSuffix = RESERVED_SUFFIXES.find((suf) => slug.endsWith(suf));
  if (badSuffix) {
    return {
      ok: false,
      reason: `"${pretty}" ends in "${badSuffix}", reserved for device staging — pick another name.`,
      slug,
    };
  }
  const existing = opts.existingSlugs || [];
  if (existing.includes(slug) && !opts.allowReplace) {
    return {
      ok: false,
      reason: "replace",
      slug,
      pretty,
    };
  }
  return { ok: true, slug, pretty };
}

/**
 * A non-reserved pretty name for a remixed / sent-as-is example.
 * "Melody" → "My Melody" (slug my_melody). If that is reserved, tries
 * "My Melody 2", "My Melody 3", … until validateGameName accepts it.
 */
export function remixName(pretty) {
  const base = (pretty || "").trim() || "Game";
  for (let n = 1; n < 100; n++) {
    const candidate = n === 1 ? `My ${base}` : `My ${base} ${n}`;
    const check = validateGameName(candidate);
    if (check.ok) return check.pretty;
  }
  return `My ${base} Copy`;
}
