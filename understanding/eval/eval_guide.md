# The `eval/` folder: a beginner’s guide

## 1. What is this?

This folder is a **test harness for a RAG application**, here a Kubernetes operations assistant. It asks the app a fixed set of questions, collects the answers, scores them and writes a report.

Unit tests check exact outputs (`2 + 2 == 4`). An AI answer is worded differently each time, so instead we **score its quality** and compare scores between configurations. The goal is to answer questions such as “does adding a reranker actually help?”

### What is a test harness?

A **test harness** is the code and data set up around a system to run it automatically under controlled conditions, collect what it produces, and check or score the results. The system being tested is often called the *system under test*. Here, that is your RAG application.

| Part | What it does | In this folder |
|---|---|---|
| Test inputs | The cases to run, with expected results | `seed_questions.yaml`, `schema.py` |
| Driver | Feeds each input to the system | `run_ragas.py`, `invokers.py` |
| Checks | Judge the output | `ragas_adapter.py`, `post_checks.py` |
| Report | Summarises the results | `reporting.py` |

`profiles.py` supplies the configuration, so the same questions can be run with different features switched on.

### Words you need first

| Term | Plain meaning |
|---|---|
| **RAG** (Retrieval-Augmented Generation) | Find relevant document pieces, then have an LLM answer using them |
| **Chunk / context** | A small piece of a document that was retrieved |
| **Golden** | A hand-written test case: a question plus what a good result looks like |
| **Dense search** | Search by meaning, using embeddings (lists of numbers representing text) |
| **Sparse search** | Search by words, good for exact tokens such as `ErrImagePull` |
| **Hybrid search** | Dense and sparse results combined |
| **Rerank** | A second model re-orders the retrieved chunks by relevance |
| **HyDE** | The LLM drafts a hypothetical answer, and that draft is used to search |
| **CRAG** (Corrective RAG) | Grades the retrieved chunks and, if they are poor, corrects course (for example, by searching the web) |
| **Self-reflective RAG** | The system critiques its answer and tries to improve it |
| **Text2SQL** | Turning a question into a database query |

> The word **hybrid** means two different things here. As a *search mode* it is dense + sparse. As a question *intent* it is documents + SQL database.

## 2. Folder structure

```text
eval/
├── run_ragas.py          # Entry point: you run this
├── schema.py             # Defines and validates a test question
├── seed_questions.yaml   # The 40 test questions
├── profiles.py           # Feature on/off presets
├── invokers.py           # Calls your application
├── ragas_adapter.py      # Calls the RAGAS scoring library
├── post_checks.py        # Simple rule-based checks
├── reporting.py          # Averages and prints results
└── results/              # JSON reports, created at run time
```

The folder also depends on code **outside** it, which this guide has not inspected: `app.config`, `app.models` and `app.services.rag_service`.

### How the pieces connect

```mermaid
flowchart TD
    CLI["Command line"] --> RUN["run_ragas.py<br/>orchestrator"]
    YAML[("seed_questions.yaml")] --> SCHEMA["schema.py<br/>load and validate"]
    SCHEMA --> RUN
    PROF["profiles.py<br/>feature flags"] --> RUN
    RUN --> INV["invokers.py<br/>ask the question"]
    INV <--> APP["Your RAG app<br/>app.services.rag_service"]
    INV -. "unsupported or missing key" .-> SKIP["skipped list"]
    RUN --> RAGAS["ragas_adapter.py<br/>LLM-judged scores"]
    RUN --> CHECK["post_checks.py<br/>forbidden words, sources"]
    RAGAS --> REP["reporting.py<br/>aggregate and print"]
    CHECK --> REP
    SKIP --> REP
    REP --> TERM["Terminal table"]
    RUN --> JSON[("results/*.json")]
```

### The life of one run

1. Read your command-line options.
2. Load the questions and reject the file if it is malformed.
3. Ask the app each question, one at a time, using the chosen profile.
4. Score all the answers together with RAGAS.
5. Run the rule-based checks on each answer.
6. Save a JSON report, then print a table.

## 3. How to run it

Run from the **project root** (the parent of `eval/`), because imports and default paths assume it.

```bash
python -m eval.run_ragas --profile naive
python -m eval.run_ragas --profile hybrid+rerank
python -m eval.run_ragas --profile all --filter hyde --output eval/results/hyde.json
```

