import os
import json
import hashlib
import yaml
from datetime import datetime, UTC

BASELINE_FILE = "reports/baseline_snapshot.json"
DRIFT_REPORT = "reports/config_drift_report.json"


def hash_file(path):
    """Return SHA-256 hash of a file"""
    h = hashlib.sha256()
    try:
        with open(path, "rb") as f:
            while chunk := f.read(8192):
                h.update(chunk)
        return h.hexdigest()
    except Exception:
        return None


def load_targets():
    """Load monitored paths and file types"""
    with open("config/drift_targets.yml", "r") as f:
        return yaml.safe_load(f)


def build_snapshot(targets):
    """Create a snapshot of monitored configuration files"""
    snapshot = {}

    for base in targets["monitor"]["paths"]:
        if not os.path.exists(base):
            continue

        for root, _, files in os.walk(base):
            for file in files:
                ext = os.path.splitext(file)[1].lower()
                if ext in targets["monitor"]["file_types"]:
                    full_path = os.path.join(root, file)
                    snapshot[full_path] = {
                        "hash": hash_file(full_path),
                        "mtime": os.path.getmtime(full_path),
                    }

    return snapshot


def load_baseline():
    """Load baseline snapshot created by Sierra-5"""
    if not os.path.exists(BASELINE_FILE):
        print("[ERROR] Baseline not found. Run Sierra-5 first.")
        exit(1)

    with open(BASELINE_FILE, "r") as f:
        return json.load(f)


def detect_drift(baseline, current):
    """Compare baseline and current snapshot"""
    added = {}
    removed = {}
    modified = {}

    for path, data in current.items():
        if path not in baseline:
            added[path] = data
        else:
            if data["hash"] != baseline[path]["hash"]:
                modified[path] = {
                    "baseline": baseline[path],
                    "current": data,
                }

    for path in baseline:
        if path not in current:
            removed[path] = baseline[path]

    return added, removed, modified


def save_report(added, removed, modified):
    """Write drift report"""
    report = {
        "timestamp": datetime.now(UTC).isoformat(),
        "summary": {
            "added": len(added),
            "removed": len(removed),
            "modified": len(modified),
        },
        "details": {
            "added": added,
            "removed": removed,
            "modified": modified,
        },
    }

    os.makedirs("reports", exist_ok=True)

    with open(DRIFT_REPORT, "w") as f:
        json.dump(report, f, indent=2)

    return report


def main():
    print("[INFO] Sierra-6 OT Config Drift Monitor starting...")

    targets = load_targets()
    baseline = load_baseline()
    current_snapshot = build_snapshot(targets)

    added, removed, modified = detect_drift(baseline, current_snapshot)
    report = save_report(added, removed, modified)

    print("[OK] Drift detection complete")
    print(f"[REPORT] {DRIFT_REPORT}")
    print(f"Added: {report['summary']['added']}")
    print(f"Removed: {report['summary']['removed']}")
    print(f"Modified: {report['summary']['modified']}")


if __name__ == "__main__":
    main()
