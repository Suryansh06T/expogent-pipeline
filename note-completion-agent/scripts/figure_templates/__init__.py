#!/usr/bin/env python3
"""Registry of deterministic figure archetypes.

A template turns planner-supplied `params` into a fixed LaTeX snippet. Because
the snippet shape is authored once and compile-checked, a template figure needs
no model call and no render/repair loop at build time: the only per-figure
variation is the parameters. Adding a new archetype means adding a module here
and listing its name in `_MODULES`.
"""

import importlib
import json

_MODULES = [
    "basis_images",
    "block_matrix",
    "boundary_region",
    "brillouin_zone",
    "commutative_grid",
    "commutative_square",
    "commutative_triangle",
    "composition_row",
    "complex_phase",
    "control_volume",
    "coordinate_axes",
    "coset_partition",
    "cube_grid",
    "degenerate_subspace",
    "dispersion_curve",
    "energy_ladder",
    "energy_profile",
    "fischer_projection",
    "flowchart",
    "function_plot",
    "functional_group",
    "gaussian_curve",
    "interface_boundary",
    "interface_fields",
    "lewis_structure",
    "linear_map_schema",
    "measurement_schematic",
    "mechanism_steps",
    "mixing_chambers",
    "mo_diagram",
    "newman_projection",
    "orbit_field",
    "particle_exchange",
    "periodic_table",
    "phase_portrait",
    "plane_arrangement",
    "plane_decomposition",
    "polygon_symmetry",
    "potential_curve",
    "precession_cone",
    "reaction_scheme",
    "reservoir_bath",
    "resonance_structures",
    "rotation_frames",
    "spacetime_lightcone",
    "sphere_cylinder",
    "stern_gerlach",
    "subspace_partition",
    "subspace_venn",
    "time_evolution",
    "wavefronts",
]

REGISTRY = {}


def _load():
    for mod_name in _MODULES:
        mod = importlib.import_module(f"{__name__}.{mod_name}")
        REGISTRY[mod.NAME] = mod
    return REGISTRY


def catalog():
    """Return template metadata sorted by name, safe to serialize as JSON."""
    if not REGISTRY:
        _load()
    out = []
    for name in sorted(REGISTRY):
        mod = REGISTRY[name]
        out.append({
            "name": name,
            "summary": mod.SUMMARY,
            "engines": list(mod.ENGINES),
            "required": list(getattr(mod, "REQUIRED", ())),
            "defaults": dict(getattr(mod, "DEFAULTS", {})),
        })
    return out


def names():
    return [item["name"] for item in catalog()]


def get(name):
    if not REGISTRY:
        _load()
    if name not in REGISTRY:
        raise KeyError(name)
    return REGISTRY[name]


def render(name, params, engine=None):
    """Render template `name` with `params`; engine defaults to the first."""
    mod = get(name)
    if engine is None:
        engine = mod.ENGINES[0]
    return mod.render(params or {}, engine)


def catalog_text():
    """A compact catalog the planner can read when choosing a template."""
    lines = []
    for item in catalog():
        lines.append(f"- {item['name']} [{', '.join(item['engines'])}]: "
                     f"{item['summary']}")
        if item["required"]:
            lines.append(f"    required params: {', '.join(item['required'])}")
        if item["defaults"]:
            pairs = ", ".join(
                f"{key}={json.dumps(value, ensure_ascii=False)}"
                for key, value in item["defaults"].items())
            lines.append(f"    optional params: {pairs}")
    return "\n".join(lines)
