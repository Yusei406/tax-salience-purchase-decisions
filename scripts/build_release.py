"""Package only reviewable source, documentation and aggregates; never raw data."""
import argparse
from pathlib import Path
import subprocess
from zipfile import ZipFile, ZIP_DEFLATED

root=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('destination',type=Path)
args=parser.parse_args()
files=subprocess.check_output(['git','ls-files','-z'],cwd=root).decode().split('\0')
files=[p for p in files if p]
for name in files:
    assert not name.startswith(('data/raw/','data/processed/','.venv/'))
    assert not name.endswith(('.dta','.do','.rtf','.pdf','.xlsx','.zip','.pyc'))
    assert not Path(name).is_absolute()
args.destination.parent.mkdir(parents=True,exist_ok=True)
with ZipFile(args.destination,'w',ZIP_DEFLATED,compresslevel=9) as z:
    for name in files:
        z.write(root/name,arcname=f'{root.name}/{name}')
print(f'Packaged {len(files)} files; {args.destination.stat().st_size:,} bytes')
