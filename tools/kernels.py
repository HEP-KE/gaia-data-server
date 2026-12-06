"""HPC dispatch kernels for the Gaia tools (pure functions: JSON-safe args ->
JSON-safe dict, output files written to the CWD = the job directory).

Imported two ways: as ``tools.kernels`` inside this server, and as the
top-level module ``kernels`` on a facility node (the staged ``tools/`` dir is
the import root there, so ``gaia`` is a top-level module too). Only numpy and
the declared pip_deps (astroquery) are used - never pydantic, matplotlib, mcp.
"""

try:
    from . import gaia
except ImportError:  # staged on a compute node: tools/ is the import root
    import gaia


def fetch_gaia_sample(min_parallax_mas: float = 10.0, min_parallax_snr: float = 10.0,
                      filename: str = "gaia_sample.csv", data_release: str = "dr4") -> dict:
    """Run the full Gaia ADQL query (DR4 by default, or DR2; with 2MASS
    cross-match) against the ESA archive and write the sample CSV into the
    CWD. Full-table scans need Gaia archive credentials in the node's
    environment (see gaia._login).

    Returns {"n_rows", "file", "data_release", "adql"} - counts and the
    query, never the table.
    """
    out = gaia.fetch_sample_to_csv(float(min_parallax_mas), float(min_parallax_snr),
                                   filename, data_release)
    out["adql"] = gaia.build_adql(float(min_parallax_mas), float(min_parallax_snr), data_release)
    return out
