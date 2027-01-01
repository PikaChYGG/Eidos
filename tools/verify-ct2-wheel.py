"""Reject unexpected native runtime dependencies in the CPU wheel."""
import sys
from pathlib import Path
from zipfile import ZipFile
import pefile

banned = ("libiomp", "libomp", "vcomp", "cudnn", "cublas", "cudart", "mkl")
wheel = Path(sys.argv[1])
with ZipFile(wheel) as archive:
    names = archive.namelist()
    assert any(n.endswith("ctranslate2.dll") for n in names), "Missing CTranslate2 DLL"
    for name in names:
        if name.lower().endswith((".dll", ".pyd")):
            assert not any(b in name.lower() for b in banned), name
            pe = pefile.PE(data=archive.read(name), fast_load=True)
            pe.parse_data_directories(directories=[
                pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"],
                pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_DELAY_IMPORT"],
            ])
            for table in ("DIRECTORY_ENTRY_IMPORT", "DIRECTORY_ENTRY_DELAY_IMPORT"):
                for entry in getattr(pe, table, []):
                    dep = entry.dll.decode().lower()
                    assert not any(b in dep for b in banned), f"{name}: {dep}"
            pe.close()
print("CPU wheel native dependency check passed.")
