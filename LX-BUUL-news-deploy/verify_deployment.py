"""Verify published bytes against the local deployment; never print article data."""
import hashlib
import os
import time
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

FILES = ('index.html', 'data.json')
MAX_BYTES = 30_000_000

def verify_once(base, root=Path('site')):
    parsed = urlsplit(base)
    if parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError('Invalid deployment URL')
    for name in FILES:
        with (root / name).open('rb') as f:
            expected = f.read(MAX_BYTES + 1)
        if len(expected) > MAX_BYTES:
            raise ValueError('Local file exceeds verification limit')
        url = base.rstrip('/') + '/' + name + '?verify=' + str(time.time_ns())
        with urlopen(Request(url, headers={'Cache-Control': 'no-cache', 'User-Agent': 'LX-Radar-deploy-check'}), timeout=15) as response:
            actual = response.read(MAX_BYTES + 1)
        if len(actual) > MAX_BYTES or hashlib.sha256(actual).digest() != hashlib.sha256(expected).digest():
            return False
    return True

def verify(base, root=Path('site'), attempts=6, delay=10):
    for i in range(attempts):
        try:
            if verify_once(base, root):
                return True
        except (OSError, ValueError):
            pass
        if i + 1 < attempts:
            time.sleep(delay)
    return False

if __name__ == '__main__':
    if not verify(os.environ.get('RADAR_DEPLOYED_URL', '')):
        raise SystemExit('Published file verification failed; deployment may already be live. Check Pages and rerun verification.')
    print('Published HTML and JSON match local deployment: PASS')
