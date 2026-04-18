import subprocess
import sys
from agency_logger import AgencyLogger


def _is_package_present(requirement: str) -> bool:
    """Check if package requirement is already satisfied in the current interpreter environment."""
    package_name = requirement.split("==")[0].split("[")[0].strip()
    result = subprocess.run(
        [sys.executable, "-m", "pip", "show", package_name],
        capture_output=True,
        text=True,
    )
    return result.returncode == 0


def _run_pip_without_spinner(package_display_name, install_string):
    """Fallback installer when Rich is unavailable in the runtime environment."""
    AgencyLogger.log("Setup_Environment", f"Provisioning {package_display_name}", "action", "fallback mode")
    process = subprocess.run(
        [sys.executable, "-m", "pip", "install", install_string, "--quiet"],
        capture_output=True,
        text=True,
    )
    detail = (process.stderr or process.stdout or "").strip()
    return process.returncode, detail


def run_pip_with_progress(package_display_name, install_string):
    """
    Handles the heavy lifting of PIP installations while showing 
    a clean Rich spinner instead of scrolling text.
    """
    try:
        from rich.progress import Progress, SpinnerColumn, TextColumn
    except Exception:
        return _run_pip_without_spinner(package_display_name, install_string)
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        transient=True, # Bar disappears after success to keep logs tidy
    ) as progress:
        task = progress.add_task(description=f"Provisioning {package_display_name}...", total=None)
        
        # We use --quiet to suppress the messy 'Collecting/Downloading' text
        process = subprocess.Popen(
            [sys.executable, "-m", "pip", "install", install_string, "--quiet"],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True
        )

        while True:
            # We pulse the UI while the background process works
            if process.stdout.readline() == '' and process.poll() is not None:
                break
            progress.advance(task, advance=1)
            
        detail = (process.stdout or "").strip()
        return process.returncode, detail

def run(root, manifest=None, installed_components=None):
    module = "Setup_Environment"
    dependencies = []

    if manifest is not None:
        dependencies.extend(manifest.get("dependencies", {}).get("python", []))
        component_names = installed_components or []
        for component_name in component_names:
            component = manifest.get("components", {}).get(component_name, {})
            dependencies.extend(component.get("dependencies", {}).get("python", []))

    deduped = []
    seen = set()
    for package in dependencies:
        if package not in seen:
            deduped.append(package)
            seen.add(package)

    if not deduped:
        AgencyLogger.log(module, "No manifest dependencies to install", "info")
        return True

    AgencyLogger.log(module, "Auditing framework dependencies", "action", f"count: {len(deduped)}")
    for package in deduped:
        if _is_package_present(package):
            AgencyLogger.log(module, f"Package already present: {package}", "info")
            continue

        exit_code, detail = run_pip_with_progress(package, package)
        if exit_code != 0:
            # Retry once to absorb transient network/index hiccups.
            AgencyLogger.log(module, f"Retrying {package}", "warn")
            exit_code, detail = run_pip_with_progress(package, package)

        if exit_code == 0:
            AgencyLogger.log(module, f"Installed {package}", "success")
        else:
            short_detail = " | ".join(line for line in detail.splitlines()[:2]) if detail else "pip returned non-zero status"
            AgencyLogger.log(module, f"Failed to provision {package}", "error", short_detail)
            return False

    AgencyLogger.log(module, "Environment fully synchronized", "success")
    return True