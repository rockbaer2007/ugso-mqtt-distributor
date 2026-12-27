"""Create reproducible installer ZIP/tar.gz from tracked deliverable paths."""
import gzip
import hashlib
import io
import tarfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def build():
    version = (ROOT / 'VERSION').read_text().strip()
    name = f'ugso-mqtt-distributor-{version}'
    out = ROOT / 'dist'
    out.mkdir(exist_ok=True)
    files = [ROOT / f for f in ('VERSION', 'README.md', 'install.sh', 'uninstall.sh')]
    for folder in ('distributor', 'systemd', 'tests', 'docs', 'scripts'):
        files.extend(p for p in (ROOT / folder).rglob('*') if p.is_file() and '__pycache__' not in p.parts)
    files = sorted(files)
    with zipfile.ZipFile(out / f'{name}.zip', 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        for path in files:
            info = zipfile.ZipInfo(f'{name}/{path.relative_to(ROOT).as_posix()}', (2026, 1, 1, 0, 0, 0))
            info.external_attr = (0o100755 if path.suffix == '.sh' else 0o100644) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, path.read_bytes())
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode='w') as archive:
        for path in files:
            content = path.read_bytes()
            info = tarfile.TarInfo(f'{name}/{path.relative_to(ROOT).as_posix()}')
            info.size = len(content)
            info.mode = 0o755 if path.suffix == '.sh' else 0o644
            info.mtime = 0
            archive.addfile(info, io.BytesIO(content))
    (out / f'{name}.tar.gz').write_bytes(gzip.compress(buffer.getvalue(), mtime=0))
    sums = []
    for extension in ('zip', 'tar.gz'):
        path = out / f'{name}.{extension}'
        sums.append(f'{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}')
        print(f'{path.name}: {path.stat().st_size} bytes')
    (out / 'SHA256SUMS.txt').write_text('\n'.join(sums) + '\n', encoding='ascii')


if __name__ == '__main__':
    build()
