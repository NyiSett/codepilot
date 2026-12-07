---
name: task-estimation
description: Estimate AI-agent effort, duration and review overhead for a coding or research task. Use when the user asks how long a task will take, to size a task, to compare agent vs human time, or to plan a deadline. Never invent numbers — call ESTIMATE_TASK.
---

# Task estimation workflow

1. **Restate the task clearly.** Capture what the agent must deliver, the scope, constraints, files or APIs involved, and whether review is required. If the description is too vague to size, ask one short clarifying question before estimating.
2. **Classify the task.** Choose a `task_type` (`coding`, `brainstorm`, `research`, `config`, `documentation`, `frontend`, `app_dev`) or leave it on `auto`. Use `research` for investigations with sources/citations, `config` for deploys and CI, `frontend` for UI work.
3. **Call `ESTIMATE_TASK`** with:
   - `description` — the task text (required),
   - `task_type` — from step 2,
   - optional `size_tier` (`xs`–`xl`) if the user already knows the size,
   - optional `review_mode` (`none`, `standard` = +15m, `complex` = +25m, `3-round` = +35m),
   - optional `spec_clarity` (0.3 clear … 1.3 vague), `warm_context` (0.3 warm … 1.15 cold), `agent_fit` (0.9 great … 1.2 poor).
4. **Report the tool result verbatim as the numbers.** Show the expected minutes and the ±1σ typical range, plus the optimistic/pessimistic endpoints. Do not recalculate, round differently, or add numbers of your own.
5. **State the caveat every time:** these are generic priors from `agent-estimate` v0.8, not calibrated to the user's team or model. Token forecasts are explicitly unavailable — never convert minutes into tokens or cost.
6. **Offer calibration.** Ask the user to report actual work minutes after the task. A later estimate should adjust the modifier factors based on that real observation rather than changing the priors secretly.
7. If the user asks for several tasks, call the tool once per task and present a table; do not sum in your head — ask for a planning request if an aggregate is needed (see the `agent-wave-planning` skill).

Output format: the tool's markdown table, one sentence of interpretation, the caveat, and one question asking for the actual duration when the task is done.
