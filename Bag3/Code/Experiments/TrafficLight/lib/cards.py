"""
cards.py -- the card check for games. A read holds the loop for up to half a
second, so call it every 10 to 15 loops, not every loop.

    from cards import wants_out
    if wants_out(nfc, "mygame"):
        return

True for a stop card, or a card that starts or loads a different game. main.py
then reads the same card again and acts on it. A game's own card is ignored:
it is often still on the reader when the game starts.
"""

import game_store
from nfc_reader import read_ndef_text, split_prefixed


def wants_out(nfc, own, timeout=100):
    if nfc is None:
        return False
    try:
        text, _uid = read_ndef_text(nfc, timeout=timeout)
    except Exception as e:
        print("  card read failed:", e)
        return False
    if not text:
        return False
    if text == "stop":
        return True
    head, slug, _host = split_prefixed(text)
    if head == "getcode":
        return slug != own
    return text != own and game_store.exists(text)
