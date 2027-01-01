/**
 * hubConnection.js — the app's one connection to a teacher hub (or, in
 * advanced mode, a wand on USB).
 *
 * It owns the device link, the link state, reconnecting and every timer that
 * goes with them. Screens never open a port: they read `hub.link`, send with
 * `hub.device.sendCmd()` and subscribe with `hub.on()`:
 *
 *   'state'   (state, prev)     the link state changed (or was set again)
 *   'change'  ()                something the badge shows changed
 *   'notice'  (text, isError)   a sentence for the teacher
 *   any other type              that device message, from whichever link is in
 *                               use now or later (status_report, mode, ...)
 *
 * What is below it: HubConnection → device link (bboxDeviceLink.js,
 * wandDeviceLink.js) → adapter. The adapter is the transport. SerialAdapter
 * (USB) is the only one there is; the device link takes another through
 * `createDeviceLink({ adapter })`. One for Bluetooth has to offer what
 * SerialAdapter does: connect, reopenLastPort, disconnect, isConnected, write,
 * onData and onClose.
 *
 * States: idle, opening, waiting (port open, nothing heard), live, sending,
 * rebooting, no-answer, stuck (at the REPL), wrong, lost.
 */
import { createDeviceLink, deviceShortName, deviceProductName } from './device/bboxDeviceLink.js';
import { createWandDeviceLink } from './device/wandDeviceLink.js';
import { isPortBusyError, askOtherTabs, answerPortQuestions, portBusyMessage } from './device/portBusy.js';
import { dbg, dbgWarn, dbgError } from './debug.js';

const BLOCKED_TEXT = "The browser blocked the device list. Allow USB or serial devices for this page, then try again. On a school computer, IT may have to allow it.";

const LIMITS = {
    silence: 15000,
    silenceInGame: 45000,
    reboot: 20000,
    watchdogTick: 2000,
    panelPing: 5000,
    /* Reconnecting by itself is a convenience for the ordinary restart after
       a send, not a promise to keep trying: `reboot` ends the wait, this ends
       the attempts. */
    reconnectAttempts: 2,
    /* A port that refuses its first open after a replug gets one more try. */
    reopenRetry: 1000,
    /* Port open to first message. A Box boot is GRACE_S (~1 s) + NFC init and
       it heartbeats every 5 s, so this allows a slow boot plus two. */
    waiting: 12000,
    /* A wand boots in >20 s (HARDWARE_PROTOCOL.md). */
    waitingWand: 25000,
    identifyNudge: 2500,
};

const OWN_EVENTS = new Set(['state', 'change', 'notice']);

export class HubConnection {
    constructor({ limits } = {}) {
        this.limits = { ...LIMITS, ...limits };
        this.device = createDeviceLink();
        this.link = {
            state: 'idle',
            boxMode: null,
            deviceInfo: null,
            lastMsgAt: 0,
            waitingSince: 0,
            detail: null,
        };
        this.uploading = false;       // a send is writing files right now
        this._subs = [];              // {type, cb}
        this._watchdogTimer = null;
        this._rebootTimer = null;
        this._identifyNudgeTimer = null;
        this._reconnecting = false;
        this._reconnectAttempts = 0;
        this._chosenIdle = false;     // the teacher chose idle (Disconnect, Cancel, `released`): plugging in does nothing; no adopting a late message
        this._lastPortGone = false;   // our last port was unplugged; its 'connect' resets the attempt cap
        this._closingPort = null;     // in-flight device.disconnect() started by _closePort()
        this._restartExpected = false; // the send told the hub to restart: its USB drop is not a fault
        this._silenceLimitMs = this.limits.silence;
    }

    /** Begin listening. Once, when the page is ready for events. */
    start() {
        if (this._listening) return;
        this._listen();
        this._wireSerialEvents();
        this._watchdogTimer = setInterval(() => this._watchdogTick(), this.limits.watchdogTick);
        this._emit('change');
    }

    /** Subscribe. Device messages keep arriving after the link is replaced. */
    on(type, cb) {
        const sub = { type, cb };
        this._subs.push(sub);
        if (this._listening) this._attach(sub);
        return () => { this._subs = this._subs.filter((s) => s !== sub); };
    }

