"""Mutation gate: stdin is `mutmut results`; stats come from export-cicd-stats.

Fails unless no mutant survives in budget.privacy and >= 90% are killed overall.
"""

import json
import sys
from pathlib import Path

stats = json.loads(Path("mutants/mutmut-cicd-stats.json").read_text(encoding="utf-8"))
survivors = [ln.strip() for ln in sys.stdin if ln.strip().endswith(": survived")]
privacy = [s for s in survivors if s.startswith("budget.privacy.")]
score = stats["killed"] / stats["total"]
print(
    f"mutmut: {stats['killed']}/{stats['total']} killed ({score:.1%}), "
    f"{stats['timeout']} timeout, {stats['survived']} survived, "
    f"{len(privacy)} survived in budget.privacy"
)
for s in privacy:
    print(f"  {s}")
sys.exit(0 if not privacy and score >= 0.90 else 1)
