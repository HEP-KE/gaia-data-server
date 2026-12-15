"""Tools tested as plain Python — no MCP, no network, no bundled data needed.

A small synthetic sample stands in for the Gaia archive: one clean star plus
one row that violates each quality filter, so every cut is exercised.
"""

import os
from pathlib import Path

import numpy as np
import pytest

from tools import (
    apply_gaia_quality_filters,
    compare_distance_shells,
    compute_gaia_absolute_magnitudes,
    fetch_gaia_sample,
    plot_gaia_cmd,
    plot_hyades,
    plot_infrared_cmd,
    plot_kinematics_cmd,
    plot_gaia_luminosity_function,
    plot_gaia_sky_map,
    plot_variable_stars_cmd,
    plot_white_dwarfs,
)
from tools import gaia


def _one(directory, base):
    """The single artifact a tool wrote for `base` (names carry an input hash)."""
    matches = sorted(Path(directory).glob(f"{base}_??????.png"))
    assert len(matches) == 1, matches
    return matches[0]


def make_sample(release=2):
    """One good star, then one row failing exactly one filter each (the
    astrometry row fails the DR2 unit-weight-error cut, or RUWE for DR4)."""
    good = dict(
        source_id=1, l=180.0, b=-22.0, parallax=50.0, parallax_over_error=100.0,
        phot_g_mean_mag=10.0, bp_rp=1.0, phot_bp_rp_excess_factor=1.1,
        phot_g_mean_flux_over_error=100.0, phot_bp_mean_flux_over_error=50.0,
        phot_rp_mean_flux_over_error=50.0, visibility_periods_used=12,
        astrometric_chi2_al=50.0, astrometric_n_good_obs_al=100,
        ruwe=1.0 if release == 4 else np.nan,
        pmra=100.0, pmdec=50.0, radial_velocity=np.nan,
        variable=0.0, j_m=8.5, ks_m=8.0, gaia_dr=float(release),
    )
    rows = [good]
    rows.append({**good, "source_id": 2, "phot_g_mean_flux_over_error": 10.0,
                 "variable": 1.0})
    rows.append({**good, "source_id": 3, "phot_bp_mean_flux_over_error": 5.0,
                 "j_m": np.nan, "ks_m": np.nan})
    rows.append({**good, "source_id": 4, "phot_bp_rp_excess_factor": 2.0})
    rows.append({**good, "source_id": 5,
                 **({"ruwe": 2.0} if release == 4 else {"visibility_periods_used": 5})})
    data = np.zeros(len(rows), dtype=[(name, "f8") for name in gaia.COLUMNS])
    for i, row in enumerate(rows):
        for name in gaia.COLUMNS:
            data[i][name] = row[name]
    return data


@pytest.fixture
def sample_csv(tmp_path):
    path = tmp_path / "gaia_sample.csv"
    gaia.write_sample_csv(make_sample(), path)
    return str(path)


@pytest.mark.parametrize("release", ["dr4", "dr2"])
def test_adql_has_no_top_truncation(release):
    adql = gaia.build_adql(10.0, 10.0, release)
    assert "TOP" not in adql.upper()
    assert "g.parallax >= 10" in adql
    assert "LEFT OUTER JOIN" in adql          # server-side 2MASS cross-match
    assert "phot_variable_flag" in adql       # becomes the "variable" column
    assert f"gaia{release}.gaia_source" in adql
    for column in gaia.COLUMNS:
        if column in ("variable", "gaia_dr") or (release == "dr2" and column == "ruwe"):
            continue
        assert column in adql


def test_dr4_adql_bridges_2mass_and_computes_excess():
    adql = gaia.build_adql(10.0, 10.0)        # DR4 is the default
    assert "gaiadr4.gaia_source" in adql
    assert "gaiadr4.dr3_neighbourhood" in adql and "probable_match" in adql
    assert "gaiadr3.tmass_psc_xsc_best_neighbour" in adql
    assert "/ g.phot_g_mean_flux AS phot_bp_rp_excess_factor" in adql
    assert "g.ruwe" in adql


