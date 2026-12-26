/**
 * Game-code validation and the push to the Broadcast Box.
 *
 * A game's play() signature is fixed per device role: a wand game only ever
 * runs on wands and an icon display game only ever runs on icon displays, so
 * each role names its own hardware. roles.js is the client-side copy of
 * what each device's main.py actually calls; keep it in step with
 * Wand Module/main.py's _start_play() and IconDisplay/main.py's.
 */
import { ROLES as ROLE_TABLE, roleInfo, signatureFor } from './roles.js';
import { splatGameProblems, companionGameProblems } from './splat/splatGameCheck.js';
import { unknownSplatActionsIn } from './splat/splatActionCheck.js';

/** Required play() parameter names, in order, keyed by device role. */
export const ROLE_SIGNATURES = Object.fromEntries(
    ROLE_TABLE.map(r => [r.key, r.signature]));

/**
 * Parameters a role's play() may omit and still run.
 *
 * `batt` became a real wand parameter long after games had been written
 * against six, and Wand Module/main.py's _start_play() still calls those the way
 * they were written. Refusing to SEND one would strand every game a teacher
 * generated before the change, on a device that can run it perfectly well.
 * New code should still declare it -- the knowledge files ask for it -- but a
 * missing one is not a reason to block a send.
 */
const OPTIONAL_PARAMS = Object.fromEntries(
    ROLE_TABLE.map(r => [r.key, r.optional]));

export { signatureFor };

/**
 * Largest wand game file, in UTF-8 bytes, that ChatBroadcast will send.
 *
 * The wand compiles a pulled game in its running heap, which needs one
 * contiguous block. Measured on the wand (2026-09-26, see
 * docs_and_design/2026-09-26-eum-bench-results.md): 33,004 B compiles,
 * 56,926 B fails. The threshold between them has not been narrowed, so
 * this sits just under the largest size known to work.
 */
export const MAX_WAND_GAME_BYTES = 32000;

/**
 * Largest icon display game file, in UTF-8 bytes. Provisional: the same
 * figure as the wand until the display's compile limit is measured
 * (integration plan session 3.4).
 */
export const MAX_DISPLAY_GAME_BYTES = 32000;

/** Size of `code` in UTF-8 bytes, as it is written to the device. */
export function codeBytes(code) {
    return new TextEncoder().encode(code || '').length;
}

/**
 * Parse the parameter names out of a `def play(...)` line.
 * Defaults are stripped, so `batt=None` reads as `batt`.
 * @returns {Set<string>|null} null when the code has no play() at all.
 */
function playParams(code) {
    for (const line of code.split('\n')) {
        const stripped = line.trim();
        if (!stripped.startsWith('def play(') && !stripped.startsWith('def play (')) continue;
        const paramsStr = stripped.slice(stripped.indexOf('(') + 1, stripped.lastIndexOf(')'));
        return new Set(
            paramsStr
                .split(',')
                .map(p => p.split('=')[0].trim())
                .filter(Boolean)
        );
    }
    return null;
}

/** Wand library modules a wand game imports and an icon display does not have. */
const WAND_ONLY_IMPORT = /^[ \t]*(?:from[ \t]+|import[ \t]+(?:[\w., \t]+,[ \t]*)?)(leds|game_tags)\b/m;

/**
 * Check a game file against its role's play() signature only. A display file
 * may take the wand's arguments (altSignature); the imports then tell it from
 * a wand file under the wrong device name.
 * @param {string} code
 * @param {string} role  a key of ROLE_SIGNATURES
 * @returns {[boolean, string|null]} [ok, error message]
 */
export function validateGameSignature(code, role) {
    const expected = ROLE_SIGNATURES[role];
    if (!expected) {
        return [false, `Unknown device role "${role}".`];
    }
    const sig = signatureFor(role);
    const params = playParams(code);
    if (params === null) {
        return [false, `Missing ${sig} function.`];
    }
    const optional = OPTIONAL_PARAMS[role] || [];
    const alt = roleInfo(role).altSignature;
    if (alt && alt.every(p => params.has(p))) {
        const wandModule = WAND_ONLY_IMPORT.exec(code);
        if (wandModule) {
            return [false, `This looks like a wand game, not a display game: `
                + `it imports \`${wandModule[1]}\`, which only the wand has.\nExpected: ${sig}`];
        }
        return [true, null];
    }
    const missing = expected.filter(p => !params.has(p) && !optional.includes(p));
    if (missing.length > 0) {
        return [false, `play() is missing parameters: ${missing.join(', ')}\nExpected: ${sig}`];
    }
    return [true, null];
}

/**
 * Check a game file before sending: its role's signature, and for the
 * wand the size the wand can load, no lobby or Splat declarations or
 * use of `net` / `splats`
 * (splatGameCheck.js), and its Splat action names (splatActionCheck.js);
 * for the Splat companion, its SPLATS_LOCAL = 1; for every role,
 * oneFileProblems (deciding without "src", MAC modulo handout).
 * @param {string} code
 * @param {string} role  a key of ROLE_SIGNATURES
 * @returns {[boolean, string|null]} [ok, error message]
 */
