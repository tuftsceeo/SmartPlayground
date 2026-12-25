/**
 * Icon helpers for the workspace Icons view: which icons a game uses, which
 * one a display game starts on, and drawing one for a list.
 */
import {
    getIcon, getGameIcons, isCustom, iconNamesIn, missingIconsIn, W, H,
} from './iconLibrary.js';

/** Where `name` is first quoted in the code; after everything when it is not. */
function mentionedAt(name, code) {
    const at = code.search(new RegExp(`["']${name}["']`));
    return at < 0 ? Infinity : at;
}

/** Order for sort(): as the code mentions them, then by name. */
const byMention = (code) => (a, b) => {
    const [i, j] = [mentionedAt(a, code), mentionedAt(b, code)];
    return i === j ? a.localeCompare(b) : i - j;
};

/**
 * The icon a display game shows first.
 *
 * Games name their resting picture in a module constant -- IDLE_ICON or
 * ICON_READY by convention -- so that is preferred; otherwise the first icon
 * the file mentions that exists. Returns null when the game names none.
 */
export function startingIcon(code) {
    if (!code) return null;
    const named = code.match(/^\s*(?:IDLE_ICON|ICON_READY|ICON_IDLE)\s*=\s*["']([a-z0-9_]+)["']/m);
    if (named && getIcon(named[1])) return named[1];
    return iconNamesIn(code).sort(byMention(code)).find((n) => getIcon(n)) || null;
}

/** Tiles of 16x16 pixels: cell size and corner, cell to cell, edge around them. */
const TILE = { size: 91, cell: 4, radius: 1, step: 5, pad: 6 };       // "Open an icon"
export const SMALL_TILE = { size: 40, cell: 2, radius: 1, step: 2, pad: 4 }; // the Icons view's list

/** LED duty -> a bright screen color. */
const screenByte = (duty) => Math.round(255 * (duty / 255) ** (1 / 2.2));

/**
 * Draw one named icon as flat pixels, every unlit one showing too.
 *
 * @returns {boolean} false, and nothing drawn, for a name with no saved icon
 */
export function drawIconCells(canvas, name, tile = TILE) {
    const flat = getIcon(name);
    if (!flat) return false;
    const scale = Math.ceil(window.devicePixelRatio || 1);
    canvas.width = canvas.height = tile.size * scale;
    const ctx = canvas.getContext('2d');
    ctx.scale(scale, scale);
    for (let i = 0; i < W * H; i++) {
        const rgb = [0, 1, 2].map((c) => screenByte(flat[i * 3 + c]));
        ctx.fillStyle = rgb.some(Boolean) ? `rgb(${rgb.join(',')})` : '#2a272f'; // --pixel-off
        ctx.beginPath();
        ctx.roundRect(tile.pad + (i % W) * tile.step, tile.pad + Math.floor(i / W) * tile.step,
            tile.cell, tile.cell, tile.radius);
        ctx.fill();
    }
    return true;
}

/**
 * Every icon a game uses, each marked by where it comes from.
 *
 * The names are what the wand and display code mention (iconNamesIn, which
 * only reads known names, plus missingIconsIn for the read_icon() calls that
 * name nothing in the library) and every icon the game has its own version
 * of. status is 'custom' for this game's own version, 'missing' for a name
 * the library cannot resolve, otherwise 'built-in'. In the order the code
 * mentions them, missing ones last.
 *
 * @param {string[]} codes  source files to scan (wand, display)
 * @returns {{name: string, status: 'built-in'|'custom'|'missing'}[]}
 */
export function gameIconEntries(codes) {
    const names = new Set(Object.keys(getGameIcons()));
    const missing = new Set();
    for (const code of codes) {
        if (!code) continue;
        iconNamesIn(code).forEach((n) => names.add(n));
        missingIconsIn(code).forEach((n) => { names.add(n); missing.add(n); });
    }
    const code = codes.filter(Boolean).join('\n');
    return [...names]
        .sort((a, b) => missing.has(a) - missing.has(b) || byMention(code)(a, b))
        .map((name) => ({
            name,
            status: missing.has(name) ? 'missing' : isCustom(name) ? 'custom' : 'built-in',
        }));
}
