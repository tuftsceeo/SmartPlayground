# Old-style wand backup, 2026-12-03

Every file read off an old-style Bag3 wand (MAC B4:3A:45:80:A1:C4, MicroPython 1.27.0) before any
update. `files/` mirrors the device root; hashes and the device listing are in `device_info.txt`.
All 36 copied files matched the on-device sha256.

`files/encrypted_key.txt` is kept out of git (see `.gitignore`) because it looks like a credential.
It exists only in the local working copy where the backup was made.
