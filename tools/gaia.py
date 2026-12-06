"""Gaia data layer (DR4 and DR2): the archive query, the bundled DR2
fallback, and the quality cuts.

Everything here is plain Python/NumPy — no MCP imports. The MCP tools in
cmd_tools.py call these functions.

Reference: Gaia Collaboration, Babusiaux et al., "Gaia Data Release 2:
Observational Hertzsprung-Russell diagrams", A&A 616, A10 (2018),
arXiv:1804.09378. The selection below is their Sect. 2.1 (Eqs. 1-3); the
100 pc sample of Fig. 5c (parallax >= 10 mas) contains 212,728 stars.

DR4 (released 2 December 2026, gaiadr4.gaia_source) is the default release.
DR2 stays for the exact Babusiaux et al. reproduction and the offline
snapshot. DR4 differences handled here: no phot_bp_rp_excess_factor column
(computed in the query from the mean fluxes, the same definition), no
2MASS cross-match of its own (bridged through gaiadr4.dr3_neighbourhood to
the DR3 one), RUWE for the astrometric cut, and a POSSIBLE value of
phot_variable_flag (counted as not variable).
"""

import gzip
import os
from pathlib import Path

import numpy as np

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
BUNDLED_FILE = DATA_DIR / "gaia_dr2_100pc.csv.gz"

# The published star count of Babusiaux et al. (2018) Fig. 5c, for comparison
# (a DR2 number: it does not apply to DR4 samples).
PUBLISHED_100PC_COUNT = 212_728

DEFAULT_RELEASE = "dr4"

# Per-release ADQL pieces. The excess factor is (BP flux + RP flux) / G flux,
# which DR2 publishes as phot_bp_rp_excess_factor and DR4 no longer does.
RELEASES = {
    "dr4": {
        "number": 4,
        "label": "DR4",
        "excess": "(g.phot_bp_mean_flux + g.phot_rp_mean_flux) / g.phot_g_mean_flux",
        "ruwe": "g.ruwe",
        "from": (
            "FROM gaiadr4.gaia_source AS g "
            "LEFT OUTER JOIN gaiadr4.dr3_neighbourhood AS nb "
            "ON g.source_id = nb.source_id AND nb.probable_match = 'true' "
            "LEFT OUTER JOIN gaiadr3.tmass_psc_xsc_best_neighbour AS bn "
            "ON nb.dr3_source_id = bn.source_id "
            "LEFT OUTER JOIN gaiadr3.tmass_psc_xsc_join AS xj "
            "ON bn.clean_tmass_psc_xsc_oid = xj.clean_tmass_psc_xsc_oid "
            "LEFT OUTER JOIN gaiadr1.tmass_original_valid AS tm "
            "ON xj.original_psc_source_id = tm.designation "
        ),
    },
    "dr2": {
        "number": 2,
        "label": "DR2",
        "excess": "g.phot_bp_rp_excess_factor",
        "ruwe": None,   # DR2 gaia_source has no RUWE column
        "from": (
            "FROM gaiadr2.gaia_source AS g "
            "LEFT OUTER JOIN gaiadr2.tmass_best_neighbour AS bn "
            "ON g.source_id = bn.source_id "
            "LEFT OUTER JOIN gaiadr1.tmass_original_valid AS tm "
            "ON bn.tmass_oid = tm.tmass_oid "
        ),
    },
}

# Anonymous archive users get a ~1 min job time-out and at most 50,000 rows
# (archive upgrade of October 2026). A result this long has been truncated.
ANONYMOUS_ROW_LIMIT = 50_000

