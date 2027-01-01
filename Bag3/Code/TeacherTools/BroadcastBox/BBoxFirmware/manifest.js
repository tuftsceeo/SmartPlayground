/**
 * manifest.js — firmware file list for Broadcast Box installer.
 * Same shape as Live_Page/WebApp2/hubCode2/manifest.js
 *
 * Modules go to the Box precompiled, as mpy/<name>.mpy (built from <name>.py
 * by Bag3/Code/tools/build_mpy.py; --check catches a stale one). Installers
 * must delete /flash/<name>.py for every .mpy they install: MicroPython imports
 * the .py first. pn532.py, opcodes.py and nfc_reader.py stay .py: nothing
 * main.py reaches imports them.
 */

export const BOX_FILES = [
    { path: 'mpy/json_link.mpy', remotePath: '/flash/json_link.mpy' },
    { path: 'mpy/reset_log.mpy', remotePath: '/flash/reset_log.mpy' },
    { path: 'mpy/stats_log.mpy', remotePath: '/flash/stats_log.mpy' },
    { path: 'mpy/buttons.mpy', remotePath: '/flash/buttons.mpy' },
    { path: 'pn532.py', remotePath: '/flash/pn532.py' },
    { path: 'mpy/ws1850s.mpy', remotePath: '/flash/ws1850s.mpy' },
    { path: 'opcodes.py', remotePath: '/flash/opcodes.py' },
    { path: 'nfc_reader.py', remotePath: '/flash/nfc_reader.py' },
    { path: 'mpy/card_writer.mpy', remotePath: '/flash/card_writer.mpy' },
    { path: 'mpy/splat_label.mpy', remotePath: '/flash/splat_label.mpy' },
    { path: 'mpy/code_link.mpy', remotePath: '/flash/code_link.mpy' },
    { path: 'mpy/code_sender.mpy', remotePath: '/flash/code_sender.mpy' },
    { path: 'mpy/fleet.mpy', remotePath: '/flash/fleet.mpy' },
    { path: 'mpy/tag_cmds.mpy', remotePath: '/flash/tag_cmds.mpy' },
    { path: 'mpy/builtin_games.mpy', remotePath: '/flash/builtin_games.mpy' },
    { path: 'mpy/bbox_ui.mpy', remotePath: '/flash/bbox_ui.mpy' },
    { path: 'mpy/bbox_server.mpy', remotePath: '/flash/bbox_server.mpy' },
    { path: 'main.py', remotePath: '/flash/main.py' },
];

export async function loadBoxFiles(baseUrl = './BBoxFirmware/') {
    const cacheBuster = '?t=' + Date.now();
    const files = [];
    for (const fileInfo of BOX_FILES) {
        const res = await fetch(baseUrl + fileInfo.path + cacheBuster, { cache: 'no-store' });
        if (!res.ok) {
            throw new Error("couldn't fetch " + fileInfo.path + " (" + res.status + ")");
        }
        files.push({
            path: fileInfo.remotePath,
            content: fileInfo.path.endsWith('.mpy')
                ? new Uint8Array(await res.arrayBuffer())
                : await res.text(),
            localPath: fileInfo.path,
        });
    }
    return files;
}