    /** A device-message subscription on the link in use; silent once unsubscribed. */
    _attach(sub) {
        if (OWN_EVENTS.has(sub.type)) return;
        this.device.on(sub.type, (obj) => { if (this._subs.includes(sub)) sub.cb(obj); });
    }

    _emit(type, ...args) {
        for (const sub of [...this._subs]) if (sub.type === type) sub.cb(...args);
    }

    _notice(text, isError = false) { this._emit('notice', text, isError); }

    // -- Names -------------------------------------------------------------

    /** Short UI name for the linked device ("teacher hub" or "Wand").
     *  `device.kind` is known the instant a wand link is picked, before the
     *  wand's own `identity` has arrived. */
    deviceShort() {
        if (this.device.kind === 'wand') return 'Wand';
        return deviceShortName(this.link.deviceInfo);
    }

    /** The same on the teacher hub's own pages, which are named before it has said what it is. */
    hubShort() {
        return this.link.deviceInfo || this.device.kind === 'wand' ? this.deviceShort() : 'teacher hub';
    }

    /** Product UI name ("Teacher hub" or "Wand"). */
    deviceProduct() {
        if (this.device.kind === 'wand') return 'Wand';
        if (!this.link.deviceInfo) return 'Teacher hub';
        return deviceProductName(this.link.deviceInfo);
    }

    // -- Open and close ----------------------------------------------------

    /**
     * Open a port the teacher picks. Needs a click (Chrome's rule).
     * @param {'box'|'wand'} kind
     * @returns {Promise<string|null>} null, or why it failed, for the teacher
     */
    async connect(kind) {
        dbg('device', `connect(${kind}) — requesting serial port`);
        if (this.device.kind !== kind) {
            // Close the old link first, or the page keeps its port open.
            try { await this.device.disconnect(); } catch (e) { dbgWarn('device', `old link disconnect: ${e.message}`); }
            this.device = kind === 'wand' ? createWandDeviceLink() : createDeviceLink();
            this._listen();
        }
        this.setLinkState('opening');
        const asked = Date.now();
        try {
            await this.device.connect();
            this._awaitHub();
            return null;
        } catch (e) {
            dbgError('device', `device.connect() rejected: ${e.message}`, e);
            const picked = kind === 'wand' ? 'wand' : 'teacher hub'; // it has not said what it is yet
            // No person closes the browser's list this fast: it never opened.
            const blocked = e.name === 'SecurityError' || (e.name === 'NotFoundError' && Date.now() - asked < 150);
            const text = blocked ? BLOCKED_TEXT
                : await this.portBusyText() || `Couldn't find a ${picked} — check the cable.`;
            this.setLinkState('idle');
            return text;
        }
    }

    /** The port is open: wait for the hub's first message, unless it came while opening. */
    _awaitHub() {
        if (this.link.state === 'live') return false;
        this.setLinkState('waiting');
        return true;
    }

    /** The teacher's own Disconnect or Cancel: nothing reconnects by itself after it. */
    async leave() {
        this._clearRebootTimer();
        await this.device.disconnect();
        this.setLinkState('idle');
        this._chosenIdle = true;
    }

    /** If the last open() failed because the port is busy, the message to
     *  show (asks the other tabs first, ~300 ms); otherwise null. */
    async portBusyText() {
        const failed = this.device.adapter?.lastOpenError;
        if (!failed || !isPortBusyError(failed)) return null;
        const heldByTab = await askOtherTabs(failed.port);
        dbg('device', `port busy (${failed.message}) — another tab ${heldByTab ? 'answered' : 'did not answer'}`);
        return portBusyMessage(heldByTab, this.device.kind === 'wand' ? 'wand' : 'teacher hub');
    }

    /**
     * After a reload: reopen the last hub's port once, without a prompt, from
     * the ports Chrome already granted. Same path as a manual connect from
     * 'waiting' on. On nothing to reopen or any failure, stay idle with the
     * normal Connect button and no error -- except a busy port, which gets a
     * notice saying so.
     */
    async restoreLinkAfterReload() {
        if (this.device.kind === 'wand' || this.link.state !== 'idle') return;
        if (!this.device.adapter?.loadSavedPortInfo?.()) return;
        try {
            if (await this.device.reconnect()) {
                if (this._awaitHub()) this._notice(`Reconnected — waking up the ${this.hubShort()}…`);
                return;
            }
        } catch (e) {
            dbgWarn('device', `restoreLinkAfterReload() failed: ${e.message}`);
        }
        const busy = await this.portBusyText();
        if (busy) this._notice(busy, true);
    }