def test_each_filter_removes_its_bad_row(sample_csv, tmp_path):
    result = apply_gaia_quality_filters(sample_csv, str(tmp_path))
    assert result.status == "success"
    assert result.metadata["n_input"] == 5
    assert result.metadata["n_output"] == 1  # only the good star survives
    removed = result.metadata["removed_by_each_filter_alone"]
    assert all(count == 1 for count in removed.values()), removed
    assert set(result.metadata["justifications"]) == set(removed)


def test_filters_can_be_disabled(sample_csv, tmp_path):
    result = apply_gaia_quality_filters(
        sample_csv, str(tmp_path),
        min_phot_g_snr=0.0, min_phot_bprp_snr=0.0,
        apply_excess_factor_cut=False, apply_astrometry_cut=False,
    )
    assert result.metadata["n_output"] == 5


def test_absolute_magnitude_formula(sample_csv, tmp_path):
    result = compute_gaia_absolute_magnitudes(sample_csv, str(tmp_path))
    cmd = np.genfromtxt(result.files[0], delimiter=",", names=True)
    # good star: G=10, parallax=50 mas -> M_G = 10 + 5*log10(50) - 10
    expected = 10.0 + 5 * np.log10(50.0) - 10.0
    assert cmd["abs_g_mag"][0] == pytest.approx(expected, abs=1e-4)


def test_negative_parallax_is_dropped(tmp_path):
    data = make_sample()
    data["parallax"][1] = -2.0  # nonsense: cannot be inverted into a distance
    path = tmp_path / "sample.csv"
    gaia.write_sample_csv(data, path)
    result = compute_gaia_absolute_magnitudes(str(path), str(tmp_path))
    assert result.metadata["n_dropped"] == 1
    assert result.metadata["n_stars"] == 4


def test_plot_cmd_writes_png(sample_csv, tmp_path):
    cmd_result = compute_gaia_absolute_magnitudes(sample_csv, str(tmp_path))
    plot_result = plot_gaia_cmd(cmd_result.files[0], str(tmp_path))
    png = plot_result.files[0]
    assert Path(png).name.startswith("gaia_cmd_hrd_") and png.endswith(".png")
    assert _one(tmp_path, "gaia_cmd_hrd").stat().st_size > 10_000
    # fixture stars sit at 20 pc: not the published 100 pc sample, and few
    # enough to draw as points
    assert plot_result.metadata["sample_radius_pc"] == 20.0
    assert plot_result.metadata["mode"] == "points"
    assert "published_count_fig5c" not in plot_result.metadata
    assert "d < 20 pc" in plot_result.message


def test_distance_shells_counts_are_nested(sample_csv, tmp_path):
    # fixture stars all have parallax = 50 mas (d = 20 pc): inside every shell
    result = compare_distance_shells(sample_csv, str(tmp_path),
                                     distances_pc=[25.0, 100.0])
    counts = result.metadata["star_counts"]
    assert counts["25_pc"] == counts["100_pc"] == 5
    assert _one(tmp_path, "gaia_cmd_shells").stat().st_size > 10_000
    # the 20 pc sample cannot fill 25 or 100 pc shells: flagged, not silent
    assert result.metadata["shells_beyond_sample_pc"] == [25.0, 100.0]
    assert "incomplete" in result.message


def test_distance_shells_rejects_cmd_table(sample_csv, tmp_path):
    cmd_result = compute_gaia_absolute_magnitudes(sample_csv, str(tmp_path))
    with pytest.raises(ValueError, match="phot_g_mean_mag columns"):
        compare_distance_shells(cmd_result.files[0], str(tmp_path))


