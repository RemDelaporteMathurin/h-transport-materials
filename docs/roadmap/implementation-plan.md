# HTM at the IAEA: implementation plan for Claude Code

Drafted on 15 December 2026 from the roadmap agreed after the IAEA kick-off meeting (Vienna, 14 December 2026): see [HTM at the IAEA: roadmap](roadmap.md) for the work packages, the user stories and the phases.

This file turns the roadmap into tasks that can be done one at a time in Claude Code sessions.
It is self-contained: everything needed to start is here or in the repository.

## How to use this file

- Read it together with `AGENTS.md` and `docs/rfc/0001-data-records.md`.
- Do one task per session, on its own branch, with its own pull request. Tick the task's box in this file in the same pull request.
- A task marked **HUMAN** needs Rémi or the IAEA (an account, a setting, a secret, an asset). Prepare everything you can, then stop and say exactly what is needed.
- A task marked **DECISION** depends on a choice listed under "Open decisions". Do not choose yourself: present the options and wait.
- If the repository contradicts this file, the repository wins. Say so and propose an update to this file.

## Ground rules

From `AGENTS.md` and the maintainer's own instructions, still valid:

- No em dashes in prose (docs, READMEs, pull request text, commit messages): use colons, semicolons or rephrase.
- Never put Claude session links in commit messages or pull request descriptions.
- Commit, push or open pull requests only when asked. Never force-push a branch with an open pull request: merge `main` into it.
- Any change to published values needs Rémi's go-ahead and must be listed (which records, by how much, why) in the commit and the pull request.
- Never invent a title, range, unit or value that is not in the source. When in doubt, add a flag to the record.

Added by the roadmap:

- Everything stays static: no server, no database engine. The website is built files on GitHub Pages.
- The compiled JSON is the single source for the dashboard and the Python interface. Neither computes its own copy of the data.
- Workflows that react to issues or comments (`contribute.yml`, `curate.yml`, `record-report-publish.yml`) must live on the default branch.
- A workflow that holds a write token never runs code from a pull request.
- Compatibility with scripts written for version 0.18 is no longer a requirement (decided 14 December 2026: HTM was experimental). Do not break the interface by accident all the same: tell Rémi before removing or renaming a public function, and list every interface change for the release notes.

Checks before any pull request:

```bash
pip install -e ".[tests,plotly,build]"
pytest                                   # whole suite, about 2 minutes
pytest tests/test_records.py -k equivalence
flake8 h_transport_materials/records --max-line-length=127
```

## State of the project on 15 December 2026

