"""Keep native evidence, control failures, and candidate qualification distinct."""
import json
import math
import sys
from pathlib import Path

root = Path(sys.argv[1])
b = json.loads((root / "baseline/results.json").read_text())
g = json.loads((root / "guarded/results.json").read_text())

def edges(r, n):
    return r[n]["exit"] == 0 and r[n].get("output", {}).get("edge_elements")
def successful(r, n):
    return r[n]["exit"] == 0 and "output" in r[n]
def temp(r, n):
    return r[n].get("output", {}).get("temperatures")
def equal_temp(a, z):
    if not a or not z or len(a) != len(z):
        return False
    return all(isinstance(y, (int, float)) and isinstance(v, (int, float))
               and math.isclose(x, u, abs_tol=1e-10)
               and math.isclose(y, v, abs_tol=1e-9, rel_tol=1e-9)
               for (x, y), (u, v) in zip(sorted(a), sorted(z)))

controls = {
    "baseline_connected_number": edges(b, "connected_number") == 1,
    "baseline_connected_radius": edges(b, "connected_radius") == 1,
    "baseline_disconnected_radius": edges(b, "disconnected_radius") == 1,
    "baseline_mixed_radius": edges(b, "mixed_radius") == 3,
    "guard_connected_number": edges(g, "connected_number") == 1,
    "guard_connected_radius": edges(g, "connected_radius") == 1,
    "guard_disconnected_radius": edges(g, "disconnected_radius") == 1,
    "guard_mixed_radius": edges(g, "mixed_radius") == 3,
    "guard_rejects_disconnected_number": g["disconnected_number"]["exit"] != 0 and g["disconnected_number"]["diagnostic"],
    "guard_rejects_mixed_number": g["mixed_number"]["exit"] != 0 and g["mixed_number"]["diagnostic"],
    "guard_preserves_official_heat": successful(b, "official_heat") and successful(g, "official_heat") and equal_temp(temp(b, "official_heat"), temp(g, "official_heat")),
    "guard_preserves_explicit_radius_thermal": successful(b, "thermal_radius") and successful(g, "thermal_radius") and equal_temp(temp(b, "thermal_radius"), temp(g, "thermal_radius")),
}
classification = {
    "silent_topology_difference": successful(b, "disconnected_number") and successful(b, "disconnected_radius") and edges(b, "disconnected_number") != edges(b, "disconnected_radius"),
    "baseline_mixed_number_exit": b["mixed_number"]["exit"],
    "baseline_thermal_number_exit": b["thermal_number"]["exit"],
    "baseline_thermal_number_finite": b["thermal_number"].get("output", {}).get("finite"),
    "finite_thermal_difference_from_fixed_radius": bool(successful(b, "thermal_number") and successful(b, "thermal_radius") and b["thermal_number"]["output"].get("finite") and b["thermal_radius"]["output"].get("finite") and not equal_temp(temp(b, "thermal_number"), temp(b, "thermal_radius"))),
    "guarded_thermal_number_exit": g["thermal_number"]["exit"],
}
summary = {"controls": controls, "observations": classification,
           "scope": "Topology differential is not by itself proof of wrong final physical results; isolated FE spacing is not uniquely defined. C1 is an experimental diagnostic, not a universal geometry policy."}
(root / "comparison.json").write_text(json.dumps(summary, indent=2) + "\n")
print(json.dumps(summary, indent=2))
if not all(controls.values()):
    raise SystemExit("One or more native controls failed; inspect evidence before qualifying candidate.")
