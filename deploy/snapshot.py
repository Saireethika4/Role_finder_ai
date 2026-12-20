"""Refresh aggregate dashboard metrics only. Review the JSON before committing."""
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
from urllib.request import urlopen

with urlopen("http://127.0.0.1:8501/results", timeout=10) as response:
    data = json.load(response)
keys = ("total_companies", "total_roles", "identified_people", "verified_matches",
        "pending_reviews", "coverage_pct", "total_searches", "not_found")
status = Counter(person["verification_status"] for person in data["people"])
status["needs_review"] += status["pending"]
activity = {}
for job in data["jobs"]:
    day = datetime.fromisoformat(job["updated_at"]).date().isoformat()
    row = activity.setdefault(day, {"searches": 0, "matched": 0})
    row["searches"] += 1
    row["matched"] += int(job["status"] == "done")
snapshot = {
    "asOf": datetime.now(timezone.utc).date().isoformat(),
    "stats": {key: data["stats"][key] for key in keys},
    "status": {key: status[key] for key in ("verified", "needs_review", "rejected", "not_found")},
    "activity": activity,
}
target = Path(__file__).resolve().parents[1] / "frontend" / "summary.json"
target.write_text(json.dumps(snapshot, indent=2, sort_keys=True) + "\n", encoding="utf-8")
