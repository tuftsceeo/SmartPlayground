/**
 * Per-role editor state.
 *
 * A multi-device game is several files -- one per device type -- and each
 * needs its own text and its own version history. There is still ONE
 * CodeMirror view on one #code-editor mount: switching role parks the
 * current document in that role's slot and loads the new one, which is
 * cheaper than N mounted editors and keeps the existing markup.
 */
import { ROLES } from './chat.js';
import { dbgWarn } from './debug.js';

/* The editor comes from another site. It loads after the page, so a school
 * network that blocks esm.sh still gets the app, with a plain text box here. */
const CODEMIRROR = ['codemirror@6.0.1', '@codemirror/lang-python@6.1.6', '@codemirror/language@6', '@lezer/highlight@1'];

/** What is on screen: {get(): string, set(text)}. A text box, then CodeMirror. */
let view = null;
let activeRole = ROLES[0];

/** @returns {{doc: string, versions: {code: string, label: string}[], index: number}} */
function emptyRole() {
    return { doc: '', versions: [], index: -1 };
}

const roleState = {};
for (const r of ROLES) roleState[r] = emptyRole();

/** The slot for a role, or the active one when role is omitted. */
function slot(role) {
    return roleState[role || activeRole] || roleState[activeRole];
}

/** Loads CodeMirror. @returns {Promise<(doc: string) => view>} */
async function loadCodeMirror(parent) {
    const [{ EditorView, basicSetup }, { python }, { HighlightStyle, syntaxHighlighting }, { tags }] =
        await Promise.all(CODEMIRROR.map((name) => import(`https://esm.sh/${name}`)));

    /* The colors of the chat code blocks (app.css --code-*). */
    const lightHighlightStyle = HighlightStyle.define([
        { tag: tags.keyword, color: 'var(--code-keyword)' },
        { tag: tags.operator, color: 'var(--code-keyword)' },
        { tag: [tags.string, tags.special(tags.string)], color: 'var(--code-string)' },
        { tag: tags.comment, color: 'var(--code-comment)', fontStyle: 'italic' },
        { tag: tags.number, color: 'var(--code-number)' },
        { tag: [tags.function(tags.variableName), tags.function(tags.propertyName)], color: 'var(--code-function)' },
        { tag: [tags.bool, tags.null, tags.atom, tags.self, tags.className], color: 'var(--code-literal)' },
        { tag: tags.propertyName, color: 'var(--code-number)' },
        { tag: tags.definition(tags.variableName), color: 'var(--code-literal)' },
    ]);

    const lightEditorTheme = EditorView.theme({
        '&': {
            height: '100%',
            maxHeight: '100%',
            backgroundColor: 'var(--code-bg)',
            color: 'var(--code-text)',
        },
        '.cm-scroller': { overflow: 'auto' },
        '.cm-content': { caretColor: 'var(--code-text)' },
        '.cm-gutters': { backgroundColor: 'var(--code-bg)', color: 'var(--ink-soft)', border: 'none' },
        // See-through: CodeMirror draws the selection under the line.
        '.cm-activeLine': { backgroundColor: 'color-mix(in srgb, var(--sky) 12%, transparent)' },
        '.cm-activeLineGutter': { backgroundColor: 'color-mix(in srgb, var(--sky) 12%, transparent)' },
        '.cm-selectionBackground, ::selection': { backgroundColor: 'color-mix(in srgb, var(--sky) 35%, transparent) !important' },
    }, { dark: false });

    return (doc) => {
        const cm = new EditorView({
            doc,
            extensions: [basicSetup, python(), syntaxHighlighting(lightHighlightStyle), lightEditorTheme],
            parent,
        });
        return {
            get: () => cm.state.doc.toString(),
            set: (text) => cm.dispatch({ changes: { from: 0, to: cm.state.doc.length, insert: text } }),
        };
    };
}

export function initEditor() {
    const parent = document.getElementById('code-editor');
    const box = document.createElement('textarea');
    box.className = 'code-plain';
    box.spellcheck = false;
    box.setAttribute('aria-label', 'Code');
    box.value = '# AI-generated code will appear here\n';
    parent.append(box);
    view = { get: () => box.value, set: (text) => { box.value = text; } };

    loadCodeMirror(parent).then((make) => {
        const swap = () => {
            const text = box.value;
            box.remove();
            view = make(text);
        };
        // Not under someone's typing.
        if (document.activeElement === box) box.addEventListener('blur', swap, { once: true });
        else swap();
    }).catch((e) => dbgWarn('app', `the code editor did not load (${e.message}) — using a plain text box`));
}

/** The code for a role: live from the view when it is the active one. */
export function getCode(role) {
    if (!role || role === activeRole) {
        return view ? view.get() : slot().doc;
    }
    return slot(role).doc;
}

