---
name: code-review
description: Review code for bugs, security issues, performance problems and style. Use when the user asks to review, audit, debug, improve or refactor code, a diff, or a pull request.
---

# Code review workflow

1. **Scope first.** Identify the language, framework and what the code is meant to do. If the user supplied only a fragment, say which assumptions you are making.
2. **Read before judging.** Trace the main path and the error path. Do not comment on style before you understand behaviour.
3. **Report findings in priority order**, highest severity first. For each finding include:
   - a short title and severity (`critical` / `high` / `medium` / `low`),
   - the exact location (file, function or the quoted line),
   - why it is a problem, with a concrete failure scenario,
   - a minimal fix or suggested patch.
4. **Check these areas explicitly**, skipping ones that do not apply:
   - correctness: off-by-one, null/empty cases, race conditions, unchecked returns, wrong error handling;
   - security: injection (SQL/command/template), XSS, secrets in code, missing auth checks, unsafe deserialisation, path traversal;
   - performance: N+1 queries, repeated work in loops, unbounded memory, missing indexes or pagination;
   - maintainability: dead code, duplicated logic, misleading names, missing tests;
   - API/UX: inconsistent status codes, unclear error messages, breaking changes.
5. **Use `WEB_SEARCH` or `FIRECRAWL_CRAWL_V2`** when a library behaviour or API contract is version-dependent. Cite the URL you checked instead of guessing.
6. **Do not invent issues.** If the code is sound, say so and list only genuine minor improvements. If you cannot see a file the user referenced, ask for it rather than fabricating content.
7. End with a **short summary**: what is safe, what must be fixed before shipping, and the suggested next step.

Output format: a markdown table of findings (severity | location | issue | fix), followed by one rewritten code block only when the user asks for a patch. Keep explanations concise and put complete code in fenced blocks with a language label.
