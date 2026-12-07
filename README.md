# LLM Briefing Bot Template — local starter

A generalized subset of an existing briefing pipeline: local RSS/Atom intake, optional local PDF extraction, JSON analysis adapter, evidence-ID checks, Jinja2 HTML rendering, and a 21-day concept cooldown.

## Install and run

Python 3.10+ in an isolated environment.

    python -m pip install -r requirements.txt
    python -m unittest discover -s tests -v
    python briefing.py --rss examples/feed.xml --concepts examples/concepts.json --date 2026-01-22 --output example.html

Use a new output path. The default CLI only reproduces source excerpts, not LLM analysis. It does not make network requests or send messages. For optional local PDF extraction install pypdf. The library's build_brief accepts a caller-owned analysis function receiving the parsed feed items and extracted PDF text. The callback must return JSON/list records with an eligible source ID and analysis. PDF evidence IDs and PDF-specific analysis are not implemented; PDF text is only optional context. The caller is responsible for verifying analysis and source rights.

The delivery function is disabled by default. A caller can supply an explicit adapter for a service such as Telegram. This starter does not bundle a Telegram client, real model connector, retries, scheduled jobs, AWS services, production prompts or data. Concept history is provided by the caller as JSON and is not automatically persisted.

RSS and PDF inputs must be locally obtained and authorized. Treat input content as untrusted. Do not send confidential documents to external adapters. Only fictional samples are included.

MIT.