- Repository: `IAEA-NDS/h-transport-materials`, transferred from `RemDelaporteMathurin/h-transport-materials` on 15 December 2026. GitHub redirects the old repository address; the old website address does not redirect.
- `main`: the overhaul, merged from `feat/records-database` on 15 December 2026 (pull request #329). `htm.database` is built from the records. Released on 15 December 2026 as database `2026.1` and package `1.0.0`, then database `2026.2` and package `1.0.1` the same day (2026.2 is the first compiled file that is strict JSON, without NaN). Tags `data-2026.1`, `data-2026.2`, `v1.0.0`, `v1.0.1`; the packages are on PyPI.
- Branches: only `main` and `bot-assets` (the plots of the record report) remain.
- Records on `main`: 482 (208 diffusivity, 137 solubility, 94 permeability, 25 recombination, 18 dissociation), 50 materials, 168 sources, 134 records with digitised data points.
- Statuses: none of the 482 records is verified. Every record has a `curation` block (task 1.4).
- Website: `https://iaea-nds.github.io/h-transport-materials/`, deployed by `pages.yml` from `main` and after each database release. `pages/build.py` writes the JSON files of every release and of `main`, one per record, and the JSON Schemas; the Svelte dashboard in `dashboard/` reads them and gives the pages (explorer, one page per record, statistics, help). The documentation pages are under `docs/`.
- Package: `setuptools_scm` takes the version from git tags. The release workflow compiles `h_transport_materials/_data/htm-data.json` into the wheel with `--data-version <tag>`. `htm.load(path)` and `htm.get(id, path)` can already read another compiled file.
- Record format version: `SCHEMA_VERSION = "0.2.0"` in `records/models.py`, stamped in the JSON with `data_version`.

## The three components

1. **The database**: `data/` (one YAML file per record, material registry, sources), the schema, the statuses, and one compiled JSON per version.
2. **The interactive dashboard**: the static website that reads the compiled JSON.
3. **The Python interface**: the `h_transport_materials` package on PyPI, which ships the compiled JSON.

All three live in one repository, with the documentation pages and the automated workflows.

## Decisions already taken

- GitHub hosts the repository and the contribution workflow; GitHub Pages hosts the website.
- The dashboard shows the latest released database, not the state of `main` (decided 15 December 2026). It marks the records that differ on `main` and can switch to `main`.
- The documentation pages move next to the dashboard, on the same website, and leave Read the Docs (decided by Rémi on 15 December 2026, for the IAEA to confirm). Reasons: one address to hand over instead of two services; one deployment, so the guides, the download addresses and the data shown cannot drift apart; one navigation. How: Sphinx stays the generator and `pages.yml` builds it into a `docs/` folder of the site, which does not depend on the dashboard framework. Lost: one copy of the documentation per release, and pull request previews. Done on 15 December 2026: all the pages moved as they were, under `docs/` of the website. Read the Docs is abandoned (decided by Rémi the same day): its configuration is removed from the repository and old links to it are not kept alive. **HUMAN**: delete the project on Read the Docs, which otherwise keeps serving its last build. Most of the user guide still describes the former library: rewriting it is 4.1.
- The repository belongs to IAEA-NDS: Rémi transferred it on 15 December 2026.
- The dashboard is rebuilt with Svelte (decided by Rémi on 15 December 2026). The IAEA leaves the choice of framework to the project; its team has worked with Angular in the past (reported by Rémi on 16 December 2026).
- Zenodo is not used. DOIs come from the IAEA DOI service.
- Record statuses: `draft`, `verified`, plus a new one: recommended by the IAEA.
- Versioning: the database by date (`2027.1`, `2027.2`, `2028.1`); the Python interface and the dashboard by semantic versioning. Tags are `data-2027.1` and `v1.2.0`; a package release bundles the latest database release (decided by Rémi on 15 December 2026, for the IAEA to confirm).
- URL access: fixed download addresses plus shareable filter links. No server-side API.
- Branches `joss`, `releases_metrics` and `better_latex` are deleted. Release metrics are redone from scratch.
- No compatibility guarantee with version 0.18.
- The merge with pmiDB is in scope. Trapping data and a campaign to verify the existing draft records are not.

## Open decisions

Do not settle these in code. Each blocks the tasks listed.

| Decision | Owner | Blocks |
| --- | --- | --- |
| Who maintains the dashboard after the handover (the framework is decided: Svelte, see "Decisions already taken") | IAEA and Rémi | 4.3 |
| Criteria and decision process for recommended by the IAEA; who may set it | IAEA | 2.3 |
| Can the IAEA DOI service issue a DOI for a dataset and for each version | IAEA | 2.6, 3.3 |
| Name of the database; the proposal is to keep the `htm:` identifiers and the package name whatever the public name | IAEA and Rémi | 2.2, 4.1 |
| Website address: `iaea-nds.github.io/h-transport-materials` since the transfer; whether the IAEA wants an address of its own | IAEA | 2.2 |
| pmiDB after the merge; whether pmiDB identifiers are kept as aliases; whether psiDB is in scope | IAEA | 3.1 |
| Licence and copyright notice after the transfer (today MIT with a personal copyright; record pages declare CC BY 4.0 for the data) | IAEA | 1.9, 4.1 |
| In which release the legacy `property_database` leaves the package (it is deprecated first, see 2.5) | Rémi | 2.5 |
| Journals and keywords for the literature watch | IAEA and Rémi | 5.1 |
| Owner of the bot's GitHub App and of the PyPI project | IAEA and Rémi | 1.9, 4.3 |
| Who is the named IAEA maintainer, and who are the curators | IAEA | 1.9, 4.2, 4.3 |
| Release rhythm: who triggers a new database version, and how often | IAEA and Rémi | 3.2, 3.3 |
| Which DOI option: dataset DOI per version, report DOI, reference paper; and how one record is cited | IAEA and Rémi | 2.6, 3.3 |

## Phase 1: consolidate (proposed January 2027)

- [x] **1.1 Merge the overhaul into `main`.**
  Done in two pull requests: #329 merged `feat/records-database` into `main` (15 December 2026); the follow-up makes `pages.yml` deploy from `main`, changes the default of `RECORDS_BRANCH` in `contribute.yml` to `main`, and updates the "Branches" section of `CLAUDE.md`.
  **HUMAN**, still to do in the repository settings: set the variable `HTM_RECORDS_BRANCH` to `main` or delete it (when set, it overrides the default); allow `main` as a deployment branch of the `github-pages` environment.
  Done when: CI is green on `main`; the site deploys from `main`; a test contribution issue gives a pull request into `main` (the target branch is chosen by `contribute.yml`, not by `htm contribute from-issue`).

- [x] **1.2 Delete the old branches.** Done on 15 December 2026: only `main` and `bot-assets` remain. **HUMAN** approval before deleting anything on the remote.
  After 1.1: `feat/records-database`, `feat/verify-records`, `fix/record-report-forks`, `feat/overhaul-records-prototype`. Decided: `joss`, `releases_metrics`, `better_latex`. Already merged: `ci/record-report-publish`, `xu_f82h`, `original-units-for-frauenfelder`. Keep `bot-assets` until 1.3.
  Also on the remote on 15 December 2026 and not listed above. Contained in `main`: `feat/contribution-bot`, `fix/codata-constants`, `fix/lipb-li-molar-mass`, `fix/patch-release-pint-packaging`, `pdcu`, `contrib/issue-320`. Not contained in `main`, with no open pull request and their records absent from `data/records`: `contrib/issue-322` (`htm:CuCrZr-D-H-dark2026`) and `contrib/issue-330` (`htm:FLiBe-D-T-heinola2019`); ask Rémi whether they were tests before deleting them.

- [x] **1.3 Find out whether `bot-assets` can go.** Result: it stays.
  Tested on 15 December 2026 in the throwaway pull request #333 (never merged): `gh pr comment --attach` on the runner refused the workflow's `GITHUB_TOKEN` ("attaching files requires write access to the repository", with `contents`, `pull-requests` and `issues` set to write), and the attempt with the bot's GitHub App token failed too. Only a personal token could upload, and the report must not depend on one person's token. The fork case was not tested, since the same-repository case already fails. Carry this reason into the maintainer guide (4.1), and test again if GitHub opens the upload to App or workflow tokens.
  The task as written before the test:
  The record report pushes its plots to the orphan branch `bot-assets` because a bot could not attach images to a comment. Since `gh` 2.99.0 (September 2026), `gh pr comment --attach <file>` uploads images. The announcement names OAuth tokens and classic personal access tokens; it does not say whether a GitHub App token or `GITHUB_TOKEN` works. Test it on a throwaway pull request with the bot's App token, including a pull request from a fork (through `record-report-publish.yml`).
  If it works: attach the plots, stop pushing to `bot-assets`, delete the branch. If not: keep the branch and write down why in the maintainer guide.
  Done when: the report comment on a test pull request shows its plots without any push to `bot-assets`, or the reason it cannot is documented.

- [x] **1.4 Give every record a `curation` block.** Done in pull request #335: the six records are drafts, and `curation` is a required field of a record. `SCHEMA_VERSION` was not bumped: settle it with the bump rule in 1.7.
  The six `esteban2001` tungsten records have none. Add `curation: {status: draft}` (no value changes) or confirm that the missing block is intended, then make the build reject records without it.

- [x] **1.5 Fix the README.** Done: its links name the current owner and the current website address, so it is part of the pull request prepared in 1.9.
  It points to a former dashboard (a Cloud Run address) and a former issue form. Present the three components, link the dashboard and the guides, and keep the citation section until 2.6 replaces it.

- [x] **1.6 Create `AGENTS.md`.** Done: `AGENTS.md` is the former `CLAUDE.md`. The short `CLAUDE.md` with what is specific to working with Rémi is kept out of the repository for now, at his request.
  Move the project-wide parts of `CLAUDE.md` (philosophy, layout, commands, data rules, contribution and curation bots, gotchas) into `AGENTS.md`. Keep a short `CLAUDE.md` that refers to it and holds what is specific to working with Rémi. Ask Rémi how to word the rule on downstream scripts now that 0.18 compatibility is dropped.

- [x] **1.7 Put the versioning in place.**
  Decided by Rémi on 15 December 2026, for the IAEA to confirm: tags `data-2027.1` and `v1.2.0`; a package release bundles the latest database release, and each database release is followed by a package release. Done: `setuptools_scm` reads `v*` tags only, with a test; `htm.database_version`; `release-database.yml` next to `python-publish.yml`; the bump rule next to `SCHEMA_VERSION`, which went to 0.2.0 for the required `curation` block of 1.4. The dry run was done in a throwaway clone (JSON stamped 2027.1; wheel 1.0.0 holding database 2027.1). Not automated: the package release that follows a database release is published by hand.
  The task as written:
  - Database versions are `YYYY.N`. `htm build --data-version` already stamps the JSON.
  - `setuptools_scm` must read software tags only: with data tags in the same repository, restrict it (for example a `tag_regex` or a describe command that matches `v*`), or the package version will follow a data tag. Add a test for this.
  - Expose the database version shipped with the package (for example `htm.database_version`).
  - Split the release workflow: a database release compiles and attaches the JSON; a package release bundles one stated database version.
  - Write the rule for bumping `SCHEMA_VERSION` (semantic versioning of the record format).
  Done when: a dry-run database tag and a dry-run software tag give the expected version strings in the JSON and in the wheel.

- [x] **1.8 First release from `main`** under the new scheme. **HUMAN** publishes the GitHub release.
  Done on 15 December 2026: `data-2026.1`, then `v1.0.0`. Checked from a fresh install from PyPI: package 1.0.0, `htm.database_version` 2026.1, 482 properties. Checklist and release notes: [first-release.md](first-release.md).
  Include release notes that list the interface changes since 0.18.

- [ ] **1.9 Transfer the repository to IAEA-NDS.** **HUMAN** (Rémi and an IAEA-NDS owner).
  Done on 15 December 2026:
  - the repository is transferred; GitHub redirects its old address;
  - the website is live at `https://iaea-nds.github.io/h-transport-materials/` (the old website address does not redirect);
  - every hard-coded address names the new owner (pull request #344): `git grep -n RemDelaporteMathurin` returns only the citation, the history in this plan and the Codecov badge;
  - the bot's GitHub App is installed on IAEA-NDS, and a test contribution went from the form to a pull request (issue #345, pull request #346). Found on the way and fixed in #347: the curation tests depended on the content of real records, and the bot reported a failure when GitHub answered 503 for a moment.

  Left before ticking, all **HUMAN**:
  - PyPI trusted publishing: the publisher entry of the PyPI project must name `IAEA-NDS/h-transport-materials` (workflow `python-publish.yml`, environment `pypi`). Adding the IAEA-NDS account to the PyPI project gives it ownership, not the right to publish from the workflow: until the entry is changed, the next package release fails at the upload;
  - Codecov: connect it to the new owner (its badge shows no coverage yet), then switch the badge in the README;
  - delete the Read the Docs project;
  - add the IAEA maintainer and curators to the repository.

  Not needed: a Zenodo hook (Zenodo is not used).

## Phase 2: build (proposed February to March 2027)

### How the dashboard gets its data (reasoning of 15 December 2026, applies to 2.1 and 2.2)

Today the whole database is inlined in `index.html` (about 800 KB). The data should leave the HTML, but the pages should not fetch it from the GitHub release at run time.

Why separate the data from the HTML:

- several pages are coming (explorer, statistics, how to cite) and each would otherwise carry its own copy;
- the pmiDB merge adds a few hundred records;
- with one JSON file, the browser caches the data once for all pages, and the dashboard can offer a choice of database version.

Why not fetch from the release:

- release downloads on GitHub are, as far as known, not served with the headers that let a page at another address read them from the browser, so the fetch would be blocked. Not tested: check it before relying on it either way;
- even if it worked, every page load would depend on GitHub's download service.

What to build instead: the site build copies the JSON next to the pages, and the pages fetch it from their own address.

- `htm-data.json`: the version the dashboard shows by default;
- one file per released version, for example `data/2026.1/htm-data.json`. As built in 2.1, the Pages workflow downloads the JSON attached to each `data-*` release and the site serves it unchanged, so the file on the site is the released file itself.

The site matches a release because the build takes the released file, not because the browser asks the release for it. These files are also the fixed download addresses of 2.1, and a version switcher then costs little.

Still open:

- decided by Rémi on 15 December 2026: the dashboard shows the latest released database. The state of `main` is served at `data/dev/htm-data.json`; a record merged into `main` appears on the dashboard at the next database release;
- data points: 134 records carry digitised points, and that part will grow. If the file gets heavy, keep the points in the per-record JSON files and load them when a record is plotted.

Cost: a saved copy of `index.html` no longer works offline on its own. Which is fine.

- [x] **2.1 Data access.** Done: `pages/build.py` writes `records/<id>/record.json`, `data/<version>/htm-data.json`, `data/latest/`, `data/dev/` and `data/versions.json`; the addresses are documented in `docs/user/data_access.rst`; schemas of the compiled files are published (`database`, `record-file`). Check the addresses once Pages has deployed. Found on the way: the compiled JSON held NaN in the data points of 22 records, which is not valid JSON. The build now leaves those padding rows out, but the file of release 2026.1 keeps them: a release 2026.2 would correct it.
  - One JSON file per record next to its page, at a permanent address built from the record identifier.
  - The whole database at one fixed address for the latest version, and one address per released version.
  - Document the addresses in the user guide.
  Done when: every address in the guide answers with JSON that validates against the published schema.

- [ ] **2.2 Dashboard on a proper site architecture.** Framework: Svelte (decided on 15 December 2026). Port the current explorer like for like first, checked page by page, then add the new features.
  Choices made by Rémi on 16 December 2026:
  - the new dashboard was a preview under `next/` of the website, then replaced the explorer without an automated comparison (decided by Rémi on 16 December 2026); the features below come after;
  - new layout and style from the start: filters on top, plot over the full width, table below, record in a side panel. No IAEA logo or name for now, so that requirement waits;
  - TypeScript;
  - with the explorer (step 2): a choice of what colour means (material, author, isotope and others) and a filter on the publication year;
  - a help page (FAQ) that links to the documentation;
  - features after the swap: search in the whole database (notes included), statistics (with the share of each journal), how to cite, export of the selection and of the figure, HTM and FESTIM 2 snippets, spread of the selection, comparison of records, coverage map, overlay of one's own data.

  Progress: the data files, the project, its checks and a first version of the layout are in `dashboard/` (step 1). The filters (status, publication year), the switch to `main` and the address of a view are done (step 2a). So are the choice of what colour means, the mean, the full record panel and the contribution buttons (step 2b). The record pages are done (step 3). So is the help page (step 4; its text is `dashboard/src/lib/help.md`). The new dashboard replaces the explorer at the main address (step 5): `pages/build.py` writes only data, `pages/template.html` is deleted, and the address parameters are in `docs/user/dashboard.rst`. The search is in the header of every page (step 6; its rules are in `dashboard/src/lib/search.ts`). The statistics page is done (step 7a, 17 December 2026): it counts in the browser, from the database the explorer loads, and its filters and the split of the charts by material, isotope or property are in the address. It has no card per status, following the decision of 16 December 2026. Its charts are SVG drawn with the scales of D3 (`d3-scale`), not Plotly: when a filter changes, the bars and the scale glide to their new state instead of being redrawn (decided by Rémi on 17 December 2026). The plot of the explorer and of the record pages followed (decided by Rémi the same day): it is drawn with D3 too, records keyed by id, so that when the selection changes the records that stay glide with the axes and the others fade in or out; a change of property, law or axis redraws at once. Zoom (drag a box, double-click to go back) and the download of the figure as a PNG image replace those of Plotly, which the site no longer uses. Next: how to cite (step 7b).

  Requirements, whatever the framework:
  - builds to static files; the Python build writes the data files and the site only reads them, from its own address (see "How the dashboard gets its data" above);
  - pages: explorer, one page per record (keep the schema.org metadata), statistics, how to cite;
  - filters written in the address (for example `?property=diffusivity&material=tungsten`), so a link reproduces a view;
  - material selection through one dropdown per material family, from the `families` field of `data/materials/*.yaml`, in place of the scroll list;
  - no status on the records and no filter on it (decided by Rémi on 16 December 2026, in place of the earlier requirement). Nearly every record is a draft, so the status says little: the help page says once that most records have not been checked again, and each record keeps its open questions. How a recommended record shows is decided with 2.3;
  - keep what the former explorer did since 2.1: it shows the latest release, tags the records that are changed, added or removed on `main`, and switches to `main` on demand (`?db=main` in the address, data loaded from `data/dev/htm-data.json`);
  - statistics cards: records, materials, sources, records per property, and the size of the database per version (redone from scratch). No count per status (decided on 17 December 2026, following that of 16 December);
  - download buttons: whole database, current record;
  - the contribution buttons that open prefilled forms keep working;
  - the database version and the dashboard version are displayed;
  - IAEA logo and name (**HUMAN**: the IAEA supplies the logo file and its rules of use).
  Done when: the pages above are online, and CI builds and deploys them.

- [ ] **2.3 Status recommended by the IAEA.** **DECISION** on criteria and on who may set it.
  Touch points: `Curation.status` in `records/models.py` (a `Literal` of two values today), a record of who recommended and when, a `/recommend` command in `records/curate.py` and `curate.yml` limited to the people the IAEA names, `htm curate check` (proposed: only verified records can be recommended, and a value change withdraws the status), `tests/test_curate.py`, the record report, the dashboard, the JSON Schema and `SCHEMA_VERSION`.

- [x] **2.3b Problems are open flags.** Decided by Rémi on 16 December 2026. A problem raised on a record is an open flag, and the flags are the only place for it: no status, no separate kind of flag, no tag on the website. The change form adds a flag and makes a verified record a draft again. Record format 0.3.0. `htm:LiPb-D-H-fauvet1988` is a draft with its question kept.

- [x] **2.3d Deprecated records.** Decided by Rémi on 23 December 2026 (issue #396). A record that is wrong or superseded is deprecated with a reason and, optionally, the record that replaces it, and stays in the database. The explorer hides it unless asked, `htm.database` leaves it out, and the change form proposes it. Record format 0.5.0. The two records of Petucci 2013 are deprecated in pull request #395.

- [ ] **2.3c Error bars.** Decided by Rémi on 17 December 2026. Four kinds, kept apart: error bars on points, uncertainties printed for the parameters, the 95% band of HTM's fits, the spread between records. Printed uncertainties on the parameters are shown as text and not turned into a band; what an uncertainty means is always given, `not_stated` included; error bars do not weight the fits, so no published value changes. Record format 0.4.0.
  - [x] Format, build and Python interface (`band`, `spread`, `data_y_low`, `data_y_high`, `plot(show_uncertainty=True)`).
  - [x] Dashboard: error bars, band of the record in focus, spread of the selection.
  - [x] Contribution form and record report.
  - [x] Data: the uncertainties printed in Grant 1987 (five records).
  - [ ] Data: the error bars of `htm:SS321-P-D-yang2026`, once its pull request is merged.

- [x] **2.4 Pipeline to add a material.** Decided by Rémi on 29 December 2026: no separate form. The new-record form (and the wizard) describes a material that is not in the list, and the bot adds it in the same pull request as the record. The rules for families are in `AGENTS.md`. A density is still added by hand, with its source, and so is a material without any record. The text below is the original task.
  Today a contributor describes a missing material in the notes of the record form and a maintainer writes `data/materials/<id>.yaml` by hand. Build: a `new-material` issue form generated from `records/contribute.py` (name, families, composition, density where known); the bot writes the registry file and opens a pull request; validation (identifier, families from an agreed list, composition); the record forms are regenerated (a test already fails when they drift). Write the rules for families, since the dashboard groups by them.
  Done when: a material goes from the form to the dashboard dropdown without a hand-written file.

- [ ] **2.5 Python interface.** Low priority (Rémi, 15 December 2026), except its last point: the user guide must be updated, and should not wait for the rest. The filter on record status matters most in the dashboard (it is a requirement of 2.2).
  - A filter on record status (name of the argument to agree with Rémi).
  - Installing straight from the repository works: today the compiled JSON is only generated at release.
  - Deprecate the legacy database (asked by Rémi on 15 December 2026). Today nothing announces that it will go. In the next package release: `htm.legacy_database()` and `HTM_LEGACY_DATABASE=1` emit a `DeprecationWarning` that names the release in which they are removed; the release notes, the README and the user guide say the same; the library's own use of it (the migration tool and the equivalence test) does not trigger the warning.
  - **DECISION**: in which release the legacy `property_database` and `htm.legacy_database()` are removed; the equivalence test and `data/migration/legacy.yaml` go with them, and the removal is listed as an interface change in the release notes.
  - Update the user guide and its examples for the record-based database. Done on 15 December 2026: new pages on the record database (`docs/user/records.rst`) and on the explorer (`docs/user/dashboard.rst`), getting started and the contributing guide rewritten (forms first, code second), `htm.get` and `htm.load` in the API reference. The pages on properties, groups and plotting were still correct and are kept. Left for 4.1: the curator and maintainer guides.

- [ ] **2.6 Citation and credits.**
  Add `CITATION.cff`. Generate, for each database version, the list of contributors and curators from `curation.contributed_by` and `curation.verifications`. Generate release notes listing new and changed records between two database versions (`htm report --base --head` already compares two builds). Provide the "How to cite" text to the dashboard. **HUMAN**: the DOI itself is requested from the IAEA. Contact at the NDS (given by Rémi on 15 December 2026): Alejandra I., administrator of the IAEA-NDS organisation on GitHub, who is in touch with the person responsible for DOIs at the NDS.

## Phase 3: integrate (proposed April to May 2027)

- [ ] **3.1 Merge the pmiDB records.** **DECISION** on aliases and on what happens to pmiDB.
  pmiDB (`https://db-amdis.org/pwidb/pmi/`) lists 365 datasets: diffusivity, solubility, recombination and permeation, for H, D and T. In November 2026 each dataset had a JSON address under `/pwidb/pmi/api/`; confirm before relying on it.
  Steps: keep a dated snapshot of the pmiDB export outside `data/records`; write the mapping (process to property, species to isotope, fitted parameters to `reported`, comment to note, references to sources); express "scaled for isotope mass" as a transformation linked to the measured record; report duplicates (same source, property, isotope, material) and every disagreement for a human to check against the paper; align material names, adding materials through 2.4; trace compilations back to the original papers where possible.
  Rules: everything is imported as draft; no existing record is overwritten without Rémi's go-ahead.

- [ ] **3.2 Write the reference procedure**: new or changed record, automatic checks, curation, recommendation, release, citation, dissemination. It becomes part of the guides in 4.1.

- [ ] **3.3 First database release with a DOI.** **HUMAN** for the DOI. Prepare the checklist and do a dry run.

## Phase 4: hand over (proposed June 2027)

- [ ] **4.1 Documentation pages.** Published on the same website as the dashboard (see "Decisions already taken").
  User guide (database, dashboard, Python interface); contributing guide (the forms, what a record contains, how review works; the current `docs/dev/contributing.rst` describes the former git workflow); curator guide (check, verify, recommend); maintainer guide (release, DOI, website build, bot and secrets); final `AGENTS.md`; README.

- [ ] **4.2 Training material** for the IAEA maintainer and curators: a worked contribution, a verification, a release.

- [ ] **4.3 Handover checklist**: a named IAEA maintainer; curators with write access; the IAEA holds the GitHub organisation, the PyPI project, the bot and the website address; the IAEA runs one release without help.

## Phase 5: stretch goal, only if time allows

- [ ] **5.1 Literature watch.** Started early, on 15 December 2026, at Rémi's request. **DECISION** left: the IAEA confirms the journals and the words.
  Choices made by Rémi: keywords only (no language model); a short list of journals read in full, plus searches across all journals; one digest issue per run, monthly; flag only, never a proposed value; measure on the past before switching on.
  What the measurement showed (2025 papers and the papers HTM cites):
  - abstracts are not available: Crossref has none for Journal of Nuclear Materials, Fusion Engineering and Design, Nuclear Materials and Energy and Fusion Science and Technology; OpenAlex has one for 20% of recent Journal of Nuclear Materials papers, and now meters requests without a key. Google Scholar has no API and forbids automated queries;
  - titles are enough: a hydrogen species and a transport property in the title catches 116 of the 146 article titles in `data/sources` (79%). Most misses are titles such as "Hydrogen in beryllium";
  - the volume is small: about 46 candidates a year in the five watched journals, plus about 100 a year from the searches across other journals, which hold more papers outside the scope;
  - abstracts would add noise: in Nuclear Fusion, matches go from 9 to 43 with abstracts, mostly plasma transport;
  - Int. J. Hydrogen Energy is not read in full (143 title matches a year, mostly pipelines, embrittlement and membranes); the searches still reach it, with the stricter rule.

  Built: `records/watch.py` (`htm watch run`, `htm watch check`), the configuration `.github/literature-watch.yaml` (journals, searches, words, a list of DOIs to ignore), the workflow `literature-watch.yml` (2nd of each month, or by hand, with a dry run), tests. A run on November 2026 listed 14 papers, 7 from the watched journals.
  Left: run the workflow once as a dry run on GitHub, then for real; after a few months, compare what curators ticked as useful with what was listed, and adjust the words; decide who reads the digests.

## Definition of done for any task

- The checks listed under "Ground rules" pass.
- The documentation touched by the change is updated in the same pull request.
- No published value changed, or every change is listed and approved.
- The task's box is ticked in this file, and any new open question is added to "Open decisions".

## Starting a session

> Read `docs/roadmap/implementation-plan.md` and `AGENTS.md`. Do the first unticked task that is not blocked by an open decision, up to an open pull request. Do not merge, and do not delete any branch.