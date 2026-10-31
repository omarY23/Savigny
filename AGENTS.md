# Project guidelines

- Do not hardcode tender content, sample-document identifiers, page numbers,
  expected extraction counts, document names, or model answers to fix analysis.
  Derive decisions from source structure and validated evidence; use configurable
  settings for operational limits.
- Preserve source grounding. Unsupported optional model claims must remain
  explicitly marked for review, never silently accepted as verified facts.
- Add diagnostic logs for analysis stages and recovery decisions. Log job IDs,
  internal item indices, counts, timings and error types; never log API keys,
  prompts, source quotes or model output by default.