You need the project’s dependencies installed (including `ragas`, `datasets`, `langchain-openai`, `pydantic` and `pyyaml`), your document index populated, and an OpenAI API key in the app settings. Web questions also need `TAVILY_API_KEY`. Each run calls paid APIs, both to answer and to grade.

| Option | Default | Meaning |
|---|---|---|
| `--profile` | required | Which feature preset to test |
| `--questions` | `eval/seed_questions.yaml` | Which question file to use |
| `--filter` | none | One feature, plus the `baseline` questions |
| `--mode` | `service` | `api` is listed but not implemented yet |
| `--output` | timestamped file | Where to save the JSON report |

## 4. `run_ragas.py`: the orchestrator

**Job:** connect all the other files. It contains no scoring logic of its own.

- It looks up the flags for your profile and loads the questions.
- It calls the invoker for each question. A `SkippedIntent` or **any other error** puts the question in `skipped`, and the run continues.
- It builds a row per answer. `ground_truth`, the “correct answer” given to RAGAS, is the golden keywords joined with commas.
- It attaches the scores and checks, then writes the report.

**Beginner tip:** read `main()` first. It is the map of the whole system.

## 5. `schema.py`: the rules for a question

**Job:** catch mistakes in the YAML *before* you spend money on API calls. It uses Pydantic, a library that checks data against declared types.

| Field | Rule | Used by the runner? |
|---|---|---|
| `id` | Format `q-001`, unique | Yes |
| `question` | Not empty | Yes |
| `intent` | `rag`, `sql`, `hybrid`, `web_fallback` | Yes |
| `golden_sources` | At least one | Yes, for source overlap |
| `golden_answer_keywords` | At least one | Yes, as the RAGAS reference |
| `demonstrates_feature` | One of the allowed labels | Yes, for filtering |
| `expected_baseline` | `pass` or `fail` | **No**, documentation only |
| `expected_with_feature` | Must be `pass` | **No**, documentation only |
| `notes` | Required text | **No**, documentation only |
| `forbidden_keywords` | Optional list | Yes |

`load_goldens()` also rejects duplicate IDs and warns about labels with no questions. With the current file, expect a warning for `sparse`, `dense` and `security`.

The `check_expected_with_feature` validator is redundant, since the type `Literal["pass"]` already enforces the rule.

## 6. `seed_questions.yaml`: the test data

**Job:** hold the 40 goldens. Example:

```yaml
- id: q-001
  question: "What is a Pod in Kubernetes?"
  intent: rag
  golden_sources: [pods.html]
  golden_answer_keywords: [pod, container, namespace]
  demonstrates_feature: baseline
  expected_baseline: pass
  expected_with_feature: pass
  notes: "Direct keyword match."
```

| Feature | Count | What it probes |
|---|---|---|
| `baseline` | 4 | Easy questions that basic search should handle |
| `hybrid` | 5 | Exact terms and multiple documents |
| `rerank` | 5 | Picking the best chunk among similar ones |
| `hyde` | 5 | Everyday wording that differs from the documents |
| `crag` | 4 | Questions outside the documents |
| `self_rag` | 4 | Vague questions |
| `sql` | 5 | Database questions |
| `hybrid_rag_sql` | 4 | Documents and database together |
| `wild` | 4 | Mixed cases, including one security check |

By intent: 27 `rag`, 4 `web_fallback`, 5 `sql`, 4 `hybrid`. Some section comments in the YAML still say “4 goldens” where there are now 5.

**To add a question:** copy an entry, give it a new ID, and check that the source document really exists in your index.

## 7. `profiles.py`: the experiment settings

**Job:** name each combination of features, so runs can be compared fairly. All use `top_k: 5` (return five chunks).

| Profile | Search | HyDE | Rerank | CRAG | Self-reflect |
|---|---|:-:|:-:|:-:|:-:|
| `naive` | dense | | | | |
| `sparse_only` | sparse | | | | |
| `hybrid` | hybrid | | | | |
| `hybrid+rerank` | hybrid | | ✓ | | |
| `hybrid+rerank+hyde` | hybrid | ✓ | ✓ | | |
| `hybrid+rerank+crag` | hybrid | | ✓ | ✓ | |
| `all` | hybrid | ✓ | ✓ | ✓ | ✓ |

Change one thing at a time when comparing. Self-reflection appears only in `all`, alongside everything else, so its effect cannot currently be isolated. Adding a `hybrid+rerank+self_reflective` profile would fix that.

