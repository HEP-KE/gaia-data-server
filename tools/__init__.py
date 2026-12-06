"""Gaia (DR4 / DR2) solar-neighbourhood tools. Only names in __all__ become MCP tools.

The tools live in cmd_tools.py (data layer: gaia.py; figure style:
plotting.py; HPC kernels: kernels.py). Add your own modules here and extend
__all__ to expose new tools - nothing else changes. Discovery tools
(list_gaia_skills, list_gaia_datasets, ...) live in tools.meta; the dataset
registry in tools.registry.
"""

from .cmd_tools import (
    apply_gaia_quality_filters,
    compare_distance_shells,
    compute_gaia_absolute_magnitudes,
    fetch_gaia_sample,
    plot_gaia_cmd,
    plot_gaia_luminosity_function,
    plot_gaia_sky_map,
    plot_hyades,
    plot_infrared_cmd,
    plot_kinematics_cmd,
    plot_variable_stars_cmd,
    plot_white_dwarfs,
)
from .common import ArtifactResult  # noqa: F401 - re-exported for notebooks / clients

__all__ = [
    "fetch_gaia_sample",
    "apply_gaia_quality_filters",
    "compute_gaia_absolute_magnitudes",
    "plot_gaia_cmd",
    "compare_distance_shells",
    "plot_kinematics_cmd",
    "plot_variable_stars_cmd",
    "plot_infrared_cmd",
    "plot_gaia_sky_map",
    "plot_hyades",
    "plot_white_dwarfs",
    "plot_gaia_luminosity_function",
]

# HPC dispatch manifest (collected by mcp_server.dispatch / export_dispatch_pack).
# Function paths are relative to tools/ (the staged pack root).
DISPATCH_KERNELS = {
    "fetch_gaia_sample": {
        "function": "kernels.fetch_gaia_sample",
        "args_shape": "{'min_parallax_mas': float (>= 1; 10 = 100 pc), 'min_parallax_snr': float (default 10), 'data_release': 'dr4' | 'dr2' (default 'dr4')}",
        "pip_deps": ["numpy", "astroquery"],
        "duration_hint_s": 1800,
        "returns": "n_rows, file ('gaia_sample.csv' in the job dir, same columns as the local tool's CSV), data_release, adql",
    },
}

# The archive query is a full-table scan (~13 min for the DR2 100 pc sample):
# serialize it, heartbeat progress, and make it HPC-dispatchable.
fetch_gaia_sample.weight = "heavy"
