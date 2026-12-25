"""Empacota somente os arquivos públicos do CTI e registra seus digests."""
from pathlib import Path
from hashlib import sha256
import argparse
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PUBLIC_DIRS = {'assets', 'data', 'docs', 'frontend', 'scripts', 'sql', 'src', 'tests'}
PUBLIC_ROOT = {
    '.gitignore', '.nojekyll', 'README.md', 'index.html', 'backend.py', 'run.py',
    'requirements.txt', 'Corporate_Turnaround_Intelligence_Colab.ipynb',
}

def public_files():
    for p in sorted(ROOT.rglob('*')):
        rel = p.relative_to(ROOT)
        if not p.is_file() or p.is_symlink():
            continue
        if p.name in {'SHA256SUMS.txt'}:
            continue
        if any(part.startswith('.') or part == '__pycache__' for part in rel.parts):
            if rel.as_posix() not in PUBLIC_ROOT:
                continue
        if p.suffix in {'.pyc', '.pyo', '.tmp', '.log', '.zip'} or p.name.endswith(('-wal', '-shm', '-journal')):
            continue
        if len(rel.parts) == 1 and rel.name in PUBLIC_ROOT or len(rel.parts) > 1 and rel.parts[0] in PUBLIC_DIRS:
            yield p

def package(destination):
    files = list(public_files())
    if not files:
        raise RuntimeError('Nenhum arquivo público encontrado.')
    sums = ROOT / 'SHA256SUMS.txt'
    sums.write_text(''.join(f'{sha256(p.read_bytes()).hexdigest()}  {p.relative_to(ROOT).as_posix()}\n' for p in files), encoding='utf-8')
    destination = destination.resolve()
    if destination.is_relative_to(ROOT):
        raise ValueError('Use destino externo à pasta do projeto.')
    destination.parent.mkdir(parents=True, exist_ok=True)
    expected = files + [sums]
    with zipfile.ZipFile(destination, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for p in expected:
            archive.write(p, 'Corporate_Turnaround_Intelligence/' + p.relative_to(ROOT).as_posix())
    with zipfile.ZipFile(destination) as archive:
        assert archive.testzip() is None
        assert len(archive.namelist()) == len(expected)
        for p in expected:
            key = 'Corporate_Turnaround_Intelligence/' + p.relative_to(ROOT).as_posix()
            assert sha256(archive.read(key)).digest() == sha256(p.read_bytes()).digest(), key
    print(f'{destination.name}: {len(expected)} arquivos; {destination.stat().st_size:,} bytes')
    print(f'SHA-256: {sha256(destination.read_bytes()).hexdigest()}')

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    package(parser.parse_args().destination)
