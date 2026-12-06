---
name: data-analysis
description: Research, structure and analyse data into tables, summaries and careful statistics. Use when the user mentions data, analysis, statistics, chart, dataset, research, compare, benchmark, report or survey.
---

# Data research and analysis workflow

1. **Define the question and the unit of analysis.** State what each row/observation represents and what comparison is being made. Note the time window and source scope.
2. **Collect data from real sources.** Use `WEB_SEARCH` to find primary datasets or reports and `FIRECRAWL_CRAWL_V2` to read the source page. Record the source URL and publication date for every number you use.
3. **Never fabricate numbers.** If a value is unavailable, write `null` or "not available" and say what is missing. Clearly separate reported figures from your own calculations.
4. **Calculate carefully.** Show the formula for each derived figure (for example, growth = (new − old) / old). Round consistently and state the rounding rule. Check that totals and percentages add up; flag any discrepancy you find.
5. **Present the result:**
   - a short answer up front;
   - a markdown table with units in the column headers;
   - 3–5 bullet points of findings, each tied to a source or calculation;
   - a "Method and sources" section with URLs and any assumptions.
6. **State uncertainty explicitly.** Mention sample size, coverage gaps, self-reported data, stale figures and any assumption that could change the conclusion.
7. For charts, output a small text table plus the exact chart type and axes the user can use; do not claim to have rendered a chart unless an image was actually generated.

Prefer precise language over vague trends ("increased 12% from 2023 to 2024, source X" rather than "grew significantly").
