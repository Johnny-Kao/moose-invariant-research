"""Native MOOSE mesh and thermal-solver probes, not a synthetic RED/GREEN oracle."""
import csv
import json
import math
import subprocess
import sys
from pathlib import Path

from netCDF4 import Dataset, chartostring

root = Path(sys.argv[1]).resolve()
mode = sys.argv[2]
work = Path(sys.argv[3]).resolve() / mode
work.mkdir(parents=True, exist_ok=True)
exe = root / "modules/peridynamics/peridynamics-opt"

def gmsh(path, intervals):
    # Separate elements share vertex IDs only when their coordinates match.
    points, cells = {}, []
    for left, right in intervals:
        cell = []
        for xy in [(left, 0), (right, 0), (right, 1), (left, 1)]:
            if xy not in points:
                points[xy] = len(points) + 1
            cell.append(points[xy])
        cells.append(cell)
    lines = ["$MeshFormat", "2.2 0 8", "$EndMeshFormat",
             "$PhysicalNames", "1", '2 1 "material"', "$EndPhysicalNames",
             "$Nodes", str(len(points))]
    lines += [f"{idx} {x} {y} 0" for (x, y), idx in points.items()]
    lines += ["$EndNodes", "$Elements", str(len(cells))]
    lines += [f"{i} 3 2 1 1 " + " ".join(map(str, c))
              for i, c in enumerate(cells, 1)]
    lines += ["$EndElements"]
    path.write_text("\n".join(lines) + "\n")

def mesh_input(mesh, radius, retain, thermal=False):
    text = f"""[Mesh]
  type = PeridynamicsMesh
  {radius}
  [fe]
    type = FileMeshGenerator
    file = {mesh}
  []
  [pd]
    type = MeshGeneratorPD
    input = fe
    retain_fe_mesh = {'true' if retain else 'false'}
  []
"""
    if thermal:
        text += """  [left]
    type = BoundingBoxNodeSetGenerator
    input = pd
    bottom_left = '0.49 0.49 -0.01'
    top_right = '0.51 0.51 0.01'
    new_boundary = left_pd
  []
  [right]
    type = BoundingBoxNodeSetGenerator
    input = left
    bottom_left = '2.74 0.49 -0.01'
    top_right = '2.76 0.51 0.01'
    new_boundary = right_pd
  []
"""
    return text + "[]\n"

thermal_input = """[Variables]
  [temp]
    initial_condition = 0
  []
[]
[AuxVariables]
  [bond_status]
    order = CONSTANT
    family = MONOMIAL
    initial_condition = 1
  []
[]
[Kernels]
  [heat_conduction]
    type = HeatConductionBPD
    variable = temp
  []
[]
[BCs]
  [left]
    type = DirichletBC
    variable = temp
    boundary = left_pd
    value = 0
  []
  [right]
    type = DirichletBC
    variable = temp
    boundary = right_pd
    value = 1
  []
[]
[Materials]
  [thermal_mat]
    type = ThermalConstantHorizonMaterialBPD
    temperature = temp
    thermal_conductivity = 1
  []
[]
[Preconditioning]
  [SMP]
    type = SMP
    full = true
  []
[]
[Executioner]
  type = Steady
  solve_type = NEWTON
[]
[Outputs]
  exodus = true
  file_base = thermal
[]
"""

def read_mesh(path):
    with Dataset(path) as f:
        blocks = []
        for name, var in f.variables.items():
            if name.startswith("connect") and var.ndim == 2:
                blocks.append({"name": name, "shape": list(var.shape),
                               "type": str(getattr(var, "elem_type", ""))})
        return {"nodes": len(f.dimensions["num_nodes"]),
                "edge_elements": sum(b["shape"][0] for b in blocks if b["shape"][1] == 2),
                "blocks": blocks}

def read_thermal(path):
    with Dataset(path) as f:
        names = [str(n).strip() for n in chartostring(f.variables["name_nod_var"][:])]
        i = names.index("temp") + 1
        x = f.variables["coordx"][:] if "coordx" in f.variables else f.variables["coord"][0, :]
        t = f.variables[f"vals_nod_var{i}"][-1, :]
        values = [[float(xx), float(tt)] for xx, tt in zip(x, t)]
        return {"finite": all(math.isfinite(v) for _, v in values),
                "temperatures": [[x, v if math.isfinite(v) else str(v)] for x, v in values]}

results = {}
def run(name, input_path, args, output, read):
    try:
        p = subprocess.run([str(exe), "-i", str(input_path), "--no-color", *args],
                           cwd=input_path.parent, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, text=True, timeout=180)
        log = p.stdout
        result = {"exit": p.returncode,
                  "diagnostic": "Cannot infer peridynamic horizon" in log}
        if output.exists():
            try:
                result["output"] = read(output)
            except Exception as exc:
                result["parse_error"] = repr(exc)
    except subprocess.TimeoutExpired as exc:
        log = str(exc.stdout or "")
        result = {"exit": "timeout", "diagnostic": False}
    (input_path.parent / "run.log").write_text(log)
    results[name] = result
    print(name, json.dumps(result), flush=True)

geometries = {
    "connected": [(0, 1), (1, 2)],
    "disconnected": [(0, 1), (1.25, 2.25)],
    "mixed": [(0, 1), (1, 2), (2.25, 3.25)],
}
for name, intervals in geometries.items():
    for policy, radius in [("number", "horizon_number = 3"), ("radius", "horizon_radius = 3")]:
        tag = f"{name}_{policy}"
        case = work / tag
        case.mkdir(exist_ok=True)
        gmsh(case / "source.msh", intervals)
        inp = case / "case.i"
        inp.write_text(mesh_input("source.msh", radius, True))
        mesh = case / "generated.e"
        run(tag, inp, ["--mesh-only", str(mesh)], mesh, read_mesh)

# Nontrivial solve: two prescribed temperatures and one free material point.
# Fixed radius is a reference for these unit-width cells, not a universal
# definition of spacing on disconnected/irregular meshes.
for policy, radius in [("number", "horizon_number = 3"), ("radius", "horizon_radius = 3")]:
    case = work / f"thermal_{policy}"
    case.mkdir(exist_ok=True)
    gmsh(case / "source.msh", geometries["mixed"])
    inp = case / "case.i"
    inp.write_text(mesh_input("source.msh", radius, False, True) + thermal_input)
    run(f"thermal_{policy}", inp, [], case / "thermal.e", read_thermal)

# Existing official heat-conduction input, with a research-only output path.
case = work / "official_heat"
case.mkdir(exist_ok=True)
inp = case / "case.i"
inp.write_text((root / "modules/peridynamics/test/tests/heat_conduction/2D_steady_state_BPD.i").read_text())
run("official_heat", inp, ["Outputs/file_base=official_heat"], case / "official_heat.e", read_thermal)
(work / "results.json").write_text(json.dumps(results, indent=2, allow_nan=False) + "\n")
