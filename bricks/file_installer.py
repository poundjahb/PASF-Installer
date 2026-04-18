from pathlib import Path
from shutil import copy2
import hashlib
import fnmatch

from agency_logger import AgencyLogger


def _project_root() -> Path:
	"""Return installer project root based on this file location."""
	return Path(__file__).resolve().parent.parent


def _resolve_source_from_filename(filename: str, module: str, source_root: Path | None = None):
	"""Find a source template by filename under src/ recursively."""
	src_root = source_root or (_project_root() / "src")
	if not src_root.exists():
		AgencyLogger.log(module, "source directory missing", "error", str(src_root))
		return None

	matches = list(src_root.rglob(filename))
	if len(matches) == 0:
		AgencyLogger.log(module, "source template not found", "error", filename)
		return None
	if len(matches) > 1:
		AgencyLogger.log(module, "ambiguous source template filename", "error", filename)
		return None

	return matches[0]


def _file_sha256(file_path: Path) -> str:
	"""Return SHA-256 hash for a file using chunked reads."""
	digest = hashlib.sha256()
	with file_path.open("rb") as stream:
		for chunk in iter(lambda: stream.read(8192), b""):
			digest.update(chunk)
	return digest.hexdigest()


def _same_content(source: Path, destination: Path) -> bool:
	"""Fast compare using size first, then hash if needed."""
	if source.stat().st_size != destination.stat().st_size:
		return False
	return _file_sha256(source) == _file_sha256(destination)


def ensure_file_installed(source_file, destination_file, module="file_installer"):
	"""
	Ensure destination file matches source file content.

	Behavior:
	1. If destination does not exist, copy source to destination.
	2. If destination exists and content differs, replace destination.
	3. If destination exists and content is identical, do nothing.

	Returns True on success, False on failure.
	"""
	source = Path(source_file)
	destination = Path(destination_file)

	try:
		if not source.exists() or not source.is_file():
			AgencyLogger.log(module, "source file missing", "error", str(source))
			return False

		destination.parent.mkdir(parents=True, exist_ok=True)

		if not destination.exists():
			copy2(source, destination)
			AgencyLogger.log(module, "file installed", "success", f"{source} -> {destination}")
			return True

		if _same_content(source, destination):
			AgencyLogger.log(module, "file already up to date", "info", str(destination))
			return True

		copy2(source, destination)
		AgencyLogger.log(module, "file updated", "success", f"replaced: {destination}")
		return True

	except Exception as error:
		AgencyLogger.log(module, f"file installation failed: {error}", "error")
		return False


def install_from_src(filename, destination_file, module="file_installer"):
	"""
	Install/update destination from src/ by template filename.

	Use this when a brick knows only the template filename and destination path.
	"""
	source = _resolve_source_from_filename(filename, module)
	if source is None:
		return False
	return ensure_file_installed(source, destination_file, module)


def _normalized_globs(patterns):
	if patterns is None:
		return []
	return [str(pattern).replace("\\", "/") for pattern in patterns]


def _matches_any(path_value: str, patterns) -> bool:
	for pattern in patterns:
		if fnmatch.fnmatch(path_value, pattern):
			return True
		if pattern.startswith("**/") and fnmatch.fnmatch(path_value, pattern[3:]):
			return True
	return False


def _iter_source_files(source_dir: Path):
	for path in source_dir.rglob("*"):
		if path.is_file():
			yield path


def deploy_component(source_root: Path, destination_root: Path, component_manifest: dict, module="file_installer"):
	"""
	Deploy files from extracted artifact using manifest include/exclude rules.

	Rules:
	- include empty -> copy all files under source_dir except excluded files.
	- include non-empty -> copy only files matching at least one include pattern.
	- exclude always wins over include.
	"""
	source_dir = source_root / component_manifest.get("source_dir", "")
	target_dir = destination_root / component_manifest.get("target_dir", "")

	if not source_dir.exists() or not source_dir.is_dir():
		AgencyLogger.log(module, "source directory missing", "error", str(source_dir))
		return False

	include_patterns = _normalized_globs(component_manifest.get("include", []))
	exclude_patterns = _normalized_globs(component_manifest.get("exclude", []))

	if not include_patterns:
		include_patterns = ["*", "**/*"]

	AgencyLogger.log(module, "deploying files", "action", f"{source_dir} -> {target_dir}")

	deployed = 0
	skipped = 0
	for source_file in _iter_source_files(source_dir):
		relative_path = source_file.relative_to(source_dir).as_posix()

		if not _matches_any(relative_path, include_patterns):
			skipped += 1
			continue

		if _matches_any(relative_path, exclude_patterns):
			skipped += 1
			continue

		destination_file = target_dir / relative_path
		if ensure_file_installed(source_file, destination_file, module):
			deployed += 1
		else:
			return False

	AgencyLogger.log(module, "component deployment complete", "success", f"files: {deployed}, skipped: {skipped}")
	return True


def run(root, component_manifest=None, source_root=None):
	"""Generic installer entrypoint for components without dedicated setup modules."""
	module = "file_installer"
	if component_manifest is None or source_root is None:
		AgencyLogger.log(module, "missing component context", "error")
		return False
	return deploy_component(Path(source_root), Path(root), component_manifest, module)