# Columns the pipeline carries. Names are exactly the Gaia archive column
# names (https://gea.esac.esa.int/archive/) so they can be looked up in the
# docs — with exceptions created at fetch time: "variable" is
# phot_variable_flag recoded to 1.0/0.0 (keeps every column numeric), j_m /
# ks_m come from the server-side 2MASS cross-match (NaN if unmatched),
# phot_bp_rp_excess_factor is computed in the DR4 query, ruwe is NaN for DR2,
# and gaia_dr is the data release number (4 or 2) stamped on every row.
COLUMNS = [
    "source_id",
    "l",
    "b",
    "parallax",
    "parallax_over_error",
    "phot_g_mean_mag",
    "bp_rp",
    "phot_bp_rp_excess_factor",
    "phot_g_mean_flux_over_error",
    "phot_bp_mean_flux_over_error",
    "phot_rp_mean_flux_over_error",
    "visibility_periods_used",
    "astrometric_chi2_al",
    "astrometric_n_good_obs_al",
    "ruwe",
    "pmra",
    "pmdec",
    "radial_velocity",
    "variable",
    "j_m",
    "ks_m",
    "gaia_dr",
]

# Columns not read straight from g.<name> by the ADQL.
_DERIVED = ("phot_bp_rp_excess_factor", "ruwe", "variable", "j_m", "ks_m", "gaia_dr")

# The bundled file was fetched with exactly these cuts; a fallback query
# cannot go below them.
BUNDLED_MIN_PARALLAX_MAS = 10.0
BUNDLED_MIN_PARALLAX_SNR = 10.0


def _release(release: str) -> dict:
    try:
        return RELEASES[release]
    except KeyError:
        raise ValueError(f"data_release must be one of {sorted(RELEASES)}, got {release!r}") from None


def build_adql(min_parallax_mas: float, min_parallax_snr: float,
               release: str = DEFAULT_RELEASE) -> str:
    """The full-sample ADQL query (no TOP: a truncated result is NOT a random
    sample — the archive returns rows in an arbitrary, correlated order; use
    the random_index column if you ever need an unbiased subsample). The
    LEFT JOINs attach 2MASS infrared photometry server-side where a
    cross-match exists (DR4: via the DR3 source it probably matches)."""
    rel = _release(release)
    select = [f"g.{name}" for name in COLUMNS if name not in _DERIVED]
    select.append(f"{rel['excess']} AS phot_bp_rp_excess_factor")
    if rel["ruwe"]:
        select.append(f"{rel['ruwe']} AS ruwe")
    select += ["g.phot_variable_flag", "tm.j_m", "tm.ks_m"]
    return (
        f"SELECT {', '.join(select)} "
        + rel["from"]
        + f"WHERE g.parallax >= {min_parallax_mas} "
        f"AND g.parallax_over_error > {min_parallax_snr}"
    )


def table_to_array(table, release: str = DEFAULT_RELEASE) -> "np.ndarray":
    """Astropy Table (from the archive) -> numeric structured array with
    COLUMNS as fields: masked entries become NaN, phot_variable_flag becomes
    the 1.0/0.0 column "variable" (only VARIABLE counts, not DR4's
    POSSIBLE), columns the release lacks (DR2 ruwe) become NaN. Duplicate
    source_ids (a DR4 source with two probable DR3 matches) keep the row
    that has 2MASS photometry."""
    rel = _release(release)
    out = np.zeros(len(table), dtype=[(name, "f8") for name in COLUMNS])
    for name in COLUMNS:
        if name == "variable":
            flags = np.asarray(table["phot_variable_flag"]).astype(str)
            out[name] = (flags == "VARIABLE").astype(float)
        elif name == "gaia_dr":
            out[name] = rel["number"]
        elif name not in table.colnames:
            out[name] = np.nan
        else:
            column = np.ma.asarray(table[name]).astype(float)
            out[name] = np.ma.filled(column, np.nan)
    if len(out):
        ids = np.asarray(table["source_id"], dtype=np.int64)  # exact, unlike float64
        order = np.lexsort((np.isnan(out["j_m"]), ids))
        _, first = np.unique(ids[order], return_index=True)
        out = out[np.sort(order[first])]
    return out


def _login(gaia) -> bool:
    """Log in to the Gaia archive if credentials are configured: the
    GAIA_ARCHIVE_USER / GAIA_ARCHIVE_PASSWORD environment variables, or an
    astroquery credentials file (user on line 1, password on line 2) named
    by GAIA_CREDENTIALS_FILE. Returns whether a login happened."""
    user = os.environ.get("GAIA_ARCHIVE_USER")
    secret = os.environ.get("GAIA_ARCHIVE_PASSWORD")
    cred_file = os.environ.get("GAIA_CREDENTIALS_FILE")
    if user and secret:
        gaia.login(user=user, password=secret)
    elif cred_file:
        gaia.login(credentials_file=os.path.expanduser(cred_file))
    else:
        return False
    return True


