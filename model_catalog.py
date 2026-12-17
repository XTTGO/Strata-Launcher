"""Read the installed Strata setup catalog for launcher-only display names."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from urllib.parse import urlparse

from benchmark.models import captured_args, effective_config, qwen4_options, runtime_paths


def _publisher(spec: dict, model_spec: dict) -> str:
    source = str(model_spec.get("repo") or spec.get("hf") or "")
    if "/resolve/" in source:
        source = urlparse(source).path.lstrip("/").split("/resolve/", 1)[0]
    elif "://" in source:
        source = urlparse(source).path.lstrip("/")
    return source.split("/", 1)[0] if "/" in source else ""


def _source_label(family: str, model: str, spec: dict, model_spec: dict) -> str:
    publisher = _publisher(spec, model_spec)
    if family == "qwen" and publisher == "ISTA-DASLab" and "GSQ-RCO" in spec.get("file", "") and "ISTA-DASLab" in spec.get("by", ""):
        return "ISTA-DASLab GSQ-RCO"
    if family == "coder" and publisher == "ISTA-DASLab" and "GSQ-RCO" in spec.get("file", "") and "ISTA-DASLab" in spec.get("by", ""):
        return "ISTA-DASLab GSQ-RCO"
    if family == "swift" and publisher.lower() == "ukisai" and "GSQ-RCO" in spec.get("file", "") and "UkisAI" in spec.get("by", ""):
        return "UkisAI GSQ-RCO"
    if family == "unsloth" and publisher.lower() == "unsloth" and "Unsloth" in spec.get("by", ""):
        return "Unsloth"
    if family == "qwen36" and publisher.lower() == "unsloth" and "MTP-GGUF" in spec.get("hf", "") and "Unsloth" in spec.get("by", ""):
        return "Unsloth MTP"
    if family == "nvfp4" and model == "NVFP4" and model_spec.get("repo", "").endswith("NVFP4-GPTQ-Strata"):
        return "sergqwer GPTQ"
    if family == "nvfp4" and model == "NVFP4-NVIDIA" and model_spec.get("repo", "").endswith("NVIDIA-NVFP4-Strata"):
        return "NVIDIA; sergqwer conversion"
    return f"HF: {publisher}" if publisher else ""


def build_catalog(setup_module) -> list[dict[str, str]]:
    catalog = []
    for family, spec in setup_module.FAMILIES.items():
        for model, model_spec in setup_module.MODELS.items():
            if family not in model_spec.get("families", ("qwen", "swift")):
                continue
            name = f"{spec['name']}-{model.lower()}"
            source = _source_label(family, model, spec, model_spec)
            quant = "NVFP4" if family == "nvfp4" and model == "NVFP4-NVIDIA" and source == "NVIDIA; sergqwer conversion" else model
            title = spec["title"]
            if family == "nvfp4" and title.endswith(" (NVFP4)"):
                title = title[:-len(" (NVFP4)")]
            if source and title.endswith(f" ({source})"):
                label = f"{title} {quant}"
            else:
                label = f"{title} ({source}) {quant}" if source else name
            catalog.append({"model_name": name, "arch": "", "label": label})
    for family, spec in getattr(setup_module, "OWN_PATH_FAMILIES", {}).items():
        for model in spec["models"]:
            name = f"{spec['name']}-{model.lower()}"
            source = _source_label(family, model, spec, {})
            label = f"{spec['title']} ({source}) {model}" if source else name
            catalog.append({"model_name": name, "arch": str(spec.get("arch") or ""), "label": label})
    for key in ("INKLING", "HY4", "LING32", "QWEN4"):
        module = getattr(setup_module, key.lower() + "_family", None)
        for spec in getattr(setup_module, key + "_FAMILIES", {}).values():
            for model in spec["models"]:
                name = (module.model_key(model) if hasattr(module, "model_key")
                        else f"{spec['name']}-{model.lower()}")
                arch = spec["arch"]
                if key == "HY4" and model in getattr(getattr(setup_module, "hy4_gguf", None), "BUILDS", {}):
                    arch = "hy4-flash"
                catalog.append({"model_name": name, "arch": arch,
                                "label": f"{spec['title']} {model}"})
    return catalog


def profile_info(path: Path) -> dict:
    """Resolve the selected config afresh. Catalog entries are not per-install settings."""
    cfg = json.loads(path.read_text(encoding="utf-8-sig"))
    from strata_control import user_args

    mine = user_args.capture(cfg) if hasattr(user_args, "capture") else captured_args(cfg)
    effective = user_args.merge(cfg["args"], mine) if hasattr(user_args, "merge") else effective_config(cfg)["args"]
    profile = {"args": effective, "user_args": mine}
    cfg = {**cfg, "args": effective}
    arch = cfg.get("arch")
    try:
        if arch == "qwen4exp_q4_lite":
            from serve import qwen4_kind
            profile.update(qwen4_options(cfg))
            profile["effort"] = qwen4_kind.effort_default({**cfg, "reasoning_effort": None}) or "high"
        elif arch == "ling32":
            from serve import ling32_kind
            profile["effort"] = ling32_kind.config_effort({**cfg, "reasoning_effort": None})
        elif arch in ("inkling2_loop", "inkling2", "inkling2_loop_text"):
            from serve import inkling_dialect
            profile["effort"] = inkling_dialect.normalize_effort(None)
        elif arch == "qwen35moe":
            from serve.server_parts import http_api
            mtp = effective[effective.index("--mtp") + 1] if "--mtp" in effective[:-1] else "0"
            profile["greedy"] = http_api.mtp_greedy_default(arch, str(mtp).lower() not in ("off", "0", "false"))
    except (ImportError, AttributeError, KeyError, TypeError, OSError, ValueError) as exc:
        profile["warning"] = str(exc)
    return profile


def component_info(path: Path) -> dict[str, str]:
    """Resolve the installed component without downloading. The server verifies hashes at start."""
    from strata_control import engine_component as ec

    try:
        cfg = json.loads(path.read_text(encoding="utf-8-sig"))
        root = path.parent
        components = root / "components" if (root / "portable/Strata/settings.json").is_file() else None
        exe = Path(ec.expand(cfg["exe"], cfg, root=components, full=False))
        build = exe.with_name("BUILD.json")
        version = json.loads(build.read_text(encoding="utf-8-sig")).get("version", "") if build.exists() else ""
        return {"path": str(exe), "version": version}
    except (OSError, ValueError, ec.EngineMissing, ec.EngineIntegrityError) as exc:
        return {"error": str(exc)}


if __name__ == "__main__":
    sys.path.insert(0, str(runtime_paths().root))
    import setup

    if sys.argv[1:2] == ["--component"]:
        result = component_info(Path(sys.argv[2]))
    elif sys.argv[1:2] == ["--profile"]:
        result = profile_info(Path(sys.argv[2]))
    else:
        result = build_catalog(setup)
    print(json.dumps(result, ensure_ascii=True))