    /** Restart the hub's program. */
    async restart() {
        this._rebooting();
        try {
            const state = await this.device.restartFirmware();
            if (state === 'running') {
                this.setLinkState('live');
                const name = this.hubShort();
                this._notice(`${name[0].toUpperCase()}${name.slice(1)} is back.`);
            } else {
                this._notice(`Still waiting for the ${this.hubShort()}…`, true);
            }
        } catch (e) {
            dbgError('device', `restartFirmware failed: ${e.message}`, e);
            this._notice(`Could not restart the ${this.hubShort()} — try unplugging.`, true);
            this.setLinkState('stuck');
        }
    }

    // -- Sending a game ----------------------------------------------------

    /** False if the hub still has not said what it is after being asked:
     *  sending could then stop some other board. */
    async knowsDevice() {
        if (this.device.kind === 'wand' || this.link.deviceInfo) return true;
        await this.device.nudgeIdentify();
        return !!this.link.deviceInfo;
    }

    beginSend() {
        this._restartExpected = false;
        this.uploading = true;
        this.setLinkState('sending');
    }

    /** @param {{ok: boolean, live?: boolean, restarted?: boolean}} result  uploadPayload()'s */
    endSend(result) {
        this.uploading = false;
        // The hub's own restart can already have moved the link on.
        if (this.link.state !== 'sending') return;
        if (!this.device.isConnected()) {
            this._dropped(this.deviceProduct());
        } else if (result.ok ? !(result.live || result.restarted || this.device.kind === 'wand') : this._restartExpected) {
            this._rebooting();
        } else {
            this.setLinkState('live');
        }
    }

    // -- Device messages ---------------------------------------------------

    /** Attach to the link in use: this object first, then the subscribers. */
    _listen() {
        const link = this.device;
        // A message that arrives in the middle of a send does not end the send.
        const sent = () => this.link.state === 'sending' && !this.uploading;
        const promotes = (s) => s === 'waiting' || s === 'rebooting' || s === 'no-answer';
        const onTyped = (obj, label) => {
            dbg('device', `event: ${label}`, obj);
            this._noteMessage(obj);
            const s = this.link.state;
            if (s === 'wrong') return;
            // 'no-answer' is included deliberately: giving up must not be a
            // one-way door. If the Box is restarted, finally finishes booting,
            // or comes back from a blocking serve, its first message promotes
            // us straight back to live with no user action.
            if (promotes(s) || s === 'opening' || sent()) {
                this.setLinkState('live');
            } else if (s === 'stuck' && obj?.type && obj.type !== 'repl') {
                this.setLinkState('live');
            } else if ((s === 'idle' || s === 'lost') && this._canAdopt()) {
                dbgWarn('device', `adopted an open port (${label} in ${s}) → live`);
                this.setLinkState('live');
            } else {
                this._emit('change');
            }
        };
        link.on('identity', (obj) => onTyped(obj, 'identity'));
        link.on('heartbeat', (obj) => onTyped(obj, 'heartbeat'));
        link.on('mode', (obj) => {
            this._noteMessage(obj);
            this.link.boxMode = obj.mode || null;
            this.link.detail = { ...(this.link.detail || {}), active: obj.active || null, games: obj.games };
            if (promotes(this.link.state) || sent()) this.setLinkState('live');
            else this._emit('change');
        });
        link.on('pull', (obj) => this._noteMessage(obj));
        // Wand only: a running game blocks the wand's idle loop -- raise the
        // silence limit while it runs.
        link.on('game_start', (obj) => {
            this._noteMessage(obj);
            this._silenceLimitMs = this.limits.silenceInGame;
            if (promotes(this.link.state)) this.setLinkState('live');
            else this._emit('change');
        });
        link.on('game_end', (obj) => {
            this._noteMessage(obj);
            this._silenceLimitMs = this.limits.silence;
            this._emit('change');
        });
        link.on('wrong_device', (obj) => {
            dbgWarn('device', 'event: wrong_device', obj);
            const label = this.device.kind === 'wand' ? 'a wand' : 'a teacher hub';
            this._notice(`That device isn't ${label} — check what's plugged in.`, true);
            this.setLinkState('wrong');
        });
        link.on('bye', (obj) => {
            dbg('device', 'event: bye', obj);
            this._rebooting();
        });
        // The end of a send, good or bad: the hub is about to restart.
        link.on('restarting', () => { this._restartExpected = true; });
        link.on('released', async () => {
            dbg('device', 'event: released');
            await this.leave();
            this._notice('Disconnected.');
        });
        link.on('booting', (obj) => {
            dbg('device', 'event: booting', obj);
            // Also from 'no-answer': a `# booting` line is proof the Box is
            // alive after all, so stop saying it isn't answering and wait out
            // the boot instead.
            const s = this.link.state;
            if (promotes(s) || s === 'live' || s === 'sending') this._rebooting();
        });
        link.on('repl', (info) => {
            dbgWarn('device', 'event: repl (firmware not running)', info);
            if (this.link.state === 'sending' || this.link.state === 'rebooting') return;
            this.setLinkState('stuck');
        });
        link.on('close', async (info) => {
            dbgWarn('device', 'adapter close', info);
            const name = this.deviceProduct();   // forgotten once the link is lost
            try {
                await link.disconnect();
            } catch (_) { /* already gone */ }
            if (link === this.device) this._dropped(name);
        });
        for (const sub of this._subs) this._attach(sub);
        this._listening = true;
    }

