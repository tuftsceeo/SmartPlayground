/**
 * Splat action names: the list the system prompt carries, and the static
 * check a Splat game gets before it is sent.
 *
 * The names come from splatActions.js, generated from the wand's
 * MockWand/lib/splat_api.py -- see tools/sync_splat_actions.py.
 */
import { COLORS, NOTES, SOUNDS, PARTS } from './splatActions.js';

const BY_METHOD = {
    color: new Set(COLORS),
    waiting: new Set(COLORS),
    note: new Set(NOTES),
    sound: new Set(SOUNDS),
};
const ALL = new Set([...COLORS, ...NOTES, ...SOUNDS]);
const PART_SET = new Set(PARTS);

/** Every action name by category, for the system prompt. */
export function listSplatActions() {
    return { colors: [...COLORS], notes: [...NOTES], sounds: [...SOUNDS], parts: [...PARTS] };
}

/** The strings that are whole items of the list whose first item starts at `i`. */
function listItemStrings(code, i) {
    const out = [];
    let depth = 1, before = ",";   // the last character that was not a space
    for (; i < code.length && depth > 0; i++) {
        const c = code[i];
        if (/\s/.test(c)) continue;
        if (c === "#") { while (i < code.length && code[i] !== "\n") i++; continue; }
        if (c === '"' || c === "'") {
            const start = i + 1;
            for (i++; i < code.length && code[i] !== c; i++) if (code[i] === "\\") i++;
            const next = code.slice(i + 1).match(/^(?:\s|#[^\n]*)*(.)/)?.[1];
            if (depth === 1 && before === "," && /[,\])]/.test(next || "")) out.push(code.slice(start, i));
        } else if ("([{".includes(c)) depth++;
        else if (")]}".includes(c)) depth--;
        before = c;
    }
    return out;
}

/**
 * Action names a Splat game passes as string literals that the device does
 * not have, sorted and de-duplicated.
 *
 * Checks the first argument of any `.color("x")`, `.waiting("x")` (a color),
 * `.note("x")` and `.sound("x")` call against that category, and every string literal that is itself
 * an item of a `.play([...])` or `.play((...))` list against all three
 * (`TURN["red"]` in the list is a lookup: its "red" is not an action), and a `.color("x", "part")`
 * second argument against PARTS ("inner", "outer", "left", "right"). The receiver is not checked, so
 * `splats.unit(0).color("x")` and an alias such as
 * `s = splats.unit(0); s.color("x")` are both covered; `buz.play(name)` takes no
 * list and is not matched. Names built at run time (a
 * variable, a table lookup) cannot be checked here; the device prints
 * `[ERR]` for those.
 */
export function unknownSplatActionsIn(code) {
    if (!code) return [];
    const bad = new Set();
    for (const m of code.matchAll(/\.(color|waiting|note|sound)\s*\(\s*["']([^"']*)["']/g)) {
        if (!BY_METHOD[m[1]].has(m[2])) bad.add(m[2]);
    }
    for (const m of code.matchAll(/\.color\s*\(\s*["'][^"']*["']\s*,\s*(?:part\s*=\s*)?["']([^"']*)["']/g)) {
        if (!PART_SET.has(m[1])) bad.add(m[1]);
    }
    for (const m of code.matchAll(/\.play\s*\(\s*[\[(]/g)) {
        for (const s of listItemStrings(code, m.index + m[0].length)) {
            if (!ALL.has(s)) bad.add(s);
        }
    }
    return [...bad].sort();
}
