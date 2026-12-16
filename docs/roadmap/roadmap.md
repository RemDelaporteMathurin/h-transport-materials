# HTM at the IAEA: roadmap

Dec 14, 2026 · @Remi

## Summary

In 2027 the HTM repository moves to the IAEA-NDS organisation on GitHub, and the IAEA takes over its maintenance. Kalle Heinola is the IAEA point of contact.

The project has three components: the database, the interactive dashboard and the Python interface. The plan delivers them, the migrated repository and the documentation pages through nine work packages in four phases. Phase dates are proposals to adjust.

Not in this plan: trapping data, and a campaign to verify the existing draft records. A literature watch that flags new papers is a stretch goal, if time allows.

## Outcomes of the kick-off, 14 December 2026

Agreed:

- GitHub hosts the repository and the contribution workflow. GitHub Pages hosts the website.
- Ownership of the repository is transferred to the IAEA-NDS organisation.
- Zenodo is not used. DOIs would come from the IAEA's own service.

To deliver:

- Download of the whole database as a single JSON file, and of any single record as JSON.
- Queries from a URL: fixed download addresses, plus links that open the website already filtered. No server-side API is planned.
- A fourth record status, recommended by the IAEA, on top of draft, verified and disputed.
- The IAEA logo and statistics cards on the website.
- A documented workflow: new or changed record, curation, version release, citation and dissemination.
- A name for the database.
- The merge with pmiDB.

## Where HTM stands today