export function setCode(code, role) {
    const target = role || activeRole;
    roleState[target].doc = code;
    if (target === activeRole) view?.set(code);
}

export function getActiveRole() { return activeRole; }

/** Roles that currently hold code -- what the device tab rail shows. */
export function rolesWithCode() {
    return ROLES.filter(r => getCode(r).trim().length > 0);
}

/**
 * Park the current document in its own slot and show another role's.
 * A no-op for an unknown role, so a stale tab cannot blank the editor.
 */
export function setActiveRole(role) {
    if (!roleState[role] || role === activeRole) return activeRole;
    roleState[activeRole].doc = getCode();
    activeRole = role;
    view?.set(slot().doc);
    updateVersionUI();
    return activeRole;
}

/** Drop every role's code and history -- starting a different game. */
export function clearAllRoles() {
    for (const r of ROLES) roleState[r] = emptyRole();
    activeRole = ROLES[0];
    setCode('');
    updateVersionUI();
}

export function saveVersion(code, label = "AI generated", role) {
    const st = slot(role);
    st.versions.push({ code, label });
    st.index = st.versions.length - 1;
    st.doc = code;
    updateVersionUI();
}

const plain = (code) => code.replace(/\r\n?/g, '\n').trim();

/** Roles whose text was changed by hand since their version was loaded. */
export function editedRoles() {
    return ROLES.filter((r) => {
        const v = slot(r).versions[slot(r).index];
        return !!v && plain(v.code) !== plain(getCode(r));
    });
}

/** Make each hand edit a version, next to the one it changed, so replacing the text cannot lose it. */
export function keepEdits() {
    for (const r of editedRoles()) {
        const st = slot(r);
        const was = st.versions[st.index];
        st.versions.splice(++st.index, 0, { code: getCode(r), label: 'Your edit', from: was.from ?? was.code });
    }
    updateVersionUI();
}

/** The code the role's current version is a hand edit of, or ''. */
export function editedFrom(role) {
    return slot(role).versions[slot(role).index]?.from || '';
}

export function getVersionCount(role) { return slot(role).versions.length; }
export function getVersionIndex(role) { return slot(role).index; }

export function updateVersionUI() {
    const labelEl = document.getElementById("version-label");
    const prevBtn = document.getElementById("btn-prev");
    const nextBtn = document.getElementById("btn-next");
    if (!labelEl || !prevBtn || !nextBtn) return;
    const st = slot();
    const total = st.versions.length;
    if (total === 0) {
        labelEl.textContent = "v0/0";
        prevBtn.disabled = true;
        nextBtn.disabled = true;
    } else {
        labelEl.textContent = `v${st.index + 1}/${total}`;
        prevBtn.disabled = st.index <= 0;
        nextBtn.disabled = st.index >= total - 1;
    }
}

export function onPrevVersion(addMsg) {
    keepEdits();
    const st = slot();
    if (st.index > 0) {
        st.index--;
        const v = st.versions[st.index];
        setCode(v.code);
        updateVersionUI();
        addMsg(`Loaded v${st.index + 1}: ${v.label}`, "system");
    }
}

export function onNextVersion(addMsg) {
    keepEdits();
    const st = slot();
    if (st.index < st.versions.length - 1) {
        st.index++;
        const v = st.versions[st.index];
        setCode(v.code);
        updateVersionUI();
        addMsg(`Loaded v${st.index + 1}: ${v.label}`, "system");
    }
}

/**
 * Download the active role's code.
 * @param {(msg: string, kind: string) => void} addMsg
 * @param {string} [baseName]  defaults to the game's slug where the caller
 *                             knows it, else the role name
 */
export function onDownload(addMsg, baseName) {
    const code = getCode().trim();
    if (!code) { addMsg("Nothing to download.", "system"); return; }
    const st = slot();
    const base = baseName || activeRole;
    const blob = new Blob([code], { type: "text/plain" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = st.index >= 0 ? `${base}_v${st.index + 1}.py` : `${base}.py`;
    a.click();
    URL.revokeObjectURL(url);
    addMsg(`Downloaded as ${a.download}`, "system");
}

export function onClearCode() {
    setCode("# Code will appear here\n");
}

/** Full reset for "New game": unlike onClearCode(), also drops the version
 * history -- onClearCode() only ever touched the editor text, which is why
 * "Start from scratch" used to leave the old version stack (and therefore
 * getVersionCount() > 0, so the unsaved-work check still saw "work") behind.
 *
 * Clears EVERY role, not just the one on screen: a display file left behind
 * would otherwise be sent with the next game. */
export function resetEditor() {
    clearAllRoles();
    setCode("# AI-generated code will appear here\n");
    updateVersionUI();
}
