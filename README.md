# CodePilot — Free AI Coding Assistant

A full-stack coding assistant web app. Chat with an AI about code, get syntax-highlighted answers with copy buttons, and switch between **free** AI providers. No paid subscription needed.

## Stack

- **Backend:** Python + FastAPI (streaming SSE API)
- **Frontend:** HTML + CSS + vanilla JavaScript (no build step)
- **Providers:** Pollinations.ai (default, no key), Groq, Google Gemini, or local Ollama

## Quick start

```powershell
cd ai-coding-assistant\backend
python -m pip install -r requirements.txt
python -m uvicorn app:app --host 0.0.0.0 --port 8000
```

Then open **http://127.0.0.1:8000** in your browser. Use `--host 127.0.0.1` instead if you only want local access.

That's it. The default provider (Pollinations) needs no account and no API key.

### Password protection

The app is password protected. Set `CODEPILOT_PASSWORD` and `CODEPILOT_SECRET` in `backend/.env` (see `.env.example`) before starting the server, then restart it. Every page and API route except `/login` and health checks requires the password; a signed session cookie keeps you signed in for 7 days. Use **↪ Sign out** in the sidebar to end the session.

### Use from your phone (same Wi-Fi)

Start the server on all interfaces and allow port 8000 through Windows Firewall (admin required):

```powershell
python -m uvicorn app:app --host 0.0.0.0 --port 8000
New-NetFirewallRule -DisplayName "CodePilot 8000" -Direction Inbound -Protocol TCP -LocalPort 8000 -Action Allow -Profile Any
```

Then open `http://<PC-LAN-IP>:8000` on your phone. Only use this on a trusted network — the rule allows all firewall profiles, so other devices on the same network can reach the app. The password protects access; traffic is still plain HTTP on the LAN. To remove the rule later: `Remove-NetFirewallRule -DisplayName "CodePilot 8000"` (admin).

For a stable address, add a DHCP reservation in your router for this PC's Wi-Fi MAC address.

## Android app (WebView APK)

A minimal native wrapper lives in `android-app/`. It opens `http://<PC-LAN-IP>:8000` inside a WebView, so the same password applies — no password is stored in the APK.

- Built APK: `android-app/app/build/outputs/apk/debug/app-debug.apk`
- Also served for download (after signing in): `http://<PC-LAN-IP>:8000/static/downloads/CodePilot.apk`
- The URL is hardcoded in `app/src/main/java/com/codepilot/android/MainActivity.java` (`APP_URL`) — change it if the PC's LAN IP changes.

To rebuild after an IP or code change:

```powershell
cd android-app
$env:JAVA_HOME = ((Get-Command java).Source | Split-Path -Parent | Split-Path -Parent)
& "$env:USERPROFILE\.gradle\wrapper\dists\gradle-8.9-bin\<hash>\gradle-8.9\bin\gradle.bat" assembleDebug --no-daemon
```

To install: sign in on the phone browser, open the APK download URL above, then open the downloaded file and allow "Install unknown apps" for Chrome. With USB debugging you can instead run `adb install app-debug.apk`.

## DeepSeek Harness (MCP tool)

`mcp_server.py` exposes CodePilot as three MCP tools: `codepilot_status`, `codepilot_models`, and `codepilot_chat`. It is registered in DeepSeek Harness via `~/.dsh/cordis.patch.yml` (alongside the existing `browse` MCP client). Restart DeepSeek Harness once to load the new MCP server.

Requirements: the CodePilot server must be running on port 8000, and `CODEPILOT_PASSWORD` must be set in `backend/.env` — the MCP server logs in before each chat call. Check with `codepilot_status` inside Harness.

For clients that ask for an **MCP server URL** (such as Gemini Desktop → Developer Mode → Add MCP Server), run the bridge in HTTP mode and use this URL:

```
http://127.0.0.1:8001/mcp
```

```powershell
cd ai-coding-assistant
$env:CODEPILOT_MCP_TRANSPORT = 'streamable-http'
$env:CODEPILOT_MCP_PORT = '8001'
python mcp_server.py
```

