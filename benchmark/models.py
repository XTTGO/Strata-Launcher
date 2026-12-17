from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class RuntimePaths:
    root: Path
    launcher: Path
    python: Path
    server: Path
    reports: Path


@dataclass(frozen=True)
class ModelProfile:
    model_id: str
    model_name: str
    config_path: Path
    config_hash: str
    config_bytes: bytes
    config: dict[str, Any]
    port: int


@dataclass(frozen=True)
class ConfigSnapshot:
    model_id: str
    model_name: str
    source_path: Path
    source_hash: str
    path: Path
    config: dict[str, Any]
    port: int


def runtime_paths(root: Path | None = None) -> RuntimePaths:
    launcher = Path(__file__).resolve().parents[1]
    candidate = launcher.parent
    if root is None and not (candidate / "START-HERE.bat").is_file() and (candidate / "Strata" / "START-HERE.bat").is_file():
        candidate /= "Strata"
    strata_root = (root or Path(os.environ.get("STRATA_LAUNCHER_TEST_ROOT", candidate))).resolve()
    if (strata_root / "terminal" / "setup.py").is_file():
        strata_root /= "terminal"
    return RuntimePaths(
        root=strata_root,
        launcher=launcher,
        python=strata_root / ".venv" / "Scripts" / "python.exe",
        server=strata_root / "serve" / "server.py",
        reports=launcher / "reports",
    )


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _safe_id(value: str) -> str:
    value = re.sub(r"[^A-Za-z0-9._-]+", "-", value.strip()).strip("-.")
    return value.lower() or "model"


