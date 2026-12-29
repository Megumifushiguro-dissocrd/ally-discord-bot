# The AI Brain — six providers, one interface

**Made by Neel Madanlal.**

Ally's AI layer (`brain/`) talks to **six providers** and routes every request
through the healthiest key available:

| Provider | Section in `brains.txt` | Default model | API style |
|---|---|---|---|
| Gemini (Google) | `Gemini:` | `gemini-3.1-flash-lite` (pinned) | google-genai SDK |
| ChatGPT (OpenAI) | `ChatGPT:` | `gpt-4o-mini` | OpenAI-compatible REST |
| Anthropic (Claude) | `Anthropic:` | `claude-3-5-haiku-latest` | `/v1/messages` REST |
| Groq | `Groq:` | `llama-3.3-70b-versatile` | OpenAI-compatible REST |
| OpenRouter | `OpenRouter:` | `meta-llama/llama-3.3-70b-instruct` | OpenAI-compatible REST |
| Kimi (Moonshot AI) | `Kimi:` | `moonshot-v1-8k` | OpenAI-compatible REST |

## Configuring keys (`brains.txt`)

```bash
cp brains.example.txt brains.txt   # then edit
```

```ini
Priority: gemini, chatgpt, groq, anthropic, openrouter, kimi

Gemini:
api: AIzaSy...
api1: AIzaSy...

ChatGPT:
api: sk-...

Anthropic:
model: claude-3-5-haiku-latest   # optional override
api: sk-ant-...
```

- Every provider accepts **11 key slots** (`api`, `api1` … `api9`, `api0`).
- Empty slots and unknown providers are skipped — delete lines freely.
- `Priority:` sets the fallback order; providers without keys are ignored.
- Optional per provider: `model:` (model id) and `url:` (custom base URL / proxy).
- **Gemini keys may also live in `ai.txt`** (Endpoint blocks) — both sources are merged.
- The Gemini model is **pinned to `gemini-3.1-flash-lite`**; a `model:` override for Gemini is ignored on purpose.
- `brains.txt` is **gitignored** — keys never get committed. `brains.example.txt` is the shipped template.

## Routing & failover

```
request → BrainService.complete()
            │  cache hit? → return instantly (no API call)
            ▼
         BrainRouter.next() → healthiest (provider, key) by Priority
            │  quota/rate-limit → cool that key down (AI_QUOTA_COOLDOWN), rotate
            │  network/5xx/timeout → retry next key, brief pause
            ▼
         provider.complete(key) → response
            │
            ▼
         safety.sanitize() → redact any leaked secrets → return
```

- **Round-robin + priority:** the `Priority:` order decides which provider is preferred; keys within a provider rotate.
- **Per-key cooldowns:** a 429/quota marks just that key; the next request uses another key or provider instantly.
- **All keys down:** users get the familiar *"AI API is not working"* ping with a retry time.
- **Response cache:** identical questions within `BRAIN_CACHE_TTL` (default 300s) are served free — JSON-mode answers are never cached.
- **Conversation memory:** the last exchanges per user (data/brain_memory.json, 6h TTL) can be injected with `use_memory=True` — AI chat uses it.
- **Safety:** every response is scanned for secret shapes (AIza…, sk-…, ghp_…, Discord tokens) and redacted; guilds can add blocked words via `brain safety add <word>`.

## Commands

| Command | What it does |
|---|---|
| `!brains` | v2 components card: every provider, key count, model, health, totals + **Test keys / Refresh / Clear cache** buttons (mods) |
| `!brain test <provider>` | Live-tests every key of one provider with tiny real calls (mods) |
| `!brain models` | Shows which model each provider uses |
| `!brain safety <on\|off\|list\|add\|remove>` | Output filtering controls (mods) |

## Adding a provider

1. Create `brain/myprovider.py` subclassing `OpenAICompatProvider` (or `BaseProvider` for other shapes) with a `name`.
2. Register it in `brain/registry.py` (default model + base URL) and `brain/config.py` (aliases).
3. Add a section to `brains.example.txt`.
4. Add a test in `tests/test_brain.py`.

## Where the brain is used

- `cog/ai.py` — chat by mention/reply/`!ask` (memory enabled)
- `cog/ai_tasks.py` — task planning (strict JSON system prompt, no memory)
- `cog/ai_tools.py` — the 14 writing/study/coding tools
- `ai_service.py` — the facade every cog calls: per-user limits in front of `BrainService`