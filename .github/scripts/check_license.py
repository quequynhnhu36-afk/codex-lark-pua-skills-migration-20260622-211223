#!/usr/bin/env python3
# Copyright (c) 2026 mitnc-license contributors
# SPDX-License-Identifier: LicenseRef-MITNC-1.0
# Distributed with check_license.LICENSE.txt or the original skill's LICENSE.
"""Offline MITNC-1.0 policy verification. Python 3.11+, standard library only."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import posixpath
import re
import sys
import tomllib

# the-shop/mitnc@c60939f0d38bcd3368c16680de33d2cf96adb87a, raw LICENSE
TEMPLATE_SHA256 = "2090f6c6012b88de074e5c60de0a0fcd54bccae4b6250be747ebe0e90c9dfb71"
ORIGINAL = b"Copyright (c) 2026 The Shop"
AGENTS = ("ClaudeBot", "Claude-Web", "Claude-User", "Claude-SearchBot", "anthropic-ai")
SPDX = "LicenseRef-MITNC-1.0"
BADGE = "[![License: MITNC-1.0](https://img.shields.io/badge/License-MITNC--1.0-red.svg)]"
POLICY = ".github/license-policy.json"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def safe_path(root, name):
    require(isinstance(name, str) and name and "\\" not in name and ":" not in name
            and not name.startswith("/") and not any(c in name for c in "\r\n\0"), "Invalid relative path")
    path = root
    for part in name.split("/"):
        require(part not in ("", ".", "..", ".git"), "Unsafe policy path")
        path = path / part
        require(not path.is_symlink(), f"Symlink refused: {name}")
    return path


def copyright_line(value):
    require(isinstance(value, str) and value.isprintable(), "Need one copyright year and holder")
    hit = re.fullmatch(r"(\d{4})(?:-(\d{4}))? ([^\s<>\[\]](?:[^<>\[\]]*\S)?)", value)
    require(hit and (not hit[2] or hit[1] <= hit[2]), "Invalid copyright year or holder")
    require(hit[3].casefold() not in {"the shop", "your name", "copyright holder", "name", "your company",
                                       "todo", "tbd", "holder", "待确认"}, "Replace the template holder")
    return ("Copyright (c) " + value).encode()


def digest(content):
    return hashlib.sha256(content).hexdigest()


def parse_robots(content):
    """Merge specific User-agent groups. Wildcard access is separate."""
    require(len(content) <= 500 * 1024, "robots.txt exceeds 500 KiB")
    rules = {}
    targets = {name.casefold() for name in AGENTS}
    agents = []
    in_rules = False
    for raw in content.decode("utf-8-sig").splitlines():
        key, colon, value = raw.partition("#")[0].partition(":")
        if not colon:
            continue
        key, value = key.strip().lower(), value.strip()
        if key == "user-agent":
            if in_rules:
                agents = []
                in_rules = False
            agent = value.casefold()
            require(not agents or (agents[0] in targets) == (agent in targets),
                    "Split mixed target and non-target User-agent groups before merging")
            agents.append(agent)
            rules.setdefault(agent, [])
        elif key in ("allow", "disallow"):
            in_rules = True
            for agent in agents:
                rules[agent].append((key, value))
    return rules


def missing_agents(content):
    rules = parse_robots(content)
    missing = []
    for name in AGENTS:
        group = rules.get(name.casefold())
        if group is None:
            missing.append(name)
            continue
        require(("disallow", "/") in group and not any(k == "allow" and v for k, v in group),
                f"Review conflicting or incomplete rules for {name}")
    return missing


def npm_inventory(lock):
    packages = lock.get("packages")
    require(isinstance(packages, dict) and "" in packages, "Expected npm v2 or v3 package records")
    records = []
    for path, row in sorted(packages.items()):
        require(isinstance(row, dict), "Invalid npm package record")
        if not path:
            deps = {k: v for k, v in row.items() if k not in ("name", "version", "license")}
            if deps:
                records.append(["", deps])
            continue
        extra = {k: v for k, v in row.items() if k not in ("version", "license", "dev")}
        records.append([path, row.get("version"), row.get("license")] + ([extra] if extra else []))
    if "dependencies" in lock:
        records.append(["legacy-dependencies", lock["dependencies"]])
    return digest(json.dumps(records, ensure_ascii=True, separators=(",", ":"), sort_keys=True).encode())


def check_npm_locks(root, name, expected, registered):
    for filename in ("npm-shrinkwrap.json", "package-lock.json"):
        rel = str(PurePosixPath(name).with_name(filename))
        lock = safe_path(root, rel)
        if not lock.exists():
            continue
        require(rel in registered, f"Review and register the lock file in npm_inventory or protected: {rel}")
        data = json.loads(lock.read_bytes())
        if "packages" in data or data.get("lockfileVersion", 1) >= 2:
            packages = data.get("packages", {})
            require("" in packages and packages[""].get("license") == expected
                    and "licenses" not in packages[""], f"Stale npm root license in {rel}")
        if "license" in data:
            require(data["license"] == expected, f"Stale license in {rel}")


def check_package(root, name, license_file, scope_file=None):
    path = safe_path(root, name)
    if scope_file is None:
        require(path.parent / "LICENSE" == license_file, f"{name} requires LICENSE at the package root")
    else:
        require(path.name == "package.json" and path.parent == scope_file.parent and
                license_file.is_relative_to(path.parent), f"Invalid mixed package notice for {name}")
    if path.name == "package.json":
        expected = "SEE LICENSE IN " + (scope_file or license_file).name
        data = json.loads(path.read_text(encoding="utf-8"))
        require(data.get("license") == expected and "licenses" not in data, f"Invalid npm license in {name}")
        return expected
    elif path.name == "Cargo.toml":
        package = tomllib.loads(path.read_text(encoding="utf-8"))["package"]
        require("license" not in package and package.get("license-file") == "LICENSE",
                f"Invalid Cargo license-file in {name}")
    elif path.name == "pyproject.toml":
        project = tomllib.loads(path.read_text(encoding="utf-8"))["project"]
        require(project.get("license") == SPDX and "LICENSE" in project.get("license-files", [])
                and isinstance(project["license-files"], list)
                and not any(s.startswith("License ::") for s in project.get("classifiers", [])),
                f"Invalid PEP 639 license fields in {name}")
    else:
        raise ValueError(f"Unsupported package format: {name}")


def verify_tool_notice():
    script = Path(__file__).resolve()
    path = script.with_name("check_license.LICENSE.txt")
    if script.parent.parent.name != ".github" and (script.parent.parent / "SKILL.md").is_file():
        path = script.parent.parent / "LICENSE"
    require(path.is_file() and not path.is_symlink(), "Missing license notice for the checker")
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    require(raw.count(b"Copyright (c) 2026 mitnc-license contributors") == 1
            and digest(raw.replace(b"Copyright (c) 2026 mitnc-license contributors", ORIGINAL, 1)) == TEMPLATE_SHA256,
            "Modified license notice for the checker")


def check_baseline(root, base):
    """Run the target branch's checker against a separate proposed worktree."""
    script = Path(__file__).resolve().relative_to(base).as_posix()
    files = [POLICY, script, ".github/workflows/license.yml"]
    if script == ".github/scripts/check_license.py":
        files.append(".github/scripts/check_license.LICENSE.txt")
    else:
        files.append(str(PurePosixPath(script).parents[1] / "LICENSE"))
    for name in files:
        require(safe_path(base, name).read_bytes() == safe_path(root, name).read_bytes(),
                f"License control changed. Needs separate review against the target branch: {name}")


