"""Single source of truth for the data this server exposes.

Keys are dataset ids shown by list_gaia_datasets / describe_gaia_dataset.
"access" is "bundled" (file in data/) or "remote-query" (live ESA Gaia
archive TAP service via astroquery). DR4 is the default release; the DR2
entries back the Babusiaux et al. reproduction and the offline snapshot.
"""

from .gaia import BUNDLED_MIN_PARALLAX_MAS, BUNDLED_MIN_PARALLAX_SNR, COLUMNS, PUBLISHED_100PC_COUNT

_CITATION = ("Gaia Collaboration, Babusiaux et al. 2018, A&A 616, A10 (arXiv:1804.09378); "
             "Gaia Collaboration, Brown et al. 2018, A&A 616, A1 (Gaia DR2)")
_CITATION_DR4 = ("Gaia Collaboration, Gaia Data Release 4 (ESA, 2 December 2026; see "
                 "https://www.cosmos.esa.int/web/gaia/data-release-4 for the summary paper); "
                 "Gaia Collaboration, Babusiaux et al. 2018, A&A 616, A10 (selection)")
_CATALOG_TOOLS = ["fetch_gaia_sample", "apply_gaia_quality_filters", "compute_gaia_absolute_magnitudes",
                  "plot_gaia_cmd", "compare_distance_shells", "plot_kinematics_cmd", "plot_variable_stars_cmd",
                  "plot_infrared_cmd", "plot_gaia_sky_map", "plot_hyades", "plot_white_dwarfs"]
_SUMMARY_TOOLS = ["plot_gaia_luminosity_function"]
_CONVENTIONS = (
    "Column names are the Gaia archive names, except 'variable' (phot_variable_flag recoded 1.0/0.0; "
    "DR4's POSSIBLE counts as 0), j_m / ks_m (2MASS J, Ks from the server-side cross-match; NaN where "
    "unmatched), gaia_dr (data release, 4 or 2) and, for DR4, phot_bp_rp_excess_factor (computed as "
    "(BP flux + RP flux) / G flux) and ruwe (NaN for DR2). parallax in mas, "
    "magnitudes in Vega mag, pmra/pmdec in mas/yr, radial_velocity in km/s, l/b in deg. "
    "Distance d = 1000/parallax pc is used only because parallax_over_error > 10. "
    "M_G = G + 5 log10(parallax/mas) - 10, no extinction correction (negligible within 100 pc). "
    "Sample radius R = 1000 / min_parallax_mas pc."
)

DATASETS: dict[str, dict] = {
    "gaia_dr4_archive": {
        "title": "Gaia DR4 gaia_source live ADQL query (any parallax floor 1-1000 mas; the default release), "
                 "2MASS J/Ks via gaiadr4.dr3_neighbourhood -> DR3 tmass_psc_xsc_best_neighbour",
        "products": {
            "catalog": ["per-star astrometry + photometry + quality columns: " + ", ".join(COLUMNS)],
            "summary_statistic": ["luminosity function of the queried sample (plot_gaia_luminosity_function)"],
            "published_result": [],
        },
        "access": "remote-query: ESA Gaia archive TAP (asynchronous job, astroquery.gaia); full-table scan. "
                  "Needs a Gaia archive account (GAIA_ARCHIVE_USER + password env vars, or "
                  "GAIA_CREDENTIALS_FILE): anonymous jobs stop after ~1 min and 50,000 rows. No offline "
                  "snapshot. HPC-dispatchable (fetch_gaia_sample with set_dispatch)",
        "urls": ["https://www.cosmos.esa.int/web/gaia/data-release-4",
                 "https://gea.esac.esa.int/archive/", "https://gea.esac.esa.int/tap-server/tap"],
        "citation": _CITATION_DR4,
        "conventions": _CONVENTIONS + " Quality cuts on DR4: astrometry via RUWE < 1.4; the excess-factor "
                       "envelope is the DR2 calibration. No SELECT TOP: a truncated result is not a random sample.",
        "tools": _CATALOG_TOOLS + _SUMMARY_TOOLS,
    },
    "gaia_dr2_100pc": {
        "title": "Gaia DR2 stars within 100 pc (parallax >= 10 mas, parallax_over_error > 10), "
                 "with 2MASS J/Ks - bundled snapshot (439,019 rows)",
        "products": {
            "catalog": ["per-star astrometry + photometry + quality columns: " + ", ".join(COLUMNS)],
            "summary_statistic": ["stellar luminosity function: stars per 0.5 mag M_G bin, full sample and "
                                  "inner R/4 sphere x64 (completeness test) - computed by "
                                  "plot_gaia_luminosity_function"],
            "published_result": [f"Babusiaux+18 Fig. 5c count after the quality cuts: {PUBLISHED_100PC_COUNT:,} "
                                 "stars (reproduced exactly by apply_gaia_quality_filters)"],
        },
        "access": "bundled (data/gaia_dr2_100pc.csv.gz, ~33 MB, fetched August 2026); "
                  f"fetch_gaia_sample(source='bundled') re-applies tighter cuts only (parallax >= "
                  f"{BUNDLED_MIN_PARALLAX_MAS:g} mas, SNR > {BUNDLED_MIN_PARALLAX_SNR:g})",
        "urls": ["https://gea.esac.esa.int/archive/"],
        "citation": _CITATION,
        "conventions": _CONVENTIONS,
        "reference_values": {"rows in snapshot": 439_019,
                             "stars after Babusiaux+18 cuts (Fig. 5c)": PUBLISHED_100PC_COUNT},
        "tools": _CATALOG_TOOLS + _SUMMARY_TOOLS,
    },
    "gaia_dr2_archive": {
        "title": "Gaia DR2 gaia_source live ADQL query (any parallax floor 1-1000 mas), LEFT JOINed to "
                 "2MASS via tmass_best_neighbour",
        "products": {
            "catalog": ["same columns as gaia_dr2_100pc, for any sample radius R = 1000/min_parallax_mas pc"],
            "summary_statistic": ["luminosity function of the queried sample (plot_gaia_luminosity_function)"],
            "published_result": [],
        },
        "access": "remote-query: ESA Gaia archive TAP (asynchronous job, astroquery.gaia); full-table scan, "
                  "~13 min for the 100 pc sample (needs a Gaia archive account: anonymous jobs stop after "
                  "~1 min); fetch_gaia_sample(data_release='dr2'); HPC-dispatchable",
        "urls": ["https://gea.esac.esa.int/archive/", "https://gea.esac.esa.int/tap-server/tap"],
        "citation": _CITATION,
        "conventions": _CONVENTIONS + " No SELECT TOP: a truncated result is not a random sample.",
        "tools": _CATALOG_TOOLS + _SUMMARY_TOOLS,
    },
}
