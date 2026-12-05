# builtin_games.py -- card tags for games built into every Bag3 wand.
# The controller has no code for these, so each group is a Play card (the
# game's own tag) and the cards the game reads, with no Code card.
# Source: each game's COMMANDS in Bag3/Code/Wand Module/ (main.py games, then
# games/ examples). Imported in _rebuild_entries, after the radio is up.
# PEER copies: BDialFirmware/, BBoxFirmware/; CrowPanel5_Display/library.py
# BUILTIN_TAGS holds the same lists.

GAMES = (
    ("melody", "Melody", ("note_c", "note_d", "note_e", "note_f", "note_g",
                          "note_a", "note_b", "note_c_high", "rest", "erase",
                          "backspace", "double_length", "halve_length")),
    ("cooking", "Cooking", ("tomato", "milk", "cheese", "flour", "egg",
                            "butter", "sugar")),
    ("nfcsound", "NFC Sound", ("note_c", "note_d", "note_e", "note_f",
                               "note_g", "note_a", "note_b", "note_c_high")),
    ("freezedance", "Freeze Dance", ("caller", "player", "go", "freeze",
                                     "rejoin")),
    ("colorsays", "Color Says", ("caller", "turnblue", "turnyellow",
                                 "turnpurple", "turnwhite")),
    ("movemixer", "Move Mixer", ("move_jump", "move_spin", "move_wave",
                                 "move_freeze", "move_twice", "share")),
    ("echobeat", "Echo Beat", ()),
    ("picturemoves", "Picture Moves", ()),
)
