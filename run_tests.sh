#!/usr/bin/env bash
# Runs Cowrie's unit tests against this project's HoneyFS.
# Run from the repository root after setup_env.sh:  bash run_tests.sh
set -euo pipefail
source cowrie-env/bin/activate
export COWRIE_HONEYPOT_CONTENTS_PATH="cowrie_data/honeyfs"
python -m unittest discover -s src -t src "$@"
