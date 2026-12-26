// Only icons that differ from the shipped default go into an upload: every
// Icon Display already has the defaults (isDefaultIcon, app.js send path).
// Run: node tools/icon_upload_test.mjs
import { isDefaultIcon, saveIcon, revertIcon, getIcon, setGameIcons } from '../js/ledicons/iconLibrary.js';
import { DEFAULT_ICONS } from '../js/ledicons/defaultIcons.js';

let fail = 0;
const check = (label, got, want) => {
    const ok = got === want;
    if (!ok) fail++;
    console.log(`${ok ? 'ok  ' : 'FAIL'} ${label}${ok ? '' : ` -- got ${got}`}`);
};

const name = Object.keys(DEFAULT_ICONS)[0];
setGameIcons({});
check(`default ${name} unchanged: not sent`, isDefaultIcon(name), true);
const edited = getIcon(name);
edited[0] = (edited[0] + 1) % 256;
saveIcon(name, edited);
check(`default ${name} edited: sent`, isDefaultIcon(name), false);
saveIcon(name, DEFAULT_ICONS[name]);
check(`default ${name} edited back to the same pixels: not sent`, isDefaultIcon(name), true);
revertIcon(name);
saveIcon('my_custom_icon', DEFAULT_ICONS[name]);
check('a new name (not shipped): sent', isDefaultIcon('my_custom_icon'), false);
check('an unknown name: not a default', isDefaultIcon('no_such_icon'), false);

console.log(fail ? `${fail} FAILED` : 'icon upload OK');
process.exit(fail ? 1 : 0);
