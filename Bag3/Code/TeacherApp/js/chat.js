import { renderMarkdown } from './markdown.js';
import { ROLES as ROLE_TABLE, DEFAULT_ROLE } from './roles.js';
import { knowledgePaths } from './prompt/buildRequest.js';
import { iconSvg } from './icons.js';

// path -> text for every knowledge file (knowledgePaths()); empty until
// loadKnowledgeBase() succeeds.
let knowledgeFiles = {};

/**
 * Fetch every knowledge file. All of them are required: a chat without its
 * knowledge base answers from general memory, which is how it ends up
 * inventing device behavior. Throws naming every file that failed.
 * @returns {Promise<Object<string,string>>} path -> text
 */
export async function loadKnowledgeBase() {
    knowledgeFiles = {};
    const paths = knowledgePaths();
    const failed = [];
    const loaded = {};
    await Promise.all(paths.map(async (path) => {
        try {
            const resp = await fetch(path, { cache: "no-cache" });
            if (!resp.ok) { failed.push(`${path} (HTTP ${resp.status})`); return; }
            loaded[path] = await resp.text();
        } catch (e) {
            failed.push(`${path} (${e.message})`);
        }
    }));
    if (failed.length) throw new Error(`Could not load knowledge files: ${failed.join(", ")}`);
    knowledgeFiles = loaded;
    return knowledgeFiles;
}

export function getKnowledgeFiles() { return knowledgeFiles; }
export function getKnowledgeFileCount() { return Object.keys(knowledgeFiles).length; }

export function addMsg(text, cls = "bot") {
    const box = document.getElementById("chat-box");
    const div = document.createElement("div");
    div.classList.add("msg", cls);
    if (cls === "bot") {
        renderMarkdown(div, text);
    } else {
        div.textContent = text;
    }
    if (cls === "bot") {
        box.appendChild(besideFace(div));
    } else {
        box.appendChild(div);
    }
    box.scrollTop = box.scrollHeight;
    return div;
}

/**
 * When the chat box gets shorter (the simulator loads above it on a narrow
 * window, the message box grows), keep showing the end if the end was in
 * view. Someone reading further up is left where they are.
 */
export function keepChatAtBottom() {
    const box = document.getElementById("chat-box");
    let height = 0;
    new ResizeObserver(() => {
        if (!box.clientHeight) return; // not on screen
        const below = box.scrollHeight - box.scrollTop - height;
        height = box.clientHeight;
        if (below < 8) box.scrollTop = box.scrollHeight;
    }).observe(box);
}

/**
 * A row with the coder's pixel face beside the bubble. Callers hold the
 * inner .msg, so removing it also removes its row.
 */
function besideFace(div) {
    const row = document.createElement("div");
    row.className = "msg-row bot";
    const face = document.createElement("span");
    face.className = "px-face px-face-chat";
    face.setAttribute("aria-hidden", "true");
    row.append(face, div);
    div.remove = () => row.remove();
    return row;
}

/**
 * Fold everything before the latest teacher message into one row,
 * "Earlier: <Game> made · N changes", that opens on tap. Does nothing until
 * an earlier reply has carried code (a "See the code" link or a code block).
 * Called on every send in simple mode and when a saved game opens in any mode.
 * @param {string} gameName
 */
export function collapseEarlier(gameName) {
    const box = document.getElementById("chat-box");
    if (!box) return;
    const kids = [...box.children];
    let last = -1;
    kids.forEach((k, i) => { if (k.matches?.(".msg.user")) last = i; });
    if (last <= 0) return;
    let group = box.querySelector(":scope > .earlier");
    const fresh = kids.slice(0, last).filter((k) => k !== group);
    if (!fresh.length) return;
    if (!group) {
        group = document.createElement("div");
        group.className = "earlier";
        const toggle = document.createElement("button");
        toggle.type = "button";
        toggle.className = "earlier-toggle";
        toggle.setAttribute("aria-expanded", "false");
        toggle.addEventListener("click", () => {
            const open = group.classList.toggle("open");
            toggle.setAttribute("aria-expanded", String(open));
        });
        const body = document.createElement("div");
        body.className = "earlier-body";
        group.append(toggle, body);
        box.insertBefore(group, box.firstChild);
    }
    const body = group.querySelector(".earlier-body");
    // Only fold once a game has been made; an interview is left in view.
    const CODE = ".see-code, .code-block-wrap";
    if (!body.querySelector(CODE) && !fresh.some((k) => k.querySelector?.(CODE))) return;
    fresh.forEach((k) => body.appendChild(k));
    // One change per reply that carried code, after the first.
    const withCode = [...body.children].filter((k) => k.querySelector?.(CODE)).length;
    const changes = Math.max(0, withCode - 1);
    const label = document.createElement("span");
    label.textContent =
        `Earlier: ${gameName || "Your game"} made${changes ? ` · ${changes} change${changes === 1 ? "" : "s"}` : ""}`;
    const toggle = group.querySelector(".earlier-toggle");
    toggle.innerHTML = iconSvg("chevronRight", { size: 16 });
    toggle.appendChild(label);
}

