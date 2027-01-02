# Roadmap: job-helper v2

A Python API and a Next.js web app that replace the terminal tool. This document holds the agreed decisions, the design and the deliveries. Every session that works on v2 starts here and updates [Status](#status) when it finishes.

Until delivery 7, the current tool keeps working from `backend/`, as [USAGE.md](USAGE.md) describes.

## Why

The current tool works, but it depends on editing files, on reading LinkedIn through a browser, and on the terminal. In v2 the person enters their data in a local web app, searches the whole market by job title, and sees each offer with a score and its reasons. At the end it is hosted at low cost.

## Status

| Delivery | State |
| --- | --- |
| 0. Documents | Done |
| 0b. Backend folder | Done |
| 1a. API for my data | Done |
| Pause: frontend rules | Done |
| 1b. Web app for my data | Done |
| 2. Search without AI | In progress: [task 6](#tasks-of-delivery-2), the search from the page, is left |
| 3. Scoring | Pending |
| 4. More of the market | Pending |
| 5. CV and cover letter | Pending |
| 6. LinkedIn | Pending |
| 7. Cleanup | Pending |
| 8. Hosting | Pending |
| 9. Closing v2 | Pending |

## Decisions

| Topic | Decision |
| --- | --- |
| First goal | Search and score. The tailored CV comes later. |
| Profiles | Several from the start, each with its own filters and CV. |
| Sources | Search by job title across the whole market. No fixed list of companies. |
| Location | Europe is the starting value. Countries can be chosen and filtered, and the search is never limited to one or two. |
| Offer statuses | `new`, `saved`, `applied`, `interview`, `offer`, `rejected` and `dismissed`. An offer has one status for all profiles, and it can be changed to any other. `dismissed` is "Not for me", decided by the person (2027-01-01); `rejected` only means that the company said no. |
| Models | Three tiers: light, standard and strong. Claude by default, Ollama as a secondary option in `.env`, and room for more providers. |
| Spending | No money cap; the cost is shown. Each search has editable limits: 100 extractions and 50 scores. |
| Database | Local Postgres 17. Neon when the app is hosted: create the Neon project with Postgres 17, because Neon uses 18 by default. 17 is also available on Supabase. No Docker for development. |
| CV | Imported once from the current `.md` format, or typed in. The file only fills the form and is not kept; the reviewed fields are saved. Importing PDF and Word comes later. |
| LinkedIn | Secondary, after the CV, with its own button and only on the local machine. |
| Semantic memory | Removed, with Mem0 and Qdrant. |
| Existing history | Not imported. v2 starts with an empty database. |
| Language | Everything new is in English. The web app ships in English, ready for Spanish. Offers in both languages can be found and understood. |
| Repository | One repository with two independent parts: `backend/` and `frontend/`. The root holds only what both share. |
| Frontend structure | Presentation only, one folder per feature ([ARCHITECTURE.md](ARCHITECTURE.md#frontend)). |
| Design | Yellow header, and cards only where needed ([DESIGN.md](DESIGN.md)). |
| Light and dark | The person chooses System, Light or Dark in the web app. System is the default, and the choice stays in the browser. |
| Frontend package manager | pnpm. |
| Web app and API | The browser calls the API directly, from `http://localhost:3100`. The API accepts that one address. The web app never forwards requests, for the reason in [security.md](security.md) (T-06). |
| API client | Generated with Hey API. TypeScript stays at 6 until Hey API supports 7. |
| End-to-end tests | In a real browser, against the real API and their own database, `job_helper_e2e`. |

## What stays, changes and goes

- **Stays:** the layers and `lint-imports`; `domain/exclusions.py`, `languages.py`, `workplace.py`, `evidence.py` (literal quotes) and `rubric.py`; `domain/documents/` (master CV, ids and template filling); `ModelProvider` with Claude and Ollama through LangChain; the error catalogue in `shared/errors.py`.
- **Changes:** `criteria.yaml` and `profile.md` become a form and database rows; `model_scorer.py` scores against the profile's CV; `tailor_documents.py` reads the offer from the database.
- **Goes in delivery 7, once the web app replaces it:** the CLI, the notebooks, LangGraph, Mem0, Qdrant, the markdown shortlists and `runs.jsonl`.
- **Untouched:** the personal files in `config/` and `data/`. Only the person deletes them.

## Architecture

```text
frontend/ (Next.js) --HTTP--> FastAPI --> use cases --> Postgres
                                                   |--> job sources
                                                   '--> model (Claude or Ollama)
```

- **Backend:** Python and FastAPI. It holds every business rule.
- **Frontend:** Next.js, TypeScript, Tailwind, shadcn/ui, TanStack Query and next-intl. It shows data and collects input.
- **Background search:** a search runs in a thread of the API, with a single process and one search at a time, which the database also enforces. It saves its progress in Postgres after each answer; the web app will ask for it every two seconds (task 6). If the API stops, the search is marked as interrupted: what was saved stays and a new one can start at once. No Celery or Redis.
- **Configuration:** keys and `DATABASE_URL` live only in `backend/.env`. Nothing important is kept on disk.

### Repository layout

```text
job-helper/
  backend/                 everything Python
    src/job_helper/        the application, by layers
    tests/                 same tree as src/job_helper/
    migrations/            Alembic
    templates/             example CV and LaTeX files
    scripts/               start-chrome.sh
    notebooks/             until delivery 7
    config/  data/         personal files, never in git, until delivery 7
    pyproject.toml  uv.lock  .python-version  alembic.ini  README.md
    openapi.json           the contract the frontend is generated from
    docker-compose.yml     Ollama, optional
    .env  .env.example     backend keys and DATABASE_URL
  frontend/                everything Next.js
    .env.local             the API address, only if it is not the usual one
  docs/                    documents of the whole project
  .github/                 CI for both parts
  AGENTS.md  CLAUDE.md  README.md  CHANGELOG.md  LICENSE ...
  Makefile                 `make dev` starts both parts, and each check covers both
  scripts/                 dev.mjs, which `make dev` runs
  apm.yml  apm.lock.yaml  .delivery-workflow.yml
  .env                     only the workflow's own variables, such as the forge token
```

**Where does a file go?**

| Question | Place |
| --- | --- |
| Does only Python use it? | `backend/` |
| Does only the web app use it? | `frontend/` |
| Is it about the whole project, or does GitHub or APM need it in the root? | Root or `docs/` |

- The two parts never import each other's code. They share one contract: `backend/openapi.json`. The frontend's API client is generated from it, and CI fails if either is out of date.
- Each part installs, tests and deploys on its own: Render uses `backend/` and Vercel uses `frontend/`.
- `docs/ARCHITECTURE.md` stays in the root `docs/`, because the skills read it there. It holds one map per part: layers for the backend, structure and import rules for the frontend.
- APM scripts run from the root, so commands name the folder: `uv --directory backend run pytest`.
- `make dev`, from the root, starts the API and the web app together.
- `.gitignore` names the exact personal folders (`/backend/config/`, `/backend/data/`), so it cannot hide a source folder with the same name.

### Backend layers

The four layers and `shared/` stay. What is new is a folder per topic inside a layer when it has several files, with the same topic names in every layer: `profiles`, `resumes`, `offers`, `search`, `scoring` and `documents`.

```text
backend/src/job_helper/
  presentation/
    api/
      routes/              one file per topic
      schemas/             request and response shapes
      error_responses.py   error code to HTTP status
  application/
    profiles/  resumes/  offers/  search/  scoring/  documents/
    ports/                 interfaces that infrastructure implements
  domain/
    profiles/  resumes/  offers/  search/  scoring/  documents/
  infrastructure/
    database/              tables, session and repositories
    sources/               one file per job source, and linkedin/
    models/                Claude, Ollama, tiers and prompts
    latex/                 Tectonic
  shared/                  text, dates, escaping and errors
  bootstrap.py             creates and connects everything
  main.py                  starts FastAPI
```

| Layer | What goes there | Example | Never contains |
| --- | --- | --- | --- |
| Presentation | Checks the shape of a request, calls one use case, builds the response | `routes/profiles.py` | Business rules, SQL |
| Application | One use case per file; coordinates steps and the database transaction | `search/run_search.py` | SQL, HTTP, prompts |
| Domain | Rules that would be true without a computer | `search/exclusions.py` | Input, output, frameworks |
| Infrastructure | Everything that talks to the outside | `sources/himalayas.py` | Business rules |
| Shared | Generic pieces with no business meaning | `text.py` | Imports from other layers |

Example, saving a profile: `routes/profiles.py` checks the request, `application/profiles/save_search_profile.py` runs the use case, `domain/profiles/` applies the rules, and `infrastructure/database/` stores it.

- Dependencies point inwards and `lint-imports` checks them. Infrastructure implements the interfaces in `application/ports/`.
- Database tables are not domain models: the repositories translate between them.
- Each API route is one business operation. There is no generic update route.
- Folders by topic inside each layer, not a full module per topic: the topics share offers and profiles, and modules would add boundaries with little gain.
- Current files move to their topic folder when a task changes them.

### Frontend structure

The frontend map is in [ARCHITECTURE.md](ARCHITECTURE.md#frontend): folders, import rule, state and forms. Its look and behaviour are in [DESIGN.md](DESIGN.md), and its code rules in [STYLE.md](STYLE.md#typescript).

`dependency-cruiser` checks the frontend's imports in CI, as `lint-imports` does for the backend.

### API technologies

| Technology | Purpose | Status |
| --- | --- | --- |
| Python 3.12 and uv | Language and dependencies | In use |
| FastAPI | API routes and their automatic documentation | New |
| Pydantic | Validating input and output | In use |
| SQLAlchemy (synchronous) and `psycopg` | Reading and writing in Postgres | New |
| Alembic | Creating and changing tables with migrations | New |
| `httpx` | Calling the job sources | In use |
| LangChain | Calling Claude, Ollama and future providers in the same way | In use |
| Tectonic | Turning the LaTeX CV into a PDF | New, delivery 5 |
| pytest, Ruff and import-linter | Tests and quality | In use |

### Database rules

- The connection lives only in `DATABASE_URL`: moving to Docker or Neon does not change the code.
- Tables are created and changed only with migrations (`backend/migrations/`), never by hand.
- The same major version, Postgres 17, is used everywhere.
- Rules that protect the data are also constraints in the database, such as one row per source and external id. Each constraint has a test that checks Postgres rejects bad data.
- Development uses the `job_helper` database, the backend tests use `job_helper_test` and the end-to-end tests use `job_helper_e2e`.

| Table | What it holds |
| --- | --- |
| `resumes` | The structured CV as JSON, based on `MasterCv`. |
| `search_profiles` | Name, job titles, filters, location, "what I am looking for" and CV. |
| `offers` | One row per offer: title, company, places (worldwide, regions and countries), workplace, text, salary, level, contract type, publication and closing dates, the date it was saved, its [status](#decisions) and the date of that status. Delivery 3 adds the extracted data. |
| `offer_sources` | One row per link of an offer: source, id there, link to its page, application link if given, and the places, text and closing date that the link gave (empty if never kept). An offer can have several. |
| `evaluations` | The result of an offer for one profile: whether it passed the filters, the rule that left it out and the notices. Delivery 3 adds the score, reasons, quotes and gaps. |
| `search_runs` | One row per search: profile and its version, status, start and end times, the four counters and, per source, its state, failure reason, countries done and total, finished steps, times (start of the reading, end and wait), unread offers and numbers of unknown places and skipped entries. Warnings are built from these. No text of an offer or profile. |
| `documents` | Generated CVs and cover letters. |
| `model_calls` | Task, provider, model, tokens, estimated cost, duration and error. |
| `settings` | Limits and active sources. |

### The six search steps

Today a search does steps 1, 2 and 5. The others arrive with scoring and more sources.

1. **Fetch** from every active source. If one fails, the search shows a warning and the others continue.
2. **Prefilter** by title and remove duplicates: first by source and id, then by normalized company and title, merging their countries.
3. **Complete the text.** If the link belongs to Greenhouse, Lever or Ashby, the text is read from their public API. Otherwise the offer is marked "incomplete description" and is not scored until the person pastes the text.
4. **Extract** with the light tier: technologies, seniority, salary, workplace, languages, and the countries the job can be done from.
5. **Filter** with [rules and no AI](#rules-without-ai). Missing data does not discard an offer; it shows a notice.
6. **Score** with the standard tier, from 0 to 100, with reasons and checked quotes. `company_size` leaves the rubric because the new sources do not provide it.

Offers are filtered and saved in batches while the search runs, and shown as they are found (decided by the person, 2027-01-01).

An offer that was already extracted or scored is not paid for again. If the profile or the CV changes, the score is marked as outdated and the person decides whether to repeat it.

### Rules without AI

The rules are in `backend/src/job_helper/domain/search/`. Each search runs them.

- **Order:** the title, then the filters of the profile, then [location](#location). The first rule that fails leaves the offer out. An offer that stays gets notices, such as `salary_not_stated`. Both are codes, listed in `verdict.py`.
- **Filters:** excluded companies, title words, contract types, seniority, technologies and description words; accepted languages; workplace; maximum age. An empty filter does nothing, and missing data never leaves an offer out. The sector is not checked.
- **Duplicates:** the same source and id, or the same company and title, ignoring capitals, accents, punctuation and endings such as "(m/f/d)". Offers without a company are not joined by title. A joined offer keeps every link and all the places (worldwide wins), and a saved offer keeps its id, status and the dates set by the app.
- **Copies:** each link keeps its own places, text and closing date, and the rules read each copy with them. The offer passes if one open copy passes ([links of an offer](USAGE.md#links-of-an-offer)).
- **Groups:** in the list, new offers of the same company, with the same title without its place and practically the same text (95 %), are one row. In doubt they stay apart ([groups and their limits](USAGE.md#groups-in-the-list)).

### Location

A profile asks two separate questions:

- **Which country do you work from?** The question is optional, and it only matters for remote offers. The country never affects hybrid or on-site offers.
- **Where do you want to search?** A new profile starts with Europe selected. It can be changed to single countries, other regions or the whole world. This answer decides hybrid and on-site offers, and which countries the sources are asked for.

The rule reads each [copy](#rules-without-ai) of an offer with its own places and text. An unknown workplace counts as remote:

| Offer | Result |
| --- | --- |
| Hybrid or on-site | Only "Where to search" decides. Without places it is kept with a notice, also when searching the whole world |
| Remote, with no places or open to the whole world | Kept |
| Remote, no country to work from | Kept only if one of its places is in "Where to search". With Europe selected, a "US only" offer is left out |
| Remote, its places include the person's country | Kept |
| Remote, its places do not include it | Kept with a notice to check whether they hire there. Left out only if the text clearly says no |

With a country, a remote offer that is kept although its text clearly says no gets a notice.

The text (title and description, sentence by sentence) **clearly says no** only with one of these phrases and a country or region that does not include the person's country:

| Form | English | Spanish |
| --- | --- | --- |
| Phrase, then the place | "must be based in", "must be located in", "must live in", "must reside in", "only open to candidates in", "only open to candidates based in", "only open to candidates located in" | "imprescindible residir en", "imprescindible vivir en", "obligatorio residir en", "debes residir en", "debe residir en", "solo para residentes en", "solo para residentes de" |
| Around the place | "residents of … only" | |
| "only" form | "… only" | "solo …" |

- **Places:** countries and regions in English or Spanish, and short forms such as "EU", "US" and "UK". Cities and unknown places do not count. The place comes right next to the phrase, with at most an article between them, and several places can be listed.
- **"only" forms:** they count only at certain positions in a sentence. In the title, "(Germany only)" counts alone, unless the title has one of the words below. In the description, these forms and "residents of … only" count only in a sentence made of places and a short list of words, with at least one word about the job or the place, such as "Remote" or "Location". So "Germany only." alone is not a clear no, and neither is "Parental leave for residents of Germany only".

It is **not a clear no** when:

- the same sentence names a place that includes the person's country, or says the whole world;
- a negation comes before the phrase, or the sentence states a preference ("ideally");
- "or" and something unknown follow the places of the first form ("Germany or nearby");
- the name is "Georgia" or "Granada", which are also other places, or "city", "office", "time", "timezone" or "hours" follow it.

Some words speak of something else than the person: office, headquarters, company, work permit, visa, time zone or hours, and their Spanish forms. In the title, an "only" form and "residents of … only" do not count when the title has one of them ("time zone: Germany only"). A phrase does not count when one of them is right before it: "Our office must be located in Germany." keeps the offer. The full lists of words are in `location_phrases.py` (in `domain/search/`) and `domain/place_names.py`.

Europe is a starting value, not a limit: with a country, this rule also keeps remote offers from companies outside Europe. The offer list also has a country filter that does not change the profile.

### Models by tier

| Tier | Tasks | Claude | Ollama |
| --- | --- | --- | --- |
| Light | Extract | Haiku 5.5 | `OLLAMA_MODEL` |
| Standard | Score, cover letter | Sonnet 5.6 | `OLLAMA_MODEL` |
| Strong | Tailored CV | Opus 5.6 | `OLLAMA_MODEL` |

Each provider declares its own table in `provider_registry.py`. The rest of the code asks for a tier, never for a model. Estimate with December 2026 prices: about $1 per 50 scores with Sonnet, and $0.10 to $0.20 per CV with Opus.

### Cost and tracing

- **Always:** `model_calls` records every call without the text that was sent. Settings shows the summary by model and task.
- **Optional:** LangSmith, to debug prompts. It works without LangGraph, because LangChain sends the traces. It is off by default and meant for fictional data. With real data, inputs and outputs are hidden (`LANGSMITH_HIDE_INPUTS` and `LANGSMITH_HIDE_OUTPUTS`).
- **Never traced:** the CV and the cover letter.
- **PostHog:** decided in delivery 8. It would add browser errors and app usage, and could replace LangSmith. If it is added, pages that show the CV are not recorded and model texts are hidden.
- All model calls go through one place in the code, so changing the tool does not touch the use cases.

## Language

| What | Language |
| --- | --- |
| New code, comments, docstrings, tests, prompts and API messages | English |
| Existing Spanish code | Translated when a task rewrites the file; there is no mass translation |
| Documents | New ones in English. Existing ones are translated when a delivery rewrites them |
| Issues and pull requests | English content. The headings and markers of the APM templates stay in Spanish |
| APM skills and agents | Spanish, unchanged |
| Conversations with the person | The language they write in |
| Score reasons, CV and cover letter | English |
| Quotes from an offer | The original language, because they are checked literally |

The rule for issues and pull requests lives in `AGENTS.md` and overrides the Spanish body that the skills ask for. APM files are not edited: they are not in git and `apm install` can overwrite them. `AGENTS.md` keeps its `## Comandos` heading and gains the lines `- Lint:`, `- Formato:` and `- Tests:`; without them the workflow skips those checks, as it does today. Headings such as `## Cómo probarlo` and `### Ronda N`, and markers such as `> Estado:`, `**Agente:**` and `Depende de:`, stay exactly as they are, because the workflow's scripts and agents read them.

The API returns stable codes (`remote`, `SALARY_NOT_STATED`, `SCORER_UNAVAILABLE`) and the web app translates them.

### Finding offers in Spanish and other languages

- `languages.py` and `workplace.py` keep their vocabulary in both languages: it is data for understanding offers, not project text. Languages are stored as codes (`es`, `en`, `de`, `pl`).
- Job titles and filter terms in a profile accept both languages ("Backend Developer", "Desarrollador Backend"). Only job titles have synonyms; each filter term is a separate entry, in either language.
- More English markers for optional languages are added ("preferred", "bonus", "desirable").
- Offers in German or Polish are outside that vocabulary. The extraction step returns the language of the offer and the languages it requires, and the filter uses those codes.
- The CV importer accepts section titles in both languages.

### Web app translations

The web app uses next-intl:

- `locales/en.json` holds every text, in nested namespaces.
- `lib/i18n/routing.ts` sets `locales: ['en']`, `defaultLocale: 'en'` and `localePrefix: 'as-needed'`. `navigation.ts` and `request.ts` sit next to it.
- `proxy.ts`, the plugin in `next.config.ts`, and `app/[locale]/` with a translated layout, pages, 404 and error page.
- Visible text lives in `locales/` ([STYLE.md](STYLE.md#typescript)). Internal links use `Link` from `@/lib/i18n/navigation`. Dates, numbers and amounts use next-intl's formats.
- The language switcher appears only when there is more than one language.
- A test checks that every file in `locales/` has the same keys.

To add Spanish, create `locales/es.json` and add `'es'` to `routing.ts`. With two languages, next-intl opens the one of the browser and then remembers the last one opened, so Spanish also needs a way to change language in the app.

## Job sources

Checked in December 2026. "Not verified" means the official documentation did not confirm it.

| Source | Delivery | Key | Verified | Conditions and open points |
| --- | --- | --- | --- | --- |
| [Himalayas](https://himalayas.app/api) | 2 | No | Remote jobs, country filter, full text. Tried with Poland, Germany and Spain | No "Europe" region: it is asked by country. Show a visible link, keep the application link unchanged and remove expired offers |
| [Jobicy](https://jobicy.com/jobs-rss-feed) | 2 | No | Remote jobs, Europe region, full text, AI processing allowed | Last 7 days only. Credit Jobicy with a link |
| JSearch | 4 | Yes | A free plan exists | Not verified: quota (200 a month according to third parties), countries, full text and terms |
| [Adzuna](https://developer.adzuna.com/docs/terms_of_service) | 4 | Yes, free | Personal job search is allowed. Returns only a snippet | Countries and limits are checked with the key. Requires its label. Showing offers behind a login needs a licence |
| [Greenhouse](https://docs.greenhouse.io/job-board.html), [Lever](https://github.com/lever/postings-api), [Ashby](https://developers.ashbyhq.com/docs/public-job-posting-api) | 4 | No | Public reading with full text, one company at a time | Used only to complete texts. No published read limits, so requests stay low |
| JustJoin.it | Candidate for 4 | No | Strong in Poland. Its public sitemap (`https://justjoin.it/sitemaps/active-jobs.xml`) lists about 10,900 active jobs, with the title in each link. The one page opened had full text, company, city, dates and allowed country as structured data | Not verified: its current terms, which have to be read before using it. Read only the sitemap and job pages: its `robots.txt` disallows the API. Pages are almost 1 MB, so filter by title first and open each job once |
| [Hacker News, "Who is hiring?"](https://hn.algolia.com/api) | Candidate for 4 | No | Good for startups. One public thread a month with an open API. December 2026: 224 posts, 132 mention remote | Not verified: the API's terms and limits. Posts are free text and can hold several jobs, so the extraction step has to split them. Contact emails are not saved as separate data |
| LinkedIn | 6 | Own session | Already works | Against its terms of use. The current limits, pace and block stay. Delivery 6 compares the current adapter with [JobSpy](#jobspy-an-option-to-compare) |
| Indeed | Decided after JSearch, in delivery 4 | No | Works through [JobSpy](#jobspy-an-option-to-compare), with full text and a link to the company's site | JobSpy uses the private access of Indeed's mobile app. Its terms are not verified. Using it needs a second exception in the constitution |
| [InfoJobs](https://developer.infojobs.net/) | Later | Yes | Has search and detail | Not verified: whether new applications are accepted |
| Manfred | Later | No | `robots.txt` allows it; about 15 offers | No official API or terms found |
| Tecnoempleo | No | No | Has an RSS feed | Its `robots.txt` disallows the feed. Only with permission |

With JSearch and Adzuna, each job title and country can be one request. The app shows how many it will use before a search and counts the monthly quota. Sources receive only job titles, synonyms and places, never the CV.

### Himalayas and Jobicy, checked on 2027-01-01

| Topic | Himalayas | Jobicy |
| --- | --- | --- |
| Request | Public search API, `https://himalayas.app/jobs/api/search`, without a key | Public jobs API, `https://jobicy.com/api/jobs`, without a key |
| Filters used | Search term, one country, worldwide | Terms joined with commas (up to 140 characters), country and region names |
| Page size | 20 | Up to 100 |
| Paging | Page number. The app reads the next one while the last had a matching title, up to 10 per query | Cursor. The app reads up to 5 pages per group of terms |
| Limits | The request limit without a key is not published. The app sends about one request per second | Automated passes at most once an hour. Only the last 7 days |
| Terms | Clause 113: personal use, application link unchanged, visible credit and link, jobs not passed on to third parties, expired jobs removed, answers cached where possible | Storing and processing allowed with credit and link. Closed jobs marked or left out |

A search of all of Europe on Himalayas is about one query per country for each title and synonym, plus one for worldwide offers, so it takes some minutes. Jobicy takes one query when the terms fit its 140 characters.

Not done yet, and needed by these terms:

- Deleting closed offers: a `new` one whose closing date has passed is left out of the list and stays in the database.
- Answers are not cached. The limits on repeated requests are the hour after a source was read to its end, for the same version of a profile, and the wait a source asks for. The hour counts for one profile, so another or an edited one asks again at once, and so does a source that did not end and asked for no wait, although Jobicy asks for automated passes at most once an hour.

**Real searches of Himalayas, 2027-01-02:** at about one request per second, it limited the requests after about 2 min 40 s, with 19 of 52 countries done. The wait it asks for is not known yet. A free key with 60 requests a minute exists: it is an option for later, documented and not tried.

**Order of the countries:** those chosen by hand, then the large markets of the chosen regions, then a longer fixed list by size of job market, then the rest by code. The list and its criterion are in `domain/search/country_order.py`.

**Open decision for delivery 3 (not verified):** clause 113(c) of Himalayas says its jobs are not passed on to third parties. Before scoring them with Claude, the person has to decide whether that is allowed or whether only the local model is used for them.

### JobSpy, an option to compare

[JobSpy](https://github.com/speedyapply/jobspy) is a Python package that reads several job boards without a key, a login or a browser. It is not approved as a source yet. One small test on 2026-12-29 (version 1.1.82, "AI Engineer", remote only, 10 results per board) gave:

| | LinkedIn, European Union | Indeed, Poland |
| --- | --- | --- |
| Full text | 10 of 10 | 10 of 10 |
| Link to the company's site | 0 of 10 | 10 of 10 |
| Remote filter | Not reliable: at least 4 were on-site or hybrid | Better: at least 4 say "100% remote" in the text |
| Age | 1 from August | 2 from March 2025 |

- **LinkedIn, delivery 6:** compare it with the current adapter. It needs no Chrome or account, but LinkedIn forbids it too and can block the connection.
- **Indeed, delivery 4:** try JSearch first. If it does not bring enough offers, the person decides whether to accept Indeed through JobSpy.
- **If it is used:** only on the local machine, with low volume and a date limit (`hours_old`). The workplace comes from the extraction step, not from JobSpy's `is_remote`. Its `emails` column is not saved.

## Deliveries

Each delivery is usable on its own and is split into small tasks, one at a time in `staging`.

| No. | Delivery | What you can do when it is done |
| --- | --- | --- |
| 0 | **Documents.** This roadmap, the constitution, and the language rules in `AGENTS.md` and `STYLE.md`. | Any session can follow the plan. |
| 0b | **Backend folder.** Move everything Python to `backend/`, with no change in behaviour. | Use the current tool as before, from `backend/`. |
| 1a | **API for my data.** Postgres, migrations, profiles and CV. | Save your data from FastAPI's documentation page. |
| – | **Pause.** The frontend's folder and structure rules are written in `docs/ARCHITECTURE.md`, and its design in `docs/DESIGN.md`. `frontend/` is not created before this. | |
| 1b | **Web app for my data.** Next.js base with next-intl in English, `make dev`, import-rule checks, profiles, and CV (import `.md`, edit). | Stop editing YAML for v2. |
| 2 | **Search without AI.** Himalayas and Jobicy, duplicates, prefilter, progress, and a list with country filters and statuses. | Find offers in Europe for free. |
| 3 | **Scoring.** Model tiers, extraction, filters, score with reasons, limits, cost, and adding an offer by pasting its text. | **First version for daily use.** |
| 4 | **More of the market.** JSearch, Adzuna, and full text from Greenhouse, Lever and Ashby. JustJoin.it and Hacker News if their terms allow it. Then decide on Indeed. | Reach small companies and offers that are not remote. |
| 5 | **CV and cover letter.** Import the LaTeX template, generate, review, edit, and download the `.tex` for Overleaf or the PDF that Tectonic builds from it. | Prepare an application from the web app. |
| 6 | **LinkedIn.** Its own button, only on the local machine. Compare the current adapter with JobSpy and keep one. | Add LinkedIn when you want it. |
| 7 | **Cleanup.** Delete data older than one year from Settings. Then remove the CLI, notebooks, LangGraph, Mem0 and Qdrant, and reorganize `ARCHITECTURE.md` into two matching parts, Backend and Frontend, in English. | Less code and less to install. |
| 8 | **Hosting.** Login for one person, Neon, the web app on Vercel and the API on Render. | Use it from anywhere. |
| 9 | **Closing v2.** Remove the text that only made sense during the change. | Read documents that describe only the finished app. |

**To solve in delivery 3:** some offers written in Polish or German pass the language filter, and the sources mark every offer as remote, so some hybrid jobs pass.

**Later:** the web app in Spanish, importing PDF or Word CVs, ready-to-copy answers, more providers, InfoJobs and interview preparation.

### Tasks of delivery 1b

1. **Project and tools.** The Next.js project, the generated client, the checks, CI, `make dev`, and a page that says whether the API answers. Done.
2. **Look and first page.** Colours, fonts, header, phone menu, light and dark, and the list of saved CVs. Done.
3. **CVs.** Import the `.md` file, review, edit and save. Done.
4. **Theme switch.** The person chooses System, Light or Dark in the header. Done.
5. **Profiles.** List, create and edit. Done.
6. **Load pages with fewer waits.** Done. On a slow connection the waits added up: "Profiles" opened `/profiles`, asked for the list, moved to the first profile's page, and only then asked for that profile.
   - **Result:** the first profile opens without the extra page change, or with fewer waits in a row. Going back to a profile that was already loaded feels instant.
   - **Must not break:** the form never shows an old version as if it were the current one, and never overwrites unsaved changes. A copy kept in memory is [checked again on each visit](ARCHITECTURE.md#saved-items-in-memory).
   - **CVs:** check whether their pages have the same waits.
   - **Check:** measure before and after on the production build, at phone size and with a simulated slow connection, and write both results in the issue.
   - **Starting point:** with `make dev`, at 375 px and no slow connection, the "Profiles" menu takes 0.18 to 0.24 s and a profile 0.08 to 0.11 s, about the same as on desktop.
   - **What changed:** opened profiles, CVs and their lists stay in memory until the tab is closed or reloaded, each saved item is checked again on each visit, and a tap asks for the item at the same time as its page.
   - **Measured** with a simulated Slow 4G, before and after: first "Profiles" 1.86 s and 1.27 s; another profile 1.22 s and 0.64 s; one already seen 1.22 s and 0.04 s; a CV 1.21 s and 0.63 s; the same CV again 1.19 s and 0.05 s.
7. **Delete a CV and a profile.** Done. Delete a whole saved CV or search profile, from the API and the web app.
   - **CV in use** (decided by the person, 2027-01-01): a CV that a profile uses is not deleted. The web app names the profiles that use it, so the person can choose another CV in them or delete them first.
   - **Memory:** deleting an item also drops its [copy in memory](ARCHITECTURE.md#saved-items-in-memory).

### Tasks of delivery 2

1. **Offers and their statuses.** The "Not for me" decision, the three tables, list, open and mark over the API, and a migration. Every status can be changed to any other, so interview, offer and rejected work from here. Done.
2. **Himalayas and Jobicy.** One shared interface, recorded answers in the tests, and HTML turned into plain text. Done.
3. **Rules.** Title and synonyms, duplicates, location and filters. Offers left out by their title are counted apart from those left out by other filters. Done: see [the rules](#rules-without-ai).
4. **Run a search.** The table `search_runs`, progress, warnings, one search at a time and interrupted searches. It saves and returns both counts. It needs a migration. Each search leaves the offers that have closed out of the new ones, and checks the saved new offers again with the filters of the profile. Done, from the API only: see [how to use it](USAGE.md#searches-in-the-api-v2).
   - **Batches:** offers are filtered and saved after each answer. Countries go in [this order](#himalayas-and-jobicy-checked-on-2027-01-01); none is left out. Progress says how far the search is (for example "18 of 54 countries") and how many offers it has so far.
   - **Counts can change** until the end: a later answer can add places to a saved offer, so a left-out offer can come in.
   - **Searching again:** the rules of this task were replaced by those of the next block ([how it works now](USAGE.md#searching-the-same-profile-again)).

**Between 4 and 5: copies, continued search and groups.** Done, from the API only. It needs a migration.

It covers the [copies and groups](#rules-without-ai) of an offer, and [going on with a search](USAGE.md#searching-the-same-profile-again) that did not end.

5. **Jobs page.** List, open offer, country filter, statuses and undo. The "Not for me" message names the offer, and long titles fit at 320 px. A saved or applied offer that has closed stays, marked "Closed". Each offer shows the credit and the link of its sources. If the profile that found a "Not for me" offer was deleted, undoing it must not leave the offer in no list. Done: see [the Jobs page](DESIGN.md#jobs) and [how to use it](USAGE.md#jobs-page-v2).
   - **Draw before building,** on desktop and phone: an applied offer with its next steps (interview, offer, rejected by the company), and the "All" tab, with how each status looks and how "Not for me" is undone there. Also the countries beside each link, the row of a [group](USAGE.md#groups-in-the-list) (such as "Warsaw, Poland, and 52 more cities"), its notice when no ad fits, and "Not for me" and undo of a whole group.
6. **Search from the page.** "Search now", progress, warnings and result; close the delivery.
   - **Progress and result:** the progress card stays on top until the end, then becomes the result: new offers, offers already in the list and offers left out by title. "New" counts the new ones from the start.
   - **The list does not move:** new arrivals wait behind a button ("5 more offers. Show them"), also after the end. The button lasts for that visit; after a reload or coming back, all of them are in the list.
   - **Stop** (asked by the person): a button to stop a running search; what was saved stays. To show in the drawings: where it is, if it asks first, what the result says, and if a stopped search can start again at once.
   - **Source state:** in an interrupted or failed search the source that was being read stays as `running`; the status of the search is the one that counts.
   - **Draw before building,** on desktop and phone: the progress card, the result and the button. Also an incomplete search: what is missing, from when it can be retried and how it goes on. Also the text and place of the number of offers left out by their title, which suggests adding a synonym.

### Sessions

- The planning session does delivery 0 and stays open for questions and changes to the plan.
- Each later delivery gets a new session, started by the person, that begins by reading this document.
- Deliveries go one at a time: they share `staging` and each one needs the previous one merged.
- Each session updates [Status](#status) and records new decisions here.

### Moving the backend

Delivery 0b is one pull request that only moves files and fixes paths, so it is easy to review and git keeps the history.

1. Move `src/`, `tests/`, `notebooks/`, `templates/`, `scripts/`, `pyproject.toml`, `uv.lock`, `.python-version`, `docker-compose.yml` and `.env.example` with `git mv`.
2. Fix CI, `.gitignore`, the tests that read files from the root, and the commands in the documents.
3. The person moves `config/` and `data/` to `backend/`, and the backend variables from `.env` to `backend/.env`. Agents do not open those files.
4. The quality commands pass from the root, and the person runs the current tool once.

The new topic folders are not created here. They arrive with the code that needs them.

### Closing v2

While v2 is being built, several documents describe two versions at once. When it is finished, that text is noise. Delivery 9 leaves the documents describing only the finished app:

| Where | What goes |
| --- | --- |
| `docs/CONSTITUTION.md` | The introduction about two versions, the **Today** and **v2** marks, and the table of changes. The final rules stay |
| `docs/STYLE.md` and `AGENTS.md` | The rules about translating existing text, once no Spanish text is left to translate, and the pointer to this roadmap |
| `README.md` | The notes about the next version and about documents still in Spanish |
| `docs/dpia.md`, `docs/ai-act.md`, `docs/security.md` and `docs/system-card.md` | The "Review for v2" sections, only after each point is resolved in the document itself |
| `docs/ROADMAP.md` | The whole file. Decisions that still matter move first to `ARCHITECTURE.md` or the constitution |

Before that, two rules keep it small: each delivery removes the notes it makes obsolete, and new temporary text always contains the word "v2" or names its delivery. A search for `v2`, `delivery` and `roadmap` in the documents finds what is left.

### Before hosting

- A login is required, because the app holds the CV.
- Adzuna is off in the cloud unless they confirm that the use is allowed.
- Test Tectonic with the 512 MB of Render's free plan. That service sleeps after 15 minutes without traffic and takes about a minute to wake up.
- Railway, at $5 a month, is the paid alternative and needs no code changes.
- LinkedIn and Ollama stay on the local machine.

## Changes to the constitution

| Section | Today | v2 |
| --- | --- | --- |
| Goal | A daily top from LinkedIn | Offers from several sources, with a score and reasons that can be checked, in a web app |
| Scope | LinkedIn, markdown and semantic memory | Sources with an API, profiles, tracking and Postgres. LinkedIn is secondary |
| Out of scope | Remote service | A service for several people. Personal hosting arrives in delivery 8 |
| Cost | Local and free by default | Claude by default, with visible cost. Ollama is the local option |
| Data that leaves the machine | Only what the person turns on | Offer, profile and CV without name or contact details, to Anthropic. Job titles, synonyms and places, to the sources |
| Processors | Anthropic and LangSmith | Anthropic. Neon, Render and Vercel only from delivery 8. LangSmith is optional and gets no real content |
| Retention | 1 year, deleted with `forget` | 1 year, deleted from Settings |

These stay the same: the person sends every application, facts are never invented, secrets stay out of logs, personal data stays out of git, and LinkedIn keeps its limits.

`dpia.md`, `ai-act.md`, `security.md` and `system-card.md` are reviewed as well. Each delivery updates `ARCHITECTURE.md`, `USAGE.md`, `CONFIGURATION.md` and `COMMANDS.md`.

## Key files

Paths are relative to `backend/src/job_helper/` unless they start with `backend/`.

- **New:** `main.py`, `presentation/api/`, `infrastructure/database/`, `infrastructure/sources/`, `application/search/run_search.py`, `backend/migrations/` and `backend/openapi.json`.
- **Changed:** `domain/models.py`, `domain/criteria.py`, `application/ports.py`, `bootstrap.py`, `application/tailor_documents.py`; in `infrastructure/`, `model_scorer.py`, `provider_registry.py`, `claude_provider.py` and `ollama_provider.py`; `backend/pyproject.toml` and `.github/workflows/ci.yml`.
- **`lint-imports` contracts:** SQLAlchemy only in `infrastructure/`; FastAPI only in `presentation/api/`, `bootstrap.py` and `main.py`.

## Verification

- **Every task:** the [quality commands](COMMANDS.md#calidad); in `frontend/`, lint, type check, import-rule check, tests and build. CI runs the same with a temporary Postgres.
- **No network in tests:** each source uses saved responses and each model a fake one. The backend tests refuse any database other than `job_helper_test`, and the end-to-end tests any other than `job_helper_e2e`.
- **Delivery 0:** the first issue and its pull request have English content, and the workflow scripts read them without errors.
- **Delivery 0b:** the same tests pass before and after the move, and the pull request shows renames, not new files.
- **Delivery 1:** import `backend/templates/master_cv.example.md`, edit it, restart, and check that it is unchanged. A temporary `es.json`, plus `'es'` in `routing.ts`, is enough to see the web app at `/es`.
- **Delivery 2:** a search with English and Spanish terms and fictional data shows offers for Poland, Germany and all of Europe. Repeating it creates no duplicates. If one source fails, the other finishes.
- **Delivery 3:** the limits of 100 and 50 are respected, an invented quote is flagged, repeating a search does not pay twice, and the same flow works with Ollama. The person compares 20 real offers with their own judgement before trusting the score.
- **Delivery 5:** the PDF contains only facts from the master CV.
- **Real data:** the person runs the real searches and the paid models, as `AGENTS.md` says.
