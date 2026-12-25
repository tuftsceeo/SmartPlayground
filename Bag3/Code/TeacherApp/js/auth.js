import { dbg, dbgWarn, dbgError } from "./debug.js";
import { hideOverlay } from "./router.js";

const ENCRYPTED_KEY_URL = "https://raw.githubusercontent.com/tuftsceeo/SmartPlayground/refs/heads/beta_January_2026/Bag2/Utilities/encrypted_key.txt";

let encryptedKey = "";

export function xorDecrypt(encryptedB64, passphrase) {
    const raw = atob(encryptedB64);
    let result = "";
    for (let i = 0; i < raw.length; i++) {
        result += String.fromCharCode(raw.charCodeAt(i) ^ passphrase.charCodeAt(i % passphrase.length));
    }
    return result;
}

export async function loadEncryptedKey() {
    dbg("auth", `fetching encrypted key from ${ENCRYPTED_KEY_URL}`);
    try {
        const resp = await fetch(ENCRYPTED_KEY_URL);
        if (resp.ok) {
            encryptedKey = (await resp.text()).trim();
            dbg("auth", `encrypted key loaded (${encryptedKey.length} chars, base64)`);
        } else {
            dbgWarn("auth", `failed to load encrypted key: HTTP ${resp.status}`);
        }
    } catch (e) {
        dbgError("auth", `error loading encrypted key: ${e}`, e);
    }
}

export function getApiKey(passphrase) {
    if (!passphrase || !encryptedKey) return null;
    try {
        const key = xorDecrypt(encryptedKey, passphrase);
        return key.startsWith("sk-ant-") ? key : null;
    } catch {
        return null;
    }
}

export function hasEncryptedKey() {
    return !!encryptedKey;
}

// sessionStorage, not localStorage: tab-scoped and cleared when the tab closes,
// so a stray reload keeps the unlock but a new tab or browser asks again.
const UNLOCK_KEY = "cb.unlockPassphrase";

function saveUnlock(passphrase) {
    try { sessionStorage.setItem(UNLOCK_KEY, passphrase); } catch { /* storage blocked: modal next time */ }
}

function loadUnlock() {
    try { return sessionStorage.getItem(UNLOCK_KEY) || ""; } catch { return ""; }
}

/**
 * "Continue without a code": closes the pop-up and leaves no code behind.
 * What needs the code asks for it again (app.js needsCode()). Bound before
 * the key is fetched, so a slow network does not hold anyone at the door.
 */
export function initSkipCode() {
    document.getElementById("btn-modal-skip").addEventListener("click", () => {
        dbg("auth", "continuing without a code");
        document.getElementById("modal-passphrase").value = "";
        document.getElementById("modal-error").textContent = "";
        hideOverlay("modal-overlay");
    });
}

export function initAuthModal() {
    const overlay = document.getElementById("modal-overlay");
    const unlockBtn = document.getElementById("btn-modal-unlock");
    const passphraseInput = document.getElementById("modal-passphrase");
    const errorEl = document.getElementById("modal-error");

    dbg("auth", "initAuthModal() wiring unlock button + Enter key", {
        overlayFound: !!overlay,
        overlayHiddenNow: overlay?.classList.contains("hidden"),
        overlayPersistent: overlay?.dataset.persistent,
        hasEncryptedKey: !!encryptedKey,
    });

    function unlock() {
        const passphrase = passphraseInput.value.trim();
        errorEl.textContent = "";
        dbg("auth", `unlock attempt (passphrase length ${passphrase.length})`);
        if (!passphrase) {
            dbgWarn("auth", "unlock rejected: empty passphrase");
            errorEl.textContent = "Please enter the magic code.";
            return;
        }
        if (!encryptedKey) {
            dbgWarn("auth", "unlock rejected: encryptedKey not loaded yet (fetch still pending or failed)");
            errorEl.textContent = "No key configured. Contact your instructor.";
            return;
        }
        try {
            const key = xorDecrypt(encryptedKey, passphrase);
            if (!key.startsWith("sk-ant-")) {
                dbgWarn("auth", "unlock rejected: decrypted key does not look like an Anthropic key");
                errorEl.textContent = "Wrong code. Try again.";
                return;
            }
            dbg("auth", "unlock succeeded — hiding modal, dispatching app:unlocked");
            saveUnlock(passphrase);
            hideOverlay("modal-overlay");
            document.dispatchEvent(new CustomEvent("app:unlocked", { detail: { restored: false } }));
        } catch (e) {
            dbgError("auth", `unlock threw during decrypt: ${e}`, e);
            errorEl.textContent = "Invalid code. Try again.";
        }
    }

    unlockBtn.addEventListener("click", unlock);
    passphraseInput.addEventListener("keydown", e => { if (e.key === "Enter") unlock(); });

    // Reload in the same tab: reuse the saved code if it still decrypts.
    // The input keeps the code because app.js resolveApiKey() reads it there.
    const saved = loadUnlock();
    if (saved && getApiKey(saved)) {
        dbg("auth", "unlock restored from sessionStorage — skipping modal");
        passphraseInput.value = saved;
        overlay.classList.add("hidden");
        document.dispatchEvent(new CustomEvent("app:unlocked", { detail: { restored: true } }));
    }
}