export function addThinkingMsg() {
    const box = document.getElementById("chat-box");
    const div = document.createElement("div");
    div.classList.add("msg", "system", "thinking");
    div.innerHTML = '<span class="thinking-dots"><span></span><span></span><span></span></span>Thinking…';
    box.appendChild(besideFace(div));
    box.scrollTop = box.scrollHeight;
    return div;
}

export function removeTyping() {
    const box = document.getElementById("chat-box");
    box.querySelectorAll(".msg.thinking").forEach(m => m.remove());
}

/** Device roles a reply may carry code for, in tab order (roles.js). */
export const ROLES = ROLE_TABLE.map(r => r.key);

const LANG_LINES = ["python", "py", "micropython", ""];

/**
 * Strip a fenced block's language line and trim it.
 * @param {string} block  the text between two ``` fences
 */
function blockCode(block) {
    const lines = block.split("\n");
    if (lines[0] && LANG_LINES.includes(lines[0].trim().toLowerCase())) {
        return lines.slice(1).join("\n").trim();
    }
    return block.trim();
}

/**
 * The role a fenced block belongs to, from the [DEVICE: ...] marker most
 * recently seen before it. Defaults to "wand" so a single-block reply --
 * every reply before this marker existed -- still lands somewhere.
 */
function roleBefore(prose) {
    const matches = [...prose.matchAll(/\[DEVICE:\s*([a-z_]+)\s*\]/gi)];
    if (!matches.length) return null;
    return matches[matches.length - 1][1].toLowerCase();
}

/**
 * Every fenced code block in a reply, tagged with its device role.
 *
 * A multi-device game is several files -- one per device type -- so a reply
 * can carry more than one block. Each is preceded by a [DEVICE: wand] or
 * [DEVICE: icon] marker; blocks with no marker before them are wand code.
 * A block under a marker naming no current role (e.g. the retired `splat`)
 * is left out, so it never lands in another role's editor.
 *
 * @returns {{role: string, code: string}[]} in the order they appeared
 */
export function extractCodeBlocks(text) {
    if (!text || !text.includes("```")) return [];
    const parts = text.split("```");
    const out = [];
    let role = DEFAULT_ROLE;
    for (let i = 0; i < parts.length; i++) {
        if (i % 2 === 0) {
            // Prose. A marker here names the role of the block that follows.
            const named = roleBefore(parts[i]);
            if (named) role = named;
            continue;
        }
        const code = blockCode(parts[i]);
        if (code && ROLES.includes(role)) out.push({ role, code });
    }
    return out;
}

/**
 * The first block's code, or null.
 * Single-role callers that do not care which device a reply was for.
 */
export function extractCode(text) {
    const blocks = extractCodeBlocks(text);
    return blocks.length ? blocks[0].code : null;
}

export function stripDeviceMarkers(text) {
    return text.replace(/\[DEVICE:\s*[a-z_]+\s*\]/gi, "").trim();
}

export function parseNfcCards(text) {
    const match = text.match(/\[NFC_CARDS:\s*([^\]]+)\]/);
    if (!match) return null;
    return match[1].split(",").map(s => s.trim().replace(/^["']|["']$/g, "")).filter(Boolean);
}

export function stripNfcMarker(text) {
    return text.replace(/\[NFC_CARDS:[^\]]+\]/g, "").trim();
}

export function parseGameName(text) {
    const match = text.match(/\[GAME_NAME:\s*([^\]]+)\]/);
    if (!match) return null;
    return match[1].trim().replace(/^["']|["']$/g, "") || null;
}

export function stripGameNameMarker(text) {
    return text.replace(/\[GAME_NAME:[^\]]+\]/g, "").trim();
}

/**
 * The start signature from a [GAME_ICON: SHAPE_FLAME, ORANGE] marker:
 * {shape, color}, or null when there is no marker.
 */
export function parseGameIcon(text) {
    const match = text.match(/\[GAME_ICON:\s*\(?\s*([A-Za-z0-9_]+)\s*,\s*([A-Za-z]+)\s*\)?\s*\]/);
    return match ? { shape: match[1], color: match[2].toUpperCase() } : null;
}

export function stripGameIconMarker(text) {
    return text.replace(/\[GAME_ICON:[^\]\n]*\]?/g, "").trim();
}

/** Follow-up options from a [CHOICES: "a", "b"] marker, or null. */
export function parseChoices(text) {
    const match = text.match(/\[CHOICES:\s*([^\]]+)\]/);
    if (!match) return null;
    const quoted = [...match[1].matchAll(/["“]([^"”]+)["”]/g)].map(m => m[1].trim());
    const list = quoted.length ? quoted : match[1].split(",").map(s => s.trim());
    return list.filter(Boolean).slice(0, 4);
}

export function stripChoicesMarker(text) {
    return text.replace(/\[CHOICES:[^\]]+\]/g, "").trim();
}

