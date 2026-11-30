# 🛡 Secure SSH Honeypot Platform for Cyber Threat Intelligence

[![License: BSD-3-Clause](https://img.shields.io/badge/License-BSD--3--Clause-blue.svg)](LICENSE.rst)
[![Deployment](https://img.shields.io/badge/Deployment-Docker_Compose-2496ED?logo=docker&logoColor=white)](docker-compose.yml)
[![Honeypot](https://img.shields.io/badge/Honeypot-Cowrie-2E7D32)](https://github.com/cowrie/cowrie)
[![Status](https://img.shields.io/badge/Status-Research_Prototype-orange)](#-implementation-status)

A containerized cybersecurity research platform that combines **Cowrie**, **Filebeat**, **Logstash**, **Elasticsearch**, and **Kibana** to observe SSH interactions and investigate attacker behavior.

Developed as a graduation project at **Mutah University**, Faculty of Information Technology, Department of Computer Science, **2025–2026**.

> **Research use only.** The checked-in configuration is a laboratory prototype, not a hardened Internet-facing deployment. Elasticsearch authentication is disabled, management ports are published on all host interfaces, and the ingestion pipeline has correctness issues described below. Complete the deployment gates before starting it on a reachable host.

## Contents

- [Overview](#-overview)
- [Key features](#-key-features)
- [Architecture](#-architecture)
- [Implementation status](#-implementation-status)
- [Honeypot engineering](#-honeypot-engineering)
- [Dashboard](#-dashboard)
- [Technology stack](#-technology-stack)
- [Repository layout](#-repository-layout)
- [Deployment](#-deployment)
- [Validation and investigation](#-validation-and-investigation)
- [Local development and tests](#-local-development-and-tests)
- [Filesystem customization](#-filesystem-customization)
- [Security and responsible use](#-security-and-responsible-use)
- [Roadmap](#-roadmap)
- [Academic team and attribution](#-academic-team-and-attribution)
- [License](#-license)

## 📖 Overview

The platform presents a simulated Linux server to SSH clients and records their interactions for defensive analysis. Its purpose is to help researchers study authentication attempts, command activity, session behavior, and transferred files without exposing a genuine production shell.

This deployment uses Cowrie's **shell-emulation mode**, commonly described as a **medium-interaction honeypot**. Cowrie also supports other backends, but this repository does not configure a high-interaction VM backend.

The project's integration work consists of container orchestration, log transport and processing configuration, a customized decoy filesystem, and supporting Python utilities. The honeypot engine and most Python source files originate from the upstream Cowrie project.

### 🎯 Objectives

- Collect SSH attack data in a controlled, authorized environment.
- Study attacker techniques: credential guessing, reconnaissance commands, and file transfers.
- Centralize and visualize events with the Elastic Stack.
- Provide a safe platform for cybersecurity research and teaching.
- Demonstrate deception technology and active-defense concepts in practice.

## ✨ Key features

**🎭 Deception**
- A customized virtual Linux filesystem with a believable administrator home directory.
- Decoy user accounts and sensitive-looking honeyfiles containing fabricated data.
- A simulated shell that responds to common commands without giving real system access.

**📡 Event capture**
- Login attempts with the usernames and passwords tried.
- Commands entered in the emulated shell.
- Uploaded or downloaded files, stored under their SHA-256 hash.
- Session start, end, and client metadata in structured JSON logs.

**🐳 Containerized deployment**
- One Docker Compose file starts Cowrie and the analytics stack.
- The attacker only reaches Cowrie's emulated shell, never a real shell on the host.

**📈 Analysis with the Elastic Stack**
- Filebeat ships Cowrie's JSON logs to Logstash.
- Elasticsearch stores the events in `cowrie-*` indices.
- Kibana provides search, Discover, and dashboards.

See [Implementation status](#-implementation-status) for which of these were verified and which still need work.

## 🧭 Architecture

```mermaid
flowchart LR
    C["SSH client / authorized lab traffic"] -->|"TCP 2222"| H["Cowrie · simulated shell"]
    H --> J["Persistent JSON event logs"]
    H --> F["Captured file artifacts"]
    H --> T["TTY recordings · persistence needs adjustment"]
    J --> B["Filebeat · JSON decoding"]
    B -->|"Beats · TCP 5044"| L["Logstash"]
    L --> E[("Elasticsearch · cowrie-*")]
    E --> K["Kibana · Discover and visualizations"]
    S["kibana-setup · one-shot helper"] -.-> K
```

There are **five long-running services** and one setup helper. In the current Compose file, all services share the `honeynet` bridge network. This is not equivalent to separating the exposed honeypot from the analytics services.

**Important:** Docker Compose pulls the upstream `cowrie/cowrie` image; it does **not** build or execute the repository's local `src/` tree. Container validation and local source-code tests therefore cover different artifacts.

## ✅ Implementation status

The following distinguishes implemented behavior from missing or unverified functionality.

| Capability | Current status |
|---|---|
| SSH shell emulation on port `2222` | Confirmed in an isolated container smoke test |
| Authentication and JSON event logging | Confirmed with a configured decoy login |
| Command events at the Cowrie layer | Confirmed; downstream `input` field is overwritten by Filebeat |
| Harmless SFTP upload capture | Confirmed; test artifact stored by its SHA-256 digest |
| Filebeat configuration and JSON decoding | Configuration test passed; synthetic event exposed a field collision |
| Event-time normalization | Needs correction: Logstash tests `[type]`, but Filebeat sends `[fields][log_type]` |
| GeoIP enrichment | Not implemented in the active Logstash pipeline |
| Elasticsearch and Kibana end-to-end flow | Not revalidated during this review |
| Reproducible dashboards | Documentation contains screenshots; the committed NDJSON contains an index pattern, not a dashboard |
| Telnet | Disabled in `cowrie.cfg`; not published by Compose |
| Persistent TTY recordings and SSH identity | Default state directories are not persisted by the current mounts |
| Production security | Additional access control, network separation, and hardening required |

The review also ran **216 selected Cowrie tests successfully**, after providing the required HoneyFS path. These are Cowrie component tests—not a passing integration test of the entire platform. See the [technical review](docs/PROJECT_REVIEW.md) for scope, findings, and reproducible checks.

## 🎭 Honeypot engineering

### Custom filesystem

The decoy content in `cowrie_data/honeyfs/` is shaped to look like a real administrator's server rather than Cowrie's default image. It includes system files such as `/etc/passwd`, `/etc/shadow`, `/etc/hostname`, `/etc/motd`, and `/proc/cpuinfo`, plus a populated home directory for a `sysadmin` user.

### Strategic honeyfiles

Fabricated but realistic files are placed in `/home/sysadmin/`:

| File | What it imitates |
|---|---|
| `backup.sql` | A database dump |
| `config.php` | Web application configuration with database settings |
| `env` | An environment file with application secrets |
| `password.txt` | A careless plaintext password note |
| `tnsnames.ora` | Oracle database connection settings |
| `docker-compose.yml` | Container deployment configuration |
| `firewall-rule.sh` | A firewall administration script |
| `.bash_history` | Previous administrator commands |
| `todo.txt` | Personal administration notes |

Watching which of these files an attacker opens shows what they are looking for. All contents are fake and must stay fake.

All of these files are registered in `fs.pickle` with `sysadmin` ownership, real sizes and realistic permissions (`600` for `.bash_history`, `env` and `password.txt`). If you add or rename a HoneyFS file, run `python3 fix_fs_pickle.py`; see [Filesystem customization](#-filesystem-customization).

### User persona simulation

`cowrie_data/etc/userdb.txt` defines which login attempts succeed. It covers system-style accounts (`root`, `sysadmin`, `oracle`, `mysql`) and personal accounts (`yousef`, `abdallah`, `mohammad`, `raad`), so the server looks like a shared team machine. Every account also appears in the decoy `/etc/passwd`, `/etc/shadow` (fake hashes) and `/etc/group`, has its own home directory (`/var/lib/mysql` for `mysql`), and `sysadmin` is a member of `sudo` and `adm`. Keep the passwords in this file out of screenshots and public reports.

## 📊 Dashboard

![Historical Kibana dashboard from the submitted graduation-project documentation](docs/images/dashboard.png)

*A dashboard screenshot extracted from the submitted project documentation. It illustrates the team's historical interface; it is not a fresh test result, a benchmark, or an automatically provisioned dashboard. Its displayed counts are not independently validated here.*

Useful analysis views include event counts over time, attempted usernames, command activity, and session timelines. Geographic maps require GeoIP enrichment and a correctly mapped `geo_point` field before they can be reproduced.

## 🧰 Technology stack

| Component | Role | Checked-in image selection |
|---|---|---|
| Cowrie | SSH deception, event capture, file interception | `cowrie/cowrie:latest` — pin before deployment |
| Filebeat | Read Cowrie JSON logs and forward events | `7.17.9` |
| Logstash | Process events and send them to Elasticsearch | `7.17.9` |
| Elasticsearch | Searchable event storage | `7.17.9` |
| Kibana | Event exploration and visualization | `7.17.9` |
| curl helper | Create the `cowrie-*` index pattern | `curlimages/curl:latest` |
| Python | Cowrie source and filesystem utilities | Local Cowrie metadata requires Python 3.10+ |

The supplied documentation mentions Elastic 8.x in one section, but Compose actually selects **7.17.9**. Review vendor support and security updates before deployment, and test upgrades as a matched stack.

## 📂 Repository layout

```text
.
├── docker-compose.yml
├── etc/cowrie.cfg.dist         # Cowrie defaults for local runs and tests
├── setup_env.sh                # Rebuilds the Python environment
├── run_tests.sh                # Runs the unit tests
├── cowrie_data/
│   ├── etc/
│   │   ├── cowrie.cfg          # Operator configuration
│   │   ├── userdb.txt          # Decoy authentication rules
│   │   └── fs.pickle           # Serialized virtual-filesystem metadata
│   ├── honeyfs/                # Backing content for decoy files
│   ├── log/                    # JSON and text event logs
│   └── downloads/              # Captured artifacts; never execute them
├── filebeat/
│   ├── filebeat.yml
│   └── filebeat-entrypoint.sh
├── logstash/pipeline/logstash.conf
├── elasticsearch/
│   ├── elasticsearch-cowrie.yml
│   └── elasticsearch-index-template-cowrie.json
├── kibana/
│   ├── config/kibana.yml
│   └── IndexPattern.ndjson
├── src/cowrie/                 # Cowrie engine source and tests
├── bin/                       # Additional Cowrie utilities
├── sync_honeyfs.py             # Add HoneyFS entries to a pickle
├── edit_fs.py                  # Virtual-filesystem editing utility
├── fix_fs_pickle.py            # Repairs fs.pickle to match HoneyFS
├── docs/                      # Cowrie documentation and project review assets
├── requirements.txt
├── pyproject.toml
└── LICENSE.rst
```

The Elasticsearch configuration and template files are present in the repository, but the current Compose file does **not** mount or automatically install them.

## 🚀 Deployment

### Prerequisites

- A dedicated Linux VM; Ubuntu Server 22.04 LTS is the documented reference host.
- Docker Engine and Docker Compose v2.
- At least **4 GB RAM**, as recommended in the project documentation; allow additional memory for sustained traffic and analysis.
- Adequate disk capacity and a retention policy for logs, indices, and captured files.
- An SSH client and `curl` for local validation.

Python dependencies are only needed for local development and utilities; the Compose services run from container images.

### 1. Clone the project

```bash
git clone https://github.com/speedw124/Secure-SSH-Honeypot-Platform-for-Cyber-Threat-Intelligence.git
cd Secure-SSH-Honeypot-Platform-for-Cyber-Threat-Intelligence
```

### 2. Complete the deployment gates

Before starting the stack:

1. **Restrict exposed ports.** For a local lab, replace the mappings for Cowrie, Elasticsearch, and Kibana with `127.0.0.1:2222:2222`, `127.0.0.1:9200:9200`, and `127.0.0.1:5601:5601`. Remove Logstash host mappings for `5044` and `9600` unless explicitly needed. Container-to-container communication does not need those host mappings.
2. **Correct the ingestion pipeline.** Preserve Cowrie JSON under a namespace such as `cowrie`, avoiding Filebeat's reserved `input` field. Match `[fields][log_type]` in Logstash, and parse the Cowrie event timestamp into `@timestamp`. Update queries and mappings to the chosen namespace consistently.
3. **Persist runtime state.** Persist the configured TTY/session directory and required Cowrie state, not only the download directory. Check paths against the pinned image version.
4. **Pin and document images.** Replace mutable `latest` tags with tested versions or image digests. The runtime image can differ substantially from the local Cowrie source.
5. **Check permissions and existing evidence.** Verify that the Cowrie container user can write logs and artifacts. Preserve historical logs before preparing a clean lab input directory; do not silently overwrite research evidence.

Loopback binding is a local-lab precaution, **not** a substitute for authentication, TLS, network segmentation, or outbound restrictions on a publicly reachable deployment. The supplied Filebeat entrypoint also changes ownership and permissions of its bind-mounted configuration.

### 3. Validate and launch the prepared configuration

Run these commands **after** completing the gates above:

```bash
docker compose config --quiet
docker compose pull
docker compose up -d
docker compose ps -a
```

No local Docker image build is defined, so `docker compose build` is not a required deployment step.

The `kibana-setup` helper is intended to exit after creating an index pattern; it is not a sixth continuously running application. Inspect its logs to confirm success rather than assuming startup completed.

## 🔍 Validation and investigation

### Check the analysis services

With management access restricted to the local host:

```bash
curl --fail http://127.0.0.1:9200/
curl --fail http://127.0.0.1:5601/api/status
docker compose logs --tail=50 filebeat logstash kibana-setup
```

Adapt these requests to the authentication and TLS settings if security has been enabled. Do not put passwords or API keys directly in shared commands or screenshots.

### Generate authorized test traffic

```bash
# Replace DECOY_USER with an account permitted by your local userdb rules.
ssh -p 2222 DECOY_USER@127.0.0.1
```

Use harmless commands such as `whoami`, `ls`, and `cat /etc/hostname`. Validate that a new session and command events appear in the JSON log, then confirm that the **same event** reaches Elasticsearch with its command text and original event time intact.

```bash
docker compose exec filebeat filebeat test config -e -strict.perms=false
docker compose exec filebeat filebeat test output -e -strict.perms=false
curl --fail 'http://127.0.0.1:9200/_cat/indices/cowrie-*?v'
```

Inspect raw logs locally at `cowrie_data/log/cowrie.json`. They can contain captured credentials and sensitive research data; redact them before sharing. Cowrie TTY replay files are separate artifacts, not the same thing as JSON command events.

### Explore in Kibana

Open `http://127.0.0.1:5601` and select or create the `cowrie-*` index pattern using `@timestamp` as its time field. In Discover, search for a known test event, session, or `eventid`.

If data is missing:

- Check the selected time range and Filebeat's `ignore_older: 24h` setting.
- Verify the Cowrie log mount and the Filebeat-to-Logstash connection.
- Confirm that the Logstash condition matches the actual incoming fields.
- Inspect JSON parsing errors and indexing rejections.
- Check the setup-helper response; an index pattern is not a dashboard.

After namespacing the event payload, use the corresponding field paths, for example `cowrie.eventid`, rather than assuming every Cowrie field remains at the document root.

To stop the lab while retaining named volumes:

```bash
docker compose stop
```

## 🧪 Local development and tests

The Python environment is not stored in the repository. Rebuild it from `requirements.txt` (Python 3.10+):

```bash
bash setup_env.sh                 # creates cowrie-env/ and installs Cowrie in editable mode
bash run_tests.sh                 # runs the Cowrie unit tests against cowrie_data/honeyfs
```

`run_tests.sh` uses `python -m unittest` with `COWRIE_HONEYPOT_CONTENTS_PATH=cowrie_data/honeyfs`; the suite currently reports 293 passing tests. `etc/cowrie.cfg.dist` provides Cowrie's default settings for local runs; the Docker deployment uses `cowrie_data/etc/cowrie.cfg`. If you install from a GitHub ZIP instead of `git clone`, `setup_env.sh` supplies the version that setuptools-scm would otherwise read from git.

See [docs/TEST_REPORT.md](docs/TEST_REPORT.md) for the errors found during testing and how each was fixed.

## 🧱 Filesystem customization

Cowrie combines **virtual metadata** in `fs.pickle` with **file contents** in `cowrie_data/honeyfs/`. A file generally needs a matching virtual-filesystem entry to be readable in the emulated shell; placing content in HoneyFS alone is insufficient.

- **`fix_fs_pickle.py` (recommended):** registers every HoneyFS file that is missing from `fs.pickle`, creates home directories for all accounts, sets owners, real file sizes, correct file-type bits and realistic permissions, and removes leftover test entries. It writes `fs.pickle.bak` first and is safe to run repeatedly; `python3 fix_fs_pickle.py --check` reports problems without changing anything. Keep its `USERS` table in sync with `honeyfs/etc/passwd` when you add accounts.
- `sync_honeyfs.py` adds missing entries with appropriate file-type mode bits, but uses absolute developer-machine paths, does not refresh existing file sizes, and does not remove stale entries.
- `edit_fs.py` edits serialized entries, but newly added entries omit file-type mode bits. Backing HoneyFS content also takes precedence over embedded content for matching files.
- The checked-in `filesystem` option is under `[honeypot]`, while the local engine reads `[shell].filesystem`; verify this setting against the pinned runtime instead of relying on resource-file mounts to mask the mismatch.

Do not run these utilities unchanged on your only copy of the filesystem. Make a backup, parameterize their paths, validate the output, and test it in a disposable container first. **Never load untrusted Python pickle files**; deserialization can execute code.

## 🔐 Security and responsible use

- Deploy only on infrastructure you own or are explicitly authorized to monitor.
- Use a dedicated VM or DMZ and separate the deception and analytics networks.
- Restrict honeypot egress so the sensor cannot become a pivot or abuse source.
- Protect Elasticsearch and Kibana with authentication, TLS, and access controls.
- Treat Docker isolation as risk reduction, not proof that escape or pivoting is impossible.
- Apply least privilege per service; Filebeat currently runs as root.
- Treat all captured files as untrusted. Hash-based filenames are identifiers, not a malware sandbox or an execution barrier.
- Use synthetic decoy data only. Do not place real credentials, personal records, or production configuration in HoneyFS.
- Keep captured credentials, live logs, runtime state, and intercepted artifacts out of public commits.
- Define retention, backup, resource limits, health checks, and monitoring before extended collection.

Honeypot traffic is valuable evidence, but a connection alone is not proof of malicious intent or attacker identity. GeoIP, when implemented, indicates an approximate IP location—not reliable attribution.

## 📈 Roadmap

- Correct and regression-test the event schema and timestamp handling.
- Add reproducible GeoIP enrichment and index mappings.
- Export and version Kibana dashboards with their dependencies.
- Harden authentication, network separation, and outbound policy.
- Make HoneyFS utilities portable and add filesystem regression tests.
- Add a repeatable SSH → Elasticsearch → Kibana acceptance test.
- Add retention management, backup procedures, and operational monitoring.
- Evaluate additional honeypots and external intelligence integrations.

These are planned improvements, not claims of currently implemented functionality.

## 👥 Academic team and attribution

**Project team**

- Yousef Abdel-Hay Yousef Al-Ghoul
- Abdullah Essam Saeed Mustafa
- Mohammed Sahal Salam Al-Maayta
- Raad Raed Hassan Al-Dhamour

**Supervisors:** Dr. Ra'Fat A. AL-Msie'DeeN and Dr. Moaath Hajaya.

Names are reproduced from the supplied graduation-project documentation.

**Upstream projects**

- [Cowrie](https://github.com/cowrie/cowrie) — honeypot engine and associated source.
- [Elastic](https://www.elastic.co/) — Filebeat, Logstash, Elasticsearch, and Kibana.
- [Docker](https://www.docker.com/) — container runtime and orchestration tooling.

This project integrates these technologies; their authors retain their respective rights and attribution.

## 📜 License

The repository includes the Cowrie **BSD 3-Clause** license in [LICENSE.rst](LICENSE.rst). Preserve its copyright notices and conditions when redistributing the covered code.

Third-party container images and components retain their own licenses. This README does not relicense them or assert that every included component is MIT-licensed.