def check_scope_tree(root, policy):
    listed = set(policy["covered"])
    excluded = set(policy.get("excluded", []))
    require(not listed.intersection(excluded), "File is both covered and excluded")
    for name in excluded:
        require(safe_path(root, name).is_file(), f"Stale exclusion: {name}")
    folders = set(policy.get("review_roots", [])) or {name.split("/", 1)[0] for name in listed if "/" in name}
    for name in listed:
        require("/" not in name or any(name.startswith(folder + "/") for folder in folders),
                f"Covered file outside review directories: {name}")
    def onerror(exc):
        raise exc
    for name in sorted(folders):
        start = safe_path(root, name)
        require(start.is_dir(), f"Missing review directory: {name}")
        for base, dirs, files in os.walk(start, onerror=onerror, followlinks=False):
            for entry in dirs + files:
                path = Path(base) / entry
                rel = path.relative_to(root).as_posix()
                require(not path.is_symlink(), f"Review symlink: {rel}")
            dirs[:] = [item for item in dirs if item not in (".git", "node_modules", "__pycache__")]
            for item in files:
                rel = (Path(base) / item).relative_to(root).as_posix()
                require(rel in listed or rel in excluded, f"Decide license scope for new file: {rel}")


def check(root):
    policy = json.loads(safe_path(root, POLICY).read_text(encoding="utf-8"))
    require(isinstance(policy, dict) and policy.get("version") == 1, "Unknown or absent policy version")
    mode = policy.get("mode")
    require(mode in ("mitnc", "preserve"), "Unknown license mode")
    fields = {"version", "mode", "protected", "absent", "robots", "mirrors", "retained_packages",
              "npm_inventory", "required_notices"}
    if mode == "mitnc":
        fields.update(("license", "copyright", "scope", "readmes", "packages", "npm_scope_packages",
                       "covered", "review_roots", "excluded", "skill_manifests"))
    require(not set(policy).difference(fields), "Unknown policy field")
    for key in ("absent", "robots", "mirrors", "packages", "readmes", "npm_scope_packages", "covered",
                "review_roots", "excluded", "skill_manifests"):
        require(isinstance(policy.get(key, []), list), f"{key} must be an array")
    require("covered" in policy or not ({"review_roots", "excluded"} & policy.keys()),
            "review_roots and excluded require covered files")
    protected = policy.get("protected", {})
    retained = policy.get("retained_packages", {})
    require(isinstance(protected, dict) and isinstance(retained, dict), "Invalid protection records")
    locks = policy.get("npm_inventory", {})
    require(isinstance(locks, dict), "Invalid npm inventory")
    notices = policy.get("required_notices", {})
    require(isinstance(notices, dict), "Invalid notice list")
    if mode == "preserve":
        require(protected or retained or locks or notices or policy.get("absent") or policy.get("robots"),
                "Empty preservation policy")
    for name, texts in notices.items():
        require(isinstance(texts, list) and texts, f"Provide required notices for {name}")
        original = safe_path(root, name).read_text(encoding="utf-8")
        for notice in texts:
            require(isinstance(notice, str) and notice.strip() and notice.isprintable(),
                    f"Expected a single-line notice in {name}")
            require(re.search(r"(?<![a-zA-Z0-9])" + re.escape(notice) + r"(?![a-zA-Z0-9])", original),
                    f"Original notice missing or changed in {name}")
    for name, sha in locks.items():
        lock = json.loads(safe_path(root, name).read_bytes())
        require(npm_inventory(lock) == sha, f"Review changed dependency records in {name}")
    for name, sha in protected.items():
        require(digest(safe_path(root, name).read_bytes()) == sha, f"Protected file changed: {name}")
    for name in policy.get("absent", []):
        require(not safe_path(root, name).exists(), f"Unreviewed new license: {name}")
    for name, expected in retained.items():
        require(PurePosixPath(name).name == "package.json", "retained_packages expects package.json files")
        pkg = json.loads(safe_path(root, name).read_text(encoding="utf-8"))
        require(pkg.get("license") == expected and "licenses" not in pkg, f"Preserved license changed: {name}")
        check_npm_locks(root, name, expected, protected.keys() | locks.keys())
    if mode == "mitnc":
        lic = safe_path(root, policy["license"])
        line = copyright_line(policy["copyright"])
        raw = lic.read_bytes().replace(b"\r\n", b"\n")
        require(raw.count(line) == 1 and digest(raw.replace(line, ORIGINAL, 1)) == TEMPLATE_SHA256,
                f"Wrong holder or altered MITNC-1.0 terms: {policy['license']}")
        scope = policy["scope"]
        require(scope in protected and SPDX in safe_path(root, scope).read_text(encoding="utf-8"),
                "Need an explicit, protected license scope")
        require(policy.get("readmes"), "Missing README list")
        for name in policy["readmes"]:
            body = safe_path(root, name).read_text(encoding="utf-8")
            folder = posixpath.dirname(name) or "."
            badge = BADGE + "(" + posixpath.relpath(policy["license"], folder) + ")"
            require(body.count(badge) == 1 and "](" + posixpath.relpath(scope, folder) + ")" in body,
                    f"Missing MITNC badge or scope link: {name}")
            require(not re.search(r"!\[licen[cs]e\s*:?\s*(?:MIT|Apache[- ]?2(?:\.0)?|GPL[^\]]*)\]", body, re.I),
                    f"Conflicting license badge: {name}")
        for name in policy.get("packages", []):
            expected = check_package(root, name, lic)
            if expected is not None:
                check_npm_locks(root, name, expected, protected.keys() | locks.keys())
        for name in policy.get("npm_scope_packages", []):
            expected = check_package(root, name, lic, safe_path(root, scope))
            check_npm_locks(root, name, expected, protected.keys() | locks.keys())
        for name in policy.get("skill_manifests", []):
            lines = safe_path(root, name).read_text(encoding="utf-8").splitlines()
            require(lines and lines[0] == "---" and "---" in lines[1:], f"Missing Skill frontmatter: {name}")
            header = lines[1:lines.index("---", 1)]
            values = [line.strip() for line in header if re.match(r"^license\s*:", line)]
            require(values == ["license: " + SPDX], f"Wrong or duplicate Skill license: {name}")
        if "covered" in policy:
            listed = policy["covered"]
            require(listed and len(listed) == len(set(listed)), "Empty or repeated scope entries")
            scope_text = safe_path(root, scope).read_text(encoding="utf-8")
            for name in listed:
                require(safe_path(root, name).is_file() and f"`{name}`" in scope_text,
                        f"Missing file or scope entry: {name}")
            check_scope_tree(root, policy)
    for name in policy.get("robots", []):
        missing = missing_agents(safe_path(root, name).read_bytes())
        require(not missing, f"{name} missing crawler rules: {', '.join(missing)}")
    for pair in policy.get("mirrors", []):
        require(isinstance(pair, list) and len(pair) == 2, "Need a pair of mirror paths")
        require(safe_path(root, pair[0]).read_bytes() == safe_path(root, pair[1]).read_bytes(),
                f"File copies differ: {pair[0]}, {pair[1]}")
    return mode


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--baseline", type=Path, help="Separate trusted checkout containing this checker")
    try:
        args = parser.parse_args()
        verify_tool_notice()
        root = args.root.resolve(strict=True)
        if args.baseline is not None:
            check_baseline(root, args.baseline.resolve(strict=True))
        verified = check(root)
        print(f"License policy OK ({verified}).")
    except (ValueError, OSError, KeyError, TypeError, AttributeError) as exc:
        print(f"License check failed: {exc}", file=sys.stderr)
        sys.exit(1)
