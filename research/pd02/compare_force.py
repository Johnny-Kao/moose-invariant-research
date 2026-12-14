"""Require normal Jacobian controls and targeted diagnostic; retain baseline observations."""
from pathlib import Path
import json
import sys
root = Path(sys.argv[1])
b, c = [json.loads((root / x / "force.json").read_text()) for x in ("baseline", "diagnostic")]
checks = {}
for kind in ("mechanics", "thermomechanics"):
    for v in ("official", "stitched_radius"):
        k = f"{kind}_{v}"
        checks[k] = b[k]["jacobian_pass"] and c[k]["jacobian_pass"]
    k = f"{kind}_disjoint_radius"
    checks[k + "_diagnostic"] = c[k]["exit"] != 0 and c[k]["spacing_diagnostic"]
summary = {"checks": checks, "baseline": b, "candidate": c,
           "scope": "Diagnostic only; no assumed spacing convention or claim of general physical recovery."}
print(json.dumps(summary, indent=2))
(root / "comparison.json").write_text(json.dumps(summary, indent=2) + "\n")
if not all(checks.values()):
    raise SystemExit("Native controls not all satisfied; inspect logs.")
