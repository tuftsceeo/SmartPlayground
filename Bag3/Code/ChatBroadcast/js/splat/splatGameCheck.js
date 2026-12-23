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

import { unknownSplatActionsIn } from './splatActionCheck.js';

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

/** The code with only comments and docstrings removed: string literals stay,
 * for the action name check. */
function withoutComments(code) {
    return code.replace(/"""[\s\S]*?"""|'''[\s\S]*?'''/g, '""')
        .replace(/("[^"\n]*"|'[^'\n]*')|#[^\n]*/g, (m, str) => str || '');
}

/**
 * Every name that holds the Splat in `body` (from codeBody): `splats`, what
 * is assigned from `splats.unit(...)`, copies and loop variables of those,
 * and the parameters of the file's own functions they are passed to.
 */
function splatNames(body) {
    const names = new Set(['splats']);
    const isSplat = (expr) => {
        const e = expr.trim().replace(/^[[(]\s*/, '').replace(/[\])\s]+$/, '');
        return /^splats\s*\.\s*unit\s*\([^)]*$/.test(e) || names.has(e.replace(/\s*\[[^\]]*$/, ''))
            || /^splats\s*\.\s*unit\s*\([^)]*\)\s*for\b/.test(e);
    };
    const defs = [...body.matchAll(/^[ \t]*def\s+(\w+)\s*\(([^)]*)\)/gm)]
        .map(m => [m[1], m[2].split(',').map(p => p.split(/[=:]/)[0].trim())]);
    for (let size = -1; size !== names.size;) {
        size = names.size;
        for (const m of body.matchAll(/^[ \t]*([\w.]+)\s*=(?!=)\s*(.+)$/gm)) {
            if (isSplat(m[2])) names.add(m[1]);
        }
        for (const m of body.matchAll(/\bfor\s+(\w+)\s+in\s+([^:\n]+)/g)) {
            if (isSplat(m[2])) names.add(m[1]);
        }
        for (const [fn, params] of defs) {
            const own = params[0] === 'self' ? params.slice(1) : params;
            for (const m of body.matchAll(new RegExp(`(?<!def\\s+)\\b${fn}\\s*\\(((?:[^()]|\\([^()]*\\))*)\\)`, 'g'))) {
                m[1].split(/,(?![^(]*\))/).forEach((arg, i) => {
                    const kw = arg.match(/^\s*(\w+)\s*=\s*(.+)$/s);
                    const param = kw ? kw[1] : own[i];
                    if (param && isSplat(kw ? kw[2] : arg)) names.add(param);
                });
            }
        }
    }
    return names;
}

/** True when `body` calls off() on the Splat; off() on lights, a buzzer or a
 * pin is not the Splat's. */
function callsSplatOff(body) {
    if (/\bsplats\s*\.\s*unit\s*\([^)]*\)\s*\.\s*off\s*\(/.test(body)) return true;
    const names = splatNames(body);
    return [...body.matchAll(/(?<![\w.)\]])([\w.]+?)\s*(?:\[[^\]]*\])?\s*\.\s*off\s*\(/g)]
        .some(m => names.has(m[1]));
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
 * Problems with a Splat Companion file's declarations, `leds` use, Splat
 * action names, and Splat calls that do not exist or would mute the Splat
 * (soundOff, allTasksOff, anything through `.link`); empty when none.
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
    const body = codeBody(code);
    const unknown = unknownSplatActionsIn(withoutComments(code));
    if (unknown.length) {
        out.push(`The Splat file uses names the Splat does not have: ${unknown.join(', ')}. `
            + 'Use only the colors, notes and sounds in the Splat list.');
    }
    if (callsSplatOff(body)) {
        out.push('The Splat file calls `off()` on the Splat. There is no such call, so the game would stop '
            + 'with an error there. Use `note_off()` to stop a note and `color("turnoff")` for the lights.');
    }
    const mutes = ['soundOff', 'allTasksOff'].filter(n => new RegExp(`\\b${n}\\b`).test(body));
    if (mutes.length) {
        out.push(`The Splat file uses ${mutes.map(n => `\`${n}\``).join(' and ')}, which would silence the Splat's notes `
            + 'even after it is switched off and on again. To be quiet, play nothing.');
    }
    if (/\.\s*link\b/.test(body)) {
        out.push('The Splat file uses `.link`, the Splat\'s raw connection, which can leave it silent or stuck. '
            + 'Use the calls on `splats.unit(0)` only, such as `color`, `note`, `note_off` and `sound`.');
    }
    if (/(^|[^\w.])leds\s*\./m.test(body)) {
        out.push('The Splat file uses `leds`, which does nothing on the companion: its lights show '
            + 'only its ID code. Show everything on the Splat (`splats.unit(0)`).');
    }
    return out;
}
