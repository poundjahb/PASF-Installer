#!/bin/bash

# --- Configuration ---
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FRAMEWORK_NAME="Private Agentic SDLC Framework (PASF)"
DEFAULT_INSTALL_NAME="soft-agency"
INSTALL_NAME="${PASF_INSTALL_NAME:-}"
if [ -z "$INSTALL_NAME" ]; then
    INSTALL_NAME="$DEFAULT_INSTALL_NAME"
fi
AGENCY_ROOT="$HOME/$INSTALL_NAME"
VENV_PATH="$AGENCY_ROOT/venv"
INSTALLER_SCRIPT="$SCRIPT_DIR/bricks/install_agency.py"
README_SOURCE="$SCRIPT_DIR/src/readme.first"
INSTALL_PROFILE="${PASF_PROFILE:-}"
INSTALL_ARTIFACT="${PASF_ARTIFACT:-}"
INSTALL_MANIFEST="${PASF_MANIFEST:-}"
PC1_IP="192.168.10.102"
TIMESTAMP=$(date +"%d-%m-%y %H:%M:%S")

echo "--------------------------------------------------------------------------------"
echo "[$TIMESTAMP] [start] [PASF Setup] initializing $FRAMEWORK_NAME"
echo "--------------------------------------------------------------------------------"

# 0. Ask User Where to Install (home directory only)
echo "[$TIMESTAMP] [action] [PASF Setup] selecting install folder name under $HOME"
if [ -z "${PASF_INSTALL_NAME:-}" ]; then
    while true; do
        read -r -p "Install folder name in your home directory [${DEFAULT_INSTALL_NAME}]: " INSTALL_NAME_INPUT
        INSTALL_NAME_INPUT="${INSTALL_NAME_INPUT:-$DEFAULT_INSTALL_NAME}"

        if [[ "$INSTALL_NAME_INPUT" == *"/"* ]]; then
            echo "[$TIMESTAMP] [warn]   [PASF Setup] folder name must not contain '/'. try again"
            continue
        fi

        INSTALL_NAME="$INSTALL_NAME_INPUT"
        break
    done
else
    INSTALL_NAME="$PASF_INSTALL_NAME"
fi

AGENCY_ROOT="$HOME/$INSTALL_NAME"
VENV_PATH="$AGENCY_ROOT/venv"
echo "[$TIMESTAMP] [result] [PASF Setup] install target resolved: $AGENCY_ROOT"

# 1. Pre-flight Check: PC1 Connectivity
echo "[$TIMESTAMP] [action] [PASF Setup] checking connectivity to PC1 ($PC1_IP)"
if ping -c 1 -W 2 "$PC1_IP" > /dev/null 2>&1; then
    echo "[$TIMESTAMP] [result] [PASF Setup] PC1 is reachable"
    # 1.2. Pre-warm PC1 Models (if reachable)
    echo "[$TIMESTAMP] [action] [PASF Setup] pre-warming PC1 models..."
    curl -s -X POST http://192.168.10.102:11434/api/show -d '{"name":"llama3.2:3b"}' > /dev/null
    curl -s -X POST http://192.168.10.102:11434/api/show -d '{"name":"nomic-embed-text"}' > /dev/null

else
    echo "[$TIMESTAMP] [warn]   [PASF Setup] PC1 is unreachable. local governance will be limited"
fi

# 2. Check for Sudo / System Requirements
echo "[$TIMESTAMP] [action] [PASF Setup] checking system dependencies (sudo required)"
if sudo apt-get update -y && sudo apt-get install -y python3-venv python3-pip; then
    echo "[$TIMESTAMP] [result] [PASF Setup] system dependencies ready"
else
    echo "[$TIMESTAMP] [error]  [PASF Setup] failed to install system dependencies"
    exit 1
fi

# 3. Create Agency Root
if [ ! -d "$AGENCY_ROOT" ]; then
    echo "[$TIMESTAMP] [action] [PASF Setup] creating agency root at $AGENCY_ROOT"
    mkdir -p "$AGENCY_ROOT"
    echo "[$TIMESTAMP] [result] [PASF Setup] agency root created"
fi

# 4. Handle Virtual Environment (VENV)
if [ ! -d "$VENV_PATH" ]; then
    echo "[$TIMESTAMP] [action] [PASF Setup] creating virtual environment (venv)"
    python3 -m venv "$VENV_PATH"
    echo "[$TIMESTAMP] [result] [PASF Setup] virtual environment created"
else
    echo "[$TIMESTAMP] [skip]   [PASF Setup] virtual environment already exists"
fi

# 5. Activate VENV and Run Python Installer
echo "[$TIMESTAMP] [action] [PASF Setup] activating venv and launching modular installer"
source "$VENV_PATH/bin/activate"

# Ensure pip is up to date in the venv
pip install --upgrade pip > /dev/null 2>&1

# Run the modular python installer
if [ -f "$INSTALLER_SCRIPT" ]; then
    INSTALL_ARGS=("--destination" "$AGENCY_ROOT")

    if [ -n "$INSTALL_PROFILE" ]; then
        echo "[$TIMESTAMP] [action] [PASF Setup] using install profile: $INSTALL_PROFILE"
        INSTALL_ARGS+=("--profile" "$INSTALL_PROFILE")
    fi
    if [ -n "$INSTALL_MANIFEST" ]; then
        echo "[$TIMESTAMP] [action] [PASF Setup] using manifest: $INSTALL_MANIFEST"
        INSTALL_ARGS+=("--manifest" "$INSTALL_MANIFEST")
    fi
    if [ -n "$INSTALL_ARTIFACT" ]; then
        echo "[$TIMESTAMP] [action] [PASF Setup] using artifact: $INSTALL_ARTIFACT"
        INSTALL_ARGS+=("--artifact" "$INSTALL_ARTIFACT")
    fi

    echo "[$TIMESTAMP] [action] [PASF Setup] running modular installer"
    if python3 "$INSTALLER_SCRIPT" "${INSTALL_ARGS[@]}"; then
        echo "[$TIMESTAMP] [result] [PASF Setup] modular installer completed"
    else
        echo "[$TIMESTAMP] [error]  [PASF Setup] modular installer failed"
        exit 1
    fi
else
    echo "[$TIMESTAMP] [error]  [PASF Setup] installer not found: $INSTALLER_SCRIPT"
    exit 1
fi

# 6. Synchronize readme.first from src/
README_FILE="$AGENCY_ROOT/readme.first"
if [ ! -f "$README_SOURCE" ]; then
    echo "[$TIMESTAMP] [error]  [PASF Setup] readme source missing: $README_SOURCE"
    exit 1
fi

if [ ! -f "$README_FILE" ] || ! cmp -s "$README_SOURCE" "$README_FILE"; then
    echo "[$TIMESTAMP] [action] [PASF Setup] synchronizing documentation (readme.first)"
    cp "$README_SOURCE" "$README_FILE"
fi

# 7. Final Wrap up
TIMESTAMP_FINISH=$(date +"%d-%m-%y %H:%M:%S")
echo "--------------------------------------------------------------------------------"
echo "[$TIMESTAMP_FINISH] [end]   [PASF Setup] installation successfully completed"
echo "--------------------------------------------------------------------------------"
echo "To begin, run: source $VENV_PATH/bin/activate"