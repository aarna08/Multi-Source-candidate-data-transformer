# Multi-Source Candidate Data Transformer

Ingests candidate data from multiple heterogeneous sources, normalises it, merges across sources into a single canonical profile, and emits schema-valid JSON — with full provenance and optional runtime output projection.

---

## Quick Start

```bash
# 1. Create and activate a virtual environment
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run with sample inputs (default schema)
python cli.py \
  --source csv:sample_inputs/candidate.csv \
    --source ats_json:sample_inputs/ats.json \
      --source resume:sample_inputs/resume.txt \
        --source notes:sample_inputs/recruiter_notes.txt \
          --out output/default_output.json

          # 4. Run with a custom config (minimal projection)
          python cli.py \
            --source csv:sample_inputs/candidate.csv \
              --source ats_json:sample_inputs/ats.json \
                --config sample_configs/minimal.json \
                  --out output/minimal_output.json
                  ```

                  ---

                  ## CLI Reference

                  ```
                  python cli.py [OPTIONS]

                  Options:
                    -s, --source TEXT    Source spec as TYPE:VALUE. Repeatable.
                                           Types: csv | ats_json | github | resume | notes
                                             -c, --config PATH    JSON output-config file (optional)
                                               -o, --out PATH       Output file (default: stdout)
                                                 --candidate-id TEXT  Override auto-generated candidate_id
                                                   --pretty / --compact Pretty-print JSON (default: pretty)
                                                     --help
                                                     ```

                                                     ### Source type examples

                                                     | Type        | Example value                          |
                                                     |-------------|----------------------------------------|
                                                     | `csv`       | `sample_inputs/candidate.csv`          |
                                                     | `ats_json`  | `sample_inputs/ats.json`               |
                                                     | `github`    | `janedoe` or `https://github.com/janedoe` |
                                                     | `resume`    | `sample_inputs/resume.txt` (or `.pdf`, `.docx`) |
                                                     | `notes`     | `sample_inputs/recruiter_notes.txt`    |

                                                     For GitHub, set `GITHUB_TOKEN` env var to avoid rate limiting:
                                                     ```bash
                                                     export GITHUB_TOKEN=ghp_...
                                                     python cli.py --source github:janedoe ...
                                                     ```

                                                     ---

                                                     ## Output Configs

                                                     Configs live in `sample_configs/`. Three are provided:

                                                     | File                       | Description                              |
                                                     |----------------------------|------------------------------------------|
                                                     | `minimal.json`             | name, email, phone, skills only          |
                                                     | `full_with_provenance.json`| All fields + provenance trail            |
                                                     | `omit_missing.json`        | Full profile, missing fields omitted     |

                                                     ### Config schema

                                                     ```json
                                                     {
                                                       "fields": [
                                                           {
                                                                 "path": "output_key",
                                                                       "from": "canonical_path",   // optional; defaults to path
                                                                             "type": "string|string[]|number|boolean",
                                                                                   "required": true,
                                                                                         "normalize": "E164|canonical"
                                                                                             }
                                                                                               ],
                                                                                                 "include_confidence": true,
                                                                                                   "include_provenance": false,
                                                                                                     "on_missing": "null|omit|error"
                                                                                                     }
                                                                                                     ```

                                                                                                     **Path syntax:** `full_name`, `emails[0]`, `phones[0]`, `skills[].name`, `experience[0].company`

                                                                                                     ---

                                                                                                     ## Default Output Schema

                                                                                                     ```
                                                                                                     candidate_id       string          — SHA-256 of primary email (deterministic)
                                                                                                     full_name          string
                                                                                                     emails             string[]
                                                                                                     phones             string[]        — E.164 format
                                                                                                     location           {city, region, country}  — country: ISO-3166 alpha-2
                                                                                                     links              {linkedin, github, portfolio, other[]}
                                                                                                     headline           string | null
                                                                                                     years_experience   number | null
                                                                                                     skills             [{name, confidence, sources[]}]  — canonical names
                                                                                                     experience         [{company, title, start, end, summary}]  — dates: YYYY-MM
                                                                                                     education          [{institution, degree, field, end_year}]
                                                                                                     provenance         [{field, source, method}]
                                                                                                     overall_confidence number          — 0–1
                                                                                                     ```

                                                                                                     ---

                                                                                                     ## Running Tests

                                                                                                     ```bash
                                                                                                     source .venv/bin/activate
                                                                                                     python -m pytest tests/ -v
                                                                                                     ```

                                                                                                     57 tests cover normalizers, each extractor, merger logic (confidence/dedup/provenance), projector (all on_missing modes, field remapping, type coercion), and end-to-end pipeline (default schema, custom configs, malformed input, determinism).

                                                                                                     ---

                                                                                                     ## Sample Output

                                                                                                     `output/default_output.json` — full canonical profile from all 4 local sources  
                                                                                                     `output/minimal_output.json` — minimal projection (name, email, phone, skills)  
                                                                                                     `output/provenance_output.json` — all fields + provenance  
                                                                                                     `output/omit_missing_output.json` — missing fields omitted

                                                                                                     ---

                                                                                                     ## Architecture

                                                                                                     ```
                                                                                                     cli.py
                                                                                                       └─ src/pipeline.py          # Orchestrator: dispatch → extract → merge → project → validate
                                                                                                              ├─ src/extractors/     # Per-source extractors → RawRecord
                                                                                                                     │    ├─ csv_extractor.py
                                                                                                                            │    ├─ ats_extractor.py
                                                                                                                                   │    ├─ github_extractor.py
                                                                                                                                          │    ├─ resume_extractor.py   (PDF, DOCX, TXT)
                                                                                                                                                 │    └─ notes_extractor.py
                                                                                                                                                        ├─ src/merger.py        # RawRecord[] → CandidateProfile
                                                                                                                                                               ├─ src/projector.py     # CandidateProfile + config → output dict
                                                                                                                                                                      ├─ src/validator.py     # output dict + config → validation errors
                                                                                                                                                                             ├─ src/normalizers/     # phone (E.164), date (YYYY-MM), location (ISO), skills (canonical)
                                                                                                                                                                                    └─ src/models.py        # Pydantic models
                                                                                                                                                                                    ```

                                                                                                                                                                                    ### Key design decisions

                                                                                                                                                                                    1. **Strict separation between canonical record and projection.** `CandidateProfile` is immutable after merging; the projector only reshapes it for output. Adding a new output format never touches extraction or merge logic.

                                                                                                                                                                                    2. **Confidence-weighted merge policy.** Each source carries a reliability weight (CSV 0.9, ATS 0.85, resume 0.75, GitHub 0.7, notes 0.5). Scalar fields pick the highest-confidence winner; list fields (emails, skills) take the union. Experience picks the source with the most entries.

                                                                                                                                                                                    3. **Provenance on every field.** Every field in the output traces back to a source name and method string, enabling audits without re-running the pipeline.

                                                                                                                                                                                    4. **Deterministic IDs.** `candidate_id` is a SHA-256 hash of the primary email, so the same candidate always gets the same ID regardless of run order.

                                                                                                                                                                                    5. **Graceful degradation.** Any extractor can return `None` (logged as warning); the pipeline continues with remaining sources. Only if *all* sources fail does it raise.

                                                                                                                                                                                    ### Edge cases handled

                                                                                                                                                                                    - **Missing / empty source file** — extractor returns `None`, pipeline logs and skips.
                                                                                                                                                                                    - **Malformed JSON / unreadable file** — caught, logged, returns `None`.
                                                                                                                                                                                    - **Invalid phone** — `normalize_phone` returns `None`; phone is omitted rather than stored as garbage.
                                                                                                                                                                                    - **"Present" end dates** — mapped to `null` in experience entries, never stored as a string.
                                                                                                                                                                                    - **Skill dedup across sources** — case-insensitive canonical map; confidence boosted per additional source.
                                                                                                                                                                                    - **Conflicting location data** — sub-field fallback fills in city/region/country from different sources.
                                                                                                                                                                                    - **Recruiter email in notes** — pipeline picks up `recruiter@agency.com` as a second email; downstream config using `emails[0]` gets only the primary.

                                                                                                                                                                                    ### Deliberately out of scope

                                                                                                                                                                                    - LinkedIn scraping (terms of service prohibit automated access)
                                                                                                                                                                                    - PDF layout reconstruction beyond text extraction
                                                                                                                                                                                    - Entity resolution across different candidate names
                                                                                                                                                                                    - LLM-based extraction (would break determinism requirement)
                                                                                                                                                                                    