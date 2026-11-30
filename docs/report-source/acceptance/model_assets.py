"""Resolve native Astah figure exports by stable report model ID."""
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

from pypdf import PdfReader


ROOT = Path(__file__).resolve().parent


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def native_inventory(root=ROOT, *, allow_missing_exports=False):
    folder = root / "astah"
    path = folder / "models.json"
    if not path.is_file():
        return {}
    inventory = json.loads(path.read_text(encoding="utf-8"))
    expected = set(inventory)
    present = {p.stem for p in (root / "figures").glob("*.pdf")}
    if present - expected or (not allow_missing_exports and expected != present):
        raise ValueError("Astah inventory and vector output set differ")
    projects = set()
    for key, figure in inventory.items():
        export = root / "figures" / f"{key}.pdf"
        name = figure["project"]
        if Path(name).name != name or not name.endswith(".asta"):
            raise ValueError(f"{key}: expected a local Astah project")
        project = folder / name
        if name not in projects:
            with ZipFile(project) as container:
                if "EntityStore" not in container.namelist():
                    raise ValueError(f"{key}: no editable Astah model store")
            projects.add(name)
        if digest(project) != figure["project_sha256"] or (
            key in present and digest(export) != figure["pdf_sha256"]
        ):
            raise ValueError(f"{key}: native project or figure has changed")
    return inventory


def load_assets(keys, legacy):
    inventory = native_inventory(allow_missing_exports=True)
    if inventory and inventory.keys() != set(keys):
        raise ValueError("Native model IDs and report placements differ")
    lookup = {}
    for key in keys:
        standalone = ROOT / "figures" / f"{key}.pdf"
        if standalone.is_file():
            pages = PdfReader(standalone).pages
            if len(pages) != 1:
                raise ValueError(f"{key}: a native figure must be exactly one page")
            lookup[key] = pages[0]
        elif key in legacy:
            lookup[key] = legacy[key]
        else:
            raise ValueError(f"{key}: no native or legacy figure available")
    return lookup