def test_kinematics_writes_both_figures(sample_csv, tmp_path):
    result = plot_kinematics_cmd(sample_csv, str(tmp_path))
    assert len(result.files) == 2
    assert _one(tmp_path, "gaia_cmd_velocity_slices").exists()
    assert _one(tmp_path, "gaia_cmd_mean_vtan").exists()
    # fixture stars: v_T = 4.74047 * hypot(100, 50) / 50 ~ 10.6 km/s -> all slow
    assert result.metadata["slice_star_counts"] == [5, 0, 0]


def test_variable_stars_are_counted(sample_csv, tmp_path):
    result = plot_variable_stars_cmd(sample_csv, str(tmp_path))
    assert result.metadata["n_variable"] == 1
    assert _one(tmp_path, "gaia_cmd_variables").exists()


def test_infrared_skips_unmatched(sample_csv, tmp_path):
    result = plot_infrared_cmd(sample_csv, str(tmp_path))
    assert result.metadata["n_matched"] == 4  # one fixture row has no 2MASS
    assert _one(tmp_path, "gaia_cmd_infrared").exists()


def test_sky_map_writes_png(sample_csv, tmp_path):
    result = plot_gaia_sky_map(sample_csv, str(tmp_path))
    assert _one(tmp_path, "gaia_sky_map").stat().st_size > 10_000
    assert result.metadata["n_stars"] == 5


def test_extended_tools_reject_cmd_table(sample_csv, tmp_path):
    cmd_result = compute_gaia_absolute_magnitudes(sample_csv, str(tmp_path))
    with pytest.raises(ValueError, match="lacks the column"):
        plot_kinematics_cmd(cmd_result.files[0], str(tmp_path))


def make_population_sample():
    """The 5 filter-test rows plus one Hyades-like member and one white dwarf."""
    base = make_sample()
    hyades = base[0:1].copy()
    hyades["source_id"] = 6
    hyades["parallax"] = 21.3          # 47 pc
    hyades["pmra"], hyades["pmdec"] = 105.0, -28.0
    wd = base[0:1].copy()
    wd["source_id"] = 7
    wd["phot_g_mean_mag"] = 13.5       # parallax 50 mas -> M_G = 15
    wd["bp_rp"] = 0.2                  # 15 > 3.25*0.2 + 9.63: a white dwarf
    return np.concatenate([base, hyades, wd])


@pytest.fixture
def population_csv(tmp_path):
    path = tmp_path / "population.csv"
    gaia.write_sample_csv(make_population_sample(), path)
    return str(path)


def test_hyades_selection(population_csv, tmp_path):
    result = plot_hyades(population_csv, str(tmp_path))
    assert result.metadata["n_members"] == 1
    assert result.metadata["mean_distance_pc"] == pytest.approx(47.0, abs=0.5)
    assert _one(tmp_path, "gaia_hyades").exists()


def test_white_dwarf_selection(population_csv, tmp_path):
    result = plot_white_dwarfs(population_csv, str(tmp_path))
    assert result.metadata["n_white_dwarfs"] == 1
    assert _one(tmp_path, "gaia_white_dwarfs").exists()


def test_luminosity_function(population_csv, tmp_path):
    result = plot_gaia_luminosity_function(population_csv, str(tmp_path))
    # sample radius from the farthest star (Hyades member, 47 pc); inner
    # completeness sphere is R/4 — too few stars there for the overlay
    assert result.metadata["sample_radius_pc"] == 47.0
    assert result.metadata["inner_radius_pc"] == pytest.approx(11.75)
    assert "too few stars" in result.message
    assert 0.0 <= result.metadata["fraction_fainter_than_sun"] <= 1.0
    assert _one(tmp_path, "gaia_luminosity_function").exists()


def test_bundled_fallback_rejects_looser_cuts():
    with pytest.raises(ValueError, match="bundled snapshot"):
        gaia.load_bundled(min_parallax_mas=5.0, min_parallax_snr=10.0)


