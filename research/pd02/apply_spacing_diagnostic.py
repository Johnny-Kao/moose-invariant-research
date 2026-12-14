"""C2 diagnostic candidate: keep explicit radius when spacing is not needed."""
from pathlib import Path
import sys

p = Path(sys.argv[1]) / "modules/peridynamics/src/mesh/PeridynamicsMesh.C"
s = p.read_text()
def replace(old, new):
    global s
    assert s.count(old) == 1, old
    s = s.replace(old, new, 1)

replace("    _pdnode_average_spacing[id] = dist_sum / n_fe_neighbors;\n",
        "    // Zero denotes unavailable spacing when there are no adjacent FE elements.\n"
        "    _pdnode_average_spacing[id] = n_fe_neighbors ? dist_sum / n_fe_neighbors : 0.0;\n")
replace("  return _pdnode_average_spacing[node_id];\n",
        "  if (_pdnode_average_spacing[node_id] == 0.0)\n"
        "    mooseError(\"Cannot infer peridynamic average spacing for material point \", node_id,\n"
        "               \" because adjacent finite-element spacing is unavailable.\");\n\n"
        "  return _pdnode_average_spacing[node_id];\n")
assert "if (_has_horizon_number && n_fe_neighbors == 0)" in s
p.write_text(s)
