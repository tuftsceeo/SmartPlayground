/**
 * Inline stroke icons for ChatBroadcast chrome.
 * Mock paths from Box Manager.dc.html; Lucide paths (ISC) for the rest.
 * No lucide npm package — paths only.
 */

const SVG_ATTRS =
    'viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"';

/** Lucide / mock inner path markup keyed by name. */
const PATHS = {
    // Mock-up paths
    wifi:
        '<path d="M2 8.5a15 15 0 0 1 20 0"/><path d="M5.5 12a10 10 0 0 1 13 0"/><path d="M9 15.5a5 5 0 0 1 6 0"/><circle cx="12" cy="19" r="1" fill="currentColor" stroke="none"/>',
    box:
        '<path d="M21 8l-9-5-9 5 9 5 9-5zM3 8v8l9 5 9-5V8M12 13v8"/>',
    plug:
        '<path d="M9 2v4M15 2v4"/><path d="M6 6h12v4a6 6 0 0 1-12 0V6z"/><path d="M12 16v6"/>',
    floppy:
        '<path d="M5 4h11l3 3v13H5V4z"/><path d="M8 4v5h7V4"/><path d="M8 14h8v6H8z"/>',
    wand:
        '<path d="M8 2h8a3 3 0 0 1 3 3v14a3 3 0 0 1-3 3H8a3 3 0 0 1-3-3V5a3 3 0 0 1 3-3zM9 6h6v5H9zM12 17h.01"/>',
    nfcCard:
        '<path d="M4 5h16a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2zM8 9a4 4 0 0 1 0 6M11 8a6 6 0 0 1 0 8M14 7a8 8 0 0 1 0 10"/>',
    close:
        '<path d="M18 6 6 18M6 6l12 12"/>',
    plus:
        '<path d="M12 5v14M5 12h14"/>',
    more:
        '<circle cx="12" cy="5" r="1.8" fill="currentColor" stroke="none"/><circle cx="12" cy="12" r="1.8" fill="currentColor" stroke="none"/><circle cx="12" cy="19" r="1.8" fill="currentColor" stroke="none"/>',
    refresh:
        '<path d="M21 12a9 9 0 1 1-2.6-6.4L21 8M21 3v5h-5"/>',
    trash:
        '<path d="M3 6h18M8 6V4h8v2M6 6l1 14h10l1-14"/>',
    pencil:
        '<path d="M12 20h9M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z"/>',
    radio:
        '<circle cx="12" cy="12" r="8"/>',
    radioOn:
        '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="3.5" fill="currentColor" stroke="none"/>',
    check:
        '<circle cx="12" cy="12" r="9"/><path d="M8 12l3 3 5-6"/>',
    warning:
        '<path d="M12 3 2 20h20zM12 10v4M12 17h.01"/>',
    modeServe:
        '<rect x="3" y="4" width="18" height="6" rx="1.5"/><rect x="3" y="14" width="18" height="6" rx="1.5"/><circle cx="7" cy="7" r="0.6" fill="currentColor" stroke="none"/><circle cx="7" cy="17" r="0.6" fill="currentColor" stroke="none"/>',
    shakePhone:
        '<rect x="7" y="2" width="10" height="20" rx="3"/><path d="M7 7h10M7 17h10"/>',
    spinner:
        '<circle cx="12" cy="12" r="8" stroke-dasharray="38" stroke-dashoffset="12"/>',
    // Saved-game card icons: two crossed wands, a Splat (pad), a 16x16 display.
    splat:
        '<g transform="translate(1.5 1.55) scale(0.082)" stroke-width="21.95"><rect x="0" y="0" width="256" height="254.7" rx="17.5"/><circle cx="45.6" cy="44.9" r="22.5"/><path d="M232.2,111.7c-9.1-12.7-26.6-1.9-39.2-5.2-4-1.2-7.3-4.5-9.8-7.8-14.6-19.5,32.1-29.9,38.2-48.4,1.2-3.5-.1-7.6-2.6-10.4-7.5-8.5-20-5.4-28.2,2.4-2.9,2.7-5.5,5.8-8.5,8.4-6.6,5.8-14.5,10.3-21.3,14.3-7,4.6-13.5,7.7-21.8,4.1-11.2-5.3-14.5-18.9-18.4-29.8-1.5-4.4-3.1-9.2-6.3-12.7-5.5-6.3-15.2-8-22.6-5.2-9,3.1-12.2,12-10.2,20.8,2,13.1,16.8,25,12.4,37.8-8.8,14.7-31.9-10.1-40.2,5.7-2.5,5-1.9,11.3,3.2,14.4,4.7,2.9,10,5.4,14.1,9.5,15.1,14.7-25.5,19.9-34.8,36-1.3,3.4-.4,7.5,1,10.7,2.6,5.7,7.3,7,13.1,6.2,7.8-1.2,16.8-6.1,24.3-9.7,5.7-2.3,11.4-6.9,17.6-4.5,12.1,5.9,6.6,23.5,6.7,35,.1,4.7-.8,9.4-1.4,14.1-.7,7.1.2,12.5,7.3,13.7,5.4.6,12.7-.6,17.5-3.7,10.1-7.9,6.6-22.9,9.6-33.9,4.1-15.1,12.5-15,22.7-2.8,6,7,11.8,17,15.8,25,1.6,3.3,3.2,6.9,5.6,9.9,15.7,18.5,47.4-13.8,25.9-29.5-4.4-3.7-10.1-6.9-13.4-11.5-2.8-4-3.9-10.1-2.7-14.7,5.3-21.2,59-12.3,46.3-38.2v-.2Z"/></g>',
    // Splat companion (device list): lucide circle-ellipsis.
    companion:
        '<circle cx="12" cy="12" r="10"/><path d="M17 12h.01"/><path d="M12 12h.01"/><path d="M7 12h.01"/>',
    iconDisplay:
        '<rect width="18" height="18" x="3" y="3" rx="2"/><path d="M3 9h18"/><path d="M3 15h18"/><path d="M9 3v18"/><path d="M15 3v18"/>',
    battery:
        '<rect x="2" y="7" width="17" height="10" rx="2"/><path d="M22 11v2"/>',
    locate:
        '<path d="M12 3v3M12 18v3M3 12h3M18 12h3"/><circle cx="12" cy="12" r="4"/>',
    laptop:
        '<path d="M18 5a2 2 0 0 1 2 2v8.526a2 2 0 0 0 .212.897l1.068 2.127a1 1 0 0 1-.9 1.45H3.62a1 1 0 0 1-.9-1.45l1.068-2.127A2 2 0 0 0 4 15.526V7a2 2 0 0 1 2-2z"/><path d="M20.054 15.987H3.946"/>',
    teacherHub:
        '<path d="M2 8V6a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-6"/><path d="M2 12a9 9 0 0 1 8 8"/><path d="M2 16a5 5 0 0 1 4 4"/><line x1="2" x2="2.01" y1="20" y2="20"/>',
    // Lucide "tablet": the M5Paper Remote
    tablet:
        '<rect width="16" height="20" x="4" y="2" rx="2" ry="2"/><line x1="12" x2="12.01" y1="18" y2="18"/>',
    station:
        '<path d="M11 15H7"/><path d="M15.41 2.49a.6.6 0 011.18 0l.63 3.334a1.2 1.2 0 00.956.955l3.334.631a.6.6 0 010 1.18l-3.334.63a1.2 1.2 0 00-.955.956l-.631 3.334a.6.6 0 01-1.18 0l-.63-3.334a1.2 1.2 0 00-.956-.955L10.49 8.59a.6.6 0 010-1.18l3.334-.63a1.2 1.2 0 00.955-.956z"/><path d="M21 13v6a2 2 0 01-2 2H5a2 2 0 01-2-2V5a2 2 0 012-2h6"/><path d="M9 13v4"/>',
    code:
        '<path d="M8 6l-5 6 5 6"/><path d="M16 6l5 6-5 6"/>',

    // Smart Playground 2.0
    tick:
        '<path d="M20 6 9 17l-5-5"/>',
    "arrow-left":
        '<path d="M19 12H5M12 19l-7-7 7-7"/>',
    "arrow-right":
        '<path d="M5 12h14M13 6l6 6-6 6"/>',
    chevronRight:
        '<path d="M9 6l6 6-6 6"/>',
    search:
        '<path d="M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM21 21l-4.3-4.3"/>',
    "chat-bubble":
        '<path d="M21 12a8.5 8.5 0 0 1-12.4 7.5L3 21l1.5-5.6A8.5 8.5 0 1 1 21 12z"/>',
    paintPalette:
        '<path d="M12 3a9 9 0 1 0 0 18c1.1 0 1.7-.8 1.7-1.7 0-.5-.2-.9-.5-1.2-.3-.3-.5-.7-.5-1.2 0-.9.8-1.7 1.7-1.7H16a5 5 0 0 0 5-5c0-4-4-7.2-9-7.2zM7.5 11.5h.01M10.5 7.5h.01M15.5 8.5h.01"/>',
    "grid-2x2":
        '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
    folder:
        '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
    versions:
        '<path d="M6 3v12M18 9a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM6 21a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM18 9a9 9 0 0 1-9 9"/>',

    // Lucide (simplified stroke paths, viewBox 0 0 24 24)
    wrench:
        '<path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.8-3.8a6 6 0 0 1-7.9 7.9l-6.9 6.9a2.1 2.1 0 0 1-3-3l6.9-6.9a6 6 0 0 1 7.9-7.9z"/>',
    "message-circle":
        '<path d="M7.9 20A9 9 0 1 0 4 16.1L2 22z"/>',
    library:
        '<path d="M16 6l4 14"/><path d="M12 6v14"/><path d="M8 8v12"/><path d="M4 4v16"/>',
    "folder-open":
        '<path d="M6 14l1.5-2.9A2 2 0 0 1 9.24 10H20a2 2 0 0 1 1.94 2.5l-1.54 6a2 2 0 0 1-1.95 1.5H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h3.9a2 2 0 0 1 1.69.9l.81 1.2a2 2 0 0 0 1.67.9H18a2 2 0 0 1 2 2v2"/>',
    shuffle:
        '<path d="M2 18h2.5a5 5 0 0 0 4-2l5-8a5 5 0 0 1 4-2H22M18 2l4 4-4 4M2 6h2.5a5 5 0 0 1 3.4 1.4M22 18h-4.5a5 5 0 0 1-3.4-1.4M18 14l4 4-4 4"/>',
    send:
        '<path d="M22 2 11 13M22 2l-7 20-4-9-9-4z"/>',
    download:
        '<path d="M12 3v12M7 10l5 5 5-5M5 21h14"/>',
    cable:
        '<path d="M9 2v6M15 2v6M6 8h12v4a6 6 0 0 1-12 0zM12 18v4"/>',
    unplug:
        '<path d="M12 22v-5"/><path d="M9 8V2"/><path d="M15 8V2"/><path d="M18 8v5a4 4 0 0 1-4 4h-4a4 4 0 0 1-4-4V8Z"/>',
    gamepad:
        '<line x1="6" x2="10" y1="12" y2="12"/><line x1="8" x2="8" y1="10" y2="14"/><line x1="15" x2="15.01" y1="13" y2="13"/><line x1="18" x2="18.01" y1="11" y2="11"/><rect width="20" height="12" x="2" y="6" rx="2"/>',
    "square-arrow-out-up-right":
        '<path d="M15 3h6v6M10 14 21 3M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/>',
    vibrate:
        '<path d="M2 8a2 2 0 0 1 2-2h2v12H4a2 2 0 0 1-2-2Z"/><path d="M18 6h2a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-2"/><rect width="8" height="16" x="8" y="4" rx="1"/><path d="m5.5 2.5-.5-.5"/><path d="m5.5 21.5-.5.5"/><path d="m18.5 2.5.5-.5"/><path d="m18.5 21.5.5.5"/>',
    circle: '<circle cx="12" cy="12" r="10"/>',
    chevronDown: '<path d="M6 9l6 6 6-6"/>',
    "volume-2":
        '<path d="M11 4.702a.705.705 0 0 0-1.203-.498L6.413 7.587A1.4 1.4 0 0 1 5.416 8H3a1 1 0 0 0-1 1v6a1 1 0 0 0 1 1h2.416a1.4 1.4 0 0 1 .997.413l3.383 3.384A.705.705 0 0 0 11 19.298z"/><path d="M16 9a5 5 0 0 1 0 6"/><path d="M19.364 18.364a9 9 0 0 0 0-12.728"/>',
    "grid-3x3":
        '<rect width="18" height="18" x="3" y="3" rx="2"/><path d="M3 9h18"/><path d="M3 15h18"/><path d="M9 3v18"/><path d="M15 3v18"/>',
    music:
        '<path d="M9 18V5l12-2v13M9 18a3 3 0 1 1-6 0 3 3 0 0 1 6 0zM21 16a3 3 0 1 1-6 0 3 3 0 0 1 6 0z"/>',
    palette:
        '<circle cx="13.5" cy="6.5" r=".5" fill="currentColor"/><circle cx="17.5" cy="10.5" r=".5" fill="currentColor"/><circle cx="8.5" cy="7.5" r=".5" fill="currentColor"/><circle cx="6.5" cy="12.5" r=".5" fill="currentColor"/><path d="M12 2C6.5 2 2 6.5 2 12s4.5 10 10 10c.926 0 1.648-.746 1.648-1.688 0-.437-.18-.835-.437-1.125-.29-.289-.438-.652-.438-1.125a1.64 1.64 0 0 1 1.668-1.668h1.996c3.051 0 5.555-2.503 5.555-5.554C21.965 6.012 17.461 2 12 2z"/>',
    tag:
        '<path d="M3 12V4a1 1 0 0 1 1-1h8l9 9-9 9zM7.5 7.5h.01"/>',
    snowflake:
        '<path d="M2 12h20"/><path d="M12 2v20"/><path d="m20 16-4-4 4-4"/><path d="m4 8 4 4-4 4"/><path d="m16 4-4 4-4-4"/><path d="m8 20 4-4 4 4"/>',
    rainbow:
        '<path d="M22 17a10 10 0 0 0-20 0"/><path d="M6 17a6 6 0 0 1 12 0"/><path d="M10 17a2 2 0 0 1 4 0"/>',
    "arrow-up":
        '<path d="M12 19V5"/><path d="M5 12l7-7 7 7"/>',
    "chef-hat":
        '<path d="M17 21a1 1 0 0 0 1-1v-5.35c0-.457.316-.844.727-1.041a4 4 0 0 0-2.134-7.589 5 5 0 0 0-9.186 0 4 4 0 0 0-2.134 7.588c.411.198.727.585.727 1.041V20a1 1 0 0 0 1 1Z"/><path d="M6 17h12"/>',
    "circle-check":
        '<path d="M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20zM8 12l3 3 5-6"/>',
    undo:
        '<path d="M9 14 4 9l5-5M4 9h11a5 5 0 0 1 0 10h-4"/>',
    sparkles:
        '<path d="M11.017 2.814a1 1 0 0 1 1.966 0l1.051 5.558a2 2 0 0 0 1.594 1.594l5.558 1.051a1 1 0 0 1 0 1.966l-5.558 1.051a2 2 0 0 0-1.594 1.594l-1.051 5.558a1 1 0 0 1-1.966 0l-1.051-5.558a2 2 0 0 0-1.594-1.594l-5.558-1.051a1 1 0 0 1 0-1.966l5.558-1.051a2 2 0 0 0 1.594-1.594z"/><path d="M20 2v4"/><path d="M22 4h-4"/><circle cx="4" cy="20" r="2"/>',
    save:
        '<path d="M5 3h11l5 5v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2zM7 3v6h8M7 21v-7h10v7"/>',
    home:
        '<path d="M15 21v-8a1 1 0 0 0-1-1h-4a1 1 0 0 0-1 1v8"/><path d="M3 10a2 2 0 0 1 .709-1.528l7-5.999a2 2 0 0 1 2.582 0l7 5.999A2 2 0 0 1 21 10v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
    "brain-circuit":
        '<path d="M12 5a3 3 0 1 0-5.997.125 4 4 0 0 0-2.526 5.77 4 4 0 0 0 .556 6.588A4 4 0 1 0 12 18Z"/><path d="M9 13a4.5 4.5 0 0 0 3-4"/><path d="M12 13h4"/><path d="M12 18h4"/><path d="M12 5h4"/><path d="M16 9h.01"/><path d="M20 9h.01"/><path d="M16 13h.01"/><path d="M20 13h.01"/><path d="M16 17h.01"/><path d="M20 17h.01"/><path d="M17 5a3 3 0 1 1 .5 5.5"/><circle cx="9" cy="9" r="0.5" fill="currentColor"/>',
};

/**
 * @param {string} name
 * @param {{ size?: number, className?: string, title?: string, strokeWidth?: number|string }} [opts]
 * @returns {string} HTML string for an inline SVG
 */
export function iconSvg(name, opts = {}) {
    const size = opts.size ?? 15;
    const cls = opts.className ? ` class="${opts.className}"` : "";
    const title = opts.title ? `<title>${escapeAttr(opts.title)}</title>` : "";
    const sw = opts.strokeWidth != null ? ` stroke-width="${opts.strokeWidth}"` : "";
    const body = PATHS[name];
    if (!body) {
        console.warn(`[icons] unknown icon "${name}"`);
        return "";
    }
    return `<svg ${SVG_ATTRS.replace('stroke-width="2"', sw ? `stroke-width="${opts.strokeWidth}"` : 'stroke-width="2"')} width="${size}" height="${size}"${cls}>${title}${body}</svg>`;
}

/** Create a real SVG Element (for appendChild). */
export function iconEl(name, opts = {}) {
    const wrap = document.createElement("span");
    wrap.className = "icon-wrap";
    wrap.innerHTML = iconSvg(name, opts);
    return wrap.firstElementChild || wrap;
}


function escapeAttr(s) {
    return String(s).replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/</g, "&lt;");
}
