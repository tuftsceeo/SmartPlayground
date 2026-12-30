# game_upload.py -- write a game file over the JSON link, with no reset.
# Imported lazily by bdial_server on the first file.* command, after the radio
# is up (AGENTS.md: nothing may allocate before the radio claims its memory).
#
# file.begin {path, size, sha?}  open <path>.part (path under /flash/games/)
# file.chunk {seq, data}         base64 data, seq counts from 0
# file.end   {}                  check size and sha, rename into place
# file.abort {}                  drop the partial file
# games.rescan {active} then drops the parts of that game this send left out.
# Every reply is {"type":"ok"} or {"type":"error"} carrying the command's id.

import gc
import micropython
import os
import time

# TEST ONLY, never merge: which step of an upload takes the radio's block, and
# what keeps it from coming back. total() is Python's heap plus the largest
# free block (mem_free() counts both): about 184,500 with the block whole and
# 191,600 while Python has it, so TAKEN sits between. mem_info() prints straight to
# the port and allocates nothing; the calls here take only a small frame each.
TAKEN = 188000
_total = 0
_file = 0       # files begun since the restart
_chunk = 0      # chunks of this file written


def total():
    return gc.mem_free() + gc.mem_alloc()


def mark(step):
    global _total
    print("# UP", step, _file, _chunk, time.ticks_ms())
    micropython.mem_info()
    _total = total()


def watch(step):
    d = total() - _total
    if d > 4096 or d < -4096:
        print("# UPBLOCK moved", d)
        mark(step)


def before():
    """Free memory as a chunk arrives, for as long as the block is whole."""
    if _total < TAKEN:
        print("# UPFREE", _file, _chunk + 1)
        micropython.mem_info()


def _at(name, o):
    print("# AT", name, id(o))


def held(step, sv):
    """At the rescan: if Python still has the block, print the heap map and
    the addresses of what outlives an upload, to see what sits in it."""
    mark(step)
    if _total < TAKEN:
        return
    micropython.mem_info(1)
    up = sv._upload
    _at("watch", watch)
    _at("Upload", Upload)
    _at("upload", up)
    _at("done", up.done)
    _at("path", up.path)
    _at("sha", up.sha)
    _at("hash", up.h)
    _at("file", up.f)
    _at("buf", sv.link.buf)
    _at("index", sv._index)
    _at("groups", sv._groups)
    _at("slugs", sv._group_slugs)
    _at("active", sv._active)
    _at("pulls", sv._pulls)


ROOT = "/flash/games/"
MAX_BYTES = 96 * 1024
SLUG_MAX = 16           # the wand's nfc_reader.SLUG_MAX
STAGED = ("_icon", "_splat")    # bdial_server.STAGING_SUFFIXES, less ".py"
CHUNK_RAW = 1024        # app-side chunk size; base64 line stays well under MAX_LINE


def _bad_path(path):
    if not isinstance(path, str) or not path.startswith(ROOT):
        return "path must be under " + ROOT
    rest = path[len(ROOT):]
    if not rest or ".." in rest or rest.endswith("/") or "//" in rest:
        return "bad path"
    for ch in rest:
        if not (ch.isalpha() or ch.isdigit() or ch in "_-./"):
            return "bad character in path"
    return None


def _long_slug(path):
    """A game file whose slug a wand would refuse (over SLUG_MAX letters)."""
    rest = path[len(ROOT):]
    slug = rest.split("/")[0].split(".")[0]
    if rest.endswith(".py") and "/" not in rest:
        for suf in STAGED:
            if slug.endswith(suf):
                slug = slug[:-len(suf)]
    elif slug.endswith("_icons"):
        slug = slug[:-6]
    if len(slug) > SLUG_MAX:
        return "game name '%s' is over %d letters; rename it" % (slug, SLUG_MAX)
    return None


def _mkdirs(path):
    d = path[:path.rfind("/")]
    parts = d.split("/")
    cur = ""
    for p in parts:
        if not p:
            continue
        cur += "/" + p
        try:
            os.mkdir(cur)
        except OSError:
            pass


