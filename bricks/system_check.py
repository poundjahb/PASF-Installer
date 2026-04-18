from agency_logger import AgencyLogger


def run(agency_root):
    module = "system_check"

    required_dirs = [
        agency_root / "orchestrator",
        agency_root / "policy_engine",
        agency_root / "knowledge_base",
        agency_root / "knowledge_base" / "vector_store",
        agency_root / "knowledge_base" / "repository",
        agency_root / "customers",
    ]

    required_files = [
        agency_root / "orchestrator" / "agents.py",
        agency_root / "policy_engine" / "auditor.py",
        agency_root / "knowledge_base" / "memory_service.py",
        agency_root / ".env",
        agency_root / "readme.first",
    ]

    missing = []

    for directory in required_dirs:
        if not directory.is_dir():
            missing.append(str(directory))

    for file_path in required_files:
        if not file_path.is_file():
            missing.append(str(file_path))

    if missing:
        for item in missing:
            AgencyLogger.log(module, "missing required artifact", "error", item)
        AgencyLogger.log(module, "system integrity check failed", "error")
        return False

    AgencyLogger.log(module, "system integrity check passed", "success")
    return True