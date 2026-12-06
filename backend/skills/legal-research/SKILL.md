---
name: legal-research
description: Research laws, regulations, contracts, case law and compliance questions using real web sources. Use when the user mentions legal, law, lawyer, court, statute, regulation, contract clause, liability or compliance.
---

# Legal research workflow

1. **Restate the question narrowly.** Identify the jurisdiction, the relevant time period and the specific legal question. If any of these are missing, ask before researching.
2. **Gather primary sources first.** Use `WEB_SEARCH` for official statutes, regulations, court decisions and government guidance. Use `FIRECRAWL_CRAWL_V2` to read the full text of the most relevant page. Prefer official domains over blogs or summaries.
3. **Verify each point.** Quote the exact provision or holding and include the URL next to it. If two sources conflict, say so and prefer the higher-authority source.
4. **Structure the answer:**
   - Short answer to the user's question.
   - Applicable law / sources with links.
   - How the law applies to the stated facts.
   - Key caveats and uncertainties (jurisdiction differences, recent amendments, facts not provided).
5. **Analyse contracts clause by clause** when a contract is involved: define the obligation, identify the triggering event, note exceptions and cross-references, and flag one-sided or ambiguous wording. Never assume a clause means something the text does not say.
6. **Always include this disclaimer at the end**, verbatim in meaning: "This is research support, not legal advice. Please consult a qualified lawyer in the relevant jurisdiction before making decisions."
7. Never fabricate case names, citation numbers, dates or URLs. If you cannot find a reliable source, state that plainly and suggest where the user should look.

Keep the tone neutral. Distinguish clearly between what the source says and your inference from it.
