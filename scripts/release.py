"""Package a fresh public build without publishing it."""
from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile, ZIP_DEFLATED
from shutil import copyfile

root = Path(__file__).resolve().parents[1]
site = root / "client/out"
out = root / "dist"
out.mkdir(exist_ok=True)
local = out / "lyra-local.zip"
public = out / "lyra-site.zip"
copyfile(site / local.name, local)
with ZipFile(public, "w", ZIP_DEFLATED) as archive:
    for path in sorted(site.rglob("*")):
        if path.is_file():
            archive.write(path, path.relative_to(site))
checks = []
for path, required in [(local, {"lyra/compose.yaml", "lyra/START.md", "lyra/server/app/api/models.py"}),
                       (public, {"index.html", local.name, "LICENSE.txt"})]:
    with ZipFile(path) as archive:
        if archive.testzip() or not required.issubset(archive.namelist()):
            raise SystemExit(f"Incomplete release: {path}")
        for name in archive.namelist():
            if Path(name).name.startswith(".env") or name.endswith((".db", ".sqlite", ".pem")):
                raise SystemExit(f"Unexpected file: {name}")
    checks.append(f"{sha256(path.read_bytes()).hexdigest()}  {path.name}\n")
(out / "SHA256SUMS").write_text("".join(checks))
