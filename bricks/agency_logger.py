import datetime

class AgencyLogger:
    # ANSI Color Codes
    RED = "\033[91m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    BLUE = "\033[94m"
    CYAN = "\033[96m"
    RESET = "\033[0m"
    BOLD = "\033[1m"

    @staticmethod
    def log(module, message, level="info", detail=""):
        timestamp = datetime.datetime.now().strftime("%y-%m-%d %H:%M:%S")
        
        # Map levels to colors
        color = AgencyLogger.RESET
        level_label = level.upper().ljust(8)
        
        if level.lower() == "error" or level.lower() == "failure":
            color = AgencyLogger.RED
        elif level.lower() == "success":
            color = AgencyLogger.GREEN
        elif level.lower() == "warn":
            color = AgencyLogger.YELLOW
        elif level.lower() == "action":
            color = AgencyLogger.CYAN
        elif level.lower() == "info":
            color = AgencyLogger.BLUE

        # Construct the formatted string
        # [Timestamp] [Level] [Module] Message | Detail
        formatted_level = f"{color}{AgencyLogger.BOLD}[{level_label}]{AgencyLogger.RESET}"
        formatted_module = f"[{module.ljust(18)}]"
        
        output = f"[{timestamp}] {formatted_level} {formatted_module} {message}"
        
        if detail:
            output += f" | {detail}"
            
        print(output)