    _noteMessage(obj) {
        this.link.lastMsgAt = Date.now();
        if (obj?.type === 'identity') {
            this.link.deviceInfo = obj;
            this._clearIdentifyNudge();
        }
        this._clearRebootTimer();
        if (obj?.type && obj.type !== 'game_start') this._silenceLimitMs = this.limits.silence;
    }

    /** A message in idle or lost may promote to live only while the port is
     *  open and read, and not while it is being closed (the last chunk of a
     *  Disconnect, or setLinkState's close) or after the teacher chose idle. */
    _canAdopt() {
        return !this._closingPort && !this._chosenIdle && this.device.isConnected()
            && !!this.device.adapter?.readLoopActive;
    }

    // -- The browser's USB events ------------------------------------------

    _wireSerialEvents() {
        if (!globalThis.navigator?.serial) return;
        navigator.serial.addEventListener('disconnect', (e) => {
            dbgWarn('device', 'navigator.serial disconnect event fired');
            if (this._isLastPort(e.target)) this._lastPortGone = true;
            // Only our own port: another device's unplug (a wand on
            // another port) must not drop the hub.
            if (!e.target || e.target !== this.device.adapter?.port) return;
            this._dropped(this.deviceProduct());
        });
        // The device's own reboot (after a send, or a manual restart)
        // re-enumerates its native USB, which the browser reports here
        // the moment the port is available again -- well before any
        // fixed timeout would give up. Box and Dial both reopen the same way.
        navigator.serial.addEventListener('connect', (e) => {
            dbg('device', 'navigator.serial connect event fired');
            // Our port coming back after it dropped earns a fresh attempt
            // budget; other devices' plug-ins may have used it up.
            if (this._lastPortGone && this._isLastPort(e.target)) {
                this._lastPortGone = false;
                this._reconnectAttempts = 0;
            }
            this.tryAutoReconnect();
        });
        // A hidden tab never reopens the port (see tryAutoReconnect());
        // it tries once it is shown again.
        document.addEventListener('visibilitychange', () => {
            if (document.hidden) return;
            if (this.link.state === 'rebooting') this._armRebootTimer();   // the full wait starts now
            this.tryAutoReconnect();
        });
        // Tell another tab whose open() failed that this tab holds the port.
        answerPortQuestions(() => {
            const s = this.link.state;
            const adapter = this.device.adapter;
            if (s === 'idle' || s === 'lost' || !adapter?.port) return null;
            return adapter._lastPortInfo || {};
        });
    }

