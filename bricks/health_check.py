from agency_logger import AgencyLogger
import sys
from pathlib import Path

def run(agency_root):
    """
    MODULAR WRAPPER: This is what install-agency.py calls.
    It passes the 'agency_root' path in case we need to check local files.
    """
    return run_integrity_probe(agency_root)

def run_integrity_probe(agency_root):
    module = "Health_Check"
    try:
        agency_root = Path(agency_root)
        if str(agency_root) not in sys.path:
            sys.path.insert(0, str(agency_root))

        from knowledge_base.memory_service import MemoryService

        # 1. Initialize Service
        # Note: Ensure MemoryService knows where the vector database is!
        service = MemoryService()
        AgencyLogger.log(module, "Memory Engine online", "success")
        
        # 2. Check for existing identity
        # This is where the 5G WiFi latency usually shows up (PC2 -> PC1)
        AgencyLogger.log(module, "Checking Framework Identity...", "action")
        existing = service.recall("Framework Identity", user_id="system_probe")
        
        if not existing:
            AgencyLogger.log(module, "Memory empty - seeding identity", "info")
            # SEEDING (PC2 -> PC1 Windows 11)
            service.learn(
                "PASF: Power Agency Software Framework. Status: Active.", 
                user_id="system_probe"
            )
            
            # 3. VERIFY (The 'Double-Check')
            verification = service.recall("What is PASF?", user_id="system_probe")
            if not verification:
                raise Exception("Write operation appeared successful, but Data Recall failed.")

        AgencyLogger.log(module, "Seed & Verify successful | R/W cycle complete", "success")
        return True

    except Exception as e:
        # This catches the 'Batch entity insert failed' or 'Timeout' errors
        AgencyLogger.log(module, f"Integrity Probe FAILED | {str(e)}", "error")
        return False

if __name__ == "__main__":
    # Allows for manual testing: python3 health_check.py
    if not run_integrity_probe(Path.home() / "soft-agency"):
        sys.exit(1)