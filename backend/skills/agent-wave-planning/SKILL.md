---
name: agent-wave-planning
description: Break a multi-task project into parallel waves, assign agents and estimate each task. Use when the user asks to plan a project, split work across the CodePilot crew, sequence tasks, or say how long a multi-step job will take.
---

# Multi-agent wave planning

1. **Extract the task list** from the user's request. If the scope is unclear, ask for the deliverables before planning.
2. **Mark dependencies.** For each task note which other tasks must finish first. A task with no unfinished dependency can go in the current wave.
3. **Estimate every task individually** with `ESTIMATE_TASK` (or the `task-estimation` skill). Use `description`, `task_type`, and `review_mode`. Never invent or add up minutes yourself — report the tool outputs.
4. **Assign an agent** from the CodePilot crew: `⚖️ AI Lawyer` for legal/compliance, `📱 AI Social Media` for content, `📊 AI Data Research` for analysis, `🧑‍💻 CodePilot` for code and general work.
5. **Build waves:** wave 1 = all tasks with no dependencies; wave N = tasks whose dependencies are in earlier waves. State that tasks inside a wave are assumed to run in parallel, so the wave duration is the longest estimate in that wave, not the sum.
6. **Present a table**: wave | task | agent | expected minutes | typical range | depends on. Then list the critical path (the chain of waves with the longest estimates).
7. **Add caveats**: estimates are generic uncalibrated priors; parallel execution assumes independent files and no shared bottleneck; review overhead is already included per task. Ask the user for actual durations after execution to calibrate.

If the user asks for a single total, say that a total requires a serial vs parallel assumption and give both: sum of all expected minutes (serial) and sum of wave maxima (parallel). Label both as rough planning figures.
