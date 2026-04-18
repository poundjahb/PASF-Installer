from agency_logger import AgencyLogger
from file_installer import deploy_component

def run(root, component_manifest=None, source_root=None):
    module = "setup_knowledge_base"
    if component_manifest is None or source_root is None:
        AgencyLogger.log(module, "missing component context", "error")
        return False

    ok = deploy_component(source_root, root, component_manifest, module)
    if ok:
        AgencyLogger.log(module, "Knowledge base synchronized", "success", "manifest-driven deploy")
    return ok