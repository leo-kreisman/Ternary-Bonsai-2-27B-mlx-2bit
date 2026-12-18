"""Mirror pinned official weights in verified 1 GiB release parts."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import requests

ROOT = Path(__file__).resolve().parents[1]
catalog = json.loads((ROOT / 'scripts/bonsai25-files.json').read_text())
variant = sys.argv[1]
entry = next(e for e in catalog['files'] if e['name'] == f'Ternary-Bonsai-2.5-27B-{variant}.gguf')
tag = 'bonsai-2.5-27b-' + variant.lower().replace('_', '-') + '-v1'
out = ROOT / '.mirror-bonsai25' / variant
out.mkdir(parents=True, exist_ok=True)
url = f"https://huggingface.co/{catalog['repo']}/resolve/{catalog['revision']}/{entry['name']}?download=true"
parts = []
whole = hashlib.sha256()
total = 0
size = 1024 ** 3
print('Downloading', entry['name'], flush=True)
# Write parts directly, avoiding a second full-size copy on the runner disk.
with requests.get(url, stream=True, timeout=(30, 180)) as response:
    response.raise_for_status()
    current = None
    try:
        for block in response.iter_content(8 * 1024 * 1024):
            if not block:
                continue
            if total == 0 and block[:4] != b'GGUF':
                raise RuntimeError('Invalid GGUF header')
            whole.update(block)
            total += len(block)
            while block:
                if current is None:
                    path = out / (entry['name'] + f'.part{len(parts)+1:03d}')
                    current = path.open('wb')
                    digest = hashlib.sha256()
                    count = 0
                piece, block = block[:size-count], block[size-count:]
                current.write(piece)
                digest.update(piece)
                count += len(piece)
                if count == size:
                    current.close()
                    parts.append(dict(name=path.name, bytes=count, sha256=digest.hexdigest()))
                    current = None
        if current is not None:
            current.close()
            parts.append(dict(name=path.name, bytes=count, sha256=digest.hexdigest()))
            current = None
    finally:
        if current is not None:
            current.close()
if total != entry['bytes'] or whole.hexdigest() != entry['sha256']:
    raise RuntimeError('Upstream whole-file checksum or size mismatch')
# Independently reread the written parts in order to verify reconstruction.
reconstructed = hashlib.sha256()
for part in parts:
    with (out / part['name']).open('rb') as handle:
        for block in iter(lambda: handle.read(8 * 1024 * 1024), b''):
            reconstructed.update(block)
if reconstructed.hexdigest() != entry['sha256']:
    raise RuntimeError('Reconstruction checksum mismatch')
manifest = dict(source=catalog['repo'], revision=catalog['revision'], **entry, parts=parts)
(out/'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
(out/'SHA256SUMS').write_text(''.join(p['sha256']+'  '+p['name']+'\n' for p in parts)+entry['sha256']+'  '+entry['name']+'\n')
for src, dest in [('scripts/reconstruct_bonsai25.py','reconstruct.py'), ('BONSAI-2.5-GGUF.md','DEPLOYMENT.md')]:
    (out/dest).write_bytes((ROOT/src).read_bytes())
for name in ['README.md','LICENSE','NOTICE.txt']:
    r = requests.get(f"https://huggingface.co/{catalog['repo']}/resolve/{catalog['revision']}/{name}", timeout=60)
    if r.status_code == 404 and name != 'README.md':
        # Existing upstream Apache license and notices are already vendored.
        (out/('UPSTREAM-'+name)).write_bytes((ROOT/name).read_bytes())
    else:
        r.raise_for_status()
        (out/('UPSTREAM-'+name)).write_bytes(r.content)
def gh(*args):
    return subprocess.check_output(['gh', *args], text=True, timeout=240)
existing = subprocess.run(['gh','release','view',tag], capture_output=True)
if existing.returncode:
    notes = f"Official {entry['name']} mirrored byte-for-byte. Download all numbered parts, manifest.json and reconstruct.py, then run python3 reconstruct.py. SHA256: {entry['sha256']}. Source revision: {catalog['revision']}. See DEPLOYMENT.md. File size is not runtime memory."
    gh('release','create',tag,'--draft','--title',f'Bonsai 2.5 27B {variant} GGUF','--notes',notes)
releases = json.loads(gh('api', f"repos/{os.environ['GH_REPO']}/releases?per_page=100"))
published = next(r for r in releases if r['tag_name'] == tag)
known = {a['name']: a for a in published['assets']}
for path in sorted(out.iterdir()):
    h = hashlib.sha256()
    with path.open('rb') as source:
        for block in iter(lambda: source.read(8*1024*1024), b''):
            h.update(block)
    previous = known.get(path.name, {})
    if previous.get('size') == path.stat().st_size and previous.get('digest') == 'sha256:'+h.hexdigest():
        print('Already verified remotely', path.name, flush=True)
        continue
    for attempt in range(3):
        try:
            gh('release','upload',tag,str(path),'--clobber')
            print('Uploaded',path.name,flush=True)
            break
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
            if attempt == 2:
                raise
            time.sleep(10)
assets = json.loads(gh('release','view',tag,'--json','assets'))['assets']
remote = {a['name']:a for a in assets}
for path in out.iterdir():
    if remote.get(path.name, {}).get('size') != path.stat().st_size:
        raise RuntimeError('Remote asset size mismatch: '+path.name)
gh('release','edit',tag,'--draft=false','--latest=false')
print('Published',tag,flush=True)