The Desktop `Start CodePilot.bat` shortcut starts both the API server and this HTTP bridge automatically.

## Composio integration

Both Composio products are in use:

- **For You** (your own accounts): Composio CLI at `~/.composio`, logged in for GitHub. Real calls, e.g. `composio execute GITHUB_GET_THE_AUTHENTICATED_USER -d '{}'`.
- **Platform** (inside CodePilot): `backend/composio_integration.py` creates one reusable session for stable user ID `codepilot-local`. Endpoints:
  - `GET /api/composio/status` — key configured?
  - `POST /api/composio/connect` with `{"toolkit":"github"}` — returns a Connect Link
  - `POST /api/composio/execute` with `{"tool":"<TOOL_SLUG>","arguments":{}}` — runs a real tool

Setup: put the project key in `backend/.env.local` as `COMPOSIO_API_KEY=ak_...` (never commit it), and optionally override the user ID with `COMPOSIO_USER_ID`. The app loads both `.env` and `.env.local`. In production, replace `codepilot-local` with the authenticated user's stable ID and persist the session ID for multi-turn reuse.

## Free providers

| Provider | Key required? | Notes |
| --- | --- | --- |
| **Pollinations** (default) | None (key optional) | Works out of the box. Anonymous use is capped at 100 replies/day per server IP; set `POLLINATIONS_API_KEY` (free, from https://enter.pollinations.ai) to lift the cap |
| **Groq** | Free key | Very fast; get one at https://console.groq.com/keys |
| **Gemini** | Free key | Get one at https://aistudio.google.com/app/apikey |
| **Ollama** | None | Fully local; install Ollama and pull a model |

To use a key-based provider: copy `backend/.env.example` to `backend/.env`, add your key, and restart the server — or just paste the key into the sidebar. Keys are kept in memory only and are **not** saved to browser storage.

For Ollama, install it, run `ollama pull llama3.2`, and keep the default `OLLAMA_HOST=http://localhost:11434`. If you see `model '...' not found`, pull that model first.

Free provider model lists change over time. The **Model** field accepts typed-in values, so you can enter a newly released model slug without editing any code. The current anonymous Pollinations model is `openai-fast` (`openai` is an alias). If an upstream returns an error, the real provider message is shown in the chat instead of being hidden.

## Features

- Real-time streaming responses
- **Tool calling in chat:** enable "Use tools (GitHub + Web)" in the sidebar; the assistant can call GitHub tools (profile, list repositories), `WEB_SEARCH` (Bing with Wikipedia fallback), `FIRECRAWL_CRAWL_V2` (full site crawling), and `TINYFISH_MCP_RUN_WEB_AUTOMATION` (click/fill/interact with websites) via Composio, then answer using real results. Firecrawl needs a free `fc-...` API key; TinyFish needs a free account — both are connected through Composio Connect Links, not stored in this repo
- **Task estimation:** the `ESTIMATE_TASK` tool ports the useful parts of `agent-estimate` v0.8 (PERT baselines, size tiers, category priors, modifiers, review overhead) with no extra dependency. Two skills (`task-estimation`, `agent-wave-planning`) turn it into single-task estimates and multi-agent wave plans. Figures are generic uncalibrated priors and are labelled as such
- **Agent Skills:** 32 skills following the open Agent Skills spec — 6 built-in (`code-review`, `legal-research`, `social-post`, `data-analysis`, `task-estimation`, `agent-wave-planning`) plus 26 imported from Adobe's `adobe-for-creativity` plugin (PDF, DOCX/XLSX/PPTX, photo retouching, resize, brand kit, Firefly boards, fonts, video and more). Adobe workflows that need the Adobe MCP connector are adapted with a CodePilot compatibility note and fall back to research, image understanding, guidance and scripts. The model sees a compact catalog and loads full `SKILL.md` instructions on demand via `LOAD_SKILL` (or keyword/slash matching on free models). Add more by creating `backend/skills/<name>/SKILL.md` with `name` and `description` frontmatter; list them at `GET /api/skills`
- **File attachments:** click the 📎 button to attach text/code files (up to 10, ~12k chars each); their contents are added to the chat context
- **Image attachments / understanding:** images can be attached. Reading them works with **no API key** through BlockRun's free vision models (`nvidia/nemotron-3-nano-omni-30b-a3b-reasoning`); optional `GROQ_API_KEY` / `GEMINI_API_KEY` serve as fallbacks only
- **Basic image editing:** the `EDIT_IMAGE` tool resizes, crops, rotates, mirrors, converts to grayscale, adjusts brightness/contrast/saturation/sharpness, creates thumbnails and composes before/after pairs with Pillow. Edited images are rendered inline from `/files/{token}` (in-memory, lost on redeploy). No Adobe account or API key needed
- **Image generation:** the `GENERATE_IMAGE` tool creates images through the free Pollinations image API (no key) and renders them inline in chat
- **Sandbox code execution:** the `EXEC_IN_SANDBOX` tool runs shell commands inside the isolated OpenShell sandbox via an authenticated local bridge (`backend/sandbox_bridge.py`). Set `SANDBOX_BRIDGE_URL` and `SANDBOX_BRIDGE_TOKEN` in Render; without them the tool returns setup instructions. Both are required: the bridge refuses to start without a token, CodePilot refuses to call an unauthenticated bridge, and the URL must be `https://` (loopback `http://` is accepted). The tool never runs a command on its own: the chat shows the exact command with **Run command / Deny** buttons and the call waits for that answer — no answer within 180 seconds counts as a refusal
- **Long-term memory:** sidebar MEMORY panel adds/clears facts stored in `backend/data/memory.json`; the chat can also save facts automatically with the `MEMORY_SAVE` tool, and stored facts are injected into future prompts
- **Scheduled tasks:** sidebar SCHEDULED TASKS panel creates/removes prompts with intervals (1 minute to 1 day); results are stored in `backend/data/tasks.json`. Tasks run only while the server process is awake — a sleeping free-tier host pauses them
- Markdown rendering with syntax-highlighted code blocks, line numbers and one-click copy
- **Regenerate** button on every assistant reply
- Light/dark theme toggle (remembered across visits)
- Sidebar toggle button next to the CodePilot title; top-bar menu also toggles it
- Editable system prompt and optional "code context" (paste code/errors)
- Adjustable temperature
- **Conversation history** — multiple saved conversations in the sidebar HISTORY panel; click to reopen, × to delete. Stored in browser localStorage (`codepilot.sessions.v1`), with automatic migration from the old single-chat format
- **Calm, simple design** — muted colors, softer surfaces and lighter shadows in both dark and light themes
- **Installable PWA** — open in Android Chrome → menu → **Install app / Add to Home screen**. Requires `/manifest.webmanifest`, `/sw.js` and icons (all served by the backend). An in-app ⬇ button appears when Chrome fires `beforeinstallprompt`; Chrome may require a couple of visits before offering install
- **Working steps** — while the assistant replies, a collapsible **Working…** panel shows the real actions taken: thinking, which agent was picked, reading attachments, recalling memory, choosing tools, calling each tool, reading results and writing the answer. No raw chain-of-thought is exposed — only actual operations
- **Crew / orchestra** — select an agent in the sidebar: 🧭 Orchestrator (auto), 🧑‍💻 CodePilot, ⚖️ AI Lawyer, 📱 AI Social Media, 📊 AI Data Research. Each persona has its own system prompt and tool allowlist. Auto mode routes by keywords and reports the chosen agent as a working step. `GET /api/agents` lists them
- Markdown export and responsive mobile layout

## API

- `GET /api/health` — server check
- `POST /api/login` — password check, sets the session cookie
- `POST /api/logout` — clears the session cookie
- `GET /api/composio/status`, `POST /api/composio/connect`, `POST /api/composio/execute`
- `GET /api/providers` — available providers/models and key status
- `POST /api/chat` — streaming chat endpoint (SSE)

Example:

```powershell
curl -N http://127.0.0.1:8000/api/chat -H "Content-Type: application/json" -d "{\"messages\":[{\"role\":\"user\",\"content\":\"Write a hello world in Python\"}]}"
```
