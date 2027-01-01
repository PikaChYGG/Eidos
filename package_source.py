"""Create the source archive shipped with the installer."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from app_version import VERSION
root=Path(__file__).resolve().parent
out=root/"release_artifacts"
out.mkdir(exist_ok=True)
files=[]
for pattern in ("*.py","*.spec","*.iss","*.ps1","*.txt","*.md","LICENSE","NOTICE"):
    files.extend(root.glob(pattern))
for directory in ("assets","licenses","third_party_sources","tools",".github","vendor_wheels"):
    files.extend(p for p in (root/directory).rglob("*") if p.is_file())
target=out/f"Eidos-{VERSION}-source.zip"
with ZipFile(target,"w",ZIP_DEFLATED,compresslevel=3,allowZip64=True) as archive:
    for file in sorted(set(files)):
        archive.write(file,f"Eidos-{VERSION}/"+file.relative_to(root).as_posix())
print(target)
