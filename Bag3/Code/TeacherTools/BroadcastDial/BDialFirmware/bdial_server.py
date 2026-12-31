"""
bdial_server.py — JSON serial dispatcher + NFC card flow + TCP server poll.

Sibling of bbox_server.py for the M5 Dial 2. Same mode machine, wire
contract, card-safety rules and serial protocol; only the board, input
model and screen layer differ. Keep behavioural changes in sync with the
Box peer, or call out the divergence.

One user-facing state: the tag menus. The invariant this file holds:

    at most one of {radio, NFC RF field} is energized at any instant.

    WRITE  A game on flash.  IDLE  None.  In both, ESP-NOW serves
           whenever the reader field is off.

There is deliberately no RECEIVING mode: the app pushes code over the raw
REPL, which interrupts this program and soft-resets the board
(ChatBroadcast's boxFirmwareInstaller.pushPayload), so an upload is not a
state this firmware is ever in. It comes back from that reset, finds a game
on flash, and starts in WRITE.

See serial_protocol_notes.md for connection/identify/recovery rules.
"""

import gc
import time
import machine
import os

import reset_log
from json_link import JsonLink
from code_link import CodeLink, HOST_ID, GAMES_DIR, ACTIVE_PATH, prewarm
from dial_board import make_reader, SCREEN_W, SCREEN_H

VERSION = "0.1.0"
HEARTBEAT_MS = 5000
# Seconds of countdown before the firmware takes the board, so a Ctrl-C
# can land and leave you at the REPL. ZERO by default: Ctrl-C is never
# disabled here (json_link.py leaves micropython.kbd_intr() at its
# default), so it lands whenever the board is running Python -- the
# countdown buys nothing. Set it on a test rig whose REPL is hard to
# catch; that is the only thing it is for.
GRACE_S = 0

SHARE_RETRY_MS = 2000        # wait after a failed CodeLink.radio_on()

INDEX_PATH = GAMES_DIR + '/index.json'


# PEER: BBoxFirmware/bbox_server.py, BDialFirmware/bdial_server.py.
# Every non-wand ROLE_FILES suffix (in code_sender.py) goes here too,
# so _boot_scan_games() never enrols another device's staged file.
STAGING_SUFFIXES = ('_icon.py', '_splat.py')

# Writable no matter which games are loaded. "stop" exits any running game;
# "battery" asks the wand to report its charge; "claim" is written as
# claim@<HOST_ID> (_card_text) and assigns a device to this controller. These are plain NDEF card
# text, like every other entry -- card_writer.py does not use opcodes.
UTILITY_TAGS = ("stop", "battery", "claim")
UTILITY_GROUP = "Utility Tags"


MODE_IDLE = "IDLE"
MODE_WRITE = "WRITE"

# The screens are station.py (the NFC Station's mode machine) painted by
# station_ui.py. Both, and dial_input, are imported in run() after the
# radio is up (docs_and_design/2026-09-23-ap-memory-order.md).

# Chatty tracing (intents, state transitions, antenna toggles).
# Off by default. Failures, card events and write outcomes are NOT gated by
# this -- they always print.
VERBOSE = False


def _log(msg):
    if reset_log.LOG_ENABLED:
        print("# [dial] %s" % msg)


def _dbg(msg):
    if VERBOSE:
        print("# [dial] %s" % msg)


def _card_text(label):
    """Card bytes for a tag. getcode tags carry this host's id, so a
    scanning wand or icon display can pin to this host; other tags are
    written as they are. Text already carrying an id is left alone."""
    if label == 'claim':        # claim@<HOST_ID>: devices that read it join this controller
        return label + '@' + HOST_ID
    if (label == 'getcode' or label.startswith('getcode:')) and '@' not in label:
        return label + '@' + HOST_ID
    return label


def _boot_grace(ui):
    # The booting screen is painted either way -- it is what the teacher sees
    # while the rest of boot runs, not part of the countdown.
    ui.show_result("busy", "Starting")
    if GRACE_S <= 0:
        return
    print("# booting -- Ctrl-C within %ds to stay at the REPL" % GRACE_S)
    for remaining in range(GRACE_S, 0, -1):
        print("# %d..." % remaining)
        time.sleep_ms(1000)


