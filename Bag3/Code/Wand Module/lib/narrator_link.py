# Unicast "narrate" messages to one paired StickS3 Narrator
# (TeacherTools/StickS3Narrator). Optional: games import this lazily inside
# try/except, so a wand without this file behaves as before. Import only
# after the radio is up (AGENTS.md).
#
# Sends through the ESP-NOW object that espnow_manager already brought up,
# and adds the narrator as a peer there directly -- not with
# ESPNowManager.add_peer(), whose peer list main.py sends "stop" to and
# clears on every game switch. Other devices never receive the message
# (unicast); a wand that did would classify the unknown type as "raw" and
# ignore it.

import json

NARRATOR_MAC = "14:C1:9F:D4:CD:64"

_mac = None


def narrate(game, text, enow=None):
    global _mac
    try:
        e = None
        if enow is not None:
            if not enow.is_active:
                return
            e = enow.enow
        if e is None:
            import espnow
            e = espnow.ESPNow()
        if _mac is None:
            from espnow_manager import mac_str_to_bytes
            _mac = mac_str_to_bytes(NARRATOR_MAC)
            try:
                e.add_peer(_mac)
            except Exception:
                pass
        msg = json.dumps({"type": "narrate", "game": game, "text": text})
        try:
            e.send(_mac, msg, False)
        except OSError:
            # Peer table was reset (radio restarted): add it again, retry once.
            try:
                e.add_peer(_mac)
            except Exception:
                pass
            e.send(_mac, msg, False)
    except Exception:
        pass
