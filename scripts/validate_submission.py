#!/usr/bin/env python3
"""Local offline validator for Gemma 4 Developer Agent submissions.

Validates a submission directory against the competition constraints
specified in HARNESS_README.md without requiring GPU or external services.
"""

from __future__ import annotations

import argparse
import io
import os
import re
import sys
import zipfile
from pathlib import Path
from typing import Any

import yaml

ALLOWED_EXTENSIONS = frozenset({
    ".yaml", ".yml", ".md", ".txt", ".py", ".json", ".safetensors"
})

ALLOWED_MODEL_NAMES = frozenset({
    "gemma-4-31b-it-qat-w4a16-ct",
    "gemma-4-12b-it-qat-w4a16-ct",
    "gemma-4-e4b-it-qat-w4a16-ct",
    "gemma-4-e2b-it-qat-w4a16-ct",
})

MAX_SUBMISSION_SIZE_BYTES = 3 * 1024 * 1024 * 1024  # 3 GiB
MAX_INCLUDE_DEPTH = 10
ROOT_CONFIG_NAMES = ("agent.yaml", "agent.yml", "root_agent.yaml", "root_agent.yml")


class SandboxedYamlLoader(yaml.SafeLoader):
    """Safe YAML loader that resolves relative !include directives."""

    def __init__(self, stream: Any, base_dir: Path, depth: int = 0) -> None:
        super().__init__(stream)
        self.base_dir = base_dir
        self.depth = depth


def build_include_constructor(base_dir: Path, depth: int = 0):
    def include_constructor(loader: yaml.SafeLoader, node: yaml.Node) -> Any:
        if depth >= MAX_INCLUDE_DEPTH:
            raise ValueError(f"Exceeded maximum !include depth of {MAX_INCLUDE_DEPTH}")
        rel_path = loader.construct_scalar(node)
        target = (base_dir / rel_path).resolve()

        # Prevent directory traversal
        try:
            target.relative_to(base_dir.resolve())
        except ValueError:
            raise ValueError(f"Path traversal detected in !include: {rel_path}")

        if not target.is_file():
            raise FileNotFoundError(f"!include file not found: {rel_path} ({target})")

        ext = target.suffix.lower()
        if ext in (".md", ".txt"):
            return target.read_text(encoding="utf-8")
        elif ext in (".yaml", ".yml"):
            sub_loader_cls = type("SubLoader", (yaml.SafeLoader,), {})
            sub_loader_cls.add_constructor("!include", build_include_constructor(base_dir, depth + 1))
            return yaml.load(target.read_text(encoding="utf-8"), Loader=sub_loader_cls)
        else:
            raise ValueError(f"Unsupported !include file extension: {ext}")

    return include_constructor


