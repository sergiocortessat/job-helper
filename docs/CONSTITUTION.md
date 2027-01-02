# Constitution

job-helper is moving to a new version (v2), described in [ROADMAP.md](ROADMAP.md). This document holds the rules for both. A line marked **v2** applies from the delivery it names; everything else applies today.

## Goal

job-helper helps one person who is looking for a job to find offers that fit their profile, ordered by a score with reasons that can be checked in the text of the offer. It succeeds when it saves the manual review of offers and the person can trust each score.

- **Today:** a daily top of LinkedIn offers, from the terminal or the notebooks.
- **v2:** offers from several sources, in a web app where the person enters their own data (from delivery 3).

## Scope

In scope today:

- One person, on their Mac.
- LinkedIn offers read from their Chrome, with a session they start by hand.
- Discarding by criteria, and scoring against their profile with a local Ollama model or, if they turn it on, with Claude through its paid API.
- A daily markdown shortlist, the history of each offer, and a semantic memory of applied and rejected offers.
- A CV and cover letter adapted to an offer, which the person reviews.
- The documents and agents of the repository.

What v2 changes:

| Topic | Change | From delivery |
| --- | --- | --- |
| Data entry | Several search profiles and the CV, in the web app and stored in Postgres | 1a and 1b |
| Sources | Job sources with a public API, searched by job title | 2 |
| Models | Claude by default, with its cost visible. Ollama is the local option | 3 |
| LinkedIn | Secondary source, only on the local machine | 6 |
| Semantic memory, notebooks and terminal | Removed | 7 |
| Hosting | The person's own private instance, with a login | 8 |

Out of scope, today and in v2:

- Applying to offers on the person's behalf.
- Logging in to LinkedIn automatically, or launching a separate browser.
- A service for several people, or decisions about third parties.
- Any cloud AI service other than Claude and LangSmith, unless this document is changed first.

A remote service is also out of scope until delivery 8.

## Principles

- **Cost:** today the tool is local and free by default, and Claude is turned on in `.env`. **v2**, from delivery 3: Claude is the default, the app shows what each task costs, and each search limits how many offers it sends to a model.
- **Free steps first (v2):** rules and filters run before any paid call, and work already paid for is not repeated.
- **The person decides:** they review every document and send every application.
- **No invented facts:** a tailored CV or letter uses only facts from the master CV.
- **Checkable scores:** a score whose quote does not appear literally in the offer is marked and not taken as good.
- **Missing data does not discard an offer (v2):** the app shows a notice instead.
- **Nothing leaves the machine unless this document and the README say so.**
- **Personal data stays out of git:** the profile, the criteria, `config/`, `data/` and `.env` are never committed.
- **No secrets** in logs, errors or messages.
- **Sources are used as they allow (v2):** each source's terms, credit and limits are respected. A source that forbids automated reading is not used without permission. LinkedIn is the only exception, described below.
- **One incident does not stop everything:** it is recorded as a warning and the run continues.
- **Layers:** `lint-imports` checks the layers and their boundaries in every pull request.
- **Honesty:** the documents do not claim legal compliance, they state their gaps, and they do not invent data.
- Documents and code comments do not mention issues or pull requests.

### LinkedIn

- The person starts the session by hand; the project never does it for them.
- The volume is low and the pace is human, within fixed limits and pauses.
- At any sign of risk from LinkedIn, the run stops, stays blocked and does not retry.
- **Accepted risk:** automating LinkedIn can go against its terms of use. The person who runs the project knows that risk and accepts it.

## Datos personales

This heading ("Personal data") and four labels below stay in Spanish because the compliance scripts look for them: role in the processing, people affected, special categories and DPIA status.

- **Rol en el tratamiento:** controller. The person who configures and runs the project decides the purposes and the means.
- **Interesados:** the person themselves, whose profile, criteria and CV are processed, and third parties whose names appear in the text of the offers, such as recruiters or hiring teams. No data of children under 14 is processed.
- **Legal basis:** legitimate interest (GDPR 6.1.f), the person's job search.
- **Categorías especiales:** no.
- **Processors:** none by default today.
  - **Anthropic**, only with `MODEL_PROVIDER=claude`. When scoring, it receives the offer, the criteria and the profile. With `tailor`, it receives the saved extract of the offer and the content of the master CV, without the name or contact header. It does not train on this data unless the person sends feedback or expressly allows it. Its transfer safeguards are not verified.
  - **LangSmith**, only if it is turned on. It receives the profile, the criteria and the text of the offers, in its EU region. Its transfer safeguards are not verified. `tailor` turns tracing off, so nothing from the master CV, the letter or its offer is sent.
  - **v2, from delivery 3:** Anthropic becomes the default processor. It receives the offer, the profile and the CV, without the name or contact details. LangSmith stays off by default, and inputs and outputs are hidden when real data is used.
  - **v2, from delivery 8:** Neon, Render and Vercel, for the hosted instance. They have to be reviewed before hosting.
- **Recipients (v2):** job sources receive only job titles, synonyms and places (country codes or names, and region names), never the CV, a name or the rest of the profile. The sources are Himalayas and Jobicy, and they also see the address of the machine, as in any web request. They receive this when the person starts a search from the API; the web app has no page for it yet.
- **Retention:** 1 year. Today it covers `data/`, and the person deletes older data by hand with `job-helper forget`; there is no automatic deletion. **v2:** it also covers the database, and the person deletes older data from Settings from delivery 7.
- **Retention at Anthropic:** the person accepts that the Claude API keeps inputs and outputs for up to 30 days, with the exceptions in Anthropic's policy (up to 2 years if an automatic system flags them). The condition is that they are not used for training.
- **Personal use:** the person declares that the processing is for personal use (GDPR 2.2.c). For that reason old data is deleted directly after a year, without blocking it first (LOPDGDD 32, which does not apply here). This is a decision of the person responsible.
- **Estado de la DPIA:** pending.
