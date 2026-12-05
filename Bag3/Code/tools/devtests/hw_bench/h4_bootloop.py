"""H4 boot loop (host side). Resets a device N times and checks each boot reaches its main loop.
Usage: python3 h4_bootloop.py PORT wand|dial N LOG
Each cycle: `mpremote connect PORT reset` (plain), then read the port until the main-loop marker
or 45 s. Stops early on a beep line or if the port does not come back."""
import subprocess, sys, time
import serial

port, kind, n, logp = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
MARK = {'wand': b'"type": "identity"', 'dial': b'"type": "mode"'}[kind]
BAD = (b'Traceback', b'Guru Meditation', b'panic', b'Error', b'brownout')
log = open(logp, 'a')

def w(s):
    log.write(s + '\n'); log.flush(); print(s, flush=True)

ok = fail = 0
for i in range(1, n + 1):
    t0 = time.time()
    r = subprocess.run([sys.executable, '-m', 'mpremote', 'connect', port, 'reset'],
                       capture_output=True, timeout=150)
    tr = time.time() - t0
    seen = False; bad = []; beep = False; lines = 0; rst = ''
    t1 = time.time(); ser = None
    while time.time() - t1 < 45 and not seen:
        try:
            if ser is None:
                ser = serial.Serial(port, 115200, timeout=0.5, dsrdtr=False, rtscts=False)
            line = ser.readline()
        except (serial.SerialException, OSError):
            if ser:
                try: ser.close()
                except Exception: pass
            ser = None; time.sleep(0.5); continue
        if not line:
            continue
        lines += 1
        log.write('    %s\n' % line.decode('utf-8', 'replace').rstrip())
        if line.startswith(b'rst:'):
            rst = line.decode('utf-8', 'replace').split(',')[0]
        if MARK in line:
            seen = True
        if b'beep' in line.lower() or b'buzz' in line.lower():
            beep = True
        for b in BAD:
            if b in line:
                bad.append(b.decode())
    if ser:
        ser.close()
    tb = time.time() - t1
    if seen and not bad:
        ok += 1
    else:
        fail += 1
    w('H4 %s cycle=%d reset_rc=%d reset_s=%.1f marker=%s boot_s=%.1f lines=%d rst=%s bad=%s beep=%s' % (
        kind, i, r.returncode, tr, seen, tb, lines, rst or '-', ','.join(sorted(set(bad))) or '-', beep))
    if beep:
        w('H4 STOP: beep in log'); break
    if not seen and lines == 0:
        w('H4 STOP: no output after reset (port gone or device stalled)'); break
w('H4 %s summary ok=%d fail=%d of %d' % (kind, ok, fail, i))