def _rm_icons(path):
    # A game's main file (/flash/games/<slug>.py) comes first in an upload;
    # clear its old <slug>_icons/ so a re-sent game keeps no stale icons.
    rest = path[len(ROOT):]
    if "/" in rest or not rest.endswith(".py"):
        return
    d = ROOT + rest[:-3] + "_icons"
    try:
        names = os.listdir(d)
    except OSError:
        return
    for n in names:
        try:
            os.remove(d + "/" + n)
        except OSError:
            pass
    try:
        os.rmdir(d)
    except OSError:
        pass


class Upload:
    def __init__(self):
        self.f = None
        self.path = None
        self.size = 0
        self.got = 0
        self.seq = 0
        self.sha = None
        self.h = None
        self.done = []      # files of the current send, until games.rescan

    def _drop(self):
        if self.f is not None:
            try:
                self.f.close()
            except Exception:
                pass
            try:
                os.remove(self.path + ".part")
            except OSError:
                pass
        self.f = None
        self.path = None

    def begin(self, cmd):
        path = cmd.get("path")
        why = _bad_path(path)
        if why:
            return {"code": "bad_path", "msg": why}
        why = _long_slug(path)
        if why:
            return {"code": "slug_too_long", "msg": why}
        size = cmd.get("size")
        if not isinstance(size, int) or size < 0 or size > MAX_BYTES:
            return {"code": "bad_size", "msg": "size 0..%d" % MAX_BYTES}
        global _file, _chunk
        _file += 1
        _chunk = 0
        self._drop()
        if path in self.done:       # a new send, after one that never finished
            self.done = []
        _rm_icons(path)
        _mkdirs(path)
        watch("dirs")
        try:
            self.f = open(path + ".part", "wb")
        except OSError as e:
            return {"code": "open_failed", "msg": str(e)}
        import hashlib
        self.h = hashlib.sha256()
        self.path = path
        self.size = size
        self.got = 0
        self.seq = 0
        self.sha = cmd.get("sha")
        watch("opened")
        return None

    def chunk(self, cmd):
        if self.f is None:
            return {"code": "no_upload", "msg": "file.begin first"}
        if cmd.get("seq") != self.seq:
            return {"code": "bad_seq", "msg": "expected %d" % self.seq, "seq": self.seq}
        before()
        import binascii
        try:
            data = binascii.a2b_base64(cmd.get("data") or "")
        except Exception:
            return {"code": "bad_data", "msg": "not base64"}
        global _chunk
        _chunk += 1
        watch("decoded")
        if self.got + len(data) > self.size:
            self._drop()
            return {"code": "too_long", "msg": "more data than size"}
        try:
            self.f.write(data)
        except OSError as e:
            self._drop()
            return {"code": "write_failed", "msg": str(e)}
        self.h.update(data)
        watch("written")
        self.got += len(data)
        self.seq += 1
        return None

    def end(self, cmd):
        if self.f is None:
            return {"code": "no_upload", "msg": "file.begin first"}
        self.f.close()
        self.f = None
        part = self.path + ".part"
        if self.got != self.size:
            os.remove(part)
            return {"code": "short", "msg": "got %d of %d bytes" % (self.got, self.size)}
        if self.sha:
            import binascii
            got = binascii.hexlify(self.h.digest()).decode()
            if got != self.sha:
                os.remove(part)
                return {"code": "bad_sha", "msg": "checksum mismatch"}
        try:
            os.remove(self.path)
        except OSError:
            pass
        os.rename(part, self.path)
        self.done.append(self.path)
        self.path = None
        mark("file_end")
        return None

    def abort(self, cmd):
        self._drop()
        self.done = []
        return None

    def prune(self, slug):
        """End of a send: remove the files of this game that were not in it, or
        a device could still pull a display or Splat part the teacher removed."""
        done = self.done
        self.done = []
        parts = [ROOT + slug + suf + ext for suf in ("",) + STAGED
                 for ext in (".py", ".tags.json")]
        if not any(p in done for p in parts):
            return                  # nothing of this game was sent
        d = ROOT + slug + "_icons"
        try:
            parts += [d + "/" + n for n in os.listdir(d)]
        except OSError:
            pass
        for p in parts:
            if p not in done:
                try:
                    os.remove(p)
                except OSError:
                    pass
        try:
            os.rmdir(d)             # only if it is empty now
        except OSError:
            pass