The overhauled HTM works as a prototype but is not on `main` yet: it lives on the branch `feat/records-database`. State of the [repository](https://github.com/IAEA-NDS/h-transport-materials) on 14 December 2026:

| Item | State |
| --- | --- |
| Released library | Version 0.18.4 on `main`, with the legacy Python database |
| Overhaul | Branch `feat/records-database`, 41 commits ahead of `main` |
| Records | 482: 208 diffusivity, 137 solubility, 94 permeability, 25 recombination, 18 dissociation |
| Materials and sources | 50 materials, 168 sources; 134 records carry digitised data points |
| Record statuses | 475 draft, 1 disputed, 6 with no curation entry, none verified |
| Website | Static explorer on GitHub Pages, built from the overhaul branch, with one page per record |
| Downloads | The whole database as `htm-data.json`, with JSON Schemas; no per-record JSON file |
| Contribution | Web forms prefilled from the website; a bot turns each form into a pull request and posts a report with plots and checks |
| Curation | `/verify` and `/dispute` comments on a pull request, by someone with write access who did not contribute the record |
| Release | Publishing a GitHub release uploads the package to PyPI and attaches the compiled database |
| Citation | Today, one Zenodo DOI for the software: 10.5281/zenodo.7888448. To be replaced by DOIs from the IAEA DOI service (WP5) |
| Licence | MIT for the package; record pages declare CC BY 4.0 for the data |

## The three components

![Three components share one compiled database, in one repository: the database feeds the interactive dashboard and the Python interface through the same compiled JSON file](components.png)

The database is the source. The dashboard and the Python interface both read the JSON file compiled from the records, so the three always show the same values.

## Deliverables

The project delivers six things: the migrated repository, the three components, the documentation pages, and the training that makes the handover real.

| # | Deliverable | Contains | Done when | Work packages |
| --- | --- | --- | --- | --- |
| D1 | GitHub repository under IAEA-NDS | Code, records, history, issues, pull requests and automated workflows, with the overhaul merged into `main` | IAEA-NDS owns the repository; bots, website build and releases run from it | WP1 |
| D2 | The database | Records in the new format; four statuses; pmiDB records merged; versions with a DOI; JSON for the whole database and per record | A released version has a DOI and downloads whole or record by record | WP2 to WP6 |
| D3 | The interactive dashboard | Website at an IAEA address with the IAEA logo, statistics cards, shareable filter links, download buttons and one dropdown per material family, rebuilt as a multi-page site | Live at the IAEA address and rebuilt automatically after each merge | WP2, WP7 |
| D4 | The Python interface | Package that reads the same database, released from the IAEA repository | A release is on PyPI from IAEA-NDS | WP9 |
| D5 | Documentation pages | User guide, contributing guide, curator guide, maintainer guide, `AGENTS.md`, README with citation | Pages published and linked from the dashboard and the README | WP8 |
| D6 | Training and handover | Sessions for the IAEA maintainer and curators; one release prepared together | The IAEA runs a release without outside help | WP8 |

## User stories

The 46 stories below say what each kind of user must be able to do, component by component. State is measured on the overhaul branch: in place, partly, or to build.

Five kinds of user appear:

- Data user: a modeller or engineer who needs a value and wants to trust it
- Contributor: an author or reader of a paper who adds or corrects a record
- Curator: someone with write access who checks records against their source
- IAEA maintainer: the person who runs the repository and the releases
- Developer: someone who builds tools on the data, sometimes with an AI coding agent

### The database

| ID | Story | State |
| --- | --- | --- |
| DB-1 | As a data user, I want each record to give the values as printed in the source, with its DOI, so that I can check them against the paper. | In place |
| DB-2 | As a data user, I want every conversion applied to a value listed with the record, so that I know what the database changed. | In place |
| DB-3 | As a data user, I want to download the whole database as one JSON file from a fixed address, so that I can use it in my own tools. | In place |
| DB-4 | As a data user, I want to download a single record as JSON, so that I can share or archive exactly what I used. | In place |
| DB-5 | As a developer, I want a published schema of the JSON, so that my code can validate and read it. | In place |
| DB-6 | As a contributor, I want to propose a new record or a correction through a web form, so that I need no software and no knowledge of git. | In place |
| DB-7 | As a contributor, I want an automatic report that plots my record against existing data, so that mistakes show before review. | In place |
| DB-8 | As a curator, I want to verify or dispute a record with one comment, so that who checked what, and when, is stored with the record. | In place |
| DB-9 | As the IAEA, I want to mark records as recommended, so that users know which values the IAEA endorses. | To build |
| DB-10 | As a data user, I want to cite an exact version of the database with a DOI, so that my work is reproducible. | To build |
| DB-11 | As a contributor or curator, I want my name in the credits of each release, so that my work is recognised. | Partly |
| DB-12 | As a pmiDB user, I want the pmiDB records in the database, so that I find all hydrogen transport data in one place. | To build |
| DB-13 | As the IAEA maintainer, I want one action to publish a version, so that the package, the JSON file and the website stay in step. | In place |
| DB-14 | As a data user, I want release notes that list new and changed records, so that I know what differs between two versions. | To build |
| DB-15 | As a contributor, I want to propose a new material through a form, so that records for it can follow without a maintainer editing files by hand. | Partly |
| DB-16 | As a curator, I want new papers from selected journals flagged automatically when their abstract matches keywords such as permeation or diffusivity, so that I can check whether they hold a new record. Stretch goal. | To build |

### The interactive dashboard

| ID | Story | State |
| --- | --- | --- |
| DASH-1 | As a data user, I want to plot and compare a property across materials and isotopes in my browser, so that I need nothing installed. | In place |
| DASH-2 | As a data user, I want to see the experimental points behind a fitted law, so that I can judge the fit. | In place |
| DASH-3 | As a data user, I want a page per record at a permanent address, with its source and status, so that I can refer to it. | In place |
| DASH-4 | As a data user, I want to send a link that opens the dashboard with my filters applied, so that a colleague sees the same view. | To build |
| DASH-5 | As a data user, I want download buttons for the whole database and for the record I am viewing, so that I do not have to look for the files. | Partly |
| DASH-6 | As a data user, I want to see the status of each record and filter on it, so that I can keep only verified or recommended values. The explorer filters on the three existing statuses (`?status=verified` in the address); recommended follows with the status itself. | Partly |
| DASH-7 | As a visitor, I want statistics cards (records, materials, sources, records per status), so that I see the size and maturity of the database at a glance. | To build |
| DASH-8 | As the IAEA, I want the dashboard to carry the IAEA logo and name at an IAEA address, so that users recognise it as an IAEA service. | To build |
| DASH-9 | As a contributor, I want buttons that open the contribution form prefilled from what I am viewing, so that proposing a record or a correction takes minutes. | In place |
| DASH-10 | As the IAEA maintainer, I want the dashboard to rebuild itself after each merge, so that there is no server to run. | In place |
| DASH-11 | As a data user, I want a "How to cite" text on the dashboard and on each record page, so that I cite the database and the original paper correctly. | To build |
| DASH-12 | As a data user, I want one dropdown per material family instead of one long scroll list, so that I find a material quickly. | To build |
| DASH-13 | As a data user, I want the dashboard to show the latest released database and to say which version it is, and to tell me when a record has changed since, so that I cite a released value knowingly. | In place |
| DASH-14 | As a contributor or curator, I want to switch the dashboard to the state of `main`, so that I can see a merged record or correction before the next release. | In place |

### The Python interface

| ID | Story | State |
| --- | --- | --- |
| PY-1 | As a modeller, I want to install the package with pip and filter properties by material, isotope or author in a script, so that my simulations take their inputs from the database. | In place |
| PY-2 | As a modeller, I want values that carry their units and can be converted and plotted, so that I avoid unit mistakes. | In place |
| PY-4 | As a modeller, I want to fetch one record by its permanent identifier and read its full content, status included, so that my script states exactly which record it used. | In place |
| PY-5 | As a modeller, I want to filter on record status, so that a script can use only verified or recommended values. | To build |
| PY-6 | As a modeller, I want each package release to state which database version it ships, so that a simulation can be rerun with the same data. | Partly |
| PY-7 | As a modeller, I want the database shipped inside the package, so that it works offline and with few dependencies. | In place |
| PY-8 | As the IAEA maintainer, I want releases published on PyPI from the IAEA repository, so that users get the package from its owner. | To build |
| PY-9 | As a curator or maintainer, I want a command-line tool to build the database, add a source from its DOI and verify records, so that the routine work needs no custom script. | In place |

### Repository and documentation

| ID | Story | State |
| --- | --- | --- |
| DOC-1 | As the IAEA, I want the repository under IAEA-NDS with its history, issues and pull requests intact, so that the IAEA owns the project and nothing is lost. | In place |
| DOC-2 | As a new user, I want a user guide that covers the database, the dashboard and the Python interface, so that I can start without asking anyone. The guide now has pages on the record database, the explorer, the download addresses and the Python package. | In place |
| DOC-3 | As a contributor, I want a contributing guide that explains the web form, what a record contains and how review works, so that my first contribution is accepted. The guide now starts from the web forms and explains what a record contains and how it is checked. | In place |
| DOC-4 | As a curator, I want a curator guide on how to check a record, then verify, dispute or recommend it, so that curators decide the same way. | To build |
| DOC-5 | As the IAEA maintainer, I want a maintainer guide covering releases, DOIs, the website build, the bot and its secrets, so that the project does not depend on one person. | To build |
| DOC-6 | As a developer working with an AI coding agent, I want an `AGENTS.md` that gives the layout, the commands and the rules of the project, so that the agent's changes follow them. A first version exists as `CLAUDE.md` on the overhaul branch. | Partly |
| DOC-7 | As a visitor, I want a README that presents the three components, links to the dashboard and says how to cite, so that I find my way in one page. The current README points to a former dashboard and a former form. | Partly |
| DOC-8 | As IAEA staff taking over, I want training sessions and one release done together, so that I can run the next one alone. | To build |

## WP1. Repository: merge, then transfer

One branch needs merging before the transfer: `feat/records-database`. It holds the whole overhaul, and the contribution and curation bots only run from the default branch.

| Branch | Commits not in `main` | Last commit | Action |
| --- | --- | --- | --- |
| `feat/records-database` | 41 | Nov 2026 | Merge into `main` |
| `feat/verify-records`, `fix/record-report-forks`, `feat/overhaul-records-prototype` | 35, 33, 16 | Oct to Nov 2026 | Delete after the merge: every commit is already in `feat/records-database` |
| `bot-assets` | 9 | Nov 2026 | Test whether it can go: see below |
| `joss` | 15 | Sep 2024 | Delete (decided 15 December 2026) |
| `releases_metrics` | 7 | Dec 2024 | Delete; release metrics are redone from scratch |
| `better_latex` | 3 | Nov 2023 | Delete |
| `ci/record-report-publish`, `xu_f82h`, `original-units-for-frauenfelder` | 0 | 2024 to 2026 | Delete: already merged |

The `bot-assets` branch holds the plots that the bot shows in its report on a pull request. It exists because a bot could not attach an image to a comment the way a person does in the browser. Since September 2026 the GitHub command-line tool can upload images to comments with `gh pr comment --attach` ([GitHub changelog](https://github.blog/changelog/2026-09-01-github-cli-media-in-issues-pull-requests-and-comments)). If that works with the bot's own token, the plots go straight into the comment and the branch is deleted.

Steps:

- [x] Merge `feat/records-database` into `main`; point the website deployment and the contribution bot at `main`
- [x] Delete the old branches joss, releases\_metrics and better\_latex; test whether bot-assets can go (tested on 15 December 2026: it stays, the bot's tokens may not upload images)
- [ ] Publish a release from `main`
- [x] Transfer the repository to IAEA-NDS (done on 15 December 2026): IAEA-NDS has forked it first; Rémi then transfers ownership, once the fork is removed
- [ ] Give write access to the IAEA maintainer and curators

The transfer keeps issues, pull requests, stars and watchers, and old web and git links redirect to the new location. The GitHub Pages address does not redirect. IAEA-NDS already holds a fork of the repository; on 14 December 2026 its main branch is identical to the original and it has no other branch. GitHub refuses a transfer to an account that holds a fork of the same repository, so the fork is deleted, or detached from the original, just before the transfer. Until then, work continues in the original repository. The person who transfers needs admin rights on the repository and the right to create repositories in IAEA-NDS ([GitHub documentation](https://docs.github.com/en/repositories/creating-and-managing-repositories/transferring-a-repository)).

To re-point by hand after the transfer:

- [x] Website address: `https://iaea-nds.github.io/h-transport-materials/`
- [ ] PyPI publishing, which names the repository owner, and ownership of the PyPI project
- [ ] The contribution bot (a GitHub App): install it on IAEA-NDS and decide who owns it
- [x] The repository address written in the website builder and in the README badges (the Codecov badge waits for Codecov to be reconnected)
- [ ] Read the Docs, Codecov and Zenodo connections: Read the Docs is abandoned (decided on 15 December 2026; the project there is still to delete), Zenodo is not used, Codecov is still to reconnect

## WP2. Data access and website

Users get the whole database or a single record as JSON from fixed addresses, and can share a link to a filtered view. Everything stays a static website: there is no server to run or secure.

| Feature | Today | To do |
| --- | --- | --- |
| Whole database as one JSON | `htm-data.json` on the website and attached to each release | One fixed address for the latest version, one per released version |
| One record as JSON | A page per record at a permanent address; no JSON file | One JSON file per record next to its page, with a download button |
| Shareable filter links | Filters are remembered by the browser, not by the address; a link can open one record | Filters written in the address, for example `?property=diffusivity&material=tungsten` |
| Statistics cards | Counts on the filter buttons only | Cards for records, materials, sources and records per status, plus the size of the database per version, redone from scratch |
| IAEA identity | None | IAEA logo and the new name; the IAEA supplies the logo and its rules of use |
| Website address | GitHub Pages address of the current owner | An IAEA address |
| Material selection | One scroll list of all 50 materials, with a search box | One dropdown per material family; each material in the registry already lists its families |
| Site architecture | One HTML file with the data inlined, generated by a Python script | A multi-page site built with a component framework: see below |

Record identifiers such as `htm:W-D-H-frauenfelder1969` are permanent, so the per-record addresses stay valid across versions.

### Dashboard architecture

The dashboard moves from one HTML file to a proper site architecture that still builds to static files for GitHub Pages. Several pages are coming (explorer, record pages, statistics, how to cite), and one file will not hold them.

| Option | What it is | For | Against |
| --- | --- | --- | --- |
| Svelte with SvelteKit | Component framework that compiles to plain static pages | Little boilerplate; small output; readable by people who are not front-end developers | Smaller community than React |
| React with Vite | The most widespread component framework | Largest pool of developers and libraries | More code and more concepts for a site of this size |
| Astro | Static site generator; the interactive parts are Svelte or React components | Content pages stay simple; the documentation could live in the same site | One more tool to learn |

Decided by Rémi on 15 December 2026: Svelte. The IAEA leaves the choice to the project; its team has worked with Angular in the past. Who maintains the dashboard after the handover is still to settle.

- [x] Ask the IAEA which front-end tools its web team already uses: Angular in the past, no requirement for this project
- [x] Choose the framework at the start of phase 2: Svelte
- [ ] Keep the Python build as the only source of the data shown, so the dashboard and the package never differ
- [ ] Re-estimate the effort of WP2 once the framework is chosen: the rewrite is not counted in it

## WP3. Record lifecycle

A record has one of four statuses. Three exist today; recommended by the IAEA is new.

| Status | Meaning | Set by | In HTM today |
| --- | --- | --- | --- |
| draft | Entered, not yet checked against the source | The bot, when a record is contributed | Yes |
| verified | Checked against the source by someone other than the contributor | A curator with write access, with `/verify` and a note on what was checked | Yes |
| disputed | A problem has been raised and is not resolved | A curator, with `/dispute` and a reason | Yes |
| recommended by the IAEA | Endorsed by the IAEA as a value to use | The IAEA | No |

A verified record whose values change goes back to draft until it is verified again.

To define for the new status:

- [ ] Criteria: what makes a record recommended, and whether several records can be recommended for the same material, property and isotope
- [ ] Who decides: IAEA staff alone, or with an expert group
- [ ] Whether only verified records can be recommended (proposed: yes)
- [ ] What happens to the status when the record changes (proposed: it is withdrawn, as for verified)
- [ ] How it shows on the website, in the JSON files and in the statistics cards

Proposed by Rémi on 15 December 2026: drop the disputed status. A problem raised on a record would be expressed in one way only, as an open question on the record, and the statuses would be draft, verified and recommended.

- [ ] Decide whether to drop the disputed status
- [ ] How a record with a known problem stays visible without it: today 454 of the 482 records carry the same general question from the migration ("check the values, method and location"), so an open question alone does not single a record out. Proposed: mark the questions raised by a person about a specific problem as concerns, and have the website tag the records that have one
- [ ] What replaces `/dispute` (proposed: a command that adds a concern and leaves the status unchanged)
- [ ] The one disputed record, `htm:LiPb-D-H-fauvet1988`, becomes a draft with its question kept; its values do not change
- [ ] Removing a status changes the record format: the format version goes up and the release notes say so

## WP4. Workflow: from a new record to a citable release

![A record goes from a web form to a citable release in six steps: contribute, check, curate, recommend, release, cite and share, with the record status after each](record-workflow.png)

Steps 1, 2, 3 and 5 already work on the overhaul branch. Steps 4 and 6 are new: the IAEA recommendation, and a DOI for each version.

To settle:

- [ ] Release rhythm: who triggers a new database version, and how often
- [ ] Content of a release: package, JSON database, DOI, and notes listing new and changed records
- [ ] Whether contributors need anything beyond a GitHub account
- [ ] Dissemination: where releases are announced; an abstract for OSSFE 2027 is planned
- [ ] Write the workflow down as the reference procedure (see WP8)

### Versioning

Agreed: the database is versioned by date, and the software by semantic versioning.

| What | Scheme | Example | Changes when |
| --- | --- | --- | --- |
| Database | Year and sequence number | 2027.1, 2027.2, 2028.1 | Records are added, corrected or change status |
| Python interface | Semantic versioning | 1.2.0 | The code changes; the first number marks a breaking change |
| Dashboard | Semantic versioning | 1.0.0 | The website code changes |
| Record format | Semantic versioning; already stamped in the JSON, today 0.1.0 | 1.0.0 | The structure of the JSON changes |

Consequences to settle:

- [ ] Which database version each package release ships. The package carries the compiled database, so each package release bundles one database version; another version can already be loaded from its JSON file
- [ ] Tag names in the one repository, for example `data-2027.1` and `v1.2.0`
- [x] Whether the dashboard shows the latest released version or the current state of `main`, and where it displays the version: the latest released version (decided on 15 December 2026), displayed in the page header and footer
- [ ] The DOI attaches to the database version (WP5)
- [ ] The package takes its version from git tags: with database tags in the same repository, it must be set to read software tags only

### Adding a material

A new material needs its own pipeline. Today a contributor describes a missing material in the notes of the record form, and a maintainer adds it by hand to the material registry.

- [ ] A web form for a new material: name, families, composition, and density where known
- [ ] The bot turns the form into a registry file and a pull request, checked like a record
- [ ] A curator reviews it; the record forms and the dashboard then list the material automatically
- [ ] Rules for families, since the dashboard groups materials by family

## WP5. DOI and citation

Each released version should carry a DOI issued by the IAEA, so that users cite an exact version and contributors get credit. The IAEA service has issued DOIs for other datasets; whether it will for this database, version by version, is the open point.

Known today:

- The software has one Zenodo DOI. The IAEA does not use Zenodo.
- The IAEA Nuclear Data Section runs a records repository that issues DOIs with the prefix 10.61092/iaea ([example record](https://nds.iaea.org/records/wa7x0-zh173)). Most records there are reports, but datasets have received such DOIs too: the yearly versions of the EXFOR Master File (9 DOIs by November 2024, according to a Nuclear Data Section presentation) and the International Database of Reference Gamma Spectra, version IDB-v2024-01 (10.61092/iaea.gaef-dhff). These are precedents, not a stated policy.
- Each HTM record already stores who contributed it and who verified it.
- That repository is built on InvenioRDM, the software behind Zenodo. A GitHub release can be sent to such a repository automatically in two ways: its built-in GitHub integration, if the IAEA switches it on, or a GitHub Action that deposits with an access token. Neither is confirmed for the IAEA repository.

Options, which can be combined:

| Option | What is cited | Depends on |
| --- | --- | --- |
| A. Dataset DOI | Each released version of the database | The IAEA service accepting datasets and versions |
| B. Report DOI | A short IAEA report that describes each major version | Nothing new: the IAEA repository already issues DOIs for reports |
| C. Reference paper | A journal article that describes the database | A journal submission |

Steps:

- [ ] The IAEA confirms whether a dataset, and each of its versions, can get a DOI
- [ ] Choose the option or options
- [ ] Build the author list of each release from the contributor and curator fields of the records
- [ ] Add a "How to cite" block to the website and a citation file to the repository
- [ ] Define how to cite one record: database version, record identifier, DOI of the original paper
- [ ] Ask the IAEA whether a GitHub release can create the DOI record automatically, and whether someone at the IAEA reviews it before it is published

## WP6. Merge with pmiDB

The hydrogen transport records of [pmiDB](https://db-amdis.org/pwidb/pmi/) are brought into HTM, so that the IAEA keeps one database for these properties. pmiDB lists 365 datasets: diffusivity, solubility, recombination and permeation, for H, D and T.

The two databases store a record differently (pmiDB as read in November 2026):

|  | pmiDB | HTM |
| --- | --- | --- |
| Record content | Fitted Arrhenius parameters, temperature range, references | Values as printed in the source, digitised data points where available, named transformations |
| Tritium values scaled from H or D | A flag on the record | A transformation linked to the measured record |
| Identifiers | DM1, DM2, and so on | `htm:W-D-H-frauenfelder1969` |

Steps:

- [ ] Map the pmiDB fields to the HTM record format
- [ ] Find duplicates (same source, property, isotope and material) and check each disagreement against the original paper
- [ ] Trace records that cite a compilation back to the original paper where possible
- [ ] Align the material names of the two databases
- [ ] Decide whether the pmiDB identifiers are kept as aliases
- [ ] Decide what happens to pmiDB afterwards: retired, redirected, or fed from HTM releases

## WP7. Name

The database needs a name before the website moves to an IAEA address. Proposed criteria: it says hydrogen transport properties, it fits the IAEA family of database names, and it is short enough for a web address.

Candidates to discuss:

| Candidate | Stands for | For | Against |
| --- | --- | --- | --- |
| HTM | h-transport-materials | Continuity: package, record identifiers and existing citations keep working | Does not say database or IAEA |
| HTDB | Hydrogen Transport Database | Short; same pattern as pmiDB and CascadesDB | Generic acronym |
| HITDB | Hydrogen Isotope Transport Database | Names the isotopes; easy to say | Longer |
| HTPDB | Hydrogen Transport Properties Database | Describes the content exactly | Hard to say |

A new name can be a public title only. Proposed: the record identifiers (`htm:`) and the Python package name do not change, because identifiers are permanent and user scripts depend on the package name.

- [ ] Check the candidates for clashes with existing databases and web addresses
- [ ] Choose the name and the matching website address

## WP8. Documentation, training and handover

The handover is complete when the IAEA runs a full cycle, from a contribution to a release, without outside help.

Documentation pages:

- [ ] User guide: the database, the dashboard and the Python interface
- [ ] Contributing guide: the web form, what a record contains, how review works
- [ ] Curator guide: how to check a record, then verify, dispute or recommend it
- [ ] Maintainer guide: release, DOI, website build, the bot and its secrets
- [ ] `AGENTS.md`: layout, commands and rules of the project for AI coding agents, starting from the `CLAUDE.md` of the overhaul branch
- [ ] README: the three components, links to the dashboard and the guides, how to cite
- [x] Decide where the pages are published: Read the Docs as today, or next to the dashboard. Decided by Rémi on 15 December 2026, for the IAEA to confirm: next to the dashboard, on the same website

Training:

- [ ] Sessions for the IAEA maintainer and curators; number and format to agree
- [ ] One release prepared together, then one run by the IAEA alone

Handover criteria:

- [ ] A named IAEA maintainer, and curators with write access
- [ ] The IAEA holds the accounts: GitHub organisation, PyPI project, bot, website address
- [ ] The guides above are published

## WP9. Python interface

The Python package reads the same compiled database as the dashboard. On the overhaul branch, existing calls such as `htm.diffusivities.filter(...)` work through a compatibility layer, and `htm.get("<record id>")` returns one record with its full content. Compatibility with scripts written for version 0.18 is not required: HTM has been experimental so far.

Steps:

- [ ] Deprecate the legacy database (a warning that names the release of its removal), then decide when it is removed from the package
- [ ] Add a filter on record status, recommended by the IAEA included
- [ ] Make the package installable straight from the repository; today the compiled database is only generated at release
- [ ] Publish releases on PyPI from the IAEA repository
- [ ] Update the user guide and its examples for the record-based database

## Stretch goal: literature watch

An automation flags newly published papers that may hold a new record. It was planned as an experiment outside the four phases, if time allowed; a first version was built on 15 December 2026.

1. On the 2nd of each month, a scheduled job reads the titles of the papers registered at Crossref during the previous month: every paper of five journals (Journal of Nuclear Materials, Fusion Engineering and Design, Nuclear Fusion, Nuclear Materials and Energy, Fusion Science and Technology), and the results of a few title searches across all other journals.
2. It keeps the papers whose title names a hydrogen species and a transport property. The rule is stricter outside the five journals.
3. It drops the papers whose DOI is already a source in the database, or was listed in an earlier digest.
4. It opens one issue for the month, a checklist with one line per paper: title, journal, DOI, the matched words, and a link to the new-record form with the DOI filled in.
5. A curator reads each paper and decides: a new record through the usual form, or nothing for HTM. Either way the line is ticked.

It reads titles only and never proposes a value. Abstracts were the first idea, but most publishers do not give them to open indexes, and where they exist they brought more irrelevant papers than relevant ones. On titles, the rule catches 79% of the papers HTM already cites, and lists about a dozen papers a month.

To settle:

- [x] Where the abstracts come from: they are not used (see above)
- [x] How often the job runs: monthly
- [ ] The list of journals and the list of words: a first list is in `.github/literature-watch.yaml`, for the IAEA to confirm
- [ ] Who looks at the digests
- [ ] After a few months: compare what the curators kept with what was listed, and adjust the words

## Phases

![Four phases from January to June 2027 lead to the handover to the IAEA: consolidate, build, integrate, hand over, each closing with a gate](phases.png)

The work is expected to run until June 2027, so the four phases fit in six months. The split below is a proposal: the dates are not fixed yet. A second meeting in Vienna, for planning and review, is foreseen; its date is open.

| Phase | Proposed period | Gate |
| --- | --- | --- |
| 1. Consolidate | January 2027 | Repository under IAEA-NDS, website built from `main` |
| 2. Build | February to March 2027 | Downloads, filter links and cards on the website |
| 3. Integrate | April to May 2027 | pmiDB records merged, first release with a DOI |
| 4. Hand over | June 2027 | The IAEA runs a release without outside help |

| Work package | Phase |
| --- | --- |
| WP1. Repository: merge, then transfer | 1 |
| WP2. Data access and website | 2 |
| WP3. Record lifecycle | 2 |
| WP4. Workflow | 3 |
| WP5. DOI and citation | 2 |
| WP6. Merge with pmiDB | 3 |
| WP7. Name | 1 |
| WP8. Documentation, training and handover | 4 |
| WP9. Python interface | 2 |

## Open questions

Fifteen points need an answer; most sit with the IAEA.

| Question | Owner | Status |
| --- | --- | --- |
| Who is the named IAEA maintainer, and who are the curators | IAEA | Open |
| Will the IAEA DOI service issue a DOI for each version of this database, as it has for other datasets | IAEA | Open |
| Website address | IAEA | Open |
| Criteria and decision process for recommended by the IAEA | IAEA | Open |
| Name of the database | IAEA and Rémi | Open |
| pmiDB after the merge: retired, redirected, or fed from HTM releases | IAEA | Open |
| psiDB: in or out of scope | IAEA | Open |
| Licence and copyright notice after the transfer; today MIT with a personal copyright, and CC BY 4.0 declared for the data | IAEA | Open |
| IAEA logo: file and rules of use | IAEA | Open |
| Owner of the bot's GitHub App and of the PyPI project | IAEA and Rémi | Open |
| Date of the second meeting in Vienna | IAEA and Rémi | Open |
| Dashboard framework: Svelte (15 December 2026). Who maintains the dashboard after the handover | IAEA and Rémi | Framework decided; maintainer open |
| Can the bot attach plots to its comments directly, so that the bot-assets branch can go | Rémi | Answered on 15 December 2026: no, neither the workflow token nor the bot's App token may upload; the branch stays |
| Which database version each package release ships, and the tag names | IAEA and Rémi | Proposed on 15 December 2026, for the IAEA to confirm: tags `data-2027.1` and `v1.2.0`; a package release ships the latest database release |
| Journals and keywords for the literature watch (stretch goal) | IAEA and Rémi | Open |
