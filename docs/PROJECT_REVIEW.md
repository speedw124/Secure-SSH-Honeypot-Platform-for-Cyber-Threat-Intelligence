# Secure SSH Honeypot — Project Review

**Review date:** November 30, 2026  
**Summary verdict:** The Cowrie layer works in the tests performed, but the current version does not meet every requirement in the documentation. It cannot be treated as a complete, secure platform or deployed publicly until it is fixed and passes a final integration test.

This review covers the files, the documentation, and targeted tests run in an isolated environment. The remote GitHub repository was not modified, nothing was pushed to it, and no offensive testing was performed against external systems.

## 1. Scope and sources

The full extracted text of the documentation was read, including its chapters, requirements, test plan, and text appendices. The documentation's images were also reviewed.

Sources:

- Repository [Secure-SSH-Honeypot-Platform-for-Cyber-Threat-Intelligence](https://github.com/speedw124/Secure-SSH-Honeypot-Platform-for-Cyber-Threat-Intelligence) at commit `e4bd61afbdd450d5cfb5c32848cf790e0ed2f090`.
- Attached project archive `cowrie_1796050601551.zip`.
- Attached documentation `secure_shill_Honeypot__1796050625023.docx`.

The virtual environment bundled inside the ZIP was not used to run anything; a separate verification environment was created. Captured files and commands taken from attacker logs were never executed.

File fingerprints for reference:

```text
ZIP SHA-256:
18d71efcae7bcbf9e7641fe0f34c502c57ef363ea0283c2b322518ea6aa51024

DOCX SHA-256:
ef1080652044fd8a07474d242b461bd4ba07f32b0885daf638c59894b337577a
```

## 2. What the project is and what it delivers

The project runs a fake SSH server that emulates Linux, records interactions, and ships the events to an analysis stack:

```text
SSH → Cowrie → JSON logs → Filebeat → Logstash → Elasticsearch → Kibana
```

Login attempts, session data, and commands are stored as events. Uploaded files are saved to a capture directory, and separate TTY recordings allow sessions to be replayed. HoneyFS files add a deception layer, such as fake home-directory files and system configuration.

The project's main contribution is **integration, configuration, the deception environment, and tools to manage it**, not building an SSH engine or Elasticsearch from scratch. Most of the Python tree comes from Cowrie.

The most accurate classification for this configuration is **medium-interaction / shell emulation**. Nothing in the Compose file connects attackers to a real high-interaction virtual machine.

## 3. Differences between the ZIP and GitHub versions

The two versions are not identical:

- The main runtime files match: Compose, Filebeat, Logstash, and the two main scripts.
- Runtime logs, `fs.pickle`, and some fake account files differ.
- The ZIP contains `master_sync_honeyfs.py`, `audit_pickle.py`, and an extra HoneyFS file that are not on GitHub.
- The ZIP includes a prebuilt Python virtual environment; it should not be distributed in place of rebuildable dependency files.
- GitHub has the current README.md, while the ZIP has an RST README.

The review used the GitHub files as the primary reference and compared the significant items in the ZIP. Do not merge the two versions blindly: pick one as the source of truth and check the deception files and data before replacing anything.

## 4. Test results

| Test | Result | What it shows |
|---|---|---|
| `docker compose config --quiet` | Passed | The Compose model is valid; it does not prove the pipeline works |
| Python syntax check of the GitHub version | Passed for 224 files | No syntax errors in the checked files |
| Filebeat 7.17.9 `test config` | `Config OK` | Filebeat accepts the configuration |
| Running Cowrie with the project configuration | Passed | The SSH server starts inside a test container |
| SSH login with a configured decoy account | Passed | Authentication is accepted and a fake shell opens |
| Harmless commands: `whoami`, `ls`, `cat` | Ran and produced 4 command events | Logging works at the source |
| Username and password fields recorded | Both fields present (values not displayed) | Cowrie captures login credentials |
| Harmless text-file upload via SFTP | Passed | The file is saved under its SHA-256 hash and an upload event is generated |
| Reading a honeyfile that exists on disk but is not registered in the virtual filesystem | Failed, as predicted | A file on disk alone is not visible to the attacker |
| Selected Cowrie test modules | 216 tests passed | Specific components work once the HoneyFS path is set |
| Filebeat with a synthetic JSON event | Revealed loss of the structured command field and a routing-field mismatch | A real data-contract problem between components |
| Script tests on temporary data | Revealed confirmed gaps | See the next section |

### Versions tested

Cowrie image pulled at review time:

```text
Cowrie: 3.1.10
Python: 3.13.5
Twisted: 26.10.0
Image:
cowrie/cowrie@sha256:bb427704a27b1c18f5988292db9473944aa5d4055b749125702d569f352ea299
```

The generated version file in the local source tree declares:

```text
2.9.14.dev12+ge3f1f7426
```

This is why a passing prebuilt image cannot be equated with every file in the local source being correct. Compose does not build `src/` at all.

### Local source tests

The first attempt to run general test discovery without preparing the test context recorded 100 tests with 31 errors. These included import failures caused by missing default HoneyFS files and a missing VirusTotal configuration section. This does not prove those components are broken in the Cowrie container, nor does it count as a passing full test suite.

After setting `COWRIE_HONEYPOT_CONTENTS_PATH`, 216 tests from selected command, parser, and utility modules passed. Cowrie's declared main dependencies were used, including Twisted 25.5.0. This result does not cover VirusTotal or other external integrations.

To rerun from the repository root:

```bash
COWRIE_HONEYPOT_CONTENTS_PATH="$PWD/cowrie_data/honeyfs" \
PYTHONPATH=src python -m unittest \
  cowrie.test.test_awk cowrie.test.test_base64 \
  cowrie.test.test_base_commands cowrie.test.test_cat \
  cowrie.test.test_chmod cowrie.test.test_cut \
  cowrie.test.test_echo cowrie.test.test_fd_redirection \
  cowrie.test.test_ls cowrie.test.test_parser \
  cowrie.test.test_script_execution cowrie.test.test_tee \
  cowrie.test.test_uniq cowrie.test.test_utils
```

### Limits of verification

The full Elastic Stack was not run at once. The review environment had about 1.5 GB of total memory, while the documentation itself recommends at least 4 GB. Cowrie and Filebeat were each tested in bounded runs instead of risking memory exhaustion.

The following therefore remain **not freshly verified**: a new event reaching Elasticsearch and appearing in Kibana, the index-pattern helper succeeding, GeoIP maps, sub-two-second search latency, recovery after service failure, and isolation or escape testing. Documentation screenshots or valid YAML do not fill that gap.

Test containers were stopped and the test network was removed afterwards.

## 5. Confirmed issues and fix priorities

### P0 — Do not deploy this configuration publicly until access is fixed

**Finding:** Compose sets `xpack.security.enabled=false` and publishes `9200`, `5601`, `5044`, and `9600` without binding to a local address. The files contain no authentication or protected reverse proxy configuration. Actual Internet reachability also depends on the host firewall and network, and the user's host was not tested.

**Impact:** If the network allows access, the management interfaces and search data can be read or tampered with. This contradicts requirement NFR2 (authentication and restricted access).

**Fix:** For a lab, bind management ports to `127.0.0.1` and remove unneeded published Logstash ports. Before any public deployment, enable authentication, TLS, and access policies, separate the deception network from the analytics network, and restrict egress. A shared bridge network is not full isolation.

### P1 — Filebeat overwrites Cowrie's `input` command field

**Experimental evidence:** A synthetic event with a command string in `input` was processed with the current Filebeat configuration. The field became:

```json
{"input": {"type": "log"}}
```

**Cause:** Decoding JSON at the document root collides with Filebeat's own `input` metadata field.

**Impact:** The structured command value is lost in transit, breaking command queries and aggregations that rely on it. The command text may still survive in `message` for original Cowrie events, so not every trace of the command is gone.

**Fix:** Keep Cowrie data under its own namespace, such as `cowrie.*`, and update Logstash, Elasticsearch mappings, and Kibana visualizations to match. Add a regression test that compares the command text at the source and at the output.

### P1 — The Logstash condition does not match current events

Logstash uses:

```text
if [type] == "cowrie"
```

The Filebeat test showed the event contains:

```text
[fields][log_type] = cowrie
```

and no root `type` field. As a result, the date conversion and cleanup block is skipped. Events may still reach Elasticsearch because the output section is unconditional, so the problem is not necessarily a total ingestion stop but incorrect processing.

The synthetic event kept `timestamp` at its 2020 value while `@timestamp` was set to the 2026 shipping time. The original event time must be parsed once field names are unified.

### P1 — GeoIP and ready-made dashboards are not currently reproducible

The active Logstash file has no `geoip` filter, and no alternative ingest pipeline is wired into the output. The Elasticsearch template file exists but is not loaded automatically.

`kibana/IndexPattern.ndjson` contains an index-pattern object and export metadata, but no saved dashboard or visualizations. The `kibana-setup` service only creates the index pattern.

**Fix:** Implement GeoIP with handling for private addresses and failures, map the location field as `geo_point`, then export a real dashboard with its dependencies and test importing it into a fresh environment.

### P1 — TTY recordings and Cowrie state are not fully persisted

The SSH test confirmed recordings are written to `var/lib/cowrie/tty` inside the container. That path is not among the persistent directories mounted in Compose. The same applies to parts of the state and the default SSH host identity.

The JSON logs in `/var/log/cowrie` and captured files have their own mounts, so the problem does not affect every type of evidence.

**Fix:** Pin the image version first, then persist the actual state directory and TTY path, and test that recordings and the intended SSH identity survive container recreation.

### P1 — Relying on `latest` hides the gap between source and runtime

The tested image is newer than the local source, and Compose ignores that source in favor of the upstream image. The `filesystem` option is also placed under `[honeypot]`, while the local code reads it from `[shell]`. The image working because the pickle file is mounted into its resource path does not make that option correct.

**Fix:** Decide whether the product is an integration built on a pinned upstream image or a fork built from source. Document the choice and align paths and settings with the chosen version. Do not add a `docker compose build` step as though it builds source when no build is defined.

### P2 — HoneyFS tools are not portable and do not fully synchronize

These results were confirmed on temporary copies without modifying the original files:

| Test | Result |
|---|---|
| The scripts' original paths exist in a fresh environment | No; they are hard-coded to the developer's machine |
| `sync_honeyfs.py` adds a missing file | Yes |
| New sync entries include file-type bits | Yes |
| Sync updates the size of a previously registered file after it changes | No |
| Sync removes an entry deleted from HoneyFS | No |
| `edit_fs.py` adds `S_IFREG` to a new file | No |
| Editing embedded pickle content changes the matching HoneyFS file | No |
| An `edit_fs.py` edit is visible when a backing HoneyFS file exists | No |

Cowrie prefers a linked HoneyFS file over content embedded in the pickle, so an `edit_fs.py` change may never reach the attacker when a matching real file exists.

The GitHub version has 7 HoneyFS files not registered in the pickle, including `home/sysadmin/todo.txt`, `password.txt`, `tnsnames.ora`, and `proc/net/arp`. The ZIP has 8. In practice, `todo.txt` returns "No such file" in the shell despite existing on disk.

**Fix:** CLI parameters for paths, backups, atomic writes, correct file-type permissions, metadata sync for existing files, and a clear deletion policy. Never load untrusted pickle files; the files used here were loaded with a mechanism that blocks executable globals.

### P2 — Operational reliability and evidence handling

- There is no persistent volume for the Filebeat registry; recreating its container can cause events to be re-read or inconsistent behavior during log rotation.
- Filebeat reads only the current `cowrie.json` and ignores files older than 24 hours under its configuration; do not assume old evidence is recovered automatically.
- `depends_on` in some services does not require readiness; components may recover by retrying, but this needs testing.
- The Kibana setup helper waits indefinitely with a loose text match, does not strictly check every HTTP response, and does not handle an existing index pattern.
- The Elasticsearch configuration and index template are not active just because they exist in the folder.
- Filebeat runs as root, and its entrypoint changes ownership of a host-mounted configuration file; it is not accurate to claim all services run as non-root.
- The public repository contains runtime logs, runtime files, and bytecode. Separate private evidence from source and review files before publishing.
- GitHub log: 1,368 valid JSON lines and one non-empty invalid line. ZIP: 32 valid lines. Log contents were not republished.
- The only captured file in the original downloads folder is zero bytes with the empty-file hash; it is not evidence of real malware capture on its own.

## 6. Requirements traceability

| Requirement | Evidence-based assessment |
|---|---|
| FR1: SSH/Telnet emulation | SSH confirmed; Telnet currently disabled |
| FR2: Session and command logging | Works at Cowrie; the command field is damaged in transit and TTY is not persistent |
| FR3: Credential capture | Confirmed for the test login; historical success and failure events exist |
| FR4: File interception | Confirmed with a harmless SFTP file; not a malware analysis test |
| FR5: Log shipping | Filebeat config accepted and JSON decoded; full integration not tested |
| FR6: Processing and enrichment | Partial and faulty; wrong date condition and no GeoIP |
| FR7: Storage and search | Services configured; arrival and search of new data not freshly verified |
| FR8: Visualization | Historical screenshots exist; no importable dashboard export |
| FR9: Analytical queries | Depend on completing integration and fixing fields; not freshly measured |
| NFR1: Complete isolation | Cannot be guaranteed; the shared network does not meet the absolute claim |
| NFR2: Management interface protection | Not met in the provided files |
| NFR3: Near real time | Not measured |
| NFR4: Search under two seconds | Not measured; needs a dataset, host specifications, and benchmark results |
| NFR5: Restart behavior | `restart: always` present on main services; actual recovery not tested |

## 7. Recommended academic corrections to the documentation

1. Describe Cowrie consistently as medium-interaction shell emulation for this version, instead of calling it high-interaction in the conclusion.
2. Replace the claim that Docker prevents escape with a description of risk reduction and the limits of isolation, networking, egress, and required controls.
3. Make Elastic versions consistent: the files use 7.17.9, not 8.x.
4. State that Telnet is an optional, disabled capability, not a running service in this configuration.
5. Make the parsing description consistent: one older section parses JSON in Logstash into `cowrie_data`, while the implementation parses it in Filebeat at the root.
6. Correct the GeoIP and ready-made dashboard claims until their configuration and exports are added.
7. Do not treat the **Kibana Sample Data Logs** screenshot in Figure 4.11 as evidence of Cowrie data arriving; its name and visible fields indicate Kibana's sample data.
8. The project dashboard screenshots near Chapter 6 are useful for presentation but need dashboard files and reproducible test data to serve as evidence.
9. Separate the test plan from executed results; remove placeholder phrases such as "This figure would…" when presenting final evidence.
10. Do not promise zero false positives or that every connection is hostile; legitimate scanners or authorized tests may connect.
11. Do not describe SHA-256 storage as a barrier against execution; a hash is a name and an integrity check, not a sandbox.
12. Update the report outline that still says "Chapter 5/6: in project 2", and make section, table, and reference numbering consistent.
13. Check that the reference list matches in-text citations; numbering shifts between the study descriptions and the comparison paragraph. An independent check of every scientific reference was not performed.
14. Avoid describing all Elastic components as covered by one open license; attribute each version to its actual license.
15. Correct the previous README: the bundled license is BSD-3-Clause, not MIT, and its file structure does not match the repository.

## 8. Acceptance criteria for a corrected version

Before claiming "the project works end to end", run an acceptance round on a suitable VM:

1. Start a version-pinned build on a clean machine and confirm each service's health and API responses.
2. Generate an SSH session with a known test identity, a failed login, harmless commands, and a text file upload.
3. Match `session`, `eventid`, command text, and event time between Cowrie and Elasticsearch.
4. Prove GeoIP processing with a documentation-reserved public address or fixture, without attributing locations to private addresses.
5. Import a dashboard from a saved file and verify its fields and charts.
6. Recreate the containers and confirm events, TTY recordings, and required state persist without unexpected duplicates.
7. Confirm management ports are unreachable from the attacker network and that the egress policy is effective.
8. Measure ingestion and search latency on a documented data volume and host specification, rather than relying on the word "real-time".

## 9. What was delivered and what did not change

A new English README was produced that matches the actual structure, license, and functionality, with a Mermaid diagram and a documentation image labeled as historical. This review and short results files without credentials or raw logs are included.

**The application configuration in the repository was not fixed as part of this review.** The recommendations are not implemented changes. The right engineering next step is to fix the data contract, access controls, and persistent evidence, then run the integration test, before adding new features.

## File references

All links below are pinned to the reviewed commit:

- [Docker Compose](https://github.com/speedw124/Secure-SSH-Honeypot-Platform-for-Cyber-Threat-Intelligence/blob/e4bd61afbdd450d5cfb5c32848cf790e0ed2f090/docker-compose.yml)
- [Filebeat](https://github.com/speedw124/Secure-SSH-Honeypot-Platform-for-Cyber-Threat-Intelligence/blob/e4bd61afbdd450d5cfb5c32848cf790e0ed2f090/filebeat/filebeat.yml)
- [Logstash](https://github.com/speedw124/Secure-SSH-Honeypot-Platform-for-Cyber-Threat-Intelligence/blob/e4bd61afbdd450d5cfb5c32848cf790e0ed2f090/logstash/pipeline/logstash.conf)
- [Cowrie configuration](https://github.com/speedw124/Secure-SSH-Honeypot-Platform-for-Cyber-Threat-Intelligence/blob/e4bd61afbdd450d5cfb5c32848cf790e0ed2f090/cowrie_data/etc/cowrie.cfg)
- [sync_honeyfs.py](https://github.com/speedw124/Secure-SSH-Honeypot-Platform-for-Cyber-Threat-Intelligence/blob/e4bd61afbdd450d5cfb5c32848cf790e0ed2f090/sync_honeyfs.py)
- [edit_fs.py](https://github.com/speedw124/Secure-SSH-Honeypot-Platform-for-Cyber-Threat-Intelligence/blob/e4bd61afbdd450d5cfb5c32848cf790e0ed2f090/edit_fs.py)
- [Virtual filesystem reads](https://github.com/speedw124/Secure-SSH-Honeypot-Platform-for-Cyber-Threat-Intelligence/blob/e4bd61afbdd450d5cfb5c32848cf790e0ed2f090/src/cowrie/shell/fs.py)
- [Bundled license](https://github.com/speedw124/Secure-SSH-Honeypot-Platform-for-Cyber-Threat-Intelligence/blob/e4bd61afbdd450d5cfb5c32848cf790e0ed2f090/LICENSE.rst)
