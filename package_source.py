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
    files.extend(p for p in (root/directory).rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.suffix.lower() != ".pyc" and p.name not in {"av-18.1.1.tar.gz", "ffmpeg-8.1.3.tar.xz", "pyav-ffmpeg-build-8.1.3-1.tar.gz", "x264-b35605a.tar.bz2", "x265-4.3.tar.gz"} and "av-18.1.1" not in p.parts)
target=out/f"Eidos-{VERSION}-source.zip"
with ZipFile(target,"w",ZIP_DEFLATED,compresslevel=3,allowZip64=True) as archive:
    for file in sorted(set(files)):
        archive.write(file,f"Eidos-{VERSION}/"+file.relative_to(root).as_posix())
print(target)
