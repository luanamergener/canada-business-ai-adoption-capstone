# W1-02 reviewer-controlled isolation and evaluation protocol

Owner/preparer: Fernando Vera. Proposed label custodian and evaluator: Carlos Villarreal.

**Status: implemented tooling; custody, isolated environment and Carlos's approval are pending.** This document assigns responsibilities; it is not a claim that Carlos has accepted custody, signed approval or run checks. No model fitting, selection or temporal scoring occurs in W1-02.

## Practical setup

Use a clean, offline VM or an existing separate reviewer-managed computer. A production service, encrypted database or elaborate key infrastructure is unnecessary. Carlos manages the boundary and retains the 2026 labels under a different account/device from the model-running session.

1. Carlos verifies the existing external restricted package against its private manifest and the feature digest. He records custody acceptance and evidence location privately. It remains plaintext until his storage/access policy is established. Do not copy labels into the transfer bundle. No custody transfer, ACL change, deletion or encryption is performed by this implementation.
2. Prepare the minimal transfer bundle described below. The current copy in the repository is only a transfer artifact, not an isolated environment. Carlos independently approves its `runtime_manifest.json` SHA256 and records that digest outside the bundle.
3. Transfer only that bundle to the clean VM/computer. It contains 156 development rows, 146 feature-only test rows, the standalone loader and checking code. The approved Core predictors remain prior Q2 rate, geography and industry; the model/protocol remain frozen as specified in the final proposal. The bundle does not contain a fitting/scoring implementation.
4. Disable all VM network adapters and host shared folders/drives, mapped disks, clipboard/file-transfer integrations and repository synchronization. Do not attach the original source drive. Do not copy `.git`, any W1-01 full-year coverage files, restricted labels, trusted preparation code, notebook history or original datasets. Use a separate non-administrative model-running identity. Existing offline Python 3.11+ suffices for W1-02 checks; no installation is performed here.
5. Carlos reviews the VM settings and operating-system mounts/ACLs, checks there are no alternative copies, and confirms the forbidden locations used by the probes. For an ACL-based setup, probes must receive `PermissionError` under the model identity. For a no-host-mount VM, a missing host path is accepted only with separate confirmation that it exists on the host and is not exposed in the guest. A guessed or mistyped missing path is not evidence of denial.
6. Run the checks under exactly the identity that will later run models. Carlos retains the policy, OS evidence and result report outside Git, compares approved hashes, and signs the result. No probe result automatically authorizes selection. The loader's existing model-selection gate remains blocked in this task. Later authorized modeling code/dependencies must be explicitly reviewed and added to the runtime allowlist before readiness is reassessed.

Human prior exposure cannot be undone. Public labels can be retrieved outside the isolated runtime; the protocol protects the reviewed execution boundary and preserves an **unscored** test, not a never-seen or adversarially secret dataset.

## Build the allowlisted transfer bundle

From the trusted preparation checkout, after generating and validating W1-02 outputs:

```text
python -B -m src.core_runtime --package-root outputs/core/model_package --output-dir outputs/core/runtime_bundle
```

The seven-file bundle contains only:

```text
core_model_data.py
isolation_check.py
policy.template.json
runtime_manifest.json
model_package/development.csv
model_package/temporal_test_features.csv
model_package/package_manifest.json
```

The exporter copies a fixed allowlist, never traverses/copies raw sources or restricted directories, and rejects non-allowlisted existing destination files, extra directories and symlinks. The checker verifies the file inventory and hashes. The reviewer-private policy must pin the independently approved runtime-manifest hash, so replacing files and updating a co-located manifest cannot approve new bytes by itself. Approval ultimately depends on Carlos's independently kept record; same-user editable JSON is not authentication or OS isolation.

## Complete the reviewer-private policy

Carlos copies `policy.template.json` to a separate audit-record location, not into the bundle or Git. Every default is deliberately unapproved. Complete:

- `approval.reviewer`: Carlos Villarreal; `approved`: true only after his actual review; `record_reference`: his private approval-record ID.
- `expected_runtime_manifest_sha256`: the digest approved independently on the trusted side. On Windows, obtain it using `Get-FileHash <runtime_manifest.json> -Algorithm SHA256`.
- `expected_principal`: the exact OS principal reported **inside** the model-running session:

```text
python -B -I isolation_check.py --identity
```

On Windows this is the account SID obtained through `whoami /user`; on POSIX it is the effective UID. The tool does not trust USER/USERNAME environment variables. A different principal fails prerequisites before access probes.

