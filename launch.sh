#!/usr/bin/env bash
# launch.sh — REIT Intelligence Platform launcher
# Opens Streamlit in the default browser at http://localhost:8501
#
# Usage:
#   Double-click from Finder, or run from Terminal:
#     ./launch.sh
#
# FIRST TIME SETUP (run once in Terminal):
#   chmod +x ~/Ai-Agents\ REIT\ Intelligence/launch.sh

# Resolve the REAL directory of this script (handles spaces, symlinks, Finder launch)
SCRIPT_PATH="${BASH_SOURCE[0]:-$0}"
while [ -L "$SCRIPT_PATH" ]; do
    SCRIPT_DIR="$(cd -P "$(dirname "$SCRIPT_PATH")" && pwd)"
    SCRIPT_PATH="$(readlink "$SCRIPT_PATH")"
    [[ "$SCRIPT_PATH" != /* ]] && SCRIPT_PATH="$SCRIPT_DIR/$SCRIPT_PATH"
done
SCRIPT_DIR="$(cd -P "$(dirname "$SCRIPT_PATH")" && pwd)"

cd "$SCRIPT_DIR"
export PYTHONPATH="$SCRIPT_DIR"

# Activate conda base environment (Finder doesn't load .zshrc)
if [ -f "$HOME/anaconda3/etc/profile.d/conda.sh" ]; then
    source "$HOME/anaconda3/etc/profile.d/conda.sh"
    conda activate base
elif [ -f "$HOME/miniconda3/etc/profile.d/conda.sh" ]; then
    source "$HOME/miniconda3/etc/profile.d/conda.sh"
    conda activate base
fi

echo "============================================="
echo "  REIT Intelligence Platform"
echo "  Starting Streamlit dashboard..."
echo "  Project: $SCRIPT_DIR"
echo "  Python:  $(which python3)"
echo "============================================="

# Verify ui/app.py exists before trying to run it
if [ ! -f "ui/app.py" ]; then
    echo ""
    echo "ERROR: ui/app.py not found in $SCRIPT_DIR"
    echo "Make sure this script is in the project root folder."
    echo ""
    exit 1
fi

# Ensure Streamlit doesn't prompt for email on first run
mkdir -p ~/.streamlit
if [ ! -f ~/.streamlit/credentials.toml ]; then
    printf '[general]\nemail = ""\n' > ~/.streamlit/credentials.toml
fi

# Kill any existing instance on port 8501
lsof -ti:8501 | xargs kill -9 2>/dev/null || true
sleep 1

python3 -m streamlit run ui/app.py \
    --server.port 8501 \
    --server.headless false \
    --browser.gatherUsageStats false
