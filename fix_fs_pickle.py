#!/usr/bin/env python3
"""
Repair the Cowrie virtual filesystem (cowrie_data/etc/fs.pickle) so it matches
cowrie_data/honeyfs and looks like a consistent multi-user server.

What it does (safe to run more than once):
  * registers every HoneyFS file that is missing from the pickle
  * removes duplicate copies under /home/sysadmin (notes/, deployment/, password)
  * moves the stray /home/root content into /root and deletes junk entries
  * turns the dangling /proc/net link into a real directory (for /proc/net/arp)
  * creates home directories for every account in userdb.txt
  * sets owners, real file sizes and correct file-type mode bits
  * gives home-directory files realistic permissions (600 for secrets)

Usage (from the repository root):
    python3 fix_fs_pickle.py            # writes a .bak backup first
    python3 fix_fs_pickle.py --check    # report problems only, change nothing

Only run it on fs.pickle files you trust: loading a pickle can execute code.
"""
from __future__ import annotations

import argparse
import os
import pickle
import shutil
import stat
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
PICKLE = os.path.join(ROOT, "cowrie_data", "etc", "fs.pickle")
HONEYFS = os.path.join(ROOT, "cowrie_data", "honeyfs")

# Cowrie pickle layout
A_NAME, A_TYPE, A_UID, A_GID, A_SIZE, A_MODE, A_CTIME, A_CONTENTS, A_TARGET, A_REALFILE = range(10)
T_LINK, T_DIR, T_FILE = 0, 1, 2
CTIME = 1778348911.0  # 2026-05-09, matches the existing /home/sysadmin entries

# Accounts: must agree with honeyfs/etc/passwd
USERS = {
    "root": (0, 0, "/root"),
    "sysadmin": (1000, 1000, "/home/sysadmin"),
    "yousef": (1001, 1001, "/home/yousef"),
    "abdallah": (1002, 1002, "/home/abdallah"),
    "mohammad": (1003, 1003, "/home/mohammad"),
    "raad": (1004, 1004, "/home/raad"),
    "oracle": (1005, 1005, "/home/oracle"),
    "mysql": (110, 115, "/var/lib/mysql"),
}

PRIVATE_FILES = {".bash_history", "password.txt", "env", ".env", "shadow", "ssh-id_rsa"}
EXECUTABLES = {"network_scanner"}


def children(node):
    return node[A_CONTENTS] if isinstance(node[A_CONTENTS], list) else []


def find(node, name):
    for child in children(node):
        if child[A_NAME] == name:
            return child
    return None


def getnode(fs, path):
    node = fs
    for part in [p for p in path.split("/") if p]:
        node = find(node, part)
        if node is None:
            return None
    return node


def mkdir(fs, path, uid=0, gid=0, perm=0o755):
    node = fs
    for part in [p for p in path.split("/") if p]:
        child = find(node, part)
        if child is None:
            child = [part, T_DIR, uid, gid, 4096, stat.S_IFDIR | perm, CTIME, [], None, None]
            node[A_CONTENTS].append(child)
        node = child
    return node


def remove(fs, path, log):
    parent = getnode(fs, os.path.dirname(path))
    node = getnode(fs, path)
    if parent is not None and node is not None:
        parent[A_CONTENTS].remove(node)
        log.append(f"removed {path}")


def owner_for(path):
    best = ("root", 0)
    for user, (_, _, home) in USERS.items():
        if home != "/root" and (path == home or path.startswith(home + "/")) and len(home) > best[1]:
            best = (user, len(home))
    return USERS[best[0]][:2] if best[1] else None


