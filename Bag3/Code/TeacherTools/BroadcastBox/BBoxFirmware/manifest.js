/**
 * manifest.js — firmware file list for Broadcast Box installer.
 * Same shape as Live_Page/WebApp2/hubCode2/manifest.js
 */

export const BOX_FILES = [
    { path: 'json_link.py', remotePath: '/flash/json_link.py' },
    { path: 'reset_log.py', remotePath: '/flash/reset_log.py' },
    { path: 'stats_log.py', remotePath: '/flash/stats_log.py' },
    { path: 'buttons.py', remotePath: '/flash/buttons.py' },
    { path: 'pn532.py', remotePath: '/flash/pn532.py' },
    { path: 'ws1850s.py', remotePath: '/flash/ws1850s.py' },
    { path: 'opcodes.py', remotePath: '/flash/opcodes.py' },
    { path: 'nfc_reader.py', remotePath: '/flash/nfc_reader.py' },
    { path: 'card_writer.py', remotePath: '/flash/card_writer.py' },
    { path: 'splat_label.py', remotePath: '/flash/splat_label.py' },
    { path: 'code_link.py', remotePath: '/flash/code_link.py' },
    { path: 'code_sender.py', remotePath: '/flash/code_sender.py' },
    { path: 'fleet.py', remotePath: '/flash/fleet.py' },
    { path: 'tag_cmds.py', remotePath: '/flash/tag_cmds.py' },
    { path: 'builtin_games.py', remotePath: '/flash/builtin_games.py' },
    { path: 'bbox_ui.py', remotePath: '/flash/bbox_ui.py' },
    { path: 'bbox_server.py', remotePath: '/flash/bbox_server.py' },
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
            content: await res.text(),
            localPath: fileInfo.path,
        });
    }
    return files;
}
