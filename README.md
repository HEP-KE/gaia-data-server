# gaia-data-server

[![CI](https://github.com/HEP-KE/gaia-data-server/actions/workflows/ci.yml/badge.svg)](https://github.com/HEP-KE/gaia-data-server/actions/workflows/ci.yml)
`data` `cosmology` `HPC`  ·  part of the [HEP-KE MCP server library](https://hep-ke.github.io/hep-servers/)

An MCP server that gives an LLM agent the Gaia solar neighbourhood: the
ESA archive query of **Gaia DR4** (released 2 December 2026; the default) or
DR2 (or a bundled DR2 100 pc snapshot), the Babusiaux et al. (2018) quality
cuts, and the observational Hertzsprung-Russell diagram with its
companions - distance shells, kinematics, variables, the infrared HRD, the
Hyades, white dwarfs and the stellar luminosity function. These are measured
Gaia data, not simulations. Built on numpy, matplotlib and astroquery; the
multi-agent client in
[`multiagent-client-demo`](https://github.com/HEP-KE/multiagent-client-demo)
drives it (and its twin [`power-spectrum-server`](https://github.com/HEP-KE/power-spectrum-server)) unchanged.

## At a glance

| | |
|---|---|
| Category | data |
| Domain | cosmology (Galactic astronomy: Gaia DR4 / DR2) |
| HPC dispatch | yes (IRI + Globus via hep-genesis): the live archive query |
| Skill prefix | `gaia` (`list_gaia_skills`, `load_gaia_skill`; datasets: `list_gaia_datasets`, `describe_gaia_dataset`) |
| Default port | `8002` (streamable-http) |
| Hosted endpoint | `https://gaia.77-42-88-84.sslip.io/mcp` (tutorial sessions) |

## Data

Gaia's central achievement is a trigonometric distance scale for over a
billion stars. Distances turn an observed colour–magnitude diagram into a
physical Hertzsprung–Russell diagram, in which stellar evolution can be read
directly. The tools here reproduce the observational HRD of the stars within
100 pc — **Fig. 5c of Gaia Collaboration, Babusiaux et al. (2018), A&A 616,
A10 ([arXiv:1804.09378](https://arxiv.org/abs/1804.09378)): 212,728 stars** —
with the paper's own quality selection. The main sequence, the binary
sequence, the red clump, and the white dwarf sequence are all identifiable in
the result.

| dataset | products (data kind) | access |
|---|---|---|
| `gaia_dr4_archive` (default) | catalog: per-star astrometry, photometry, quality columns (incl. RUWE), 2MASS J/Ks; summary statistic: luminosity function | remote query, ESA Gaia archive TAP (asynchronous); **needs a Gaia archive account** (see below); no offline snapshot |
| `gaia_dr2_100pc` | catalog: per-star astrometry, photometry, quality columns, 2MASS J/Ks; summary statistic: luminosity function; published result: the 212,728 Fig. 5c count (comparison only) | bundled, `data/gaia_dr2_100pc.csv.gz` (~33 MB, 439,019 rows, fetched August 2026) |
| `gaia_dr2_archive` | catalog: the same columns for any parallax floor 1-1000 mas; summary statistic: its luminosity function | remote query, ESA Gaia archive TAP (asynchronous; ~13 min for 100 pc; account needed beyond tiny samples) |

`tools/registry.py` is the single source of truth (units, conventions,
citations); `describe_gaia_dataset` returns it. Every tool declares its data
kind (`catalog` or `summary_statistic`) in `metadata["data_kind"]`.

### The query

`fetch_gaia_sample(data_release="dr2")` runs exactly this ADQL against the
[ESA Gaia archive](https://gea.esac.esa.int/archive/) (asynchronous job —
synchronous queries time out on full-table scans), and returns the query
string in `metadata["adql"]` so an agent can show its work:

```sql
SELECT g.source_id, g.l, g.b, g.parallax, g.parallax_over_error,
       g.phot_g_mean_mag, g.bp_rp, g.phot_bp_rp_excess_factor,
       g.phot_g_mean_flux_over_error, g.phot_bp_mean_flux_over_error,
       g.phot_rp_mean_flux_over_error, g.visibility_periods_used,
       g.astrometric_chi2_al, g.astrometric_n_good_obs_al,
       g.pmra, g.pmdec, g.radial_velocity, g.phot_variable_flag,
       tm.j_m, tm.ks_m
FROM gaiadr2.gaia_source AS g
LEFT OUTER JOIN gaiadr2.tmass_best_neighbour AS bn ON g.source_id = bn.source_id
LEFT OUTER JOIN gaiadr1.tmass_original_valid AS tm ON bn.tmass_oid = tm.tmass_oid
WHERE g.parallax >= 10 AND g.parallax_over_error > 10
```

The two `LEFT JOIN`s attach 2MASS infrared photometry **server-side** (NaN
where unmatched); `phot_variable_flag` is recoded at fetch time into a
numeric 1/0 column named `variable`, so every column in the pipeline stays
numeric. Note what is **not** there: no `SELECT TOP N` — a truncated result
is not a random sample (use Gaia's `random_index` column if you ever need
one). The query returns 439,020 rows (~13 min);
`data/gaia_dr2_100pc.csv.gz` (~33 MB) is a snapshot of exactly this result
(fetched August 2026), which is what the bundled fallback and the offline
tests use.

### Gaia DR4

The default, `data_release="dr4"`, queries `gaiadr4.gaia_source` with the
same columns and cuts. Four things differ from DR2, and the server handles
each one:

| DR2 | DR4 | here |
|---|---|---|
| `phot_bp_rp_excess_factor` column | not published | computed in the query as `(phot_bp_mean_flux + phot_rp_mean_flux) / phot_g_mean_flux` (the same definition) |
| `tmass_best_neighbour` cross-match | no 2MASS cross-match of its own | bridged: `gaiadr4.dr3_neighbourhood` (`probable_match`) -> `gaiadr3.tmass_psc_xsc_best_neighbour` -> `tmass_psc_xsc_join` -> 2MASS PSC; a DR4 source with two probable DR3 matches keeps the 2MASS-matched row |
| no RUWE; unit-weight-error cut | `ruwe` | `apply_gaia_quality_filters` cuts on RUWE < 1.4 for DR4 |
| `phot_variable_flag` VARIABLE / NOT_AVAILABLE | adds POSSIBLE | only VARIABLE counts as `variable = 1` |

Every sample CSV carries a `gaia_dr` column (4 or 2), so the quality cuts,
figure titles and the published-count comparison follow the release
automatically. The 212,728 count is a DR2 number and is quoted only for DR2
samples. The excess-factor envelope is still the DR2 calibration; check
`removed_by_each_filter_alone` on a DR4 sample before you rely on it.

**Archive account.** Since the October 2026 archive upgrade, anonymous jobs
are aborted after about a minute and capped at 50,000 rows, so no DR4
full-table scan and no 100 pc sample finishes anonymously. Register for a
free account at <https://gea.esac.esa.int/archive/> and give the server
either `GAIA_ARCHIVE_USER` plus `GAIA_ARCHIVE_PASSWORD`, or
`GAIA_CREDENTIALS_FILE` (an astroquery credentials file: user on line 1,
password on line 2) in its environment. A result that hits the 50,000-row
anonymous cap is refused instead of being returned truncated. A DR4 request
that fails is reported as an error; it never silently falls back to the DR2
snapshot.

### The result

The pipeline output with the default (paper) settings — **212,728 stars**,
matching the published Fig. 5c count exactly:

![Gaia DR2 HRD, d < 100 pc](notebooks/output/gaia_cmd_hrd.png)

And `compare_distance_shells`, reproducing the full Fig. 5:

![HRD by distance shell](notebooks/output/gaia_cmd_shells.png)

Two conventions worth copying into any science MCP server:

1. Every tool returns `{status, files, message, metadata}` (`ArtifactResult`).
2. Arrays move between tools **as file paths**, never through the agent's
   context window.

### Traps this pipeline is built to avoid

- **`d = 1/parallax` is not safe in general** — it is biased for noisy
  parallaxes and meaningless for negative ones. It is acceptable here only
  because the sample demands parallax SNR > 10.
- **A parallax-SNR cut biases the sample**: it preferentially removes faint
  red stars, not a random subset.
- **`SELECT TOP N` is not a random sample.** The fetch downloads all matching
  rows; use Gaia's `random_index` column when you truly need a subsample.
- **Skipping `ruwe`/excess-factor style cuts** leaves a spurious plume of
  blended sources crossing the diagram. DR2 predates the RUWE column; the
  unit-weight-error cut used for DR2 is its published precursor, and DR4
  samples use RUWE itself.

## Tools

| tool | what it does |
|---|---|
| `list_gaia_skills` / `load_gaia_skill` | server-side skills (also served as MCP prompts) |
| `list_gaia_datasets` / `describe_gaia_dataset` | the dataset registry: products by data kind, access, units, citation |
| `fetch_gaia_sample(output_dir, ..., data_release="dr4")` | ADQL query of `gaiadr4.gaia_source` (or `gaiadr2` with `data_release="dr2"`; default parallax ≥ 10 mas = 100 pc, SNR > 10; up to 1000 mas for tiny nearby samples); DR2 falls back to the bundled snapshot offline |
| `apply_gaia_quality_filters(input_file, output_dir, ...)` | the Babusiaux+ 2018 photometric + astrometric cuts (RUWE < 1.4 for DR4), with per-filter counts and justifications |
| `compute_gaia_absolute_magnitudes(input_file, output_dir)` | M_G = G + 5 log₁₀(ϖ/mas) − 10 |
| `plot_gaia_cmd(input_file, output_dir, ...)` | HRD (log density, or points for < 5000 stars), axes matched to the published Fig. 5c |
| `compare_distance_shells(input_file, output_dir, ...)` | side-by-side HRDs within 25/50/100 pc — the full published Fig. 5 |
| `plot_kinematics_cmd(input_file, output_dir, ...)` | velocity-sliced HRDs + mean-v_T map (Fig. 7) |
| `plot_variable_stars_cmd(input_file, output_dir)` | Gaia-flagged variables on the HRD (Fig. 15) |
| `plot_infrared_cmd(input_file, output_dir)` | the 2MASS infrared HRD (Fig. 6) |
| `plot_gaia_sky_map(input_file, output_dir)` | the sample in galactic coordinates — Hyades + scanning-law holes |
| `plot_hyades(input_file, output_dir)` | pull the Hyades out of the field by parallax + proper motion (Sect. 4) |
| `plot_white_dwarfs(input_file, output_dir)` | zoom on the white dwarf sequence and its H/He bifurcation (Fig. 13) |
| `plot_gaia_luminosity_function(input_file, output_dir)` | the stellar census: M_G histogram, R/4 vs R completeness (25 vs 100 pc by default), the Sun's rank |

| `set_dispatch` / `get_dispatch` / `auth_status` | server-side HPC dispatch of the heavy tool (`fetch_gaia_sample`) |
| `export_dispatch_pack` | hand the HPC kernels to the client's hep-genesis harness (hosted mode) |

`plot_gaia_luminosity_function` also writes the binned counts as a CSV (the
summary statistic). Every plot tool takes `save_pdf=true` for a vector PDF next to the PNG.
Figures use matplotlib's built-in STIX mathtext (no TeX install needed on
the server), a colourblind-safe palette, and draw small samples as points
rather than a sparse density map. Titles and messages state the data
release and the actual sample radius; the published 212,728-star comparison
is only quoted for the DR2 100 pc sample.

**Renamed (Oct 2026)** to avoid collisions with other MCP servers' generic
tool names — update any saved prompts/skills, and redeploy hosted servers:
`apply_quality_filters` → `apply_gaia_quality_filters`,
`compute_absolute_magnitudes` → `compute_gaia_absolute_magnitudes`,
`plot_cmd` → `plot_gaia_cmd`, `plot_sky_map` → `plot_gaia_sky_map`,
`plot_luminosity_function` → `plot_gaia_luminosity_function`.
`set_dispatch` / `get_dispatch` / `auth_status` keep their names (a
cross-server convention the hep-genesis client matches by name).

The science code
in `tools/` stays plain Python (it never imports MCP); the generic
`mcp_server/` wrapper registers every name in `tools.__all__` (see
`[tool.mcp-server]` in `pyproject.toml`).

```
data/gaia_dr2_100pc.csv.gz        bundled snapshot of the 100 pc query (offline fallback)
tools/
  gaia.py                         DR4/DR2 ADQL queries, bundled loader, Babusiaux+ 2018 quality cuts
  cmd_tools.py                    the 12 science tool functions
  kernels.py                      HPC dispatch kernel (archive query -> CSV in the job dir)
  registry.py                     dataset registry (DATASETS)
  plotting.py                     shared publication figure style (no LaTeX needed)
  common.py                       ArtifactResult, ok(), data_kind() (HEP-KE standard)
  meta/                           list/load skills, list/describe datasets (generic)
  __init__.py                     __all__ - ONLY these names become tools; DISPATCH_KERNELS
skills/                           server-side recipes (also MCP prompts)
mcp_server/                       generic wrapper (FastMCP) + INSTRUCTIONS.md + dispatch.py
notebooks/01_manual_pipeline.ipynb  a walkthrough: data -> cuts -> HRD -> tools -> server
tests/                            contract, science and live smoke tests
```

## Skills

| skill | use it to |
|---|---|
| `gaia-tour` | a guided first run: every tool once on the bundled DR2 100 pc sample, with headline numbers |
| `reproduce-babusiaux-hrd` | reproduce Fig. 5c (212,728 DR2 stars) cut by cut, then vary radius, cuts and release (DR4) |
| `solar-neighbourhood-populations` | kinematics, Hyades, white dwarfs, variables, infrared HRD, luminosity function |
| `hpc-dispatch-handoff` | run the archive-query kernel on Polaris / Perlmutter via IRI |

## Install and run

```bash
git clone https://github.com/HEP-KE/gaia-data-server.git && cd gaia-data-server
uv sync                                  # creates this server's own .venv from uv.lock
./run_server.sh                          # stdio (what agent clients launch)
./run_server.sh --transport streamable-http --port 8002   # URL endpoint at http://127.0.0.1:8002/mcp
```

The default HTTP port is now **8002** (`[tool.mcp-server].port`, library
convention: spectra 8001, gaia 8002, cosmic 8003), so this server runs
alongside `power-spectrum-server`. Earlier docs used `--port 8001`; existing
deployments that pass `--port` explicitly are unaffected. Stop the server
with **Ctrl+C** (Ctrl+Z only suspends it, leaving the port taken - if that
happens, just start the server again: it detects a leftover `mcp_server`
holding the port and clears it automatically).

Without uv: `pip install -e ".[dev]"` into a Python >= 3.11 environment and
run `python -m mcp_server --transport streamable-http --port 8002` from the
repo root. Both tutorial servers export packages named `tools` and
`mcp_server`, so don't `pip install -e` both into one environment - uv gives
each its own `.venv`.

## Connect a client

Claude Code (from the repo directory, `.mcp.json` is picked up automatically):

```bash
claude mcp add gaia -- /path/to/gaia-data-server/run_server.sh
```

Claude Desktop, Codex, ChatGPT, Antigravity and hep-genesis-agent: see
[the library site](https://hep-ke.github.io/hep-servers/#connect);
[`docs/mcp-clients.md`](docs/mcp-clients.md) has per-client configs and
hosting notes (tunnels, `MCP_PUBLIC=1`).

### Try the hosted instance - no install needed

A live copy of this server (and its spectra twin) is running for tutorial
sessions:

| server | MCP endpoint |
|---|---|
| gaia | `https://gaia.77-42-88-84.sslip.io/mcp` |
| spectra | `https://spectra.77-42-88-84.sslip.io/mcp` |

```bash
claude mcp add --transport http gaia https://gaia.77-42-88-84.sslip.io/mcp
```

(Claude desktop app: Settings -> Connectors -> Add custom connector -> paste
the endpoint. Cursor: a `"url"` entry in `mcp.json`.)

Ask the agent to save files under `/srv/artifacts/<your-name>` - that is the
server's disk - then browse your figures at
<https://files.77-42-88-84.sslip.io/>. This is a small demo box: be gentle,
and expect it to be rebuilt or offline outside tutorial sessions. Hosted
deployments set `MCP_OUTPUT_ROOT` (every `output_dir` is remapped under it),
`MCP_ARTIFACT_URL` (results carry browsable URLs) and `MCP_PUBLIC=1`, and
should always launch with an explicit `--port`.

### Start with the notebook

`notebooks/01_manual_pipeline.ipynb` builds everything up in order: the
query, the quality cuts one at a time (with star counts), the HRD, the same
steps as tools, then the server. Committed outputs let you read it without
running anything.

Its **appendix** goes further with
[`jobovy/gaia_tools`](https://github.com/jobovy/gaia_tools) (archived
January 2025, still works; `pip install
git+https://github.com/jobovy/gaia_tools`): one cached extended query adds
kinematics, the variability flag, and a server-side 2MASS cross-match, and
from it the velocity-sliced HRDs of the paper's Fig. 7, the mean-$v_T$ map,
the variable stars of Fig. 15, the infrared HRD of Fig. 6, and the 100 pc
sky map with the Hyades standing out.

## Run on HPC

The live archive query (`fetch_gaia_sample`, a full-table scan) can run on
DOE facilities through the [hep-genesis](https://github.com/HEP-KE/hep-genesis-agent)
IRI dispatch engine. Local execution is the default and needs none of this;
see the `hpc-dispatch-handoff` skill.

| kernel (`DISPATCH_KERNELS`) | function | pip_deps | duration hint |
|---|---|---|---|
| `fetch_gaia_sample` | `kernels.fetch_gaia_sample` (writes `gaia_sample.csv` in the job dir) | numpy, astroquery | 1800 s |

- **Client-side (hosted servers, recommended):** `export_dispatch_pack`
  returns the `tools/` package and the kernel manifest; the client's
  hep-genesis harness, which owns tokens, project and workdir, submits it
  (`run_pack_kernel`). This server holds no credentials.
- **Server-side (your own machine):** `pip install -e <hep-genesis-agent>/backend[iri]`
  into this server's `.venv`, then `auth_status` and `set_dispatch("polaris")`
  (or `"perlmutter"`): `fetch_gaia_sample` (archive mode) runs on a compute
  node and the sample CSV is fetched back into `output_dir`, so every
  downstream tool works unchanged. `set_dispatch("local")` switches back;
  `source="bundled"` always runs locally. The archive credentials (see
  "Gaia DR4" above) must be in the compute node's environment too: they
  are never passed through the dispatch arguments.

## Development and tests

```bash
uv sync --extra dev
uv run ruff check .
uv run pytest -m "not network and not slow"   # contract + science tests (what CI runs)
uv run pytest -m network                       # live Gaia archive (DR4 needs GAIA_ARCHIVE_USER etc.)
uv run python tests/smoke_server.py            # live stdio server: lists tools and prompts
```

The science tests use a synthetic sample plus the bundled snapshot (which
must reproduce the 212,728-star count). The generic files (`mcp_server/`,
`tools/meta/`, `tests/test_contract.py`, `tests/smoke_server.py`, CI) come
from the HEP-KE MCP server standard; do not edit them per server.

## Limitations

- DR4 and DR2 only (not DR3/EDR3). The bundled snapshot is DR2 and covers
  parallax >= 10 mas and parallax_over_error > 10; DR4 and looser cuts need
  the live archive and an archive account.
- DR4's 2MASS photometry comes through the DR3 cross-match, so DR4 sources
  without a probable DR3 counterpart have no J/Ks.
- Distances are 1/parallax (valid only at parallax SNR > 10); no extinction
  correction (negligible within 100 pc).
- The live archive query is slow (~13 min for a DR2 100 pc sample; DR4 is a
  bigger table) and depends on the ESA service being up; `source="auto"`
  falls back to the snapshot for DR2 only.
- Population selections (Hyades box, white-dwarf line, velocity slices) are
  the paper's simple cuts, not membership probabilities.

## Citation and license

Gaia Collaboration, Babusiaux et al. 2018, A&A 616, A10
([arXiv:1804.09378](https://arxiv.org/abs/1804.09378)); Gaia Collaboration,
Brown et al. 2018, A&A 616, A1 (Gaia DR2); Gaia Collaboration, Gaia Data
Release 4 (2026; see the
[DR4 page](https://www.cosmos.esa.int/web/gaia/data-release-4) for the
summary paper). This work has made use of data from
the ESA mission Gaia, processed by the Gaia DPAC. MIT license (see `LICENSE`).