def query_archive(min_parallax_mas: float, min_parallax_snr: float,
                  release: str = DEFAULT_RELEASE) -> "np.ndarray":
    """Run the ADQL query against the ESA Gaia archive (asynchronous job —
    synchronous TAP queries time out on full-table scans). Returns a NumPy
    structured array with COLUMNS as field names.

    Anonymous jobs are aborted after ~1 min and capped at 50,000 rows, which
    no DR4 full-table scan and no 100 pc sample fits: configure an archive
    account (see _login) for anything but tiny DR2 samples."""
    from astroquery.gaia import Gaia  # imported here: bundled mode works without it

    label = _release(release)["label"]
    logged_in = _login(Gaia)
    try:
        try:
            table = Gaia.launch_job_async(
                build_adql(min_parallax_mas, min_parallax_snr, release)).get_results()
        except Exception as exc:
            if logged_in:
                raise
            raise RuntimeError(
                f"The anonymous Gaia {label} archive job failed ({type(exc).__name__}: "
                f"{exc}). Anonymous jobs are aborted after ~1 min, too short for a "
                "full-table scan: set GAIA_ARCHIVE_USER and GAIA_ARCHIVE_PASSWORD "
                "(free account at https://gea.esac.esa.int/archive/)."
            ) from exc
    finally:
        if logged_in:
            Gaia.logout()
    if not logged_in and len(table) >= ANONYMOUS_ROW_LIMIT:
        raise RuntimeError(
            f"The anonymous archive result has {len(table):,} rows, the anonymous "
            "row limit, so the sample is truncated. Set GAIA_ARCHIVE_USER and "
            "GAIA_ARCHIVE_PASSWORD, or raise min_parallax_mas."
        )
    return table_to_array(table, release)


def fetch_sample_to_csv(
    min_parallax_mas: float, min_parallax_snr: float, filename: str = "gaia_sample.csv",
    release: str = DEFAULT_RELEASE,
) -> dict:
    """Query the live archive and write the sample CSV into the CWD.

    The HPC-dispatch kernel behind fetch_gaia_sample: on a compute node the
    CWD is the job directory, and the CSV comes back to the client as a job
    artifact. Returns only JSON-safe counts — never the table itself.
    """
    data = query_archive(min_parallax_mas, min_parallax_snr, release)
    write_sample_csv(data, Path(filename))
    return {"n_rows": int(len(data)), "file": filename, "data_release": release}


def load_bundled(min_parallax_mas: float, min_parallax_snr: float,
                 release: str = "dr2") -> "np.ndarray":
    """Load the bundled DR2 snapshot and re-apply the requested cuts.

    The snapshot was fetched with parallax >= 10 mas and parallax_over_error
    > 10, so looser cuts than that cannot be honoured offline. There is no
    DR4 snapshot: DR4 needs the live archive.
    """
    if release != "dr2":
        raise ValueError(
            "The bundled snapshot is Gaia DR2; there is no offline DR4 sample. "
            'Use source="archive" for DR4, or data_release="dr2" offline.'
        )
    if min_parallax_mas < BUNDLED_MIN_PARALLAX_MAS or min_parallax_snr < BUNDLED_MIN_PARALLAX_SNR:
        raise ValueError(
            "The bundled snapshot only contains parallax >= "
            f"{BUNDLED_MIN_PARALLAX_MAS} mas and parallax_over_error > "
            f"{BUNDLED_MIN_PARALLAX_SNR}. Looser cuts need the live archive "
            '(source="archive").'
        )
    with gzip.open(BUNDLED_FILE, "rt", encoding="utf-8") as f:
        data = np.genfromtxt(f, delimiter=",", names=True)
    keep = (data["parallax"] >= min_parallax_mas) & (
        data["parallax_over_error"] > min_parallax_snr
    )
    return _with_columns(data[keep])