## 8. `invokers.py`: the bridge to your app

**Job:** ask the app a question and return the answer **and** the retrieved chunks.

- `Invoker` is an *abstract base class*: a contract saying every invoker must have an `invoke()` method. A future HTTP invoker can plug in without changing the runner much.
- `ServiceInvoker` calls the app’s Python function directly, with caching disabled so old answers are not reused.
- `SkippedIntent` means “cannot test this here”, which is different from “answered wrongly”.

Service mode supports only `rag` and `web_fallback`. **The 9 `sql` and `hybrid` questions are always skipped.** So at most 31 of 40 are scored, or 27 without a Tavily key.

## 9. `ragas_adapter.py`: the quality scores

**Job:** convert rows into the column names RAGAS expects and run four metrics. An LLM acts as the judge. Scores usually run from 0 to 1, and higher is better.

| Metric | Question it asks | If low, look at |
|---|---|---|
| `faithfulness` | Is the answer supported by the chunks? | Hallucination, the prompt |
| `context_precision` | Are useful chunks ranked near the top? | Ranking, reranker |
| `context_recall` | Do the chunks cover the reference? | Retrieval, chunking, search mode |
| `answer_relevancy` | Does the answer address the question? | Prompt, question handling |

| Our name | RAGAS column |
|---|---|
| `question` | `user_input` |
| `answer` | `response` |
| `contexts` | `retrieved_contexts` |
| `ground_truth` | `reference` |

The grader model comes from `settings.llm_model_grader`. RAGAS changes its API between releases, so pin the version in your dependencies.

## 10. `post_checks.py`: rule-based checks

**Job:** cheap, repeatable checks that need no LLM.

`forbidden_keywords_check` fails an answer that contains a banned term, ignoring case. It matches substrings, so a safe sentence such as “never share your kubeconfig” also fails. Only `q-033` defines banned terms. The harness does not inject any malicious document itself, so a pass alone does not prove resistance to prompt injection.

`source_overlap` reports the share of expected files that were cited. Paths and extensions are ignored: if one of `pods.html` and `services.html` is cited, the score is `0.5`. It also means `pods.html` and `pods.pdf` count as the same file. Web questions expect `tavily_web`, so they will score 0 if the app returns URLs instead.

## 11. `reporting.py`: the summary

**Job:** `aggregate()` averages each metric and counts forbidden-word violations. `print_table()` prints a Markdown table.

Source overlap is saved in the JSON but **not shown** in the table or averaged.

Illustrative output (made-up numbers):

```text
| id    | feature  | faith | ctx_prec | ctx_recall | ans_rel | forbidden |
| q-001 | baseline | 0.95  | 0.88     | 1.00       | 0.91    | OK        |
```

## 12. Known pitfalls and suggested fixes

These come from reading the code; nothing was run against your app.

| Priority | Problem | Why it matters | Suggested fix |
|---|---|---|---|
| High | Reference answer is just a keyword list | `context_precision` and `context_recall` become less reliable | Add a full-sentence `reference_answer` field |
| High | Crashes inside a question are recorded as skips | A broken profile can show *better* averages because hard questions vanished | Report errors separately and exit non-zero |
| High | RAGAS can return `NaN` for a failed score, and only `None` is filtered | One `NaN` turns the average into `nan` and makes the JSON non-standard | Filter with `math.isnan` |
| Medium | Missing metrics print as `0.00`; a `None` value crashes the table | “Not measured” looks like “terrible” | Print `n/a` |
| Medium | Answers are saved only after scoring | A RAGAS crash loses all collected answers | Save the answers first |
| Medium | Nothing decides pass or fail | `expected_baseline` is never verified | Set score thresholds and compare |
| Low | A mistyped `--filter` is accepted | You silently run only `baseline` | Restrict it with `choices` |
| Low | Unknown YAML fields are ignored | A typo in `forbidden_keywords` disables the check | Set Pydantic `extra="forbid"` |

**Before comparing profiles:** check that each run scored the **same question IDs**. Also expect small score differences between identical runs, because both the app and the judge use LLMs. Repeat runs before trusting a small gain.

## 13. Suggested reading order

`seed_questions.yaml` → `schema.py` → `profiles.py` → `run_ragas.py` → `invokers.py` → `ragas_adapter.py` → `post_checks.py` → `reporting.py`