export function validateGameCode(code, role) {
    const sigCheck = validateGameSignature(code, role);
    if (!sigCheck[0]) return sigCheck;
    const limits = { wand: [MAX_WAND_GAME_BYTES, 'wand'], icon: [MAX_DISPLAY_GAME_BYTES, 'display'] };
    if (limits[role]) {
        const [max, name] = limits[role];
        const size = codeBytes(code);
        if (size > max) {
            return [false, `This ${name} game is too big for the ${name}'s memory `
                + `(${Math.round(size / 1000)} KB; the limit is ${max / 1000} KB). `
                + `Ask the assistant to make it shorter.`];
        }
    }
    if (role === 'wand') {
        const problems = splatGameProblems(code);
        if (problems.length) return [false, problems.join('\n')];
        const unknown = unknownSplatActionsIn(code);
        if (unknown.length) {
            return [false, `The wand game uses Splat action names the Splats do not have: `
                + `${unknown.join(', ')}.`];
        }
    }
    if (role === 'splat') {
        const problems = companionGameProblems(code);
        if (problems.length) return [false, problems.join('\n')];
    }
    const rules = oneFileProblems(code, role);
    if (rules.length) return [false, rules.join('\n')];
    return [true, null];
}

/** Message types the devices themselves use (platform knowledge); a game
 * never needs a file of its own to read them. */
const RESERVED_TYPES = new Set(["stop", "start_game", "score", "splat_config", "battery",
    "scan_request", "find_device", "status_poll", "status_report",
    // Icon Display station mode obeys these with no game file (lib/display_station.py).
    "show", "dance"]);

/** Python source with comments and docstrings blanked, so a word in them
 * neither triggers nor satisfies a check. */
function codeOnly(code) {
    return (code || '')
        .replace(/("""|\'\'\')[\s\S]*?\1/g, '""')
        .replace(/(^|[^"'\w])#.*$/gm, '$1');
}

/**
 * Per-file rules a game can break whatever its other files say.
 *  - A display or Splat file that picks with `random` and broadcasts is a
 *    deciding device; two of them pick differently unless their messages
 *    carry "src" (game_patterns.md, "One decider among several"). The same
 *    for a wand file with a caller or leader card.
 *  - A note, colour or turn taken from a MAC byte modulo N: ESP32 MACs end in
 *    a multiple of 4, so devices collide (Splat Piano, 12-04).
 * @returns {string[]} problems, empty when none
 */
export function oneFileProblems(code, role) {
    const src = codeOnly(code);
    const out = [];
    const decides = /\brandom\s*\./.test(src) || /\bfrom\s+random\s+import\b/.test(src);
    const sends = /\.(broadcast|send_to|send)\s*\(/.test(src);
    const hasSrc = /["']src["']\s*:/.test(src);
    const caller = role === 'wand' && /["'](caller|leader)["']/.test(src);
    if (decides && sends && !hasSrc && (role === 'icon' || role === 'splat' || caller)) {
        const who = { icon: 'display', splat: 'Splat' }[role] || 'caller wand';
        out.push(`The ${who} file picks with random and broadcasts, but its messages carry no "src". `
            + `Two of them would each pick. Every deciding device sends "src" and the lowest src decides.`);
    }
    if (/(\bmac\w*|unique_id\(\s*\)|config\(\s*["']mac["']\s*\))\s*\[\s*-?\d+\s*\]\s*%\s*\w/.test(src)) {
        out.push(`The ${role} file picks something from a MAC byte modulo a number. `
            + `ESP32 addresses end in a multiple of 4, so devices get the same one. `
            + `Let the lowest src hand them out.`);
    }
    return out;
}

/**
 * Rules across a game's files ({role: code}): every message type one file
 * sends is read by some file of the game (the sender's own file counts: its
 * other copies hear it). Reserved types are left out.
 * @returns {string[]} problems, empty when none
 */
export function gameFilesProblems(files) {
    const roles = Object.keys(files || {}).filter(r => (files[r] || '').trim());
    const srcs = Object.fromEntries(roles.map(r => [r, codeOnly(files[r])]));
    const out = [];
    for (const role of roles) {
        const sent = new Set();
        for (const m of srcs[role].matchAll(/["']type["']\s*:\s*["']([A-Za-z0-9_]+)["']/g)) sent.add(m[1]);
        for (const type of sent) {
            if (RESERVED_TYPES.has(type)) continue;
            const read = roles.some(r => {
                const all = srcs[r].match(new RegExp(`["']${type}["']`, 'g')) || [];
                const asSent = srcs[r].match(new RegExp(`["']type["']\\s*:\\s*["']${type}["']`, 'g')) || [];
                return all.length > asSent.length;
            });
            if (!read) {
                out.push(roles.length === 1
                    ? `The ${role} file sends "${type}" messages, but the game has no other file, and this one `
                        + `does not read them. If they are for another device, its file was never written: `
                        + `ask the assistant to write it.`
                    : `The ${role} file sends "${type}" messages, but no file of the game reads them. `
                        + `Use the same message type in every file.`);
            }
        }
    }
    return out;
}

/** Wand-role shorthand, kept for callers that only ever send wand code. */
export function validateJumpin(code) {
    return validateGameCode(code, 'wand');
}

export async function uploadPayload(device, code, onProgress, opts = {}) {
    // App passes link.state; only live/sending may push.
    const product = opts.deviceProduct || "teacher hub";
    if (opts.linkState) {
        if (opts.linkState !== "live" && opts.linkState !== "sending") {
            return { ok: false, error: `Connect your ${product} first.` };
        }
    } else if (!device?.isConnected()) {
        return { ok: false, error: `Connect your ${product} first.` };
    }
    const [valid, err] = validateGameCode(code, opts.role || 'wand');
    if (!valid) {
        return { ok: false, error: err };
    }
    // opts.files: every file of the game, {role: code}, for the checks across files.
    const across = opts.files ? gameFilesProblems(opts.files) : [];
    if (across.length) {
        return { ok: false, error: across.join('\n') };
    }
    try {
        const meta = { ...(opts.meta || {}) };
        if (!meta.deviceLabel) {
            meta.deviceLabel = opts.deviceShort || "teacher hub";
        }
        return await device.sendGame(code, meta, onProgress);
    } catch (e) {
        return { ok: false, error: e.message || String(e) };
    }
}
