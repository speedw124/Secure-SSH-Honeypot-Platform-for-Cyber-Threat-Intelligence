#!/usr/bin/env bash
# Recreates the Python virtual environment (cowrie-env) from requirements.txt.
# Run from the repository root:  bash setup_env.sh
set -euo pipefail

PYTHON="${PYTHON:-python3}"
"$PYTHON" -c 'import sys; assert sys.version_info >= (3, 10), "Python 3.10+ is required"'

"$PYTHON" -m venv cowrie-env
# shellcheck disable=SC1091
source cowrie-env/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

# A GitHub "Download ZIP" has no .git folder, so setuptools-scm cannot detect
# the version. Provide one only in that case.
if [ ! -d .git ]; then
  export SETUPTOOLS_SCM_PRETEND_VERSION_FOR_COWRIE="2.9.14"
fi
python -m pip install -e .

echo "Done. Activate it with:  source cowrie-env/bin/activate"
