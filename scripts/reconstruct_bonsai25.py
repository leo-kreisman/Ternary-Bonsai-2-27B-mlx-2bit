"""Reconstruct one release's GGUF, checking parts and final SHA256."""
import hashlib
import json
from pathlib import Path

root = Path(__file__).resolve().parent
m = json.loads((root/'manifest.json').read_text())
target = root/m['name']
temporary = target.with_suffix('.gguf.tmp')
whole = hashlib.sha256()
total = 0
with temporary.open('wb') as output:
    for p in m['parts']:
        digest = hashlib.sha256()
        count = 0
        with (root/p['name']).open('rb') as source:
            for block in iter(lambda: source.read(8*1024*1024), b''):
                output.write(block)
                digest.update(block)
                whole.update(block)
                count += len(block)
        if count != p['bytes'] or digest.hexdigest() != p['sha256']:
            raise RuntimeError('Corrupt part: '+p['name'])
        total += count
if total != m['bytes'] or whole.hexdigest() != m['sha256']:
    raise RuntimeError('Final checksum mismatch')
temporary.replace(target)
print('Verified:', target)
