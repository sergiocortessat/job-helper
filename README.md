# job-helper

A daily shortlist of LinkedIn offers, local and free by default. It reads the offers from your Google Chrome through CDP, discards the ones that do not meet your criteria, scores the rest against your profile with an Ollama model on your machine (or with [Claude](#use-claude-optional), if you turn it on), and saves the day's top in a markdown file. You run it from the notebooks in `notebooks/` or from the terminal with the `job-helper` command.

The next version, with an API and a web app, is being built: see [`docs/ROADMAP.md`](docs/ROADMAP.md) for the plan and [Web app](#web-app-next-version) to start what exists today. The rest of this page describes the current tool, whose output is in Spanish.

## Requirements

- [uv](https://docs.astral.sh/uv/). The project pins Python 3.12 in `.python-version`; uv downloads it if you do not have it.
- Docker with Docker Compose, for Ollama. Ollama installed natively also works.
- Google Chrome installed. The project uses your Chrome, not Playwright's Chromium.
- Only to use Claude: a Claude API key, which is pay per use. Ollama is still needed for the semantic memory.

The current tool does not need Node. The [web app](#web-app-next-version) does.

## Web app (next version)

It opens on Jobs, which shows the offers that a search saved for a profile: read them, follow their links to the source, filter them and mark what you did with each one ([how to use it](docs/USAGE.md#jobs-page-v2)). It also works with CVs and search profiles. It lists the saved CVs, imports a `.md` file or starts an empty form, and lets you review, edit and save. It also creates and edits search profiles, each of which needs a saved CV. It deletes a whole CV or search profile for good; a CV that a profile uses is not deleted, and the profiles that use it are named. The CVs and profiles go to the API on your machine, and a search sends only the titles, synonyms and places of a profile to Himalayas and Jobicy. It needs uv, Postgres 17, Node 24, pnpm 12 and `make`. Create the databases, the tables and `DATABASE_URL` first, as [`docs/COMMANDS.md`](docs/COMMANDS.md#api-and-database-v2) explains. Then, from the root of the repository:

```bash
make install
```

```bash
make dev
```

Open `http://localhost:3100`. The first `make dev` and each build download the three fonts of the web app from Google, so they need network. Ctrl+C stops the API and the web app. `make install` also downloads the Chromium that the tests of the web app use; the current tool still uses your own Chrome.

The API can run a search of a saved profile, which reads job offers from Himalayas and Jobicy and saves them. The web app cannot start one yet: [start it from the API](docs/USAGE.md#searches-in-the-api-v2). Both services receive your job titles, their synonyms and the places where you search, and nothing else: no CV, name, profile name, work country or "what I am looking for". They also see the address of your machine, as any website does. What each one allows and how long a search takes is in [`docs/ROADMAP.md`](docs/ROADMAP.md#himalayas-and-jobicy-checked-on-2027-01-01).

## Getting started

All the Python code is in `backend/`. Run every command from here to the end of this page from that folder; the paths also start there.

```bash
cd backend
```

### 1. Python environment

```bash
uv sync
```

### 2. Ollama

```bash
docker compose up -d
```

This starts the `ollama/ollama` version pinned in `docker-compose.yml`, published only on `127.0.0.1:11434`. The models are stored in `~/.ollama`, which is mounted in the container.

Download the model `qwen3.5:9b`, the value of `OLLAMA_MODEL` in `.env.example`, and `nomic-embed-text`, the embedding model for the semantic memory. The daily run does not start without `nomic-embed-text`. With the container:

```bash
docker compose exec ollama ollama pull qwen3.5:9b
docker compose exec ollama ollama pull nomic-embed-text
```

With native Ollama, without the container:

```bash
ollama pull qwen3.5:9b
ollama pull nomic-embed-text
```

On macOS, Docker has no access to the GPU and the model can be slow: use native Ollama. It listens on the same `http://127.0.0.1:11434`, so `OLLAMA_BASE_URL` does not change. The container and native Ollama cannot run at the same time: to use the native one, do not start the container, or stop it with `docker compose down`.

### 3. Environment variables

```bash
cp .env.example .env
```

| Variable | Example value | Purpose |
| --- | --- | --- |
| `MODEL_PROVIDER` | `ollama` | Provider of the model that scores and tailors: `ollama` (default, local) or `claude` (paid API). |
| `CLAUDE_MODEL` | `claude-haiku-5-5` | Claude model; `claude-sonnet-5-6` is useful to compare. Only with `claude`. |
| `ANTHROPIC_API_KEY` | `<your-api-key>` | Claude API key. It goes only in `.env`; the example value is a placeholder. Only with `claude`. |
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | Address of Ollama. |
| `OLLAMA_MODEL` | `qwen3.5:9b` | Model that scores the offers. |
| `CHROME_CDP_URL` | `http://127.0.0.1:9222` | Address of Chrome's remote debugging. |
| `LANGSMITH_TRACING` | `true` | Turns on LangSmith traces. With `false`, nothing is sent. |
| `LANGSMITH_ENDPOINT` | `https://eu.api.smith.langchain.com` | Address of LangSmith, in its EU region. |
| `LANGSMITH_API_KEY` | `<your-api-key>` | LangSmith key. The example value is a placeholder, not a key. |
| `LANGSMITH_AGENT_ID` | `job-helper` | LangSmith agent that receives the traces. It goes together with `LANGSMITH_AGENT_ENVIRONMENT`: if only one is set, the SDK shows a warning and does not trace ([documentation](https://docs.langchain.com/langsmith/log-traces-to-agent)). |
| `LANGSMITH_AGENT_ENVIRONMENT` | `local` | Environment of that agent in LangSmith. |
| `DATABASE_URL` | `postgresql://localhost/job_helper` | Postgres database of the v2 API. The daily search does not use it. |

The v2 API needs Postgres 17. Its setup is in [`docs/COMMANDS.md`](docs/COMMANDS.md#api-and-database-v2).

If `MODEL_PROVIDER` or an Ollama or Chrome variable is missing from `.env`, the example value is used. A variable already set in the process environment takes priority over the one in `.env`. `.env` is not in git. The repository root can have another `.env`, used only by the delivery workflow for its own variables.

#### Use Claude (optional)

In `.env`, set `MODEL_PROVIDER=claude` and put your key in `ANTHROPIC_API_KEY`. The same provider is used for the daily run and for `tailor`. Before starting, both check that the key is there, that the model exists and that the API responds. If Claude fails (key, balance, spending or request limit), you get an error and the run does not switch to Ollama.

> **Data notice.** With `claude`, your data leaves the machine for Anthropic, and the daily run and `tailor` tell you so.
>
> - **What is sent:** when scoring, the offer, your criteria and your profile; with `tailor`, the saved extract of the offer and the content of the master CV, without the name or contact header. The text of the offers can include names of third parties, such as recruiters, which are sent too.
> - **Deletion:** job-helper has no way to ask Anthropic to delete what was sent.
> - **How long it is kept:** up to 30 days, and up to 2 years if an automatic system flags the content, with the exceptions in Anthropic's policy.
> - **Training:** it is not used for training unless you send feedback or expressly allow it.
> - **Transfer:** Anthropic's safeguards are not verified.

> **Tracing notice.** With `LANGSMITH_TRACING=true` and a real key in `LANGSMITH_API_KEY`, LangChain and LangGraph send every run to LangSmith's EU cloud, and with it your profile, your criteria and the text of the offers. If the key is missing, empty or the placeholder `<your-api-key>`, the run turns tracing off and shows a warning that names the variable, without its value. To send nothing even if you have a key, set `LANGSMITH_TRACING=false` in `.env`. `job-helper tailor` turns tracing off while it runs and tells you: nothing from the master CV, the letter or the offer goes to LangSmith, and at the end the variable returns to its previous value.

### 4. Profile, criteria and documents

```bash
mkdir -p config
cp templates/profile.example.md config/profile.md
cp templates/criteria.example.yaml config/criteria.yaml
cp templates/master_cv.example.md config/master_cv.md
cp templates/cv_template.example.tex config/cv_template.tex
cp templates/cover_letter_template.example.md config/cover_letter_template.md
```

Replace the content with your profile and your search criteria. Only `job-helper tailor` uses the last three files, to adapt the CV and the letter to an offer (see [`docs/USAGE.md`](docs/USAGE.md#adaptar-documentos-a-una-oferta)); skip them if you will not use it. `config/` and `data/` are not in git. [`docs/CONFIGURATION.md`](docs/CONFIGURATION.md) explains each file.

### 5. Chrome and the LinkedIn session

```bash
scripts/start-chrome.sh
```

This opens your Google Chrome with remote debugging on port 9222 and a dedicated profile, separate from your usual one. Optional variables:

| Variable | Default | Purpose |
| --- | --- | --- |
| `CHROME_BIN` | `/Applications/Google Chrome.app/Contents/MacOS/Google Chrome` | Path of the Chrome executable. It has to point to the binary, not to the `.app` folder. |
| `CHROME_PROFILE_DIR` | `$HOME/.job-helper/chrome-profile` | Folder of the dedicated profile. It is created if it does not exist. |

In the window that opens, log in to LinkedIn by hand. The project never logs in for you or launches Playwright's Chromium: it connects to this Chrome through CDP. The session stays saved in the dedicated profile.

Set LinkedIn's interface to English. The adapter finds the search box, and reads the labels of the cards and the detail, by their English text. In another language, the search does not find its box, and the workplace, seniority, contract type and employee range are not read.

> **Warning.** Automating LinkedIn goes against its terms of use and can lead to restrictions on the account. The project does it at low volume, with the limits and pace in `criteria.yaml` and a session started by hand, and the person who runs it is responsible for its use.

## Run the daily search

Once the setup is done, the daily run and the subcommands are started from the terminal or from the notebooks in `notebooks/`. [`docs/USAGE.md`](docs/USAGE.md) explains how to start each task, which cells and variables you edit in each notebook, the exit codes and what each run leaves behind. The list of commands is in [`docs/COMMANDS.md`](docs/COMMANDS.md#ejecutar).

## When something fails

| Code | What to do |
| --- | --- |
| `CONFIG_NOT_FOUND`, `INVALID_CRITERIA` | Copy the templates from step 4, or fix the field that the error names. |
| `UNKNOWN_MODEL_PROVIDER` | Fix `MODEL_PROVIDER` in `.env`. |
| `SCORER_UNAVAILABLE` | With `ollama`, start Ollama and download `OLLAMA_MODEL`. With `claude`, check what the error says: key, model, connection, balance or limits. |
| `BROWSER_UNAVAILABLE` | Run `scripts/start-chrome.sh`. |
| `LOGIN_REQUIRED` | Log in to LinkedIn by hand in that Chrome and start the daily run again. |
| `RUN_BLOCKED` | LinkedIn showed a sign of risk and the daily run is blocked. Check LinkedIn by hand and delete `data/run-block`. |
| `PAGE_STRUCTURE` | LinkedIn may have changed the page. Check that its interface is in English. |

Every code, with its cause, is in [`docs/USAGE.md`](docs/USAGE.md#errores).

## Documentation

- [`docs/ROADMAP.md`](docs/ROADMAP.md): the next version: decisions, architecture, deliveries and status.
- [`docs/CONSTITUTION.md`](docs/CONSTITUTION.md): goal, scope, principles and personal data.
- [`docs/CONFIGURATION.md`](docs/CONFIGURATION.md): reference for `criteria.yaml`.
- [`docs/USAGE.md`](docs/USAGE.md): notebooks, terminal, subcommands, results and errors.
- [`docs/COMMANDS.md`](docs/COMMANDS.md): environment, run and quality commands.
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md): layers, boundaries, errors and operation names.
- [`docs/STYLE.md`](docs/STYLE.md): language, code, tests and documents.
- [`docs/DESIGN.md`](docs/DESIGN.md): how the web app looks and behaves.

Some of these documents are still in Spanish. They are translated when v2 rewrites them.

## Development with agents

AI agents follow the rules in [`AGENTS.md`](AGENTS.md). The delivery workflow comes from an APM package (`venturars/delivery-workflow`, declared in `apm.yml`): `apm install` puts its skills and agents in the repository, and `/delivery-workflow` takes a task from the issue to the pull request. The way of working, simple mode, is set in [AGENTS.md](AGENTS.md#how-we-work): one task at a time in `staging`. The quality commands are in [`docs/COMMANDS.md`](docs/COMMANDS.md#calidad).
