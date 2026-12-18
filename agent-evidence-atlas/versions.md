# Version ledger

Component releases, source tags and the documentation built from them

Draft. Site version 0.6-draft, 2026-10-01. Rebuilt on every change; the digests let a reader check that a page matches the version recorded here.

<a id="component-versions"></a>

## Component versions

These are publication records at the read time shown. The source column names the commit behind each release or tag. Registry releases do not imply a GitHub tag; source tags name the peeled commit. A repository can publish a harness and a case package at different versions.

| Component and artifact | Publication role | Version | Source commit | Read (UTC) | Scope |
|----|----|----|----|----|----|
| [Probity Admission](start.md#artifact-digest-check) / Python digest checker | Published release | [py-v0.1.0](https://github.com/probityai/agent-evidence-admission/releases/tag/py-v0.1.0) | [`0004d2333a84`](https://github.com/probityai/agent-evidence-admission/tree/0004d2333a841c95658d4a9c75232f0913ca7141) | 2026-10-15 | This release is the digest-check package. Admission policy and budget tasks retain their own source pins. |
| [Checkout composition reference](start.md#checkout-runner) / Composition CLI and Action | Source tag | [0.2.0](https://github.com/probityai/agent-checkout-runner/tree/v0.2.0) | [`297b5b182bb4`](https://github.com/probityai/agent-checkout-runner/tree/297b5b182bb40605b62586eccbf93a9c68a4aee1) | 2026-10-15 | A bounded synthetic composition reference. The source tag pins the CLI and Action, not a registry release or a merchant deployment. |
| [dsse](start.md#dsse) / Rust crate | Registry release | [0.1.3](https://crates.io/crates/dsse/0.1.3) | [`5f1e4b5ffd61`](https://github.com/probityai/dsse/tree/5f1e4b5ffd61b6bae0f69b43766c493370004d29) | 2026-10-15 | Signature verification checks bytes under caller-selected keys, not the truth of the payload. |
| [jcs-admit](start.md#jcs-admit) / Rust crate | Registry release | [0.1.2](https://crates.io/crates/jcs-admit/0.1.2) | [`d7e65f04bf13`](https://github.com/probityai/jcs-admit/tree/d7e65f04bf13873e6579a91aa111234866020389) | 2026-10-15 | Canonicalization and raw-input admission are separate from envelope verification. |
| [Probity Observer](start.md#observer) / Python package | Registry release | [0.0.1](https://pypi.org/project/agent-evidence-observer/0.0.1/) | [`c12869620f18`](https://github.com/probityai/agent-evidence-observer/tree/c12869620f1834ce566cd924ba95918c4dde52ce) | 2026-10-15 | Root package release; separate integration profile wheels and source readers keep their own installation paths. The reviewed quick start remains a pinned source recipe. |
| [Probity Ratchet](start.md#ratchet) / Harness source | Source tag | [0.1.2](https://github.com/probityai/probity/tree/probity-ratchet-v0.1.2) | [`9c904ec9dc51`](https://github.com/probityai/probity/tree/9c904ec9dc51915b17e1ece4a5e25219e0f134dc) | 2026-11-02 | Annotated harness tag, peeled to its source commit. It is separate from the public case package. |
| [Probity Ratchet](start.md#ratchet-cases) / Public case suite | Published release | [0.2.0](https://github.com/probityai/probity/releases/tag/probity-ratchet-cases-v0.2.0) | [`a89eecb334bc`](https://github.com/probityai/probity/tree/a89eecb334bc7289d776e7cfe57b618b2fc614e4) | 2026-11-02 | The case package has its own release. All shipped splits are public. |
| [Agent Evidence Vectors](start.md#vectors) / Go verifier and Python harness | Published release | [0.18.1](https://github.com/probityai/agent-evidence-vectors/releases/tag/v0.18.1) | [`33d545104ff2`](https://github.com/probityai/agent-evidence-vectors/tree/33d545104ff2f8c124cff465c96c013eeb809156) | 2026-10-15 | The reviewed guide also carries a 0.18.0 install recipe. Select the version required by your result. |
| [Probity Verify](start.md#verify) / Python package | Registry release | [0.1.1](https://pypi.org/project/probity-verify/0.1.1/) | [`db28cc76e5f5`](https://github.com/probityai/probity/tree/db28cc76e5f5aa6932d5122d9c6241ef7adb7fee) | 2026-10-15 | The released wheel adds packaged sample inputs. The reviewed guide deliberately retains its earlier source recipe; historical 0.1.0 builder provenance remains separate. |
| [Probity Vocabulary](start.md#vocabulary) / Python package | Registry release | [0.4.0](https://pypi.org/project/agent-evidence-vocabulary/0.4.0/) | [`59c93ac4529c`](https://github.com/probityai/agent-evidence-vocabulary/tree/59c93ac4529c1e8fdf6e7cdfff7a950740c873f3) | 2026-10-15 | Python package carries the released registry and crosswalk data. The reviewed quick start still reads the independently tagged v0.4.0 raw registry. |
| [Probity Vocabulary](start.md#vocabulary) / Vocabulary registry | Published release | [v0.4.0](https://github.com/probityai/agent-evidence-vocabulary/releases/tag/v0.4.0) | [`220a4f0a08b9`](https://github.com/probityai/agent-evidence-vocabulary/tree/220a4f0a08b90a555a430bb7d4334eb2617d05ba) | 2026-10-15 | Terms and crosswalks are versioned independently of executable packages. |

<a id="choose-the-pin-for-your-task"></a>

### Choose the pin for your task

- **Install or integrate:** use a component's [reviewed guide](start.md), then keep the exact package version or source commit its recipe selects. A guide can deliberately use an older release.
- **Repeat a tested installation:** use the recipe's recorded source, environment, command and retained output. A release number alone is not an install result.
- **Cite or replay a result:** retain the source and artifact digests in that result. [Lab records](lab.md), historical examples and citation snapshots do not move when a new release appears.

<a id="documentation-revisions"></a>

## Documentation revisions

A digest here is the SHA-256 of the artifact's source file in the site's repository, truncated to 16 hexadecimal characters for display. A change to the source changes the digest, and a change that alters what a page claims also gets a new version and a note.

| artifact | version | date | status | source SHA-256 (first 16) | note |
|----|----|----|----|----|----|
| [Home page](index.md) | 1.14 | 2026-10-15 | draft | `86d02a24ffc251fc` `src/index.md` | Links the verifier task to exact-source Action controls and their retained hosted result |
| [Atlas](atlas.md) | 0.6.2-preview | 2026-11-30 | draft | `7e2d3422fdcc7b94` `data/atlas.toml` | Drops the signed-envelope row's reference to a fixture run whose sources do not meet the naming rule in data/naming.toml; other source and corpus pins stay unchanged |
| [Experiments](experiments.md) | 0.6 | 2026-11-30 | draft | `1858ce0a4f32e9a6` `src/experiments.md` | Withdraws the text of E4, whose two outside sources do not meet the naming rule in data/naming.toml; its run record is unchanged |
| [Claim ledger](claims.md) | 0.8.39 | 2026-11-30 | draft | `b65d6263945fdacd` `CLAIMS.md` | The board row B-01 and the filed-run row P-115 state what the pages show under the naming rule; rows whose source does not meet that rule keep their identifiers and stay withdrawn |
| [Probity Open Evidence Lab](lab.md) | 0.1.18 | 2026-11-30 | draft | `0bda045152362187` `src/lab.md` | Names only sources that meet the naming rule in data/naming.toml and counts what it leaves out: five examples, six retained-run sections, one paragraph and one comparison row; their records stay in the register |
| [Claim status](status.md) | 0.5.1 | 2026-11-30 | draft | `c672b681ae4132d4` `src/status.md` | Headings and page metadata say every only of what the page lists in full; records, filed runs and open cells are listed only when data/naming.toml names them, and the totals still count every record |
| [Task-grouped rates worked example](task-grouped-rates.md) | 0.1 | 2026-10-03 | draft | `92940ce8ee827ad0` `examples/task-grouped-rates/input.json` | Authored labels, paired task resampling, explicit weighting targets and unresolved outcomes |
| [Authored policy vocabulary finding](vocabulary-findings.md) | 0.1 | 2026-10-03 | draft | `f83b9c1ae54db624` `src/vocabulary-findings.md` | Fixed action vocabulary raises the finite authored score; all default quality rows hold |
| [Authored tool-argument finding](tool-argument-findings.md) | 0.1 | 2026-10-03 | draft | `8a871f92f8f890ff` `src/tool-argument-findings.md` | Preserves all native attempts, abstention failures and separate scoped-evidence publication/quality holds |
| [Project catalog](start.md) | 0.12 | 2026-10-16 | draft | `7ed6cd4957b30875` `data/catalog.json` | Uses existing registry-release rows for actual native Rust crates without invented source tags |
| [Automation guide](automation.md) | 0.3 | 2026-11-30 | draft | `d906a68a59226232` `src/automation.md` | Explains the existing Vectors Action failure controls with exact source and hosted job; the local replay section is withdrawn under the naming rule |
| [Catalog maintenance guide](catalog.md) | 0.7 | 2026-10-15 | draft | `8aad602241e86dc6` `src/catalog.md` | Explains exact registry releases without source tags and retains tagged release roles |
| [Retained evidence decision walkthrough](replay-an-evidence-decision.md) | 0.5 | 2026-10-16 | draft | `75ede8be1077c373` `src/replay-an-evidence-decision.md` | Links one reusable source-bound presentation packet without changing the replay method |
| [Retained-run browser](runs.md) | 0.2 | 2026-11-30 | draft | `fd29dfe287d250a5` `src/runs.md` | Lists a register record only when data/naming.toml names its source and counts the rest; search, exact claim-result filters and static navigation over the listed records; no aggregate run grade |
| [Published source routes](start.md) | 0.2.3 | 2026-10-15 | draft | `c939ee5b051223c3` `data/catalog-sources.json` | Appends current Python guide source reviews while retaining all earlier recipe and Action pins |
| [Historical report and diagnostic retained record](runs.md) | 0.1 | 2026-10-06 | draft | `892a154384a1c6d9` `experiments/w3c-report-replay-2026-10-06/report.json` | Original historical report outputs and separate diagnostic controls with maintained data-only accounting; no new native or independent-operator claim |
| [Test outcomes and evidence conclusions](evidence-test-meaning.md) | 0.1 | 2026-10-06 | draft | `d0b4380e2ea9f868` `src/evidence-test-meaning.md` | Worked hypothetical refund story with historical package pins, retained per-case data and a maintained Lab checking route |
| [Approved SQL illustration](approved-sql.md) | 0.1.0 | 2026-10-09 | illustration | `6c4864dca52b1f66` `src/approved-sql.md` | Checked supplied-record comparison; native audit pair and independent reader remain separate contributions |
| [Request and effect join cases](request-effect-join.md) | 0.1.1 | 2026-11-30 | proposed | `b4fba7d36908cf97` `src/request-effect-join.md` | Selected producer contract, pinned in the case table without naming its producer, and separate pre-dispatch, post-commit and target-coverage cases |
| [Synthetic authority, report and observation controls](authority-effect-cases.md) | 0.1.1 | 2026-11-30 | \[synthetic controls\]{.label .synthetic controls} | `1e80a3cd3495d0dd` `src/authority-effect-cases.md` | Authored supplied-record comparisons, source attribution in the source map and an installed-package gate; live effects, independent observation and outside operation remain separate |
| [Agent checkout authority-to-effect assessment](agent-checkout-assessment.md) | 0.1 | 2026-10-13 | proposed | `701d29e3bf2b03a4` `src/agent-checkout-assessment.md` | Assessment class from shopper approval to payment, order and effect; public synthetic method, operator records stay private |

[HTML view](versions.html) | [Agent guide](llms.txt)
