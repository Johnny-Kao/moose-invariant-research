# PD02 native result-integrity investigation

Upstream baseline pinned to c5cb7095155feb7bef1892a677d257c238b22485. The research main is not rebased or overwritten: this isolated branch checks out the clean current upstream at runtime. Existing candidate 01/03 and research evidence unchanged.

- Correction: a selected FE block with one element is not sufficient; the element must have no actual FE side neighbors in the full source mesh.
- Hypothesis: an undefined spacing-derived horizon can silently change the native bond graph or contaminate a physical calculation. Addition balance can still add bonds from a neighboring finite-horizon point; zero neighbors does not imply zero PD bonds.
- Falsifier: no native silent topology or physical difference on a relevant case, or baseline fails explicitly; do not claim silent wrong results merely from NaN.
- Geometry: connected unit cells, two disconnected unit cells, a connected pair plus one isolated cell. Retain FE mesh in topology-only test to permit meaningful output even if zero PD bonds. Fixed radius 3 is a limited comparison for these unit cells, not an asserted general spacing convention.
- Native thermal solve on mixed mesh, two Dirichlet nodes and one free material point. Compare actual exit status and temperature output to fixed-radius reference. Official heat-conduction input is a normal regression control.
- C1 research candidate: reject missing adjacent FE spacing only when horizon_number is requested. Explicit horizon_radius path unchanged (average spacing may still be undefined; separately investigate if material). Do not invent fallback spacing or claim C1 supports arbitrary isolated point physics. No production/staging/issue/PR authorization.
- Budget: one hosted Linux job, one full Peridynamics build plus one incremental rebuild, no repeated matrix or local machine. Preserve exact outputs and failures. Branch-specific push; inherited main-only builds not triggered. Historical scheduled workflows are not invoked.
