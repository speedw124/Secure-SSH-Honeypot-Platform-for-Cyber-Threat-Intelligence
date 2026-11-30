# Test Report: GitHub Copy (main branch ZIP)

Tested: the "Download ZIP" of `speedw124/Secure-SSH-Honeypot-Platform-for-Cyber-Threat-Intelligence` (main), on Python 3.13 and Docker.
All Docker, Filebeat, Logstash, Cowrie configuration and filesystem files are byte-identical to the previously reviewed GitHub clone, so the earlier ingestion findings still apply.

## Results

| Test | Result |
|---|---|
| `docker compose config` | OK |
| Cowrie container starts with the repo's config | OK: "Ready to accept SSH connections" on 2222 |
| SSH login as a decoy user | OK |
| Fake shell commands (`whoami`, `hostname`, `ls`, `cat`, `uname -a`) | OK, hostname `db-server-backup` |
| JSON event log written | OK: connect, login, command, close events |
| Logstash pipeline syntax (`logstash -t`) | OK: "Configuration OK" |
| New Python virtual environment from `requirements.txt` | OK |
| `pip install -e .` from the ZIP | **Error 1** |
| Cowrie unit tests as shipped | **Errors 2–4** (up to 287 errors) |
| Unit tests after fixes | **293 tests, OK** |
| Full Elasticsearch + Kibana run | Not run: test machine has about 1.5 GB RAM; the stack needs about 4 GB |

## Errors and fixes

### 1. `pip install -e .` fails: "setuptools-scm was unable to detect version"
**Cause:** A GitHub ZIP download has no `.git` folder, and `pyproject.toml` takes its version from git.
**Fix:** Use `git clone` instead of the ZIP, or set `SETUPTOOLS_SCM_PRETEND_VERSION_FOR_COWRIE=2.9.14` before installing. `setup_env.sh` does this automatically.

### 2. Tests fail: `No section: 'honeypot'` / `src/cowrie/data/fs.pickle` not found
**Cause:** `etc/cowrie.cfg.dist` is missing from the repository. Cowrie loads its default settings from this file; `MANIFEST.in` still references it. Your `cowrie_data/etc/cowrie.cfg` only works inside Docker, where the image already contains the defaults.
**Fix:** Add `etc/cowrie.cfg.dist` (included here, taken from the matching upstream Cowrie commit `e3f1f7426`).

### 3. Tests fail: `honeyfs/etc/passwd` not found
**Cause:** The project moved HoneyFS to `cowrie_data/honeyfs`, but the test defaults expect `honeyfs/` at the repository root.
**Fix:** Run tests with `COWRIE_HONEYPOT_CONTENTS_PATH=cowrie_data/honeyfs`. `run_tests.sh` does this.

### 4. 123 errors: `'HoneyPotInteractiveProtocol' object has no attribute 'terminal'`
**Cause:** Wrong test runner. These tests use `setUpClass`, which Twisted `trial` does not run here, and the `Makefile` calls `tox` without a `tox.ini` in the repository.
**Fix:** Run with `python -m unittest discover -s src -t src` (what `run_tests.sh` does).

## Problems found in the running honeypot

| Problem | Effect | Fix |
|---|---|---|
| ✅ Fixed: `password.txt`, `todo.txt`, `docker-compose.yml`, `bash_history`, `firewall-rule.sh`, `tnsnames.ora`, `/proc/net/arp` are on disk but not in `fs.pickle` | `cat` returns "No such file or directory" | Register them in `fs.pickle`, or make HoneyFS paths match the pickle (`password`, `notes/todo.txt`, `deployment/docker-compose.yml`) |
| ✅ Fixed: HoneyFS `/etc/passwd` and `/etc/shadow` are Cowrie's defaults (last user `phil`) | Logged in as `sysadmin`, but `sysadmin` is not in `/etc/passwd`: easy to detect as fake | Add `sysadmin`, `oracle`, `mysql` and team accounts to both files |
| ✅ Fixed: `/home` only had `abdallah`, `oracle`, `root`, `sysadmin` | Logging in as `yousef`, `mohammad`, `raad` or `mysql` gives a home directory that does not exist | Add home directories in `fs.pickle` |
| ✅ Fixed: files in `/home/sysadmin` were owned by `root` | Unrealistic for a user's home | Set uid/gid to the sysadmin user in `fs.pickle` |
| Filebeat overwrites Cowrie's `input` field; Logstash checks `[type]` but Filebeat sends `[fields][log_type]` | Command text is lost and the date filter never runs | Put Cowrie JSON under `json.target: cowrie` or rename; change condition to `[fields][log_type] == "cowrie"` |
| `kibana-setup` prints "created successfully" even when the request fails | False success | Add `--fail` to curl and check the exit code |
| Ports 2222, 9200, 5601, 5044, 9600 open on all interfaces; Elasticsearch security off | Anyone reaching the host can read or delete data | Bind to `127.0.0.1` and enable security before going online |

The four rows marked ✅ were fixed by `fix_fs_pickle.py` and the updated `honeyfs/etc/passwd`, `shadow` and `group`, and verified over SSH in a live Cowrie container.

## Repository hygiene

- **Real attack logs are public:** `cowrie_data/log/cowrie.json` (1,368 events, 1,217 from public IPs, including attempted passwords) and `logssss`. Remove them from git and keep them private.
- **No `.gitignore`:** 22 `__pycache__` folders are committed. A `.gitignore` is included.
- `Makefile` references `docker/Dockerfile` and `tox`, which do not exist in this repository.

## Files in this kit

| File | Purpose |
|---|---|
| `etc/cowrie.cfg.dist` | Restores Cowrie's missing default configuration |
| `setup_env.sh` | Rebuilds the Python environment `cowrie-env` from `requirements.txt` |
| `run_tests.sh` | Runs the 293 unit tests with the right settings |
| `.gitignore` | Keeps the virtual environment, caches and live logs out of GitHub |

Verified: copying these four files into a fresh unzip of the repository, then running `bash setup_env.sh` and `bash run_tests.sh`, gives `Ran 293 tests ... OK`.