    /** True if `port` has the USB ids of the last port this link opened. */
    _isLastPort(port) {
        const last = this.device.adapter?._lastPortInfo;
        let info = null;
        try { info = port?.getInfo?.(); } catch { /* gone */ }
        return !!(last && info && info.usbVendorId === last.usbVendorId
            && info.usbProductId === last.usbProductId);
    }

    /** The port went away. During a restart we asked for, that is no fault. */
    _dropped(name) {
        const s = this.link.state;
        if (s === 'idle' || s === 'lost') return;
        if (this._restartExpected || s === 'rebooting') {
            dbg('device', 'port closed by the restart — waiting for it to come back');
            if (this.device.isConnected()) this._closePort();
            this._rebooting();
            return;
        }
        this.setLinkState('lost');
        this._notice(`${name} disconnected — check the cable.`, true);
    }

    /**
     * Reopen a previously granted port without prompting, when the browser
     * reports the device's port is available again. Only while we are hoping
     * for the device back (rebooting, lost, or idle after an error) -- never
     * after the teacher's own Disconnect or Cancel, never more than one
     * attempt at a time, and never more than `limits.reconnectAttempts` per
     * drop. The teacher can always cancel with the header button.
     */
    async tryAutoReconnect() {
        const s = this.link.state;
        if (s !== 'rebooting' && s !== 'lost' && !(s === 'idle' && !this._chosenIdle)) return;
        // A hidden tab must not take the port from the tab the teacher is
        // using; the visibilitychange listener retries when it is shown.
        if (document.hidden) {
            dbg('device', 'tryAutoReconnect(): tab is hidden — not reopening');
            return;
        }
        if (this._reconnecting) return;
        const max = this.limits.reconnectAttempts;
        if (this._reconnectAttempts >= max) {
            dbg('device', `tryAutoReconnect(): already made ${this._reconnectAttempts} attempt(s) — not retrying again`);
            return;
        }
        this._reconnecting = true;
        this._reconnectAttempts += 1;
        dbg('device', `tryAutoReconnect() attempt ${this._reconnectAttempts}/${max} — link state is ${s}`);
        try {
            await this._closingPort;
            if (await this.device.reconnect()) {
                this._clearRebootTimer();
                this._reconnectAttempts = 0;
                if (this._awaitHub()) this._notice(`Reconnected — waking up the ${this.hubShort()}…`);
            } else if (this.device.adapter?.lastOpenError) {
                dbg('device', 'tryAutoReconnect(): the port refused to open — trying again shortly');
                setTimeout(() => this.tryAutoReconnect(), this.limits.reopenRetry);
            } else {
                dbg('device', 'tryAutoReconnect(): no matching granted port to reopen yet');
            }
        } catch (e) {
            dbgWarn('device', `tryAutoReconnect() failed: ${e.message}`);
        } finally {
            this._reconnecting = false;
        }
    }

    // -- Link state --------------------------------------------------------

    setLinkState(state) {
        const prev = this.link.state;
        dbg('device', `link state ${prev} → ${state}`);
        this.link.state = state;
        const down = state === 'idle' || state === 'lost';
        if (state === 'waiting' && prev !== 'waiting') this.link.waitingSince = Date.now();
        if (state === 'opening' || state === 'waiting' || state === 'live') this._chosenIdle = false;
        if (down) {
            // No hidden open port: the UI must not say idle or lost while
            // this page still holds the port (a later Connect into it fails).
            if (this.device.isConnected()) {
                dbgWarn('device', `${state} with the port still open — closing it`);
                this._closePort();
            }
            this.link.boxMode = null;
            this.link.deviceInfo = null;
            this.link.detail = null;
            this.link.lastMsgAt = 0;
            this.link.waitingSince = 0;
            this._silenceLimitMs = this.limits.silence;
            this._restartExpected = false;
            this._clearRebootTimer();
        }
        // A fresh cycle (explicit disconnect, or the teacher cancelling out of
        // a wait) earns a full new attempt budget next time. 'lost' does NOT
        // reset it: it is usually mid-drop, on the way back.
        if (state === 'idle') this._reconnectAttempts = 0;
        if (state === 'live') {
            this._clearRebootTimer();
            this._reconnectAttempts = 0;
            this._restartExpected = false;
        }
        // Ask the hub what it is until it has said so.
        if (state === 'waiting' || (state === 'live' && !this.link.deviceInfo)) this._armIdentifyNudge();
        else this._clearIdentifyNudge();
        this._emit('state', state, prev);
        this._emit('change');
    }

