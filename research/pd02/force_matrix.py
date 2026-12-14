"""Native FORCE Jacobian controls using the official input and tester tolerances."""
import json
import math
import re
import subprocess
from pathlib import Path
import physical_matrix as common

root, work, exe = common.root, common.work, common.exe
testdir = root / "modules/peridynamics/test/tests/jacobian_check"
pattern = re.compile(r"\|\|J - Jfd\|\|_F/\|\|J\|\|_F\s?=?\s?(\S+), \|\|J - Jfd\|\|_F\s?=?\s?(\S+)")
args = ["Outputs/exodus=false", "-snes_test_jacobian", "-snes_force_iteration",
        "-snes_type", "ksponly", "-ksp_type", "preonly", "-pc_type", "none",
        "-snes_convergence_test", "skip"]
results = {}
for kind in ("mechanics", "thermomechanics"):
    src = (testdir / f"2D_{kind}_FNOSPD.i").read_text()
    for variant in ("official", "stitched_radius", "disjoint_radius"):
        case = work / f"force_{kind}_{variant}"
        case.mkdir(exist_ok=True)
        text = src
        if variant != "official":
            common.mesh(case / "source.msh", 3.0, variant == "disjoint_radius")
            mesh = """[Mesh]
  type = PeridynamicsMesh
  horizon_radius = 0.75
  [gmg]
    type = FileMeshGenerator
    file = source.msh
  []
  [gpd]
    type = MeshGeneratorPD
    input = gmg
    retain_fe_mesh = false
  []
[]"""
            text, n = re.subn(r"(?ms)^\[Mesh\]\s*\n.*?^\[\]\s*$", lambda _: mesh, text, count=1)
            assert n == 1
        (case / "case.i").write_text(text)
        p = subprocess.run([str(exe), "-i", "case.i", "--no-color", *args],
                           cwd=case, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           text=True, timeout=180)
        (case / "run.log").write_text(p.stdout)
        pairs = []
        for a, b in pattern.findall(p.stdout):
            try:
                pairs.append([float(a.rstrip(".")), float(b.rstrip("."))])
            except ValueError:
                continue
        valid = bool(pairs) and all(math.isfinite(a) and math.isfinite(b)
                                    and a < 1e-7 and b < 1e10 for a, b in pairs)
        out = {"exit": p.returncode, "jacobian_pass": valid and p.returncode == 0,
               "jacobian_pairs": [[v if math.isfinite(v) else str(v) for v in pair] for pair in pairs],
               "spacing_diagnostic": "Cannot infer peridynamic average spacing" in p.stdout}
        results[f"{kind}_{variant}"] = out
        print(kind, variant, json.dumps(out), flush=True)
(work / "force.json").write_text(json.dumps(results, indent=2, allow_nan=False) + "\n")