def repair(fs, log):
    # 1. Stray /home/root content belongs in /root
    home_root = getnode(fs, "/home/root")
    if home_root is not None:
        root = getnode(fs, "/root")
        for child in list(children(home_root)):
            if find(root, child[A_NAME]) is None:
                root[A_CONTENTS].append(child)
                log.append(f"moved /home/root/{child[A_NAME]} -> /root/{child[A_NAME]}")
        remove(fs, "/home/root", log)

    # 2. Junk left by earlier manual edits
    remove(fs, "/root/-p", log)
    remove(fs, "/test2", log)
    remove(fs, "/etc/black", log)  # leftover "this is just a test file"

    # 3. Duplicates of HoneyFS files under /home/sysadmin
    for dup in ("/home/sysadmin/password", "/home/sysadmin/notes", "/home/sysadmin/deployment"):
        remove(fs, dup, log)

    # 4. /proc/net pointed to an empty /proc/2541/net
    proc = getnode(fs, "/proc")
    net = find(proc, "net")
    if net is not None and net[A_TYPE] == T_LINK:
        proc[A_CONTENTS].remove(net)
        log.append("replaced dangling /proc/net link with a directory")
    mkdir(fs, "/proc/net", perm=0o555)

    # 5. Home directories for every account
    for user, (uid, gid, home) in USERS.items():
        if getnode(fs, home) is None:
            log.append(f"created {home}")
        node = mkdir(fs, home, uid, gid, 0o700 if home == "/root" else 0o755)
        node[A_UID], node[A_GID] = uid, gid

    # 6. Register every HoneyFS file
    for dirpath, _, filenames in os.walk(HONEYFS):
        for filename in filenames:
            real = os.path.join(dirpath, filename)
            vpath = "/" + os.path.relpath(real, HONEYFS)
            parent = mkdir(fs, os.path.dirname(vpath))
            node = find(parent, filename)
            if node is None:
                perm = 0o600 if filename in PRIVATE_FILES else 0o644
                node = [filename, T_FILE, 0, 0, 0, stat.S_IFREG | perm, CTIME, None, None, None]
                parent[A_CONTENTS].append(node)
                log.append(f"registered {vpath}")
            node[A_SIZE] = os.path.getsize(real)

    # 7. Owners, sizes and file-type bits across the whole tree
    def walk(node, path):
        for child in children(node):
            cpath = f"{path}/{child[A_NAME]}"
            perm = stat.S_IMODE(child[A_MODE])
            if child[A_TYPE] == T_DIR and stat.S_IFMT(child[A_MODE]) != stat.S_IFDIR:
                child[A_MODE] = stat.S_IFDIR | perm
                log.append(f"fixed directory mode {cpath}")
            elif child[A_TYPE] == T_FILE and stat.S_IFMT(child[A_MODE]) != stat.S_IFREG:
                child[A_MODE] = stat.S_IFREG | (perm or 0o644)
                log.append(f"fixed file mode {cpath}")
            if child[A_TYPE] == T_FILE and isinstance(child[A_CONTENTS], bytes):
                child[A_SIZE] = len(child[A_CONTENTS])
            owner = owner_for(cpath)
            if owner:
                child[A_UID], child[A_GID] = owner
            if child[A_TYPE] == T_FILE and (owner or cpath.startswith("/root/")):
                name = child[A_NAME]
                if name in PRIVATE_FILES:
                    want = 0o600
                elif name.endswith(".sh") or name in EXECUTABLES:
                    want = 0o755
                else:
                    want = 0o644
                if stat.S_IMODE(child[A_MODE]) != want:
                    child[A_MODE] = stat.S_IFREG | want
                    log.append(f"set {cpath} to {oct(want)}")
            if child[A_TYPE] == T_DIR:
                walk(child, cpath)

    walk(fs, "")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="report changes without writing")
    args = parser.parse_args()

    with open(PICKLE, "rb") as f:
        fs = pickle.load(f)
    log: list[str] = []
    repair(fs, log)
    print("\n".join(log) or "fs.pickle is already consistent")

    if args.check:
        sys.exit(1 if log else 0)
    if log:
        shutil.copy2(PICKLE, PICKLE + ".bak")
        with open(PICKLE, "wb") as f:
            pickle.dump(fs, f)
        print(f"\nWrote {PICKLE} ({len(log)} changes); backup at {PICKLE}.bak")


if __name__ == "__main__":
    main()