def validate_submission_directory(agent_dir: Path) -> dict[str, Any]:
    agent_dir = agent_dir.resolve()
    print(f"[*] Validating submission directory: {agent_dir}")
    errors: list[str] = []

    if not agent_dir.is_dir():
        return {"valid": False, "errors": [f"Directory not found: {agent_dir}"]}

    # 1. Root config discovery
    root_configs = [name for name in ROOT_CONFIG_NAMES if (agent_dir / name).is_file()]
    if len(root_configs) == 0:
        errors.append(f"Missing root config. Expected one of: {ROOT_CONFIG_NAMES}")
        root_config = None
    elif len(root_configs) > 1:
        errors.append(f"Multiple root configs found: {root_configs}. Expected exactly one.")
        root_config = root_configs[0]
    else:
        root_config = root_configs[0]
        print(f"  [+] Found root config: {root_config}")

    # 2. File tree inspection (symlinks, extensions, total size)
    total_size = 0
    file_count = 0
    yaml_files: list[Path] = []

    for root, dirs, files in os.walk(agent_dir, followlinks=False):
        curr_path = Path(root)
        for d in dirs:
            dir_full = curr_path / d
            if dir_full.is_symlink():
                errors.append(f"Symlink directory forbidden: {dir_full.relative_to(agent_dir)}")
        for f in files:
            file_full = curr_path / f
            file_count += 1
            if file_full.is_symlink():
                errors.append(f"Symlink file forbidden: {file_full.relative_to(agent_dir)}")
                continue

            size = file_full.stat().st_size
            total_size += size
            ext = file_full.suffix.lower()
            if ext not in ALLOWED_EXTENSIONS:
                errors.append(f"Disallowed file extension '{ext}' on {file_full.relative_to(agent_dir)}")

            if ext in (".yaml", ".yml"):
                yaml_files.append(file_full)

    print(f"  [+] Files scanned: {file_count}, Total size: {total_size / (1024*1024):.2f} MiB")
    if total_size > MAX_SUBMISSION_SIZE_BYTES:
        errors.append(f"Total size {total_size} bytes exceeds maximum allowed 3 GiB.")

    # 3. Parse root agent and subagents
    declared_models: set[str] = set()

    for yf in yaml_files:
        try:
            loader_cls = type("YamlLoader", (yaml.SafeLoader,), {})
            loader_cls.add_constructor("!include", build_include_constructor(agent_dir))
            content = yaml.load(yf.read_text(encoding="utf-8"), Loader=loader_cls)
            if isinstance(content, dict) and "model" in content:
                model_name = str(content["model"]).strip()
                # strip provider prefix if present
                for prefix in ("openai/", "google/", "hosted_vllm/", "custom/"):
                    if model_name.startswith(prefix):
                        model_name = model_name[len(prefix):]
                declared_models.add(model_name)
        except Exception as exc:
            errors.append(f"YAML parsing error in {yf.relative_to(agent_dir)}: {exc}")

    print(f"  [+] Declared model(s): {sorted(declared_models)}")
    if len(declared_models) == 0:
        errors.append("No 'model' declared in any agent configuration.")
    elif len(declared_models) > 1:
        errors.append(f"Multiple models declared ({sorted(declared_models)}). Competition requires exactly ONE base model.")
    else:
        model = next(iter(declared_models))
        if model not in ALLOWED_MODEL_NAMES:
            errors.append(f"Model '{model}' is not in allowed list: {sorted(ALLOWED_MODEL_NAMES)}")

    # 4. Check eval_config.yaml if present
    eval_cfg_file = next((agent_dir / name for name in ("eval_config.yaml", "eval_config.yml") if (agent_dir / name).is_file()), None)
    if eval_cfg_file:
        try:
            ev_data = yaml.safe_load(eval_cfg_file.read_text(encoding="utf-8")) or {}
            ev_section = ev_data.get("evaluation", ev_data)
            print(f"  [+] Found eval_config: {ev_section}")
            max_time = ev_section.get("max_time_minutes")
            if max_time and float(max_time) > 60.0:
                errors.append(f"max_time_minutes ({max_time}) exceeds 60.0 min")
        except Exception as exc:
            errors.append(f"eval_config error: {exc}")

    # 5. Zip packaging test
    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for root, _, files in os.walk(agent_dir):
            for file in files:
                file_path = Path(root) / file
                archive_name = str(file_path.relative_to(agent_dir)).replace("\\", "/")
                zf.write(file_path, arcname=archive_name)

    with zipfile.ZipFile(zip_buffer, "r") as zf:
        test_res = zf.testzip()
        if test_res is not None:
            errors.append(f"Corrupt file in zip archive test: {test_res}")
        names = zf.namelist()
        if root_config and root_config not in names:
            errors.append(f"Root config {root_config} missing at archive root.")

    print(f"  [+] In-memory archive test passed: {len(names)} files, {len(zip_buffer.getvalue()) / 1024:.2f} KiB compressed.")

    valid = len(errors) == 0
    return {"valid": valid, "errors": errors, "declared_models": list(declared_models)}


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate Gemma 4 Developer Agent submission directory.")
    parser.add_argument("submission_dir", nargs="?", default="submission", help="Path to submission directory")
    args = parser.parse_args()

    sub_dir = Path(args.submission_dir)
    res = validate_submission_directory(sub_dir)
    if res["valid"]:
        print("\n[SUCCESS] Submission directory is fully compliant with competition constraints!\n")
        return 0
    else:
        print("\n[FAILURE] Submission validation failed with errors:")
        for err in res["errors"]:
            print(f"  - {err}")
        print()
        return 1


if __name__ == "__main__":
    sys.exit(main())
