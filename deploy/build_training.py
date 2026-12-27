"""Build the training release in a clean staging directory without editing web/."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'frontend/training-preview'))
from preview import page


def build(output):
    with tempfile.TemporaryDirectory() as folder:
        stage = Path(folder)
        for name in ('main.go', 'go.mod', 'seed.json'):
            shutil.copyfile(ROOT / name, stage / name)
        shutil.copytree(ROOT / 'web', stage / 'web')
        html = page(production=True).encode()
        (stage / 'web/index.html').write_bytes(html)
        sw = stage / 'web/sw.js'
        digest = hashlib.sha256(html).hexdigest()
        sw.write_bytes(sw.read_bytes().replace(b'yf-shell-1', b'yf-shell-' + digest[:12].encode()))
        print('HTML SHA256', digest)
        subprocess.run(['go', 'build', '-trimpath', '-o', str(stage / 'release'), '.'],
                       cwd=stage, check=True, env=dict(os.environ, GOOS='linux', GOARCH='amd64', CGO_ENABLED='0'))
        with output.open('xb') as dest:
            dest.write((stage / 'release').read_bytes())
        print('Linux SHA256', hashlib.sha256(output.read_bytes()).hexdigest())


if __name__ == '__main__':
    build(Path(sys.argv[1]))
