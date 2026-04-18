from agency_logger import AgencyLogger
from file_installer import deploy_component, install_from_src


def run(root, component_manifest=None, source_root=None):
    module = "setup_gateways"

    if component_manifest is not None and source_root is not None:
        ok = deploy_component(source_root, root, component_manifest, module)
        if ok:
            AgencyLogger.log(module, "Gateway component synchronized", "success", "manifest-driven deploy")
        return ok

    env_file = root / ".env"
    ok = install_from_src("pasf_gateway.env", env_file, module)
    if ok:
        AgencyLogger.log(module, "Gateway secrets template synchronized", "success")
    return ok