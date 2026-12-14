"""Research candidate C1: fail explicitly if a spacing-derived horizon is undefined.
Do not reject explicit-radius cases or choose a geometric spacing convention here.
"""
from pathlib import Path
import sys

path = Path(sys.argv[1]) / "modules/peridynamics/src/mesh/PeridynamicsMesh.C"
source = path.read_text()
anchor = "    _pdnode_coord[id] = fe_elem->vertex_average();\n"
assert source.count(anchor) == 1
assert "_pdnode_average_spacing[id] = dist_sum / n_fe_neighbors;" in source
guard = """    if (_has_horizon_number && n_fe_neighbors == 0)
      mooseError("Cannot infer peridynamic horizon from element ",
                 eid,
                 " because it has no adjacent finite elements.");

"""
path.write_text(source.replace(anchor, guard + anchor, 1))
