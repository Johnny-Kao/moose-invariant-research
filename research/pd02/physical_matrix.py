"""Native, paired PD02 result study. Preserve nonzero exits and missing outputs."""
import csv
import json
import math
import re
import subprocess
import sys
from pathlib import Path
from netCDF4 import Dataset, chartostring

root = Path(sys.argv[1]).resolve()
mode = sys.argv[2]
work = Path(sys.argv[3]).resolve() / mode
work.mkdir(parents=True, exist_ok=True)
exe = root / "modules/peridynamics/peridynamics-opt"
# Each patch uses exactly the same uniform 4x4 square material points and areas
# in both FE connectivity variants. The second patch can be separated or near.
h = 0.25
fields = {"thermal": ["temp"], "mechanics": ["disp_x", "disp_y"],
          "fracture": ["disp_x", "disp_y", "damage", "intact_bonds_num"]}
official = {
    "thermal": "heat_conduction/2D_steady_state_BPD.i",
    "mechanics": "simple_tests/2D_regularD_constH_BPD.i",
    "fracture": "failure_tests/2D_stretch_failure_BPD.i",
}
def mesh(path, dx, disconnected):
    # Physical boundary tags 11,12,13,14; FE blocks have common physical tag 1.
    pts, quads, lines = [], [], []
    shared = {}
    for patch, ox in enumerate([0.0, dx]):
        for iy in range(4):
            for ix in range(4):
                ids = []
                for a, b in [(ix, iy), (ix+1, iy), (ix+1, iy+1), (ix, iy+1)]:
                    xy = (ox + a*h, b*h)
                    key = (patch, ix, iy, a, b) if disconnected and patch == 1 else (patch, a, b)
                    if key not in shared:
                        shared[key] = len(pts)+1
                        pts.append(xy)
                    ids.append(shared[key])
                quads.append(ids)
                if iy == 0: lines.append((11, ids[0], ids[1]))
                if ix == 3: lines.append((12, ids[1], ids[2]))
                if iy == 3: lines.append((13, ids[2], ids[3]))
                if ix == 0: lines.append((14, ids[3], ids[0]))
    out = ["$MeshFormat","2.2 0 8","$EndMeshFormat","$PhysicalNames","5",
           '2 1 "material"', '1 11 "bottom"', '1 12 "right"',
           '1 13 "top"', '1 14 "left"', "$EndPhysicalNames","$Nodes",str(len(pts))]
    out += [f"{i} {x} {y} 0" for i,(x,y) in enumerate(pts,1)]
    out += ["$EndNodes","$Elements",str(len(quads)+len(lines))]
    out += [f"{i} 3 2 1 1 " + " ".join(map(str,ids)) for i,ids in enumerate(quads,1)]
    out += [f"{i+len(quads)} 1 2 {tag} {tag} {a} {b}" for i,(tag,a,b) in enumerate(lines,1)]
    out += ["$EndElements"]
    path.write_text("\n".join(out)+"\n")
def input_text(kind, policy):
    src = (root/"modules/peridynamics/test/tests"/official[kind]).read_text()
    horizon = "horizon_number = 3" if policy=="number" else "horizon_radius = 0.75"
    # Retain official solver, material, BC, failure model and postprocessor syntax.
    # Only replace mesh and adjust sideset IDs. Crack stays at original coordinates;
    # the second patch is an independently specified material region.
    cracks = "\n  cracks_start = '0.25 0.5 0'\n  cracks_end = '0.75 0.5 0'" if kind=="fracture" else ""
    new_mesh = f"""[Mesh]
  type = PeridynamicsMesh
  {horizon}{cracks}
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
    src = re.sub(r"(?ms)^\[Mesh\]\s*\n.*?^\[\]\s*$",lambda _:new_mesh,src,count=1)
    for a,b in [(1000,1011),(1001,1012),(1002,1013),(1003,1014)]:
        src = re.sub(rf"(?m)(boundary\s*=\s*){a}\b",rf"\g<1>{b}",src)
    # Native integral measures physical temperature (or displacement) over material.
    # Capture failure rather than silently dropping this oracle if the mesh is invalid.
    var = fields[kind][0]
    p = f"""  [domain_integral]
    type = NodalVariableIntegralPD
    variable = {var}
  []
