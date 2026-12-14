"""Research-only spacing hypothesis for regular axis-aligned square cells.

Not a production fix: the isolated-element spacing convention needs maintainer
agreement. Evaluate whether a unit-grid-equivalent spacing restores physics.
"""
from pathlib import Path
import sys
p=Path(sys.argv[1])/"modules/peridynamics/src/mesh/PeridynamicsMesh.C"
s=p.read_text()
anchor="    _pdnode_coord[id] = fe_elem->vertex_average();\n"
assert s.count(anchor)==1
# On the deliberately regular square input, sqrt(area) is the known spacing.
# For arbitrary geometry do not silently generalize the formula.
s=s.replace(anchor,"""    if (n_fe_neighbors == 0)
    {
      if (fe_elem->dim() != 2 || fe_elem->n_vertices() != 4)
        mooseError("Research spacing hypothesis requires a square 2D element.");
      const Real spacing = std::sqrt(fe_elem->volume());
      const auto center = fe_elem->vertex_average();
      for (unsigned int side = 0; side < fe_elem->n_sides(); ++side)
      {
        const auto ids = fe_elem->nodes_on_side(side);
        const auto edge = fe_elem->point(ids[1]) - fe_elem->point(ids[0]);
        const auto midpoint = (fe_elem->point(ids[0]) + fe_elem->point(ids[1])) * 0.5;
        if (std::abs(edge.norm() - spacing) > 1e-10 * spacing ||
            std::abs((midpoint - center).norm() - 0.5 * spacing) > 1e-10 * spacing)
          mooseError("Research spacing hypothesis requires a square 2D element.");
      }
      dist_sum = spacing;
      n_fe_neighbors = 1;
    }

"""+anchor,1)
p.write_text(s)
