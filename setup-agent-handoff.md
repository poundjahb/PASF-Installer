# soft-agency-setup Agent Handoff (Installer Behavior)

Objective:
Install soft-agency from scratch through the existing installer flow (setup_agency.sh + modular phases), while keeping install logic manifest-driven and avoiding hardcoded dependency or file-copy rules in shell scripts.

Current assumptions from soft-agency-setup context:
- Entry point is setup_agency.sh.
- Preflight/hardware checks run first (PC1 readiness, environment checks).
- Installer runs modular phases for PASF structure.
- Runtime services are separate from installer responsibilities.

Packaging source in soft-agency:
- Builder: packaging/build_artifact.py
- Manifests:
  - packaging/manifests/dev.json
  - packaging/manifests/prod.json
- Output folder:
  - packaging/artifacts/

Build commands:
- Dev:
  python3 packaging/build_artifact.py --profile dev --format tar.gz
- Prod:
  python3 packaging/build_artifact.py --profile prod --format tar.gz

Expected outputs:
- packaging/artifacts/soft-agency-<version>-<profile>.tar.gz
- packaging/artifacts/soft-agency-<version>-<profile>.tar.gz.sha256

Critical properties:
- Artifacts are destination-name agnostic (relative paths only).
- Package must not include downloaded third-party artifacts/binaries.
- External dependencies should be declared in manifest data, not hardcoded in installer scripts.

Decision: installer architecture (hybrid)
- Keep one unified orchestrator script (setup_agency.sh) as the only required entry point.
- Keep modular component install units behind the orchestrator (customer, knowledge, orchestrator, policy, etc.).
- Component units are optional to run standalone for targeted reinstalls/debugging, but orchestrator controls normal flow.

Decision: file deployment behavior
- Component installers should call a file deployer with a component directory/root and manifest context.
- File copy rules should be resolved from manifest definitions (include/exclude patterns), not enumerated one-by-one in shell code.
- Per-file explicit copying is allowed only for exceptional files that cannot be represented cleanly by patterns.

Recommended integration flow:
1. Run setup_agency.sh preflight checks.
2. Select install profile (dev/prod) and load corresponding manifest metadata.
3. Verify SHA256 of the selected soft-agency artifact.
4. Extract artifact into user-selected destination path/name.
5. For each component in manifest order:
   - invoke component install unit
   - component unit calls file deployer using manifest-driven rules
   - install component dependencies from manifest entries
6. Create/update venv and install resolved Python dependencies.
7. Perform post-install validation (required files, import sanity, script presence).
8. Do not auto-run services unless explicitly requested.

PASFWeb-related files expected after install:
- pasfweb/backend/main.py
- pasfweb/frontend/app.py
- start_services.py
- stop_services.py

Constraints:
- Installer scope is install/copy/verify only.
- Installer should remain idempotent for reruns and upgrades.
- Runtime startup stays explicit and user-triggered.

Manifest schema contract (recommended):
- Profile manifest defines install behavior and component order.
- Component entries define copy rules and dependencies.
- Installer should treat this as source of truth for what gets installed.

Top-level fields:
- profile: string (example: "dev", "prod")
- version: string (artifact version)
- install_order: array[string] (ordered component names)
- python:
  - version: string (target Python, optional)
  - venv_dir: string (default: "venv")
- dependencies:
  - python: array[string] (global packages)
- components: object keyed by component name

Component fields:
- source_dir: string (path inside extracted artifact)
- target_dir: string (path inside destination root)
- include: array[string] (glob patterns)
- exclude: array[string] (glob patterns)
- dependencies:
  - python: array[string] (component-specific packages)
- optional: bool (default false)
- enabled_by_default: bool (default true)
- validate_paths: array[string] (required files/dirs after deploy)
- post_install: array[string] (optional non-runtime setup commands)

Behavior rules:
- The orchestrator reads install_order and processes components in that order.
- A component installer receives component manifest data and calls file deployer.
- File deployer copies source_dir -> target_dir using include/exclude patterns.
- If include is empty, copy all from source_dir except excluded paths.
- Validation fails the install if any validate_paths entry is missing.
- post_install commands must be idempotent and must not start long-running services.

Example manifest shape:
```json
{
  "profile": "dev",
  "version": "0.1.0-dev",
  "install_order": [
    "orchestrator",
    "policy_engine",
    "knowledge_base",
    "customers",
    "pasfweb"
  ],
  "python": {
    "version": "3.11",
    "venv_dir": "venv"
  },
  "dependencies": {
    "python": [
      "fastapi==0.116.1",
      "uvicorn==0.35.0",
      "streamlit==1.48.1"
    ]
  },
  "components": {
    "knowledge_base": {
      "source_dir": "knowledge_base",
      "target_dir": "knowledge_base",
      "include": ["**/*"],
      "exclude": ["repository/vector_store/**", "**/__pycache__/**"],
      "dependencies": {
        "python": ["chromadb==1.0.20"]
      },
      "validate_paths": ["knowledge_base/memory_service.py"]
    },
    "pasfweb": {
      "source_dir": "pasfweb",
      "target_dir": "pasfweb",
      "include": ["**/*"],
      "exclude": ["**/.streamlit/**", "**/__pycache__/**"],
      "validate_paths": [
        "pasfweb/backend/main.py",
        "pasfweb/frontend/app.py"
      ]
    }
  }
}
```