def _load_config(path: Path) -> tuple[bytes, dict[str, Any]]:
    raw = path.read_bytes()
    # utf-8-sig accepts both ordinary UTF-8 and BOM files.
    data = json.loads(raw.decode("utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError("configuration root is not an object")
    return raw, effective_config(data)


def _arg_groups(args: Any) -> list[list[str]]:
    groups: list[list[str]] = []
    for value in args if isinstance(args, list) else []:
        word = str(value)
        if word.startswith("--") or not groups:
            groups.append([word])
        else:
            groups[-1].append(word)
    return groups


def captured_args(config: dict[str, Any]) -> list[str]:
    """Follow strata_control.user_args.capture, including hand edits since the last stamp."""
    def by_flag(items):
        result = {}
        for group in _arg_groups(items):
            result.setdefault(group[0], []).append(group)
        return result

    mine = by_flag(config.get("user_args"))
    if isinstance(config.get("args_written"), list) and isinstance(config.get("args"), list):
        written = by_flag(config["args_written"])
        current = by_flag(config["args"])
        for flag, groups in current.items():
            if flag.startswith("--") and written.get(flag) != groups:
                mine[flag] = groups
        for flag in written.keys() - current.keys():
            mine.pop(flag, None)
    return [word for groups in mine.values() for group in groups for word in group]


def effective_config(config: dict[str, Any]) -> dict[str, Any]:
    result = dict(config)
    base = _arg_groups(config.get("args"))
    user = captured_args(config)
    overridden = {group[0] for group in _arg_groups(user) if group[0].startswith("--")}
    result["args"] = [word for group in base if group[0] not in overridden for word in group] + user
    # The snapshot is an independently controlled run config. Leaving user_args in
    # it would let the server override its context, memory and vision conditions.
    result.pop("user_args", None)
    result.pop("args_written", None)
    return result


NATIVE_LIMITS = {"qwen35moe": 262144, "inkling2_loop": 1048576, "qwen4exp_q4_lite": 1048576,
                 "inkling2": 1048576, "inkling2_loop_text": 1048576,
                 "hy4flash": 131072, "hy4-flash": 131072, "ling32": 262144}
CONTEXT_FLAGS = {
    "qwen4exp_q4_lite": ("--max-ctx", "--max-context", "--ctx"),
    "ling32": ("--ctx",),
    "hy4-flash": ("--context",),
}


def context_flag(config: dict[str, Any]) -> str:
    flags = CONTEXT_FLAGS.get(config.get("arch"), ("--max-context", "--max-ctx"))
    return next((flag for flag in flags if flag in (config.get("args") or [])), flags[0])


def qwen4_options(config: dict[str, Any]) -> dict[str, Any]:
    """Consult the installed build/engine gates, without starting a server or installing anything."""
    root = runtime_paths().root
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from strata_control import qwen4_family as family, qwen4_fit

    build = family.build_of_config(config)
    backend = config.get("backend")
    result = {"contexts": qwen4_fit.contexts_for(build)}
    if family.kv_flag_wanted(backend):
        result["kv"] = family.kv_choices(build, backend)
    result["parallel"] = [1]
    if (family.ENGINE_FILE_FLAGS["loop"] not in config["args"]
            and family.parallel_offered(build, backend, env=family.saved_route_env(config))):
        result["parallel"] = list(family.PARALLEL_CHOICES)
    return result


def native_limit(config: dict[str, Any]) -> int | None:
    if config.get("arch") == "qwen4exp_q4_lite":
        try:
            return max(qwen4_options(config)["contexts"])
        except (ImportError, AttributeError, OSError, ValueError, TypeError, KeyError):
            return 524288 if "--max-ctx" in config.get("args", []) else 1048576
    return NATIVE_LIMITS.get(config.get("arch"))


def is_qwen36_own_path(config: dict[str, Any]) -> bool:
    return config.get("arch") == "qwen35moe"


def discover_profiles(root: Path) -> list[ModelProfile]:
    profiles: list[ModelProfile] = []
    used_ids: set[str] = set()
    for path in sorted(root.glob("strata-*.json"), key=lambda p: p.name.lower()):
        if path.name.lower().endswith(".shared-settings.json"):
            continue
        try:
            raw, data = _load_config(path)
            if not data.get("exe") or not isinstance(data.get("args"), list) or not data.get("model_name"):
                continue
            # The config stem is stable and keeps deeply nested Windows report paths short.
            base = _safe_id(path.stem)
            model_id = base
            suffix = 2
            while model_id in used_ids:
                model_id = f"{base}-{suffix}"
                suffix += 1
            used_ids.add(model_id)
            profiles.append(
                ModelProfile(
                    model_id=model_id,
                    model_name=str(data["model_name"]),
                    config_path=path.resolve(),
                    config_hash=_sha256(raw),
                    config_bytes=raw,
                    config=data,
                    port=int(data.get("port", 8080)),
                )
            )
        except (OSError, ValueError, TypeError, json.JSONDecodeError):
            continue
    return profiles


def revalidate_profile(profile: ModelProfile) -> None:
    current = profile.config_path.read_bytes()
    if _sha256(current) != profile.config_hash:
        raise RuntimeError(f"模型配置在测试准备期间发生变化：{profile.config_path}")


def _set_arg(args: list[str], flag: str, value: str | None) -> None:
    try:
        idx = args.index(flag)
    except ValueError:
        idx = -1
    if value is None:
        if idx >= 0:
            del args[idx : min(idx + 2, len(args))]
        return
    if idx >= 0:
        if idx + 1 < len(args):
            args[idx + 1] = str(value)
        else:
            args.append(str(value))
    else:
        args.extend([flag, str(value)])


def _without_profile_save(args: list[str]) -> list[str]:
    safe: list[str] = []
    index = 0
    while index < len(args):
        item = args[index]
        if item == "--expert-profile-save":
            index += 2
        elif item.startswith("--expert-profile-save="):
            index += 1
        else:
            safe.append(item)
            index += 1
    return safe


def snapshot_profile(
    profile: ModelProfile,
    configs_dir: Path,
    port: int,
    round_number: int,
    overrides: dict[str, str | None] | None = None,
    variant_id: str | None = None,
    *,
    uniform_phase: str | None = None,
    uniform_slots: int = 1,
) -> ConfigSnapshot:
    revalidate_profile(profile)
    config = effective_config(json.loads(profile.config_bytes.decode("utf-8-sig")))
    if uniform_phase is not None:
        from .uniform import normalize_uniform_config
        config = normalize_uniform_config(config, phase=uniform_phase, slots=uniform_slots)
    config["port"] = int(port)
    args = _without_profile_save([str(x) for x in config.get("args", [])])
    if overrides and "--max-context" in overrides and uniform_phase is not None:
        # A selected context tier replaces the source tier's YaRN settings. With no
        # selected tier, retain the source model's complete context configuration.
        for flag in ("--rope-scaling", "--rope-scale", "--yarn-orig-ctx"):
            _set_arg(args, flag, None)
    if is_qwen36_own_path(config):
        forbidden = {"--kv", "--kv-resident", "--rope-scaling", "--rope-scale", "--yarn-orig-ctx", "--vision"}
        if forbidden.intersection(overrides or {}):
            raise ValueError("Qwen3.6 独立引擎不支持 KV、YaRN 或视觉参数覆盖")
        native_context = (overrides or {}).get("--max-context")
        if native_context is not None and int(native_context) > 262144:
            raise ValueError("Qwen3.6 独立引擎的上下文上限为 262144")
    limit = native_limit(config)
    if limit and overrides:
        # The generic tier builder adds Flash-Next's YaRN switches above 256K.
        # These models use their own context handling and KV settings.
        size = overrides.get("--max-context")
        if size is None or not 0 < int(size) <= limit:
            raise ValueError(f"当前模型仅支持 1 至 {limit} 的上下文长度")
        flag = context_flag(config)
        if config.get("arch") == "hy4-flash":
            config["env"] = {**(config.get("env") or {}), "HY4_FLASH_DIRECT_CONTEXT": str(size)}
        overrides = {flag: size}
    for flag, value in (overrides or {}).items():
        _set_arg(args, flag, value)
    config["args"] = args
    configs_dir.mkdir(parents=True, exist_ok=True)
    model_id = variant_id or profile.model_id
    if _safe_id(model_id) != model_id:
        raise ValueError("invalid model-tier result ID")
    phase_suffix = f"-{uniform_phase}" if uniform_phase in {"cache", "load"} else ""
    path = configs_dir / f"{model_id}-round-{round_number}{phase_suffix}.json"
    path.write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return ConfigSnapshot(
        model_id=model_id,
        model_name=profile.model_name,
        source_path=profile.config_path,
        source_hash=profile.config_hash,
        path=path,
        config=config,
        port=port,
    )


def profile_to_dict(profile: ModelProfile) -> dict[str, Any]:
    return {
        "model_id": profile.model_id,
        "model_name": profile.model_name,
        "config_path": str(profile.config_path),
        "config_hash": profile.config_hash,
        "port": profile.port,
        "exe": str(profile.config.get("exe", "")),
        "cwd": str(profile.config.get("cwd", "")),
    }

