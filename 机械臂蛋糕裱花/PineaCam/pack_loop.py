"""Bundle the offline player with the same art as the live player."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

base = Path(__file__).resolve().parent
(base / "应用包").mkdir(exist_ok=True)
with ZipFile(base / "应用包/cream_loop_v1.0.0.zip", "w", ZIP_DEFLATED) as archive:
    for source in ("cream_loop/main.py", "cream_loop/app.yaml",
                   "cream_face/face.py", "cream_face/icon.png"):
        archive.write(base / source, "cream_loop/" + Path(source).name)