def _with_columns(data: "np.ndarray") -> "np.ndarray":
    """Bring a DR2-era array (the snapshot, older CSVs) to the current
    COLUMNS: ruwe = NaN, gaia_dr = 2."""
    names = data.dtype.names or ()
    out = np.zeros(len(data), dtype=[(name, "f8") for name in COLUMNS])
    for name in COLUMNS:
        if name in names:
            out[name] = data[name]
        else:
            out[name] = 2.0 if name == "gaia_dr" else np.nan
    return out


def release_label(data: "np.ndarray") -> str:
    """'DR4' or 'DR2' from the gaia_dr column; files without it (older
    CSVs) are DR2."""
    if "gaia_dr" in (data.dtype.names or ()) and len(data):
        values = data["gaia_dr"][np.isfinite(data["gaia_dr"])]
        if len(values) and np.all(values == 4):
            return "DR4"
    return "DR2"


def load_sample_csv(path: str) -> "np.ndarray":
    """Read a CSV written by the tools back into a structured array."""
    return np.genfromtxt(Path(path).expanduser().resolve(), delimiter=",", names=True)


def write_sample_csv(data: "np.ndarray", path: Path) -> None:
    header = ",".join(data.dtype.names)
    fmt = ["%d" if name == "source_id" else "%.10g" for name in data.dtype.names]
    np.savetxt(path, data, delimiter=",", header=header, comments="", fmt=fmt)


# --------------------------------------------------------------------------
# Quality filters — Babusiaux et al. (2018), Sect. 2.1 (DR2); for DR4 the
# astrometric cut is RUWE < 1.4 instead of the DR2 unit weight error.
# Each entry: name -> (mask function, one-line justification).
# A True in the mask means KEEP the star.
# --------------------------------------------------------------------------

def _g_snr(data, threshold):
    return data["phot_g_mean_flux_over_error"] > threshold


def _bprp_snr(data, threshold):
    return (data["phot_bp_mean_flux_over_error"] > threshold) & (
        data["phot_rp_mean_flux_over_error"] > threshold
    )


def _excess_factor(data):
    color = data["bp_rp"]
    excess = data["phot_bp_rp_excess_factor"]
    return (excess > 1.0 + 0.015 * color**2) & (excess < 1.3 + 0.06 * color**2)


def _astrometry(data):
    with np.errstate(invalid="ignore", divide="ignore"):
        unit_weight_error = np.sqrt(
            data["astrometric_chi2_al"] / (data["astrometric_n_good_obs_al"] - 5)
        )
        limit = 1.2 * np.maximum(
            1.0, np.exp(-0.2 * (data["phot_g_mean_mag"] - 19.5))
        )
    return (data["visibility_periods_used"] > 8) & (unit_weight_error < limit)


def _ruwe(data, threshold=1.4):
    with np.errstate(invalid="ignore"):
        return data["ruwe"] < threshold


JUSTIFICATIONS = {
    "phot_g_snr": "G-band flux SNR > 50: keeps G photometry good to ~2%.",
    "phot_bprp_snr": "BP and RP flux SNR > 20: keeps the colour good to ~5%.",
    "excess_factor": (
        "1.0 + 0.015(BP-RP)^2 < E < 1.3 + 0.06(BP-RP)^2: removes sources whose "
        "BP/RP flux is contaminated by neighbours or background (blends); "
        "without it a spurious plume crosses the diagram."
    ),
    "astrometry": (
        "visibility_periods_used > 8 and unit weight error "
        "sqrt(chi2/(N-5)) < 1.2 max(1, exp(-0.2(G-19.5))): removes poor "
        "astrometric solutions (the DR2-era precursor of the RUWE < 1.4 cut)."
    ),
    "ruwe": (
        "RUWE < 1.4: removes poor astrometric solutions (unresolved binaries, "
        "blends) - the standard cut since EDR3 (Lindegren et al. 2021), "
        "applied here to DR4."
    ),
}

# Appended to the excess_factor justification for DR4 samples.
EXCESS_DR4_NOTE = (
    " For DR4, E is computed from the DR4 mean fluxes and the envelope is "
    "the DR2 calibration, not re-derived for DR4: check how many stars it "
    "removes on its own."
)
