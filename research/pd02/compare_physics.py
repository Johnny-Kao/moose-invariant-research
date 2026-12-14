"""Classify exact geometry controls and numerical output; no inferred PASS."""
import json,math,sys
from pathlib import Path
p=Path(sys.argv[1])
m={v:json.loads((p/v/"matrix.json").read_text()) for v in ("baseline","guarded","spacing")}
def ok(r):
    return r["exit"]==0 and r.get("output",{}).get("finite") and bool(r["output"]["fields"]) and bool(r["output"]["rows"])
def close(a,b):
    return isinstance(a,(float,int)) and isinstance(b,(float,int)) and math.isclose(a,b,rel_tol=1e-7,abs_tol=1e-10)
def same(a,b):
    if not ok(a) or not ok(b): return False
    x,y=a["output"],b["output"]
    return x["fields"]==y["fields"] and x["edges"]==y["edges"] and len(x["rows"])==len(y["rows"]) and all(r[:2]==s[:2] and all(close(u,v) for u,v in zip(r[2:],s[2:])) for r,s in zip(x["rows"],y["rows"]))
def compare(a,b):
    if not ok(a) or not ok(b): return {"both_success":False}
    x,y=a["output"],b["output"]
    if x["fields"]!=y["fields"]: return {"both_success":True,"field_mismatch":True}
    xx={tuple(r[:2]):r[2:] for r in x["rows"]}; yy={tuple(r[:2]):r[2:] for r in y["rows"]}
    shared=xx.keys()&yy.keys()
    diffs={k:max((abs(xx[c][i]-yy[c][i]) for c in shared),default=None) for i,k in enumerate(x["fields"])}
    return {"both_success":True,"baseline_nodes":len(xx),"reference_nodes":len(yy),
            "baseline_bonds":len(x["edges"]),"reference_bonds":len(y["edges"]),
            "missing_points":len(yy.keys()-xx.keys()),"max_shared_field_error":diffs,
            "baseline_integral":a.get("postprocessors",{}).get("domain_integral"),
            "reference_integral":b.get("postprocessors",{}).get("domain_integral"),
            "baseline_field_integral":x["integral_from_points"],"reference_field_integral":y["integral_from_points"],
            "same":same(a,b)}
summary={}
for kind in ("thermal","mechanics","fracture"):
    official=f"{kind}_official"
    for loc in ("far","near"):
        names={x:f"{kind}_{loc}_{x}" for x in ("stitched","disjoint","radius")}
        b,g,s=[{x:m[v][n] for x,n in names.items()} for v in ("baseline","guarded","spacing")]
        key=f"{kind}_{loc}"
        # Stitched mesh is independent geometry oracle. Fixed radius comparison
        # only corroborates it when both produce equivalent physical results.
        summary[key]={"official_guard_unchanged":same(m["baseline"][official],m["guarded"][official]),
                      "official_spacing_unchanged":same(m["baseline"][official],m["spacing"][official]),
                      "reference_radius_matches_stitched":same(b["radius"],b["stitched"]),
                      "baseline_disjoint_vs_stitched":compare(b["disjoint"],b["stitched"]),
                      "baseline_disjoint_exit":b["disjoint"]["exit"],
                      "guard_diagnostic":g["disjoint"]["exit"]!=0 and g["disjoint"]["diagnostic"],
                      "guard_stitched_unchanged":same(b["stitched"],g["stitched"]),
                      "guard_radius_unchanged":same(b["radius"],g["radius"]),
                      "spacing_disjoint_vs_stitched":compare(s["disjoint"],b["stitched"]),
                      "spacing_stitched_unchanged":same(b["stitched"],s["stitched"]),
                      "spacing_radius_unchanged":same(b["radius"],s["radius"])}
(p/"matrix-comparison.json").write_text(json.dumps(summary,indent=2)+"\n")
print(json.dumps(summary,indent=2))
# Do not equate the experimental classification with an unconditional CI pass.
# Mandatory regular official controls must be valid in all three binaries.
if not all(v["official_guard_unchanged"] and v["official_spacing_unchanged"] for v in summary.values()):
    raise SystemExit("Official native physical controls did not match")
