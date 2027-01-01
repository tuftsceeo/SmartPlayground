/**
 * manifest.js — firmware file list for Broadcast Dial installer.
 * Same shape as BBoxFirmware/manifest.js. Every module reachable from
 * main.py must be listed, or boot is an ImportError and a fatal JSON.
 *
 * Modules go to the Dial precompiled, as mpy/<name>.mpy (built from <name>.py
 * by Bag3/Code/tools/build_mpy.py; --check catches a stale one). Installers
 * must delete /flash/<name>.py for every .mpy they install: MicroPython imports
 * the .py first, and compiling it at boot costs the radio its memory.
 */

export const DIAL_FILES = [
    { path: 'mpy/json_link.mpy', remotePath: '/flash/json_link.mpy' },
    { path: 'mpy/reset_log.mpy', remotePath: '/flash/reset_log.mpy' },
    { path: 'mpy/stats_log.mpy', remotePath: '/flash/stats_log.mpy' },
    { path: 'mpy/ws1850s.mpy', remotePath: '/flash/ws1850s.mpy' },
    { path: 'mpy/card_writer.mpy', remotePath: '/flash/card_writer.mpy' },
    { path: 'mpy/code_link.mpy', remotePath: '/flash/code_link.mpy' },
    { path: 'mpy/code_sender.mpy', remotePath: '/flash/code_sender.mpy' },
    { path: 'mpy/fleet.mpy', remotePath: '/flash/fleet.mpy' },
    { path: 'mpy/send_mode.mpy', remotePath: '/flash/send_mode.mpy' },
    { path: 'mpy/tag_cmds.mpy', remotePath: '/flash/tag_cmds.mpy' },
    { path: 'mpy/builtin_games.mpy', remotePath: '/flash/builtin_games.mpy' },
    { path: 'mpy/game_upload.mpy', remotePath: '/flash/game_upload.mpy' },
    { path: 'mpy/pn532.mpy', remotePath: '/flash/pn532.mpy' },
    { path: 'mpy/pn532_writer.mpy', remotePath: '/flash/pn532_writer.mpy' },
    { path: 'mpy/nt3h2111.mpy', remotePath: '/flash/nt3h2111.mpy' },
    { path: 'mpy/tag_emulator.mpy', remotePath: '/flash/tag_emulator.mpy' },
    { path: 'mpy/nfc_detect.mpy', remotePath: '/flash/nfc_detect.mpy' },
    { path: 'mpy/dial_board.mpy', remotePath: '/flash/dial_board.mpy' },
    { path: 'mpy/dial_input.mpy', remotePath: '/flash/dial_input.mpy' },
    { path: 'mpy/text_entry.mpy', remotePath: '/flash/text_entry.mpy' },
    { path: 'mpy/station.mpy', remotePath: '/flash/station.mpy' },
    { path: 'mpy/station_ui.mpy', remotePath: '/flash/station_ui.mpy' },
    { path: 'kb_rings.json', remotePath: '/flash/kb_rings.json' },
    { path: 'kb_letters.bin', remotePath: '/flash/kb_letters.bin' },
    { path: 'mpy/station_fonts.mpy', remotePath: '/flash/station_fonts.mpy' },
    { path: 'mpy/bdial_server.mpy', remotePath: '/flash/bdial_server.mpy' },
    { path: 'main.py', remotePath: '/flash/main.py' },
];

export async function loadDialFiles(baseUrl = './BDialFirmware/') {
    const cacheBuster = '?t=' + Date.now();
    const files = [];
    for (const fileInfo of DIAL_FILES) {
        const res = await fetch(baseUrl + fileInfo.path + cacheBuster, { cache: 'no-store' });
        if (!res.ok) {
            throw new Error("couldn't fetch " + fileInfo.path + " (" + res.status + ")");
        }
        files.push({
            path: fileInfo.remotePath,
            // .bin (the keyboard ring image) and .mpy files are bytes, not text.
            content: /\.(bin|mpy)$/.test(fileInfo.path)
                ? new Uint8Array(await res.arrayBuffer())
                : await res.text(),
            localPath: fileInfo.path,
        });
    }
    return files;
}