def test_fetch_bundled_roundtrip(tmp_path):
    if not gaia.BUNDLED_FILE.exists():
        pytest.skip("bundled snapshot not present")
    result = fetch_gaia_sample(str(tmp_path), source="bundled", data_release="dr2")
    assert result.metadata["source"] == "bundled"
    assert result.metadata["n_rows"] > 200_000


# ---------- usage-driven fixes (Oct 2026 review) ----------

def test_fetch_accepts_nearby_samples(tmp_path):
    """An agent asked for a 5 pc sample (200 mas) and was rejected by an
    le=100 bound; the nearest star is 768 mas."""
    if not gaia.BUNDLED_FILE.exists():
        pytest.skip("bundled snapshot not present")
    result = fetch_gaia_sample(str(tmp_path), min_parallax_mas=200,
                               source="bundled", data_release="dr2")
    data = gaia.load_sample_csv(result.files[0])
    assert result.metadata["n_rows"] > 0 and np.all(data["parallax"] >= 200)
    assert "bundled snapshot" in result.message


def test_quality_message_is_sample_aware(sample_csv, tmp_path):
    result = apply_gaia_quality_filters(sample_csv, str(tmp_path))
    assert result.metadata["sample_radius_pc"] == 20.0
    assert "published_count_fig5c" not in result.metadata
    assert "applies only to the DR2 100 pc sample" in result.message


def test_cmd_table_carries_parallax(sample_csv, tmp_path):
    result = compute_gaia_absolute_magnitudes(sample_csv, str(tmp_path))
    cmd = np.genfromtxt(result.files[0], delimiter=",", names=True)
    assert set(cmd.dtype.names) == {"bp_rp", "abs_g_mag", "parallax", "gaia_dr"}


def test_empty_selection_does_not_crash(sample_csv, tmp_path):
    """All fixture stars are slow: the halo panel is empty (hist2d with a
    LogNorm used to be fragile there)."""
    result = plot_kinematics_cmd(sample_csv, str(tmp_path), halo_min_km_s=1000)
    assert result.metadata["slice_star_counts"][2] == 0


def test_save_pdf(sample_csv, tmp_path):
    result = plot_variable_stars_cmd(sample_csv, str(tmp_path), save_pdf=True)
    assert [f.rsplit(".", 1)[1] for f in result.files] == ["png", "pdf"]


def test_published_sample_reproduced(tmp_path):
    """The bundled 100 pc sample still reproduces Babusiaux+18 Fig. 5c."""
    if not gaia.BUNDLED_FILE.exists():
        pytest.skip("bundled snapshot not present")
    raw = fetch_gaia_sample(str(tmp_path), source="bundled", data_release="dr2")
    clean = apply_gaia_quality_filters(raw.files[0], str(tmp_path))
    assert clean.metadata["n_output"] == gaia.PUBLISHED_100PC_COUNT
    assert clean.metadata["published_count_fig5c"] == gaia.PUBLISHED_100PC_COUNT


def test_mcp_tool_names():
    import asyncio
    from mcp_server.server import create_server
    names = {t.name for t in asyncio.run(create_server().list_tools())}
    assert {"apply_gaia_quality_filters", "compute_gaia_absolute_magnitudes",
            "plot_gaia_cmd", "plot_gaia_sky_map",
            "plot_gaia_luminosity_function"} <= names
    # dispatch trio is a cross-server contract: names must not change
    assert {"set_dispatch", "get_dispatch", "auth_status"} <= names
    assert not names & {"apply_quality_filters", "plot_cmd", "plot_sky_map"}


def test_different_cuts_do_not_overwrite(sample_csv, tmp_path):
    strict = apply_gaia_quality_filters(sample_csv, str(tmp_path))
    loose = apply_gaia_quality_filters(sample_csv, str(tmp_path),
                                       apply_excess_factor_cut=False)
    assert strict.files[0] != loose.files[0]
    assert Path(strict.files[0]).exists() and Path(loose.files[0]).exists()
    again = apply_gaia_quality_filters(sample_csv, str(tmp_path))
    assert again.files[0] == strict.files[0]  # identical call -> same name