/** Design brief between [GAME_BRIEF] and [/GAME_BRIEF] lines, or null. A missing closing
 *  tag (the model sometimes drops it) takes the brief to the end of the reply. */
export function parseGameBrief(text) {
    const match = text.match(/\[GAME_BRIEF\]([\s\S]*?)(?:\[\/GAME_BRIEF\]|$)/);
    if (!match) return null;
    return match[1].trim() || null;
}

/** The reply with its brief block removed, for showing the text around it. */
export function stripGameBrief(text) {
    return text.replace(/\[GAME_BRIEF\][\s\S]*?(\[\/GAME_BRIEF\]|$)/g, "").trim();
}

/** How many Splats (each with its companion) and wands the simulator can hold a game for. */
const SETTINGS_LIMITS = { splats: [0, 4], wands: [1, 4] };

/**
 * Simulator settings from a [GAME_SETTINGS: {...}] marker, or null.
 *
 * The game code does not carry these; only the practice window reads them.
 * `splats` is how many Splats, each with its own companion, the game is
 * for (0..4); `wands` is how many wands it is meant for (1..4). A field that is
 * missing, not a whole number or out of range is left out, and a marker
 * whose JSON does not parse gives null. `tag_groups` lists the tags that
 * belong together, [["caller", "player"], ["go"]], for the window's tag tray.
 */
export function parseGameSettings(text) {
    const match = text.match(/\[GAME_SETTINGS:\s*(\{[\s\S]*?\})\s*\]/);
    if (!match) return null;
    let raw;
    try {
        raw = JSON.parse(match[1]);
    } catch {
        return null;
    }
    if (!raw || typeof raw !== "object" || Array.isArray(raw)) return null;
    const out = {};
    for (const [key, [lo, hi]] of Object.entries(SETTINGS_LIMITS)) {
        const n = raw[key];
        if (Number.isInteger(n) && n >= lo && n <= hi) out[key] = n;
    }
    const groups = (Array.isArray(raw.tag_groups) ? raw.tag_groups : [])
        .map((g) => (Array.isArray(g) ? g.filter((t) => typeof t === "string" && t) : []))
        .filter((g) => g.length);
    if (groups.length) out.tag_groups = groups;
    return Object.keys(out).length ? out : null;
}

export function stripGameSettingsMarker(text) {
    // The line as well as the JSON: a reply still streaming has no closing
    // bracket yet.
    return text.replace(/\[GAME_SETTINGS:\s*\{[\s\S]*?\}\s*\]/g, "")
        .replace(/\[GAME_SETTINGS:[^\n]*/g, "").trim();
}

/**
 * A finished reply with any unclosed code block cut off, for display. Such
 * a block (a reply cut off at max_tokens) has no closing fence, so it would
 * stay on screen as raw unformatted text; show a placeholder instead.
 * Not used while streaming: raw code arriving as it is written is wanted
 * on screen. Only a complete message must not show incomplete code.
 * @param {string} text
 * @param {string} [placeholder]  shown where the unfinished block was
 */
export function hideOpenCode(text, placeholder = "*The code was cut off.*") {
    const fences = (text.match(/```/g) || []).length;
    if (fences % 2 === 0) return text;
    const cut = text.lastIndexOf("```");
    return `${text.slice(0, cut).trimEnd()}\n\n${placeholder}`.trim();
}

/**
 * The device whose file still has to be written, from a [NEXT_DEVICE: icon]
 * marker, or null. A multi-device game is written one device per reply; this
 * marker lets the app ask for the next file itself instead of waiting for
 * the teacher to.
 */
export function parseNextDevice(text) {
    const match = text.match(/\[NEXT_DEVICE:\s*([a-z_]+)\s*\]/i);
    return match ? match[1].toLowerCase() : null;
}

export function stripNextDeviceMarker(text) {
    return text.replace(/\[NEXT_DEVICE:[^\]\n]*\]?/g, "").trim();
}

/** Every marker line removed, for showing a reply (complete or partial). */
export function stripAllMarkers(text) {
    return stripDeviceMarkers(stripChoicesMarker(stripGameNameMarker(stripNfcMarker(
        stripGameSettingsMarker(stripNextDeviceMarker(stripGameIconMarker(text)))))));
}

export function trimForHistory(text) {
    if (!text.includes("```")) return text;
    return text.split("```").map((part, i) => {
        if (i % 2 === 0) return part;
        const lineCount = part.trim().split("\n").length - 1;
        return `\n[code: ${lineCount} lines, sent to editor]\n`;
    }).join("").trim();
}
