import argparse
import importlib
import json
import os
import sys
import tarfile
import tempfile
from pathlib import Path

from agency_logger import AgencyLogger


MODULE_BY_COMPONENT = {
    "orchestrator": "setup_orchestrator",
    "policy_engine": "setup_policy_engine",
    "knowledge_base": "setup_knowledge_base",
    "customers": "setup_customers",
    "gateways": "setup_gateways",
}


def _sha256(file_path: Path) -> str:
    import hashlib

    digest = hashlib.sha256()
    with file_path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(8192), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _parse_sha256_file(sha_file: Path) -> str:
    content = sha_file.read_text(encoding="utf-8").strip()
    if not content:
        raise ValueError("empty checksum file")
    return content.split()[0]


def _choose_profile(profile_arg: str | None) -> str:
    if profile_arg in {"dev", "prod"}:
        return profile_arg

    AgencyLogger.log("installer", "select install profile", "action", "dev or prod")
    selected = input("Install profile [dev/prod] (default: dev): ").strip().lower() or "dev"
    if selected not in {"dev", "prod"}:
        AgencyLogger.log("installer", "invalid profile, defaulting to dev", "warn", selected)
        return "dev"
    return selected


def _find_manifest(project_root: Path, profile: str, manifest_arg: str | None) -> Path:
    if manifest_arg:
        path = Path(manifest_arg).expanduser().resolve()
        if not path.is_file():
            raise FileNotFoundError(f"manifest not found: {path}")
        return path

    candidates = [
        project_root / "package" / f"{profile}.json",
        project_root / "packaging" / "manifests" / f"{profile}.json",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(f"no manifest found for profile: {profile}")


def _find_artifact(project_root: Path, profile: str, artifact_arg: str | None) -> Path:
    if artifact_arg:
        path = Path(artifact_arg).expanduser().resolve()
        if not path.is_file():
            raise FileNotFoundError(f"artifact not found: {path}")
        return path

    package_dir = project_root / "package"
    candidates = sorted(package_dir.glob(f"soft-agency-*-{profile}.tar.gz"))
    if candidates:
        return candidates[-1]

    artifact_dir = project_root / "packaging" / "artifacts"
    candidates = sorted(artifact_dir.glob(f"soft-agency-*-{profile}.tar.gz"))
    if candidates:
        return candidates[-1]

    raise FileNotFoundError(f"artifact not found for profile: {profile}")


def _load_manifest(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as stream:
        return json.load(stream)


def _extract_artifact(artifact_path: Path, extract_dir: Path) -> Path:
    with tarfile.open(artifact_path, "r:gz") as archive:
        archive.extractall(path=extract_dir)
    return extract_dir


def _install_python_dependencies(destination_root: Path, manifest: dict, installed_components: list[str]) -> bool:
    module = importlib.import_module("setup_environment")
    if not hasattr(module, "run"):
        AgencyLogger.log("setup_environment", "function 'run' missing", "error")
        return False
    return bool(module.run(destination_root, manifest=manifest, installed_components=installed_components))


def _validate_manifest_paths(destination_root: Path, manifest: dict, installed_components: list[str]) -> bool:
    missing = []
    for component_name in installed_components:
        component = manifest.get("components", {}).get(component_name, {})
        for rel_path in component.get("validate_paths", []):
            candidate = destination_root / rel_path
            if not candidate.exists():
                missing.append(str(candidate))

    if missing:
        for item in missing:
            AgencyLogger.log("system_check", "missing required artifact", "error", item)
        AgencyLogger.log("system_check", "manifest validation failed", "error")
        return False

    AgencyLogger.log("system_check", "manifest validation passed", "success")
    return True


def _run_component(component_name: str, manifest: dict, source_root: Path, destination_root: Path) -> bool:
    component_manifest = manifest.get("components", {}).get(component_name)
    if component_manifest is None:
        AgencyLogger.log(component_name, "component not declared in manifest", "error")
        return False

    module_name = MODULE_BY_COMPONENT.get(component_name)
    if module_name is None:
        module_name = "file_installer"

    try:
        module = importlib.import_module(module_name)
    except Exception as error:
        AgencyLogger.log(component_name, f"module import failed: {error}", "error")
        return False

    if not hasattr(module, "run"):
        AgencyLogger.log(component_name, "function 'run' missing", "error", module_name)
        return False

    return bool(module.run(destination_root, component_manifest=component_manifest, source_root=source_root))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Install soft-agency from artifact using manifest-driven flow")
    parser.add_argument("--destination", help="Destination root (defaults to ~/soft-agency)")
    parser.add_argument("--profile", choices=["dev", "prod"], help="Install profile")
    parser.add_argument("--manifest", help="Path to manifest json")
    parser.add_argument("--artifact", help="Path to artifact tar.gz")
    return parser.parse_args()

def main():
    args = parse_args()
    script_dir = Path(__file__).parent.absolute()
    project_root = script_dir.parent
    destination_root = Path(args.destination).expanduser() if args.destination else (Path.home() / "soft-agency")
    destination_root.mkdir(parents=True, exist_ok=True)

    if str(script_dir) not in sys.path:
        sys.path.append(str(script_dir))

    AgencyLogger.log("system", "starting installation", "start", f"target: {destination_root}")

    all_ok = True

    try:
        profile = _choose_profile(args.profile)
        AgencyLogger.log("installer", "install profile selected", "success", profile)

        AgencyLogger.log("installer", "loading manifest", "action", profile)
        manifest_path = _find_manifest(project_root, profile, args.manifest)
        manifest = _load_manifest(manifest_path)
        AgencyLogger.log("installer", "manifest loaded", "success", str(manifest_path))

        AgencyLogger.log("installer", "resolving install artifact", "action", profile)
        artifact_path = _find_artifact(project_root, profile, args.artifact)
        AgencyLogger.log("installer", "artifact selected", "success", str(artifact_path))

        sha_path = artifact_path.with_suffix(artifact_path.suffix + ".sha256")
        AgencyLogger.log("installer", "verifying artifact checksum", "action", str(sha_path))
        expected = _parse_sha256_file(sha_path)
        actual = _sha256(artifact_path)
        if expected != actual:
            AgencyLogger.log("installer", "checksum verification failed", "error", f"expected {expected} got {actual}")
            all_ok = False
            raise RuntimeError("artifact checksum mismatch")
        AgencyLogger.log("installer", "artifact checksum verified", "success")

        with tempfile.TemporaryDirectory(prefix="soft-agency-install-") as tmp_dir:
            extracted_root = Path(tmp_dir) / "artifact"
            extracted_root.mkdir(parents=True, exist_ok=True)

            AgencyLogger.log("installer", "extracting artifact", "action", str(extracted_root))
            _extract_artifact(artifact_path, extracted_root)
            AgencyLogger.log("installer", "artifact extracted", "success")

            install_order = manifest.get("install_order", [])
            if not install_order:
                AgencyLogger.log("installer", "manifest install_order is empty", "error")
                all_ok = False
            installed_components: list[str] = []

            for component_name in install_order:
                component = manifest.get("components", {}).get(component_name, {})
                if component.get("enabled_by_default", True) is False:
                    AgencyLogger.log(component_name, "component disabled by manifest", "skip")
                    continue

                AgencyLogger.log(component_name, "starting component install", "action")
                result = _run_component(component_name, manifest, extracted_root, destination_root)
                if result:
                    installed_components.append(component_name)
                    AgencyLogger.log(component_name, "component installed", "success")
                else:
                    all_ok = False
                    AgencyLogger.log(component_name, "component installation failed", "error")

            if all_ok:
                AgencyLogger.log("setup_environment", "resolving dependency phase", "action")
                if not _install_python_dependencies(destination_root, manifest, installed_components):
                    all_ok = False

            if all_ok:
                AgencyLogger.log("system_check", "running post-install validation", "action")
                if not _validate_manifest_paths(destination_root, manifest, installed_components):
                    all_ok = False

    except Exception as error:
        all_ok = False
        AgencyLogger.log("installer", f"critical failure: {error}", "error")

    final_level = "end" if all_ok else "error"
    final_message = "installation finished" if all_ok else "installation finished with errors"
    AgencyLogger.log("system", final_message, final_level)
    if not all_ok:
        sys.exit(1)

if __name__ == "__main__":
    current_dir = os.path.dirname(os.path.abspath(__file__))
    if current_dir not in sys.path:
        sys.path.append(current_dir)
    main()