# ---------- standardization: data kinds, luminosity-function table, HPC kernel ----------

def test_luminosity_function_writes_binned_counts(population_csv, tmp_path):
    result = plot_gaia_luminosity_function(population_csv, str(tmp_path))
    assert result.metadata["data_kind"] == "summary_statistic"
    csv = [f for f in result.files if f.endswith(".csv")]
    assert len(csv) == 1
    table = np.genfromtxt(csv[0], delimiter=",", names=True)
    assert table["n_stars"].sum() == result.metadata["n_stars"]
    assert np.allclose(table["abs_g_hi"] - table["abs_g_lo"], 0.5)
    assert np.array_equal(table["n_stars_inner_x64"], 64 * table["n_stars_inner"])


def test_luminosity_function_bundled_headline(tmp_path):
    """93% of the 100 pc stars are fainter than the Sun; every star is binned."""
    if not gaia.BUNDLED_FILE.exists():
        pytest.skip("bundled snapshot not present")
    raw = fetch_gaia_sample(str(tmp_path), source="bundled", data_release="dr2")
    clean = apply_gaia_quality_filters(raw.files[0], str(tmp_path))
    lf = plot_gaia_luminosity_function(clean.files[0], str(tmp_path))
    assert lf.metadata["fraction_fainter_than_sun"] == pytest.approx(0.927, abs=0.002)
    table = np.genfromtxt(lf.files[-1], delimiter=",", names=True)
    assert table["n_stars"].sum() == gaia.PUBLISHED_100PC_COUNT
    assert table["abs_g_lo"][np.argmax(table["n_stars"])] > 9.0   # M dwarfs dominate


def test_every_tool_declares_a_data_kind():
    import tools
    for name in tools.__all__:
        assert getattr(tools, name).data_kind in ("catalog", "summary_statistic"), name


def test_dispatch_manifest_points_at_kernel():
    import tools
    from tools import kernels
    spec = tools.DISPATCH_KERNELS["fetch_gaia_sample"]
    assert spec["function"] == "kernels.fetch_gaia_sample"
    assert callable(kernels.fetch_gaia_sample)
    assert tools.fetch_gaia_sample.weight == "heavy"


def test_kernel_imports_as_top_level_module(monkeypatch):
    """On a compute node the staged tools/ dir is the import root."""
    import importlib
    import sys
    tools_dir = str(Path(gaia.__file__).parent)
    monkeypatch.syspath_prepend(tools_dir)
    for mod in ("kernels", "gaia"):
        monkeypatch.delitem(sys.modules, mod, raising=False)
    mod = importlib.import_module("kernels")
    assert mod.gaia.__name__ == "gaia"
    assert "gaiadr4.gaia_source" in mod.gaia.build_adql(10.0, 10.0)
    assert "gaiadr2.gaia_source" in mod.gaia.build_adql(10.0, 10.0, "dr2")


def test_kernel_writes_csv_in_cwd(monkeypatch, tmp_path):
    """Kernel contract offline: archive query stubbed with a small table."""
    from tools import kernels
    monkeypatch.setattr(gaia, "query_archive", lambda plx, snr, release="dr4": make_sample(4))
    monkeypatch.chdir(tmp_path)
    out = kernels.fetch_gaia_sample(min_parallax_mas=20.0, min_parallax_snr=10.0)
    assert out["n_rows"] == 5 and out["file"] == "gaia_sample.csv"
    assert "parallax >= 20.0" in out["adql"]
    data = gaia.load_sample_csv(str(tmp_path / "gaia_sample.csv"))
    assert list(data.dtype.names) == gaia.COLUMNS


