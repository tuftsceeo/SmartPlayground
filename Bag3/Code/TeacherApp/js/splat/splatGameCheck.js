/**
 * Send-time checks for Splat declarations in a game's files.
 *
 * The lobby, the Splat host and Splats on a wand are gone (joint plan
 * 2026-12, section 7). The wand refuses a game declaring any of
 * LOBBY_KEYS at load (Wand Module/main.py _LOBBY_KEYS) and passes
 * `net` as None. A Splat plays from its companion's own `splat` file,
 * which declares SPLATS_LOCAL = 1 and gets its Splat as `splats`
 * (SplatCompanions/main.py _splat_decls). Each problem listed here is
 * one the device would hit only when a child taps the card.
 */

/** Declarations the wand refuses, and the companion refuses all but SPLATS_LOCAL of. */
export const LOBBY_KEYS = ['SPLAT_HOST', 'SPLATS_MIN', 'PLAYERS_MIN', 'SPLATS_LOCAL'];

/** Top-level `NAME = value` (comment stripped), or undefined. */
function constant(code, name) {
    const m = code.match(new RegExp(`^${name}\\s*=\\s*([^#\\n]*?)\\s*(?:#.*)?$`, 'm'));
    return m ? m[1] : undefined;
}

/**
 * The code with play()'s def line, comments and string literals removed,
 * so that a name match in what is left is a real use of the name.
 */
function codeBody(code) {
    return code.replace(/^def\s+play\s*\([^)]*\)/m, '')
        .replace(/"""[\s\S]*?"""|'''[\s\S]*?'''/g, '""')
        .replace(/#[^\n]*/g, '')
        .replace(/"[^"\n]*"|'[^'\n]*'/g, '""');
}

/** True when `name` appears in `body` as a bare name (not an attribute). */
function usesName(body, name) {
    return new RegExp(`(^|[^\\w.])${name}\\b`, 'm').test(body);
}

/**
 * Problems with a wand file's Splat or lobby use, as teacher-readable
 * sentences; empty when there are none.
 * @param {string} code  the wand file
 * @returns {string[]}
 */
export function splatGameProblems(code) {
    if (!code) return [];
    const out = [];
    const declared = LOBBY_KEYS.filter(k => constant(code, k) !== undefined);
    if (declared.length) {
        out.push(`The wand refuses games that declare ${declared.join(', ')}: lobby, Splat host and `
            + 'wand Splat games are gone. Splats play from the game\'s [DEVICE: splat] file.');
    }
    const body = codeBody(code);
    for (const name of ['net', 'splats']) {
        if (usesName(body, name)) {
            out.push(`The wand game uses \`${name}\`, which is always None on the wand.`);
        }
    }
    return out;
}

/**
 * Problems with a Splat Companion file's declarations and `leds` use; empty when none.
 * @param {string} code  the splat file
 * @returns {string[]}
 */
export function companionGameProblems(code) {
    if (!code) return [];
    const out = [];
    const local = constant(code, 'SPLATS_LOCAL');
    if (local !== '1') {
        out.push(`The Splat file needs SPLATS_LOCAL = 1 at the top level${local === undefined ? '' : `; it is ${local || 'empty'}`}.`);
    }
    const lobby = LOBBY_KEYS.filter(k => k !== 'SPLATS_LOCAL' && constant(code, k) !== undefined);
    if (lobby.length) {
        out.push(`The Splat companion refuses games that declare ${lobby.join(', ')}.`);
    }
    if (/(^|[^\w.])leds\s*\./m.test(codeBody(code))) {
        out.push('The Splat file uses `leds`, which does nothing on the companion: its lights show '
            + 'only its ID code. Show everything on the Splat (`splats.unit(0)`).');
    }
    return out;
}