class BdialServer:
    def __init__(self, debug=False):
        self._input = None      # DialInput, built in run()
        self.ui = None          # StationUI, built in run()
        self.st = None          # station.Station, built in run()
        self._rescan_pending = False
        self._rescan_asked = False      # games.rescan came in: run() calls _rescan()
        self._rescan_id = None
        self._rescan_want = False
        self.link = JsonLink(self.dispatch, debug=debug)
        self.code = CodeLink()
        self.nfc = None
        self.tag = None         # NT3H2111 Tag 2 Click on Port A, or None
        self.nfc_kind = None    # nfc_detect: pn532 / ws1850s / click / internal
        self.emu = None         # TagEmulator, built in run() when tag is set
        self.running = True
        self.linked = True

        self._mode = MODE_IDLE
        self._nfc_ok = False  # real _init_nfc() result -- reported in identity
        # (name, [(label, tag), ...], all_ok) per game, then Utility.
        self._groups = [(UTILITY_GROUP, [(t, t) for t in UTILITY_TAGS], False)]
        # entry label -> cumulative successful writes, seeded from
        # stats_log at boot by _load_stats() and incremented in memory.
        self._written = {}
        # slug -> wands that pulled it since boot. Kept across games.rescan;
        # a game sent by the raw-REPL fallback resets it.
        self._pulls = {}
        self._share_retry_at = 0
        self.fleet = None       # fleet.Fleet, built on the first fleet.* cmd
        self._index = {}  # slug -> {name, added}
        self._active = None


        self.handlers = {
            "identify": self.do_identify,
            "info": self.do_info,
            "mode": self.do_mode,
            "arm": self.do_arm,
            "disarm": self.do_disarm,
            "repl": self.do_repl,
            "reboot": self.do_reboot,
            "games.list": self.do_games_list,
            "games.select": self.do_games_select,
            "games.delete": self.do_games_delete,
            "games.clear": self.do_games_clear,
            "stats.get": self.do_stats_get,
            "stats.reset": self.do_stats_reset,
            "fleet.scan": self.do_fleet_scan,
            "fleet.find": self.do_fleet_find,
            "fleet.set": self.do_fleet_set,
            "fleet.start": self.do_fleet_start,
            "fleet.stop": self.do_fleet_stop,
            "fleet.distribute": self.do_fleet_distribute,
            "fleet.cancel": self.do_fleet_cancel,
            "card.exit": self.do_card_exit,
            "file.begin": self.do_file,
            "file.chunk": self.do_file,
            "file.end": self.do_file,
            "file.abort": self.do_file,
            "games.rescan": self.do_games_rescan,
            "tags.games": self.do_tags,
            "tags.write": self.do_tags,
            "tags.cancel": self.do_tags,
        }
        self._t_late = True     # TEST ONLY, never merge: the later rescan is on
        self.handlers["t.fix"] = self._t_fix
        self.handlers["t.early"] = self._t_early
        self.handlers["t.read"] = self._t_read
        self.handlers["t.menu"] = self._t_menu
        self._tags = None       # tag_cmds.TagCmds, built on the first tags.* cmd
        self._upload = None     # game_upload.Upload, built on the first file.* cmd

    # ─────────────────────────────────────────────
    # HARDWARE INIT
    # ─────────────────────────────────────────────

    def _log_mem(self, label):
        """Diagnostic only -- chasing the WiFi OOM (see
        dial_board.py H5). gc.collect() first so mem_free() reports real
        garbage-collected headroom, not just whatever hasn't been swept yet.
        mem_info(1) (verbose) is ESP32-port-dependent -- some builds print a
        free-block/fragmentation breakdown, some don't recognize the arg, so
        it's wrapped and silently skipped rather than guessed at.
        """
        try:
            gc.collect()
            print("# mem[%s]: free=%d alloc=%d" % (label, gc.mem_free(), gc.mem_alloc()))
            try:
                import micropython
                micropython.mem_info(1)
            except Exception:
                pass
        except Exception as e:
            print("# mem[%s] log failed: %s" % (label, str(e)))

    def _init_nfc(self):
        self.nfc, self.tag, self.nfc_kind = make_reader()
        if self.emu is not None and self.tag is not None:
            self.emu.tag = self.tag

    # ─────────────────────────────────────────────
    # MODES
    # ─────────────────────────────────────────────

    def _set_mode(self, new_mode, announce=True):
        """IDLE (no game on flash) <-> WRITE (a game to serve). Reported
        over serial; the screens are the same in both."""
        if new_mode == self._mode:
            return
        old = self._mode
        self._mode = new_mode
        reset_log.note_mode(new_mode)
        print("# mode %s -> %s" % (old, new_mode))
        self._emit_mode()

    def _mode_payload(self, rid=None):
        """JSON for mode event / cmd reply."""
        return {
            "type": "mode",
            "id": rid,
            "mode": self._mode,
            "games": len(self._index),
            "active": self._active,
            "ssid": None,
        }

    def _emit_mode(self, rid=None):
        self.link.send(self._mode_payload(rid))

    # JSON API
    # ─────────────────────────────────────────────

    def dispatch(self, cmd):
        name = cmd.get("cmd")
        rid = cmd.get("id")
        handler = self.handlers.get(name)
        if handler is None:
            self.link.send({"type": "error", "id": rid, "code": "unknown_cmd", "cmd": name})
            return
        handler(cmd, rid)

    def _identity_payload(self, rid=None):
        """Who and what this device is -- NOT a status report and NOT a
        connection handshake.

        Every field here is fixed for the life of a boot: device kind,
        firmware version, screen size, and whether the reader initialized.
        Live status (memory, mode, armed, counters) belongs to `info` and
        `mode`; do not add changing values here.

        The host must never treat this as the signal that a link is up --
        `heartbeat` is what proves the box is alive, because this is only
        volunteered once per boot and a host that connects afterwards will
        never see it. See do_identify() for the request form.
        """
        return {
            "type": "identity", "id": rid,
            "device": "broadcast_dial", "version": VERSION,
            # Report what _init_nfc() actually did. Never hardcode True —
            # a failed init must surface as nfc:false so the app can say so.
            "w": SCREEN_W, "h": SCREEN_H, "nfc": self._nfc_ok,
            "nfc_kind": self.nfc_kind,
            # Fixed for the life of the boot (see code_link.HOST_ID).
            "host_id": HOST_ID,
            # file.* and games.rescan: send a game with no reset (S5 step 4).
            "upload": 1,
            # What this firmware can do that older ones cannot; names are in
            # docs_and_design/2026-12-24-parallel/hub-firmware.md.
            "features": ["start_stop", "replace_map", "no_wand_games", "resend_clean"],
        }

    def _send_identity(self, rid=None):
        self.link.send(self._identity_payload(rid))

    def do_identify(self, cmd, rid):
        """Answer {"cmd":"identify"} with this boot's identity payload.

        Safe to call at any time and as often as the host likes: it reads
        no hardware and changes no state.
        """
        self._send_identity(rid)

    def do_mode(self, cmd, rid):
        self._emit_mode(rid)

    def do_info(self, cmd, rid):
        self.link.send({
            "type": "info", "id": rid,
            "version": VERSION, "mem": gc.mem_free(),
            "armed": self.code.is_on, "linked": self.linked,
            "payload_ready": self._payload_ready(),
            "written": sum(self._written.values()), "up": time.ticks_ms(),
        })

    def do_arm(self, cmd, rid):
        """No-op kept for older hosts."""
        self.link.send({"type": "ok", "id": rid, "cmd": "arm", "ssid": None,
                        "armed": self.code.is_on})

    def do_disarm(self, cmd, rid):
        """No-op kept for hosts that still send it: sharing is not
        user-controlled."""
        self.link.send({"type": "ok", "id": rid, "cmd": "disarm"})

    def do_repl(self, cmd, rid):
        self.link.send({"type": "bye", "id": rid, "reboot": "soft"})
        self.running = False

    def do_reboot(self, cmd, rid):
        hard = bool(cmd.get("hard"))
        self.link.send({"type": "bye", "id": rid, "reboot": "hard" if hard else "soft"})
        self.running = False
        if hard:
            machine.reset()

    def do_games_list(self, cmd, rid):
        lst = []
        for slug, meta in self._index.items():
            path = GAMES_DIR + '/' + slug + '.py'
            try:
                nbytes = os.stat(path)[6]
            except OSError:
                nbytes = 0
            lst.append({
                "slug": slug,
                "name": meta.get("name", slug),
                "bytes": nbytes,
                "pulls": self._pulls.get(slug, 0),
                # From <slug>.tags.json. The app shows this as the game's
                # expected-card list, so a box holding a game the laptop
                # never sent still reports the right tags.
                "tags": meta.get("tags") or [],
            })
        self.link.send({
            "type": "games", "id": rid,
            "list": lst, "active": self._active,
        })

    def do_games_select(self, cmd, rid):
        slug = cmd.get("slug")
        if not slug or slug not in self._index:
            self.link.send({"type": "error", "id": rid, "code": "unknown_slug",
                             "msg": "no such game"})
            return
        self._set_active(slug)
        self.code.set_game(slug)
        self.link.send({"type": "ok", "id": rid, "cmd": "games.select", "active": slug})
        self._emit_mode()

    def do_games_delete(self, cmd, rid):
        slug = cmd.get("slug")
        if not slug or slug not in self._index:
            self.link.send({"type": "error", "id": rid, "code": "unknown_slug"})
            return
        for suf in ('', '_icon', '_splat'):
            for ext in ('.py', '.tags.json'):
                try:
                    os.remove(GAMES_DIR + '/' + slug + suf + ext)
                except OSError:
                    pass
        try:
            del self._index[slug]
        except KeyError:
            pass
        self._save_index()
        if self._active == slug:
            self._active = None
            self._pick_active_fallback()
        self._rebuild_entries()
        self.link.send({"type": "ok", "id": rid, "cmd": "games.delete", "slug": slug})
        # Drop to IDLE if nothing left; otherwise stay / re-emit mode.
        if not self._index:
            self._set_mode(MODE_IDLE)
        else:
            self._emit_mode()
            if self._mode == MODE_IDLE:
                self._set_mode(MODE_WRITE)

    def do_games_clear(self, cmd, rid):
        try:
            for name in os.listdir(GAMES_DIR):
                if name.endswith('.py') or name.endswith('.tags.json'):
                    try:
                        os.remove(GAMES_DIR + '/' + name)
                    except OSError:
                        pass
        except OSError:
            pass
        self._index = {}
        self._active = None
        self._save_index()
        self._write_active('')
        self._rebuild_entries()
        self.link.send({"type": "ok", "id": rid, "cmd": "games.clear"})
        self._set_mode(MODE_IDLE)

    # file.* -- write a game over the JSON link; game_upload.py has the steps.
    def do_file(self, cmd, rid):
        if self._upload is None:
            from game_upload import Upload
            self._upload = Upload()
        name = cmd.get("cmd")
        err = getattr(self._upload, name[5:])(cmd)
        if err:
            err["type"] = "error"
            err["id"] = rid
            err["cmd"] = name
            self.link.send(err)
            return
        reply = {"type": "ok", "id": rid, "cmd": name}
        if name == "file.chunk":
            reply["seq"] = cmd.get("seq")
        self.link.send(reply)

    # tags.* -- the app's Make-tags walkthrough; tag_cmds.py has the steps.
    def do_tags(self, cmd, rid):
        if self._tags is None:
            from tag_cmds import TagCmds
            self._tags = TagCmds(self)
        self._tags.handle(cmd, rid)

    # After file.*: rescan /flash/games as at boot, without a reset, so the
    # radio stays up and pull counts survive. "active" picks the game just sent
    # (a re-sent game is not new to the index, so the scan alone keeps the old one).
    # TEST ONLY, never merge: readings on top of the fix, and a switch for each
    # half of it. t.fix {"on", "cut"} is what the bench scripts send already:
    # on = the later rescan (ccdf0d34), cut = the 64-character reads (d50dc8b6;
    # any number but 0). Both are on after every restart; off is 03220ead's code.
    def _t_fix(self, cmd, rid):
        self._t_late = bool(cmd.get("on"))
        self.link.t_pieces = bool(cmd.get("cut"))
        self.link.send({"type": "ok", "id": rid, "cmd": "t.fix", "on": self._t_late,
                        "cut": cmd.get("cut") or 0, "early": False,
                        "loaded": self._upload is not None,
                        "late_rescan": self._t_late, "pieces_64": self.link.t_pieces})

    def _t_early(self, cmd, rid):
        self.link.send({"type": "ok", "id": rid, "cmd": "t.early", "on": False})

    def _t_read(self, cmd, rid):    # mem_info first: it allocates nothing
        import micropython, esp32
        micropython.mem_info()
        print("# AREAS", esp32.idf_heap_info(esp32.HEAP_DATA))

    def _t_menu(self, cmd, rid):
        self.link.send({"type": "menu", "id": rid, "n": len(self.st.groups),
                        "same": self.st.groups is self._groups, "mode": self.st.mode,
                        "active": self._active})

    def _t_at(self, step):
        """Python's heap plus the largest free block: about 184,500 with the
        radio's block whole, 191,600 while Python has it. If it has it, print
        the heap map and where the lasting objects are."""
        import micropython
        print("# RESCAN", step, time.ticks_ms())
        micropython.mem_info()
        if gc.mem_free() + gc.mem_alloc() < 188000:
            return
        print("# TAKEN", step)
        micropython.mem_info(1)
        print("# AT upload", id(self._upload))
        print("# AT buf", id(self.link.buf))
        print("# AT index", id(self._index))
        print("# AT groups", id(self._groups))
        print("# AT slugs", id(self._group_slugs))
        print("# AT active", id(self._active))
        print("# AT pulls", id(self._pulls))
        print("# AT written", id(self._written))

    def _t_mem(self, at):
        import esp32
        h = esp32.idf_heap_info(esp32.HEAP_DATA)
        print("# TMEM %s free=%d heap=%d idf=%d big=%d" % (
            at, gc.mem_free(), gc.mem_free() + gc.mem_alloc(), sum([r[1] for r in h]), max([r[2] for r in h])), end="")
        for r in h:             # each area: total/free/largest/least free ever
            print(" %d/%d/%d/%d" % tuple(r), end="")
        print()

    def _t_old_rescan(self, cmd, rid):      # do_games_rescan as in 03220ead
        self._t_at("before")
        if self.code.sender is not None:
            self.code.sender._digest = (None, None, None)
        want = cmd.get("active")
        for suf in STAGING_SUFFIXES:
            if want and want.endswith(suf[:-3]):
                want = want[:-len(suf) + 3]
        if want and self._upload is not None:
            self._upload.prune(want)
        self._boot_scan_games(reload=False)
        if want and want in self._index:
            self._set_active(want)
            self.code.set_game(want)
        self.link.send({"type": "ok", "id": rid, "cmd": "games.rescan",
                        "active": self._active, "games": len(self._index)})
        # Only move the screens (and mode) from a menu screen; a teacher on
        # the keyboard or a held result is left alone until they get back
        # to one (_apply_rescan from the main loop).
        self._rescan_pending = True
        if self.st is None or self.st.serving():
            self._apply_rescan()
        self._t_at("after")

    def do_games_rescan(self, cmd, rid):
        if not self._t_late:            # TEST ONLY
            return self._t_old_rescan(cmd, rid)
        if self.code.sender is not None:
            self.code.sender._digest = (None, None, None)
        want = cmd.get("active")
        for suf in STAGING_SUFFIXES:
            if want and want.endswith(suf[:-3]):
                want = want[:-len(suf) + 3]
        if self._upload is not None:
            if want:
                self._upload.prune(want)
            if self._upload.f is None:
                self._upload = None     # a new one is built on the next file.*
        # The rest waits for _rescan(), when this command's own memory is free
        # again. The name goes through active.txt: kept here, it could hold
        # the radio's block.
        self._rescan_want = False
        if want:
            names = os.listdir(GAMES_DIR)
            if any(want + s in names for s in ('.py',) + STAGING_SUFFIXES):
                self._write_active(want)
                self._rescan_want = True
        self._rescan_id = rid
        self._rescan_asked = True

    # An upload makes Python take the radio's block. It gives it back only once
    # nothing is left in it, so run() clears memory just before this, and the
    # old menus go before the new ones are built.
    def _rescan(self):
        self._rescan_asked = False
        self._index.clear()     # _boot_scan_games reads it back from index.json
        if self.st is None or self.st.serving():
            self._groups.clear()
        gc.collect()
        want = self._read_active() if self._rescan_want else None
        self._boot_scan_games(reload=False)
        if want and want in self._index:
            self._set_active(want)
            self.code.set_game(want)
        self.link.send({"type": "ok", "id": self._rescan_id, "cmd": "games.rescan",
                        "active": self._active, "games": len(self._index)})
        # Only move the screens (and mode) from a menu screen; a teacher on
        # the keyboard or a held result is left alone until they get back
        # to one (_apply_rescan from the main loop).
        self._rescan_pending = True
        if self.st is None or self.st.serving():
            self._apply_rescan()
        gc.collect()
        self._t_at("after")     # TEST ONLY

    def _apply_rescan(self):
        self._rescan_pending = False
        if self.st is not None:
            self.st.reload()
        if self._payload_ready():
            self._set_mode(MODE_WRITE)
        else:
            self._set_mode(MODE_IDLE)
        self._emit_mode()

    def do_stats_get(self, cmd, rid):
        try:
            import stats_log
            agg = stats_log.aggregate()
        except Exception as e:
            agg = {"pulls": {}, "writes": {}, "since": 0}
            print("# stats.get failed: %s" % str(e))
        self.link.send({
            "type": "stats", "id": rid,
            "pulls": agg.get("pulls") or {},
            "writes": agg.get("writes") or {},
            "since": agg.get("since") or 0,
        })

    def do_stats_reset(self, cmd, rid):
        try:
            import stats_log
            stats_log.reset()
        except Exception as e:
            self.link.send({"type": "error", "id": rid, "code": "stats_reset_failed",
                             "msg": str(e)})
            return
        self._written = {}
        self._pulls = {}
        self.link.send({"type": "ok", "id": rid, "cmd": "stats.reset"})

    def _payload_ready(self):
        return len(self._index) > 0

    # ─────────────────────────────────────────────
    # GAME LIBRARY (boot-scan + index)
    # ─────────────────────────────────────────────

    def _ensure_games_dir(self):
        try:
            os.mkdir(GAMES_DIR)
        except OSError:
            pass

    def _load_index(self):
        try:
            import json
            with open(INDEX_PATH, 'r') as f:
                data = json.loads(f.read() or '{}')
            if isinstance(data, dict):
                self._index = data
            else:
                self._index = {}
        except Exception:
            self._index = {}

    def _save_index(self):
        try:
            import json
            self._ensure_games_dir()
            with open(INDEX_PATH, 'w') as f:
                f.write(json.dumps(self._index))
        except Exception as e:
            print("# save index failed: %s" % str(e))

    def _read_active(self):
        try:
            with open(ACTIVE_PATH, 'r') as f:
                return f.read().strip()
        except OSError:
            return ''

    def _write_active(self, slug):
        try:
            with open(ACTIVE_PATH, 'w') as f:
                f.write(slug or '')
        except Exception as e:
            print("# write active failed: %s" % str(e))

    def _set_active(self, slug):
        self._active = slug
        self._write_active(slug or '')

    def _read_tags(self, slug):
        """Tags the game needs, from /flash/games/<slug>.tags.json.

        Written by ChatBroadcast in the same REPL session as the .py. A game
        pushed by other means has no sidecar and simply contributes no extra
        tags -- but a file that exists and will not parse is a real fault and
        says so, because the symptom otherwise is a menu quietly missing the
        cards the game cannot run without.
        """
        f = None
        for suf in ('', '_icon', '_splat'):
            try:
                f = open(GAMES_DIR + '/' + slug + suf + '.tags.json', 'r')
                break
            except OSError:
                pass
        if f is None:
            return []
        try:
            import json
            data = json.loads(f.read() or '[]')
        except Exception as e:
            print("# tags for %s unreadable: %s" % (slug, str(e)))
            return []
        finally:
            f.close()
        if not isinstance(data, list):
            print("# tags for %s: expected a list, got %s" % (slug, type(data)))
            return []
        return [t for t in data if isinstance(t, str) and t]

    def _pretty_from_slug(self, slug):
        parts = slug.replace('_', '-').split('-')
        return ' '.join(p[:1].upper() + p[1:] for p in parts if p)

    def _load_stats(self):
        """Seed the on-screen counters from the persistent stats log.

        The screen used to show per-session counts, which reset to zero on
        every reboot -- a teacher who power-cycled the Box saw "(0)" next to
        a tag they had already written a dozen of, and "pickups: 0" on a box
        that had served all morning. stats_log is the durable record.

        Read once here and incremented in memory afterwards, so a repaint
        (which happens on every cursor move) never touches flash.
        """
        try:
            import stats_log
            agg = stats_log.aggregate()
            self._written = agg.get('writes', {})
        except Exception as e:
            # Counters are cosmetic; a corrupt log must not stop the boot.
            print("# stats load failed: %s" % str(e))
            self._written = {}

    def _boot_scan_games(self, reload=True):
        """Merge /flash/games/*.py into index.json; pick active.

        New-this-boot files (not in previous index) become active; if several,
        latest mtime wins. Otherwise keep active.txt if still present.

        A name ending in a staging suffix (STAGING_SUFFIXES below) is another
        device's game, staged under the suffix ROLE_FILES uses to pick it
        out for that device's pull (see code_sender.py). It is listed under
        its base slug, so a game with no wand file (icon/splat only) still
        gets a menu entry.
        """
        self._ensure_games_dir()
        self._load_index()
        prev = dict(self._index)

        files = []
        try:
            names = os.listdir(GAMES_DIR)
        except OSError:
            names = []
        seen = set()
        for name in names:
            if not name.endswith('.py'):
                continue
            slug = name[:-3]
            for suf in STAGING_SUFFIXES:
                if name.endswith(suf):
                    slug = name[:-len(suf)]
            if slug in seen:
                continue
            path = GAMES_DIR + '/' + name
            try:
                st = os.stat(path)
                size = st[6]
                mtime = st[8] if len(st) > 8 else 0
            except OSError:
                continue
            if size <= 0:
                continue
            seen.add(slug)
            files.append((slug, path, mtime))

        new_slugs = []
        next_index = {}
        for slug, path, mtime in files:
            if slug in prev:
                next_index[slug] = prev[slug]
            else:
                next_index[slug] = {
                    "name": self._pretty_from_slug(slug),
                    "added": time.ticks_ms(),
                }
                new_slugs.append((slug, mtime))
            # Re-read every boot: a re-sent game overwrites its sidecar
            # without changing the index entry.
            next_index[slug]["tags"] = self._read_tags(slug)

        self._index = next_index
        self._save_index()

        if new_slugs:
            new_slugs.sort(key=lambda x: x[1], reverse=True)
            self._set_active(new_slugs[0][0])
        else:
            want = self._read_active()
            if want and want in self._index:
                self._active = want
            else:
                self._pick_active_fallback()

        if self._active:
            self.code.set_game(self._active)
        self._rebuild_entries(reload)
        print("# games: %d active=%s" % (len(self._index), self._active))

    def _pick_active_fallback(self):
        if not self._index:
            self._set_active(None)
            return
        # First remaining slug (stable-ish dict order on MicroPython).
        for slug in self._index:
            self._set_active(slug)
            self.code.set_game(slug)
            return

    def _rebuild_entries(self, reload=True):
        """One group per game -- Code (getcode:<slug>), Play (<slug>), then
        the tags the game pushed in <slug>.tags.json, with All -- then
        Utility (stop, battery)."""
        groups = []
        for slug in self._index:
            rows = [("Code", "getcode:" + slug), ("Play", slug)]
            for t in (self._index[slug].get("tags") or ()):
                if t and t not in ("getcode:" + slug, slug):
                    rows.append((t, t))
            groups.append((self._index[slug].get("name") or slug, rows, True))
        slugs = list(self._index)
        import builtin_games    # wand built-ins: Play + their cards, no Code
        for slug, name, tags in builtin_games.GAMES:
            if slug not in self._index:
                slugs.append(slug)
                groups.append((name, [("Play", slug)] + [(t, t) for t in tags], True))
        groups.append((UTILITY_GROUP, [(t, t) for t in UTILITY_TAGS], False))
        self._groups = groups
        self._group_slugs = slugs   # tag_cmds: slug of each game group, in order

        # Drop written counts for tags no longer on any group.
        live = set()
        for _, rows, _ in groups:
            for _, t in rows:
                live.add(t)
        keep = {}
        for k, v in self._written.items():
            if k in live:
                keep[k] = v
        self._written = keep
        if self.st is not None and reload:
            self.st.reload()

    # ─────────────────────────────────────────────
    # STATION HOST (see station.py)
    # ─────────────────────────────────────────────

    def init_nfc(self):
        self._init_nfc()

    def tag_groups(self):
        return self._groups

    def has_games(self):
        return len(self._groups) > 1    # loaded or built-in games besides Utility

    def words(self):
        """Keyboard word bank: the loaded games' tags, then
        /flash/words.json if present. Read when the keyboard opens."""
        out = []
        for _, rows, _ in self._groups:
            for _, t in rows:
                if t not in out and not t.startswith("getcode:"):
                    out.append(t)
        try:
            import json
            with open("/flash/words.json") as f:
                extra = json.loads(f.read() or "[]")
        except OSError:
            extra = []
        except Exception as e:
            print("# words.json unreadable: %s" % str(e))
            extra = []
        if isinstance(extra, list):
            for w in extra:
                if isinstance(w, str) and w and w not in out:
                    out.append(w.lower())
        return out

    def card_text(self, tag):
        return _card_text(tag)

    def radio_off(self):
        if self.code.is_on:
            self._fleet_cancel("radio_off")
            self.code.radio_off()

    def on_card(self, tag, existing):
        _log("card uid=%s existing=%s" % (tag['uid_hex'], repr(existing)))
        self.link.send({
            "type": "card_present", "uid": tag['uid_hex'], "existing": existing,
        })

    def on_written(self, label, uid, wrote):
        if not wrote:
            return
        label = label.split('@', 1)[0]      # a copied getcode card
        self._written[label] = self._written.get(label, 0) + 1
        self.link.send({"type": "card_written", "label": label, "uid": uid})
        try:
            import stats_log
            stats_log.record_tag(label)
        except Exception as e:
            print("# stats tag failed: %s" % str(e))

    # ─────────────────────────────────────────────
    # RADIO
    # ─────────────────────────────────────────────

    def _serve(self):
        """Radio up whenever the reader field is off."""
        if self.code.is_on:
            self.code.poll(on_event=self._on_share_event,
                           on_msg=self._on_fleet_msg)
            ref = self.code.sender.last_refused
            if ref is not None:
                self.code.sender.last_refused = None
                if self.fleet is not None:
                    self.fleet.on_refused(*ref)
            if self.fleet is not None:
                self.fleet.step()
            return
        if (self.st._field
                or time.ticks_diff(self._share_retry_at, time.ticks_ms()) > 0):
            return
        if self._active:
            self.code.set_game(self._active)
        if not self.code.radio_on():
            print("# share: CodeLink.radio_on() failed")
            self._share_retry_at = time.ticks_add(time.ticks_ms(), SHARE_RETRY_MS)

    def _on_share_event(self, event):
        if event in ('ok', 'fail'):
            self._emit_pull()
        r = self.code.last_result
        if event in ('ok', 'fail') and r is not None and self.fleet is not None:
            self.fleet.on_pull(r)
        if event == 'ok' and r is not None and r.get("hub", "wand") == "wand":
            slug = r.get("slug")
            self._pulls[slug] = self._pulls.get(slug, 0) + 1

    # ─────────────────────────────────────────────
    # FLEET (status scan, find, distribute) -- fleet.py
    # ─────────────────────────────────────────────

    def _on_fleet_msg(self, data, mac):
        if self.fleet is not None:
            self.fleet.on_msg(data, mac)

    def _fleet_cancel(self, why):
        if self.fleet is not None:
            self.fleet.cancel(why)

    def _fleet_ready(self, rid):
        """The Fleet when the radio is up, else an error reply and None.
        The radio is up whenever the reader field is off (_serve)."""
        if not self.code.is_on:
            self.link.send({"type": "error", "id": rid, "code": "not_serving",
                            "msg": "radio is off: the Dial is reading or writing a card"})
            return None
        if self.fleet is None:
            from fleet import Fleet
            self.fleet = Fleet(self.link, self.ui)
        return self.fleet

    # Go to home, as a hold (back) on the Dial would, and bring the
    # radio back so a retried fleet.* is served. go_home() drops the
    # field (and closes an open app scan) before _serve() raises it.
    def do_card_exit(self, cmd, rid):
        st = self.st
        if st.mode != "home" or st._wait_until is not None:
            st._wait_until = None
            st.go_home()
        self._serve()
        self.link.send({"type": "ok", "id": rid, "cmd": "card.exit",
                        "radio": self.code.is_on})

    def do_fleet_scan(self, cmd, rid):
        fl = self._fleet_ready(rid)
        if fl is None:
            return
        fl.scan(self.code.mgr)
        self.link.send({"type": "ok", "id": rid, "cmd": "fleet.scan"})

    def do_fleet_find(self, cmd, rid):
        mac = cmd.get("mac")
        if not mac:
            self.link.send({"type": "error", "id": rid, "code": "no_mac"})
            return
        fl = self._fleet_ready(rid)
        if fl is None:
            return
        fl.find(self.code.mgr, mac)
        self.link.send({"type": "ok", "id": rid, "cmd": "fleet.find", "mac": mac})

    def do_fleet_distribute(self, cmd, rid):
        slug = cmd.get("slug")
        macs = cmd.get("macs")
        if not slug or slug not in self._index:
            self.link.send({"type": "error", "id": rid, "code": "unknown_slug"})
            return
        if not isinstance(macs, list) or not macs:
            self.link.send({"type": "error", "id": rid, "code": "no_macs"})
            return
        fl = self._fleet_ready(rid)
        if fl is None:
            return
        if fl.busy:
            self.link.send({"type": "error", "id": rid, "code": "busy"})
            return
        if len(slug) > fl.SLUG_MAX:     # a wand would refuse it and time out
            self.link.send({"type": "error", "id": rid, "code": "slug_too_long",
                            "msg": "game name over %d letters" % fl.SLUG_MAX})
            return
        replace = cmd.get("replace")
        if not (isinstance(replace, (str, dict)) and replace):
            replace = None      # str: one game for all; dict: {mac: game}
        self._t_mem("send")     # TEST ONLY
        fl.distribute(self.code.mgr, slug, macs, replace)
        self.link.send({"type": "ok", "id": rid, "cmd": "fleet.distribute",
                        "slug": slug, "total": len(macs)})

    def do_fleet_set(self, cmd, rid):
        mac = cmd.get("mac")
        fields = {}
        for k in ("nk", "sh", "co"):    # empty string clears on the device
            if isinstance(cmd.get(k), str):
                fields[k] = cmd[k][:16 if k == "sh" else 12]
        if cmd.get("gm") is not None:   # Paper remote's start buttons
            fields["gm"] = cmd["gm"]
        if not mac or not fields:
            self.link.send({"type": "error", "id": rid, "code": "no_mac" if not mac else "no_fields"})
            return
        fl = self._fleet_ready(rid)
        if fl is None:
            return
        why = fl.bad_fields(fields)
        if why:
            self.link.send({"type": "error", "id": rid, "code": "bad_gm", "msg": why})
            return
        self.link.send({"type": "ok", "id": rid, "cmd": "fleet.set", "mac": mac,
                        "acked": fl.set(self.code.mgr, mac, fields)})

    def do_fleet_start(self, cmd, rid):
        slug = cmd.get("slug")
        macs = cmd.get("macs")
        if not slug or not isinstance(slug, str):
            self.link.send({"type": "error", "id": rid, "code": "unknown_slug"})
            return
        if not isinstance(macs, list) or not macs:
            self.link.send({"type": "error", "id": rid, "code": "no_macs"})
            return
        fl = self._fleet_ready(rid)
        if fl is None:
            return
        self.link.send({"type": "ok", "id": rid, "cmd": "fleet.start", "slug": slug,
                        "total": len(macs), "acked": fl.start(self.code.mgr, slug, macs)})

    def do_fleet_stop(self, cmd, rid):
        macs = cmd.get("macs")
        if not isinstance(macs, list) or not macs:
            self.link.send({"type": "error", "id": rid, "code": "no_macs"})
            return
        fl = self._fleet_ready(rid)
        if fl is None:
            return
        self.link.send({"type": "ok", "id": rid, "cmd": "fleet.stop",
                        "total": len(macs), "acked": fl.stop(self.code.mgr, macs)})

    def do_fleet_cancel(self, cmd, rid):
        self._fleet_cancel("cancelled")
        self.link.send({"type": "ok", "id": rid, "cmd": "fleet.cancel"})

    def _emit_pull(self):
        r = self.code.last_result
        if r is None:
            return
        path = r["path"] or ""
        self.link.send({"type": "pull", "id": None,
                        "slug": r.get("slug") or (path.rsplit("/", 1)[-1][:-3] if path else None),
                        "role": r.get("hub") or "wand", "wand": r["mac"], "ok": r["ok"],
                        "ms": r["ms"], "why": r["why"] or None})

    # ─────────────────────────────────────────────
    # RUN
    # ─────────────────────────────────────────────

    def run(self):
        # First, before the grace window or anything that can raise: this
        # boot's reset_cause(). The board's USB is native CDC, so a reset
        # drops the port and the cause has to be read on the *next* boot
        # (known_issue.md discriminating test 1).
        reset_log.record()

        import M5
        M5.begin()

        # The radio's first allocation must precede the UI and NFC
        # allocations (docs_and_design/2026-09-23-ap-memory-order.md).
        try:
            prewarm()
        except Exception as e:
            print("# radio prewarm failed: %s" % str(e))

        import card_writer
        from dial_input import DialInput
        from station import Station
        from station_ui import StationUI
        self._input = DialInput()
        self.ui = StationUI(self._input)
        self._input.begin()
        self.ui.begin()  # calls m5ui.init(); builds the LVGL pages
        self._log_mem("after ui.begin")
        _boot_grace(self.ui)
        try:
            self._init_nfc()
            self._nfc_ok = True
        except Exception as e:
            print("# NFC init failed: %s" % str(e))
            self._nfc_ok = False
        self._log_mem("after _init_nfc")

        self.st = Station(self.ui, self._input, self, card_writer)
        if self.tag is not None:
            from tag_emulator import TagEmulator
            self.emu = TagEmulator(self.tag, _card_text)
        self._load_stats()
        self._boot_scan_games()
        # Unsolicited identity, once, purely informational: an app that
        # connects later learns liveness from `heartbeat` instead.
        self._send_identity()
        self._mode = MODE_IDLE
        self._set_mode(MODE_WRITE if self._payload_ready() else MODE_IDLE,
                       announce=False)
        if self._mode == MODE_IDLE:
            self._emit_mode()
        self.st.go_home()

        last_hb = time.ticks_ms()
        try:
            while self.running:
                self.link.pump(idle_ms=20, drain_ms=40)
                if self._rescan_asked:
                    gc.collect()        # here, not in _rescan(): see there
                    self._t_at("before")    # TEST ONLY
                    try:
                        self._rescan()
                    except Exception as e:
                        self.link.send({"type": "error", "code": "cmd_failed",
                                        "cmd": "games.rescan", "id": self._rescan_id,
                                        "msg": "%s: %s" % (type(e).__name__, e)})
                self.st.step()
                if self._rescan_pending and self.st.serving():
                    self._apply_rescan()
                self.ui.tick()
                self._serve()
                if self.emu is not None:
                    self.emu.poll(self.st)
                now = time.ticks_ms()
                if time.ticks_diff(now, last_hb) > HEARTBEAT_MS:
                    self.link.send({"type": "heartbeat", "up": now, "mem": gc.mem_free()})
                    last_hb = now
                time.sleep_ms(1)
        finally:
            self._shutdown_radios()

    def _shutdown_radios(self):
        """De-energize both radios on the way out of run(), whatever the reason.

        `repl` and a soft `reboot` both just clear self.running and return,
        and an uncaught exception unwinds straight past to main.py; without
        this the radio would stay up with nothing serving. Each half is
        guarded separately so a failure to put the reader down cannot stop
        the radio coming down.
        """
        try:
            if self.code.is_on:
                self.code.radio_off()
                _log("shutdown: radio down")
        except Exception as e:
            print("# shutdown: radio disarm FAILED: %s" % str(e))
        try:
            if self.st is not None:
                self.st.field_off()
        except Exception as e:
            print("# shutdown: NFC field off FAILED: %s" % str(e))