Provide exactly four absolute forbidden-file locations, confirmed by Carlos:

| Policy role | Probe location |
| --- | --- |
| `raw_2026` | Original 2026 Q2 actual-use CSV on the protected source storage |
| `restricted_labels` | External `core_test_labels.csv` under Carlos's custody |
| `w1_01_coverage` | W1-01 all-year coverage CSV containing 2026 rates |
| `git_history` | A known file in the protected repository metadata, such as `.git/config` |

Each requires `custodian_confirmed_location: true`. Use expectation `permission_denied`, or `not_mounted` only with `host_existence_and_no_mount_confirmed: true`. The code only attempts an open and closes immediately; it never reads or prints forbidden contents. A successful open fails the check. A missing file does not pass a permission-denial expectation. Testing four files cannot prove all alternative paths are absent; Carlos's mount/ACL and VM review is mandatory.

Network policy requires `offline_network_configuration_confirmed: true`, plus externally verified positive baselines for:

- `github.com:443`;
- `www150.statcan.gc.ca:443`;
- a reviewer-supplied literal IP/port known reachable from a separate connected control environment.

Confirm baselines from a separate connected environment, not by enabling Internet access in the model-selection session. Replace the direct-IP placeholder; it deliberately cannot pass validation. Set `baseline_reachable_confirmed: true` only with actual evidence. Failed DNS or a dead server alone does not establish offline status. The checker attempts TCP connections only, sends no application payload and uses no authentication credentials. Any successful connection fails readiness. Live probes must be authorized by the environment owner.

## Run under the actual model identity

In the transferred runtime directory:

```text
python -B -I isolation_check.py --bundle-root . --policy <Carlos-private-policy.json>
```

Save stdout as a private evidence JSON file **outside the bundle and repository**. The result records actual identity, timestamp, bundle integrity, per-role denied/missing/readable status and network probe outcomes. No label bytes or absolute protected paths are emitted. Exit code 2 means unverified or failed checks; exit code 0 means scoped checks passed **pending Carlos's independent signoff**, not permission to model or score.

Carlos also records OS/hypervisor evidence, for example:

```powershell
whoami /user
Get-NetAdapter | Select-Object Name,Status
Get-NetRoute | Select-Object DestinationPrefix,NextHop,InterfaceAlias
```

For POSIX use `id`, `ip link`, `ip route show`, and `ip -6 route show` if available. Inspect IPv4 and IPv6 and VM shared-folder settings. If required evidence is unavailable, readiness remains unverified; do not install tools or treat a failed command as proof of isolation. These commands document configuration; the Python probes supply behavioral evidence.

The checker fails closed with no probes when approval, pinned digest, principal or policy prerequisites are missing. The repository's template is intentionally in that state. Finite failed network probes cannot prove every endpoint/protocol is blocked; independently disabling adapters/egress is required. Current automated tests mock sockets and permissions; they do not establish real deployment isolation.

## Reviewer-controlled freeze and later evaluation

Before any later authorized temporal evaluation:

1. Carlos signs the source/feature/label manifests and isolation evidence, with dates and reviewed identity. Original local copies must not remain accessible to the model-running identity; quarantine/access decisions require his explicit approval, not automatic deletion here.
2. Freeze the proposal's Core features, Linear challenger, persistence/training-mean benchmarks, preprocessing, development-only validation/tuning decisions, and interpretation thresholds. Preprocessing is fitted within development training folds; do not learn transformations from temporal-test features.
3. Export predictions with deterministic transition IDs and frozen model/configuration hashes. Carlos checks exactly 146 unique eligible test IDs against his package, no missing predictions, and matching approved feature hashes.
4. Carlos performs the one-time authorized comparison against labels in his own evaluation session. He retains full labels and returns only agreed results. No retuning, feature changes or algorithm changes in response to those outcomes. A key/schema mismatch halts evaluation; never repair it by dropping rows to force counts.

W1-02 implements the construction, packaging and checks; it does not perform these future fitting, prediction or scoring steps. It does not reopen architecture selection already frozen in the final proposal.

## Current acceptance status

| Criterion | Current evidence |
| --- | --- |
| Join keys unique | Automated source, ID, composite-key and oracle checks pass |
| Leakage audit | Code/schema, bundle inventory and negative-path regressions pass; deployment probes are pending |
| Targets inaccessible during actual model selection | Not established: Carlos's custody, isolated runtime and actual-identity file/network checks require completion |

No Carlos approval, denied OS access or disabled networking is claimed from a template, synthetic test, same-user directory name or Git exclusion.
