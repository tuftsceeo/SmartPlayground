"""Host side of H1: compare an h1_baseline log with the repo at a commit.
Usage: python3 h1_compare.py LOG wand|dial [COMMIT ...]"""
import hashlib, json, subprocess, sys

def blob(commit, path):
    r = subprocess.run(['git', 'show', f'{commit}:{path}'], capture_output=True)
    return r.stdout if r.returncode == 0 else None

def manifest(kind, commit):
    if kind == 'wand':
        m = json.loads(blob(commit, 'Bag3/Code/Wand Module/flash_bundle/flash_manifest.json'))
        return {'/' + f['device']: f['repo'] for f in m['files']}
    js = blob(commit, 'Bag3/Code/TeacherTools/BroadcastDial/BDialFirmware/manifest.js').decode()
    out = {}
    for line in js.splitlines():
        if "path: '" in line and 'remotePath' in line:
            p = line.split("path: '")[1].split("'")[0]
            rp = line.split("remotePath: '")[1].split("'")[0]
            out[rp] = 'Bag3/Code/TeacherTools/BroadcastDial/BDialFirmware/' + p
    return out

log, kind, commits = sys.argv[1], sys.argv[2], sys.argv[3:] or ['dbb274ea']
dev = {}
for line in open(log):
    if line.startswith('H1F '):
        parts = line.split()
        dev[parts[1]] = parts[-1]
man = manifest(kind, commits[0])
for dpath, rpath in sorted(man.items()):
    got = dev.get(dpath)
    res = []
    for c in commits:
        b = blob(c, rpath)
        res.append('-' if b is None else ('=' if hashlib.sha256(b).hexdigest() == got else 'x'))
    state = 'MISSING' if got is None else ' '.join(f'{c[:8]}{r}' for c, r in zip(commits, res))
    print(f'{dpath:32s} {state}')
extra = sorted(set(dev) - set(man))
print(f'files on device not in manifest: {len(extra)}')
for p in extra:
    print('  +', p)