def test_fetch_routes_through_run_kernel_when_remote(monkeypatch, tmp_path):
    """With a remote site set, fetch_gaia_sample hands the kernel to run_kernel
    and moves the fetched CSV into output_dir."""
    import mcp_server.dispatch as dispatch
    from tools import kernels

    calls = {}

    def fake_run_kernel(function, args, pip_deps=None, duration=600, **kw):
        calls.update(function=function, args=args, pip_deps=pip_deps, duration=duration)
        job = tmp_path / "job"
        job.mkdir()
        monkeypatch.setattr(gaia, "query_archive", lambda plx, snr, release="dr4": make_sample(4))
        monkeypatch.chdir(job)
        res = kernels.fetch_gaia_sample(**args)
        return {"status": "success", "result": res, "host": "nid0001",
                "artifact_files": [str(job / "gaia_sample.csv")]}

    monkeypatch.setattr(dispatch, "remote_site", lambda: "perlmutter")
    monkeypatch.setattr(dispatch, "run_kernel", fake_run_kernel)
    result = fetch_gaia_sample(str(tmp_path / "out"), min_parallax_mas=20.0, source="archive")
    assert calls["function"] == "kernels.fetch_gaia_sample"
    assert calls["pip_deps"] == ["numpy", "astroquery"] and calls["duration"] == 1800
    assert calls["args"]["data_release"] == "dr4"
    assert "Gaia DR4" in result.message
    assert result.metadata["computed_on"] == "nid0001" and result.metadata["n_rows"] == 5
    assert Path(result.files[0]).parent == (tmp_path / "out").resolve()


# ---------- Gaia DR4 (Dec 2026) ----------

@pytest.fixture
def dr4_csv(tmp_path):
    path = tmp_path / "gaia_sample_dr4.csv"
    gaia.write_sample_csv(make_sample(4), path)
    return str(path)


def test_dr4_filters_use_ruwe(dr4_csv, tmp_path):
    result = apply_gaia_quality_filters(dr4_csv, str(tmp_path))
    assert result.metadata["data_release"] == "dr4"
    assert result.metadata["n_output"] == 1
    removed = result.metadata["removed_by_each_filter_alone"]
    assert "ruwe" in removed and "astrometry" not in removed
    assert all(count == 1 for count in removed.values()), removed
    assert "DR2 calibration" in result.metadata["justifications"]["excess_factor"]
    assert "Gaia DR4" in result.message


def test_dr4_labels_flow_through_the_cmd_table(dr4_csv, tmp_path):
    cmd = compute_gaia_absolute_magnitudes(dr4_csv, str(tmp_path))
    plot = plot_gaia_cmd(cmd.files[0], str(tmp_path))
    assert plot.metadata["data_release"] == "dr4"
    assert "Gaia DR4" in plot.message


def test_old_csv_without_release_column_reads_as_dr2(tmp_path):
    data = make_sample()
    keep = [n for n in data.dtype.names if n not in ("ruwe", "gaia_dr")]
    path = tmp_path / "old.csv"
    gaia.write_sample_csv(data[keep], path)
    result = apply_gaia_quality_filters(str(path), str(tmp_path))
    assert result.metadata["data_release"] == "dr2"
    assert "astrometry" in result.metadata["removed_by_each_filter_alone"]


def test_bundled_snapshot_is_dr2_only(tmp_path):
    with pytest.raises(ValueError, match="Gaia DR2"):
        fetch_gaia_sample(str(tmp_path), source="bundled")      # default dr4
    with pytest.raises(ValueError, match="no offline DR4"):
        gaia.load_bundled(10.0, 10.0, release="dr4")


def test_dr4_auto_does_not_fall_back_to_dr2(monkeypatch, tmp_path):
    """An archive failure on a DR4 request must surface, not become DR2."""
    def down(plx, snr, release="dr4"):
        raise RuntimeError("archive down")
    monkeypatch.setattr(gaia, "query_archive", down)
    with pytest.raises(RuntimeError, match="archive down"):
        fetch_gaia_sample(str(tmp_path), source="auto")


