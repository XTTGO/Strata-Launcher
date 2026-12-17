"""Inspect a local GGUF or Inkling folder against the installed Strata setup model table."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from benchmark.models import runtime_paths


def inspect_folder(folder: Path) -> dict[str, object]:
    root = runtime_paths().root
    sys.path.insert(0, str(root))
    import setup

    if not folder.is_dir():
        raise ValueError("Local model directory does not exist")
    ggufs = [path for path in folder.iterdir() if path.is_file() and path.suffix.lower() == ".gguf"
             and not path.name.lower().startswith("mmproj")]
    # Native Inkling packs have no GGUF first shard. Use the installed release's pins.
    inkling = getattr(setup, "inkling_family", None)
    packs = {}
    for family, spec in getattr(setup, "INKLING_FAMILIES", {}).items():
        for model in spec["models"]:
            path = folder / inkling.build_file(model)
            if path.is_file():
                packs[(family, model)] = path
    if packs:
        if len(packs) != 1:
            raise ValueError("Found multiple supported models in one directory")
        (family, model), path = next(iter(packs.items()))
        if any(other != path for other in ggufs):
            raise ValueError("The directory contains other GGUF model files")
        size, sha = inkling.FILES[path.name]
        if path.stat().st_size != size:
            raise ValueError(f"Model size mismatch for {path.name}: expected {size} bytes")
        if sha:
            import hashlib

            digest = hashlib.sha256()
            with path.open("rb") as stream:
                for chunk in iter(lambda: stream.read(4 << 20), b""):
                    digest.update(chunk)
            if digest.hexdigest() != sha:
                raise ValueError(f"SHA-256 mismatch for {path.name}")
        return {"family": family, "model": model, "shards": 1,
                "filenames": [path.name], "sha256_pending": False}
    if not ggufs:
        raise ValueError("No GGUF or supported Inkling model files found in the selected directory")
    choices = set(choice for path in ggufs if (choice := setup.gguf_choice(path.name)))
    multi_families = getattr(setup, "MULTI_FILE_FAMILIES", {})
    matches = {}
    for family, spec in multi_families.items():
        for model, meta in spec["models"].items():
            hits = sum(1 for path in ggufs if path.name in meta["shards"])
            if hits:
                matches[(family, model)] = hits
    if matches:
        best = max(matches.values())
        winners = [key for key, hits in matches.items() if hits == best]
        choices.update(winners)                 # several sets with the same count stay ambiguous on purpose
    for family, spec in getattr(setup, "OWN_PATH_FAMILIES", {}).items():
        for model in spec["models"]:
            if any(path.name == spec["file"].format(q=model) for path in ggufs):
                choices.add((family, model))
    choices = sorted(choices)
    if not choices:
        raise ValueError("No GGUF filename matches a model supported by this Strata setup version")
    if len(choices) != 1:
        raise ValueError("Found multiple supported models in one directory; select a directory with one model")
    family, model = choices[0]
    if family in multi_families:
        meta = multi_families[family]["models"][model]
        shards = [folder / name for name in meta["shards"]]
        missing = [path.name for path in shards if not path.is_file()]
        if missing:
            raise ValueError("Missing GGUF shards: " + ", ".join(missing[:3]))
        pinned = multi_families[family].get("sha256", {})
        for path in shards:
            expected = pinned.get(path.name)
            if expected and path.stat().st_size != expected[0]:
                raise ValueError(f"GGUF size mismatch for {path.name}: expected {expected[0]} bytes")
        return {"family": family, "model": model, "shards": len(shards),
                "filenames": [path.name for path in shards], "sha256_pending": True}
    if family in getattr(setup, "OWN_PATH_FAMILIES", {}):
        spec = setup.OWN_PATH_FAMILIES[family]
        path = folder / spec["file"].format(q=model)
        expected_size = spec["sha256"][path.name][0]
        if path.stat().st_size != expected_size:
            raise ValueError(f"GGUF size mismatch for {path.name}: expected {expected_size} bytes")
        shards = [path]
    else:
        shards = setup.gguf_dir_shards(folder, setup.FAMILIES[family], model)
        setup.check_shards(shards)
    unexpected = sorted(path.name for path in ggufs if path not in shards)
    if unexpected:
        raise ValueError("The directory contains other GGUF model files: " + ", ".join(unexpected[:3]))
    return {"family": family, "model": model, "shards": len(shards),
            "filenames": [path.name for path in shards], "sha256_pending": family in getattr(setup, "OWN_PATH_FAMILIES", {})}


if __name__ == "__main__":
    try:
        print(json.dumps(inspect_folder(Path(sys.argv[1])), ensure_ascii=False))
    except (IndexError, ValueError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(2) from None