    _closePort() {
        this._closingPort ??= this.device.disconnect()
            .catch((e) => dbgWarn('device', `closing the port failed: ${e.message}`))
            .finally(() => { this._closingPort = null; });
    }

    _watchdogTick() {
        const s = this.link.state;
        // `waiting` is checked against when we started waiting, NOT against
        // lastMsgAt — before first contact lastMsgAt is 0, so keying off it
        // here is what let this state hang indefinitely.
        if (s === 'waiting') {
            const waited = Date.now() - (this.link.waitingSince || Date.now());
            if (waited > (this.device.kind === 'wand' ? this.limits.waitingWand : this.limits.waiting)) {
                dbgWarn('device', `no reply ${waited}ms after port open → no-answer`);
                this._noAnswer();
            }
            return;
        }
        if (s !== 'live' && s !== 'stuck') return;
        // A CrowPanel cannot see the port close, so it drops the link after 15 s
        // without a command; ping it while live.
        if (s === 'live' && this.link.deviceInfo?.device === 'crowpanel'
            && Date.now() - (this._lastPingAt || 0) >= this.limits.panelPing) {
            this._lastPingAt = Date.now();
            this.device.sendCmd({ cmd: 'ping' }, { timeoutMs: 2000 }).catch(() => {});
        }
        if (!this.link.lastMsgAt) return;
        const age = Date.now() - this.link.lastMsgAt;
        if (age > this._silenceLimitMs) {
            dbgWarn('device', `watchdog silence ${age}ms > ${this._silenceLimitMs}`);
            const name = this.hubShort();
            this.setLinkState('lost');
            this._notice(`Lost the ${name} — check the cable.`, true);
        }
    }

    /** Deliberately does not say the hub is broken: connecting during a serve
     *  can block its main loop for ~30 s, which looks identical from here. Any
     *  message promotes this state straight back to live. */
    _noAnswer() {
        this.setLinkState('no-answer');
        this._notice(`The ${this.hubShort()} isn't answering. If it stays quiet, try Restart the ${this.hubShort()}.`, true);
    }

    /** Harmless to repeat: the hub just replies. No-op for a wand: it has no
     *  command listener at all, and volunteers its identity at boot. */
    _armIdentifyNudge() {
        if (this._identifyNudgeTimer || this.device.kind === 'wand') return;
        this._identifyNudgeTimer = setInterval(() => {
            const s = this.link.state;
            if (s !== 'waiting' && !(s === 'live' && !this.link.deviceInfo)) {
                this._clearIdentifyNudge();
                return;
            }
            this.device.nudgeIdentify().catch(() => {});
        }, this.limits.identifyNudge);
    }

    _clearIdentifyNudge() {
        clearInterval(this._identifyNudgeTimer);
        this._identifyNudgeTimer = null;
    }

    /** The hub is restarting: wait quietly, but not for ever. */
    _rebooting() {
        this.setLinkState('rebooting');
        this._armRebootTimer();
    }

    _armRebootTimer() {
        this._clearRebootTimer();
        this._rebootTimer = setTimeout(() => {
            if (this.link.state !== 'rebooting') return;
            // Port still open: the device never re-enumerated, so it may
            // still answer -- no-answer, which any message promotes to live.
            if (this.device.isConnected()) {
                dbgWarn('device', 'reboot timer expired with the port still open → no-answer');
                this._noAnswer();
                return;
            }
            // A hidden tab has not tried to reopen the port, so it cannot say the hub is gone.
            if (document.hidden) return this._armRebootTimer();
            dbgWarn('device', 'reboot timer expired → lost');
            const name = this.hubShort();
            this.setLinkState('lost');
            this._notice(`The ${name} did not come back — check the cable.`, true);
        }, this.limits.reboot);
    }

    _clearRebootTimer() {
        clearTimeout(this._rebootTimer);
        this._rebootTimer = null;
    }
}