def test_dr2_auto_still_falls_back(monkeypatch, tmp_path):
    if not gaia.BUNDLED_FILE.exists():
        pytest.skip("bundled snapshot not present")

    def down(plx, snr, release="dr4"):
        raise RuntimeError("archive down")
    monkeypatch.setattr(gaia, "query_archive", down)
    result = fetch_gaia_sample(str(tmp_path), min_parallax_mas=100, source="auto",
                               data_release="dr2")
    assert result.metadata["source"] == "bundled"
    data = gaia.load_sample_csv(result.files[0])
    assert np.all(data["gaia_dr"] == 2) and np.all(np.isnan(data["ruwe"]))


def _archive_table(**columns):
    from astropy.table import MaskedColumn, Table
    return Table({k: MaskedColumn(v, mask=np.isnan(v) if v.dtype.kind == "f" else None)
                  for k, v in columns.items()})


def test_table_to_array_dedupes_and_recodes_flags():
    n = 3
    cols = {name: np.full(n, 1.0) for name in gaia.COLUMNS
            if name not in ("variable", "gaia_dr", "j_m", "ks_m", "source_id")}
    table = _archive_table(
        source_id=np.array([4058733889890276099, 4058733889890276099, 7], dtype=np.int64),
        j_m=np.array([np.nan, 8.5, 9.0]), ks_m=np.array([np.nan, 8.0, 8.7]),
        phot_variable_flag=np.array(["VARIABLE", "VARIABLE", "POSSIBLE"]),
        **cols,
    )
    out = gaia.table_to_array(table, "dr4")
    assert len(out) == 2                       # duplicate DR4 source collapsed
    assert out["j_m"][0] == 8.5                # ...keeping the 2MASS-matched row
    assert list(out["variable"]) == [1.0, 0.0]  # POSSIBLE is not VARIABLE
    assert np.all(out["gaia_dr"] == 4)


def test_anonymous_truncated_result_is_refused(monkeypatch):
    import sys
    import types

    rows = gaia.ANONYMOUS_ROW_LIMIT
    cols = {name: np.ones(rows) for name in gaia.COLUMNS
            if name not in ("variable", "gaia_dr", "source_id")}
    table = _archive_table(source_id=np.arange(rows, dtype=np.int64),
                           phot_variable_flag=np.full(rows, "NOT_AVAILABLE"), **cols)

    class FakeGaia:
        @staticmethod
        def launch_job_async(query):
            return types.SimpleNamespace(get_results=lambda: table)

    for var in ("GAIA_ARCHIVE_USER", "GAIA_CREDENTIALS_FILE"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setitem(sys.modules, "astroquery.gaia", types.SimpleNamespace(Gaia=FakeGaia))
    with pytest.raises(RuntimeError, match="truncated"):
        gaia.query_archive(10.0, 10.0)


@pytest.mark.network
@pytest.mark.slow
@pytest.mark.skipif(not (os.environ.get("GAIA_ARCHIVE_USER") or os.environ.get("GAIA_CREDENTIALS_FILE")),
                    reason="needs a Gaia archive login: anonymous full-table jobs are aborted")
@pytest.mark.parametrize("release", ["dr2", "dr4"])
def test_kernel_live_archive_tiny_sphere(tmp_path, monkeypatch, release):
    """Live ESA archive: the 5 pc sphere (parallax >= 200 mas). DR4 needs
    GAIA_ARCHIVE_USER / its password set: anonymous DR4 jobs are aborted."""
    from tools import kernels
    monkeypatch.chdir(tmp_path)
    out = kernels.fetch_gaia_sample(min_parallax_mas=200.0, min_parallax_snr=10.0,
                                    data_release=release)
    assert out["n_rows"] > 100   # bundled DR2 snapshot: 792 rows (many spurious parallaxes)
    data = gaia.load_sample_csv(str(tmp_path / out["file"]))
    assert np.all(data["parallax"] >= 200.0)
    assert np.all(data["gaia_dr"] == int(release[-1]))
