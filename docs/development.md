# Development, tests and releases

[← README](../README.md) · [Installation](installation.md) · [Authentication](authentication.md) · [Monitoring](monitoring.md)

## Source layout, tests and reproducible package build

Sources live under `cmk_addons_plugins/fortianalyzer/`.
`cmk_addons/plugins` is a symlink to `../cmk_addons_plugins`, enabling local
imports through `cmk_addons.plugins.fortianalyzer`. Only `cmk_addons_plugins`
is packaged; the import symlink is excluded.

| File | Purpose |
| --- | --- |
| `libexec/agent_fortianalyzer` | HTTPS client, login/logout, API and optional SSH collection, and agent section output |
| `server_side_calls/fortianalyzer.py` | Builds the special-agent command from the host and rule settings, including password/token references |
| `rulesets/special_agent.py` | Connection settings, credentials, ADOM exclusions and optional SSH collection in Setup |
| `rulesets/check_parameters.py` | Configurable monitoring thresholds and units |
| `graphing/fortianalyzer.py` | Metrics, graphs and license perfometer |
| `agent_based/fortianalyzer.py` | Compatibility imports for checks compiled before the module split |
| `agent_based/fortianalyzer_api.py` | JSON parser and API status |
| `agent_based/fortianalyzer_system.py` | System overview and version |
| `agent_based/fortianalyzer_license.py` | Device license capacity and utilization |
| `agent_based/fortianalyzer_managed.py` | Logging device count |
| `agent_based/fortianalyzer_adoms.py` | ADOM and total log rates, including volume |
| `agent_based/fortianalyzer_support.py` | Support status and expiry |
| `agent_based/fortianalyzer_resources.py` | CPU, memory and disk |
| `agent_based/fortianalyzer_logvolume.py` | SSH volume validation and legacy volume checks |
| `lib/common.py` | Shared validation, numeric conversion and singleton discovery |

All checks continue to consume the shared `fortianalyzer` agent section.
Splitting the modules does not change service names or plugin IDs.

The data flow is: the Setup rule supplies connection settings and nested
authentication credentials, the server-side call starts the collector with a
secret reference, and the collector fetches data using the selected method.
Admin user logs in and out and optionally collects SSH volume; API user uses a
Bearer token and skips GUI/SSH. It then emits the `<<<fortianalyzer:sep(0)>>>`
JSON agent section, including the authentication method for service discovery.
The parser validates that section; the individual checks discover services and produce states and metrics.

Run these commands from the project root using Python 3.12 to match CI.
Create a virtual environment once and activate it in each new shell.

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install 'paramiko==4.0.0'
python3 -B -m unittest discover -s tests -v
python3 -B build_mkp.py
```

The offline tests require Paramiko for mocked SSH transports; no device
connections are made. They cover aggregation, real zeros, invalid and missing data,
partial rates, explicit ADOM exclusions, authentication, logout, GUI proxy
requests, Logview v3 responses, thresholds, license calculations, support,
memory units, SSH collection and deterministic package contents. They also
check unique plugin registration, the shared parser and inclusion of every
feature module and helper in the MKP. They also model both extended dictionary
constructors and verify that saved, empty and disabled exclusion lists remain
unchanged.

Without a local Checkmk installation, tests use API doubles. These do not
replace installation and discovery in a real site. Firmware-specific GUI
endpoints, memory units and account permissions must match the target appliance.
Package construction requires no external dependencies and excludes tests,
requirements notes and Python caches.

The cross-project graph test runs when a sibling `checkmk_fortimanager` or
`check_fortimanager` checkout is available. Standalone checkouts skip it.

For a standalone API test, the agent can read its password from stdin:

```sh
python3 cmk_addons_plugins/fortianalyzer/libexec/agent_fortianalyzer \
  --address faz.example.org --user monitoring --password-stdin
```

For a standalone API user test, read the token from stdin instead:

```sh
python3 cmk_addons_plugins/fortianalyzer/libexec/agent_fortianalyzer \
  --address faz.example.org --api-token-stdin
```

Supply the password or token through stdin for terminal tests. Use the Checkmk rule
for production operation.

The package test compares the built MKP with `tests/expected_package.json`.
When adding, renaming or removing packaged files, review the file list and
update the expected paths and executable in the same change.

To check reproducibility, compare the default build above with a second build
using the same sources and Python environment. A silent `cmp` with exit code 0
means the files are identical.

```sh
first=$(mktemp) &&
  cp check_fortianalyzer-1.0.3.mkp "$first" &&
  python3 -B build_mkp.py &&
  cmp "$first" check_fortianalyzer-1.0.3.mkp &&
  rm "$first"
```

## Check the installed package

As the Checkmk site user, replace `HOST` with the configured host name.
Use `cmk -D HOST` to check the data source and `cmk -d HOST` to inspect the agent output.
After service discovery, run `cmk -nv HOST` and compare the results with the
[monitoring guide](monitoring.md). Keep the agent output private.

## CI and releases

`.github/workflows/ci.yml` runs on pull requests and pushes to `main`.
Changes limited to Markdown files (`**/*.md`) and documentation paths
(`**/docs/**`) skip the workflow. CI runs lint checks and offline tests,
then builds the MKP.

Only a successful push build on `main` triggers publication of the versioned
MKP as a GitHub Release asset. `.github/scripts/release_version.py` reuses
the highest stable `vMAJOR.MINOR.PATCH` tag on the current commit.
Otherwise it increments the highest stable tag's patch number or starts at
`v1.0.0` if no stable tags exist.

The release job uses the automatic `GITHUB_TOKEN` with `contents: write`.
Download installable packages from the repository's
[GitHub Releases](https://github.com/mayuranasairatnam/checkmk_fortianalyzer/releases).

Local builds default to `1.0.3` and produce `check_fortianalyzer-1.0.3.mkp`.
To override the version for one build, run `python3 -B build_mkp.py --version 1.2.3`.

Rerunning a released commit replaces its MKP asset with `--clobber`.

## Lint checks

Run the workflow commands from the project root with the virtual environment
active. Ruff checks Python files and the extensionless script pattern shown
below. yamllint checks YAML files.

```sh
python3 -m pip install ruff==0.17.4 yamllint==1.38.0
python3 -m ruff check --isolated --target-version py311 --select E4,E7,E9,F --config 'extend-include = ["**/libexec/agent_*"]' .
yamllint -d '{extends: default, ignore: [".git/", ".venv/", ".ansible/", "dist/"]}' .
```
