"""Read pip-audit JSON on stdin and decide whether CI fails.

Fails when a dependency has a known vulnerability that a newer version fixes
(Dependabot or a version bump can act on it). Vulnerabilities with no fixed
version yet are listed as warnings and in the job summary, so they stay
visible without leaving CI red for something nobody can update.
"""
import json
import os
import sys


def main() -> int:
    data = json.load(sys.stdin)
    fixable, unfixed = [], []
    seen = set()
    for dep in data.get("dependencies", []):
        for vuln in dep.get("vulns", []):
            key = (dep["name"], vuln["id"])
            if key in seen:
                continue
            seen.add(key)
            row = (dep["name"], dep.get("version", "?"), vuln["id"],
                   ", ".join(vuln.get("aliases") or []), ", ".join(vuln.get("fix_versions") or []))
            (fixable if vuln.get("fix_versions") else unfixed).append(row)

    lines = ["## Dependency audit", ""]
    if not fixable and not unfixed:
        lines.append("No known vulnerabilities.")
    for title, rows in (("Fix available (fails CI)", fixable), ("No fix released yet (warning)", unfixed)):
        if rows:
            lines += [f"### {title}", "", "| Package | Version | ID | Aliases | Fixed in |", "|---|---|---|---|---|"]
            lines += [f"| {n} | {v} | {i} | {a} | {f or '-'} |" for n, v, i, a, f in rows]
            lines.append("")
    summary = "\n".join(lines) + "\n"
    print(summary)
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(summary)
    for n, v, i, _a, f in fixable:
        print(f"::error::{n} {v} has {i}; fixed in {f}")
    for n, v, i, _a, _f in unfixed:
        print(f"::warning::{n} {v} has {i}; no fixed version yet")
    return 1 if fixable else 0


if __name__ == "__main__":
    sys.exit(main())