"""
    if "[Postprocessors]" in src:
        src = src.replace("[Postprocessors]\n","[Postprocessors]\n"+p,1)
    else:
        src += "\n[Postprocessors]\n"+p+"[]\n"
    return src
def val(x):
    try:
        x=float(x)
        return x if math.isfinite(x) else str(x)
    except (TypeError,ValueError):
        return str(x)
def read_output(path, kind):
    with Dataset(path) as f:
        names=[str(n).strip() for n in chartostring(f.variables["name_nod_var"][:])]
        xy=[f.variables[k][:] for k in ("coordx","coordy")] if "coordx" in f.variables else f.variables["coord"][:2]
        selected={}
        for name in fields[kind]:
            if name in names:
                selected[name]=f.variables[f"vals_nod_var{names.index(name)+1}"][-1,:]
        rows=[]
        for i,(x,y) in enumerate(zip(*xy)):
            rows.append([round(float(x),10),round(float(y),10),*[val(selected[k][i]) for k in selected]])
        edges=[]
        for key,v in f.variables.items():
            if key.startswith("connect") and v.ndim==2 and v.shape[1]==2:
                for a,b in v[:]:
                    edges.append(sorted([rows[int(a)-1][:2],rows[int(b)-1][:2]]))
        return {"fields":list(selected),"rows":sorted(rows,key=lambda row:row[:2]),
                "edges":sorted(edges),"finite":all(isinstance(v,(int,float)) for row in rows for v in row[2:]),
                "integral_from_points":sum(row[2]*h*h for row in rows) if selected and all(isinstance(row[2],(int,float)) for row in rows) else None}
def run(kind, name, dx=None, disconnected=False, policy="number"):
    case=work/name
    case.mkdir(exist_ok=True)
    src=(root/"modules/peridynamics/test/tests"/official[kind]).read_text()
    if dx is not None:
        mesh(case/"source.msh",dx,disconnected)
        src=input_text(kind,policy)
    (case/"case.i").write_text(src)
    log=""
    try:
        proc=subprocess.run([str(exe),"-i","case.i","--no-color","Outputs/file_base=result","Outputs/csv=true"],
                            cwd=case,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=240)
        log=proc.stdout
        out={"exit":proc.returncode,"diagnostic":"Cannot infer peridynamic horizon" in log,
             "converged":proc.returncode==0 and bool(re.search(r"(?i)converged|solve.*converg",log))}
    except subprocess.TimeoutExpired as exc:
        log=str(exc.stdout or "")
        out={"exit":"timeout","diagnostic":False,"converged":False}
    (case/"run.log").write_text(log)
    if (case/"result.e").exists():
        try: out["output"]=read_output(case/"result.e",kind)
        except Exception as exc: out["parse_error"]=repr(exc)
    if (case/"result.csv").exists():
        try:
            rows=list(csv.DictReader((case/"result.csv").open()))
            if rows: out["postprocessors"]={k:val(v) for k,v in rows[-1].items()}
        except Exception as exc: out["csv_error"]=repr(exc)
    print(name,json.dumps({k:v for k,v in out.items() if k!="output"}),flush=True)
    if "output" in out:
        o=out["output"]
        print("FIELD",name,"nodes",len(o["rows"]),"bonds",len(o["edges"]),"finite",o["finite"],"integral",o["integral_from_points"],flush=True)
    return out

if __name__ == "__main__":
    results={}
    for kind in official:
        results[f"{kind}_official"]=run(kind,f"{kind}_official")
        for spacing,dx in [("far",3.0),("near",1.125)]:
            for variant,disconnected,policy in [("stitched",False,"number"),("disjoint",True,"number"),("radius",True,"radius")]:
                name=f"{kind}_{spacing}_{variant}"
                results[name]=run(kind,name,dx,disconnected,policy)
    (work/"matrix.json").write_text(json.dumps(results,indent=2,allow_nan=False)+"\n")
