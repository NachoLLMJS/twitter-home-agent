# Twitter Home Agent — Auto-Comment & Follow from Home Feed

Two autonomous bots that work directly from your X/Twitter home feed. One follows the authors of tweets you see. The other reads those tweets, reads the existing replies, and generates contextual comments using **DeepSeek R1 running locally via Ollama** — no API keys, no cloud, zero cost.

---

## What it does

### Script 1 — `bot.py`: Auto-Comment Bot

Connects to your Chrome session, loads the home feed, picks the most recent posts, and for each one:

1. Reads the full tweet text
2. Reads the **existing replies** on that post for context
3. Sends both to DeepSeek to generate a relevant, human-sounding comment
4. Posts the comment on the tweet

This runs every 15 minutes, 10 posts per round, indefinitely.

**The key difference from other comment bots:** it reads what other people have already said before generating a response. This produces comments that fit the conversation instead of generic replies.

### Script 2 — `follow_loop.py`: Home Feed Follow Bot

Scrolls the home feed, collects the profile URLs of tweet authors, visits each profile, and follows them. 10 follows per round, 15 minutes between rounds, infinite loop.

**Different from the suggestions-page follow bot:** this one follows people you're already seeing in your own feed — actual accounts relevant to your timeline.

---

## How the auto-comment bot works

```
┌──────────────────────────────────────────────────────────────┐
│                     x.com/home loaded                        │
└──────────────────────────────┬───────────────────────────────┘
                               │
                               ▼
┌──────────────────────────────────────────────────────────────┐
│                  Collect recent tweets                       │
│                                                              │
│  Queries DOM for [data-testid="tweet"] elements              │
│  Extracts tweet text from each                               │
│  Collects tweet links to visit individually                  │
│  Picks the top N most recent (default: 10)                   │
└──────────────────────────────┬───────────────────────────────┘
                               │
                               ▼  for each tweet
┌──────────────────────────────────────────────────────────────┐
│              Navigate to individual tweet page               │
│                                                              │
│  Opens the tweet's permalink                                 │
│  Reads full tweet text                                       │
│  Scrolls through existing replies                            │
│  Extracts up to N existing comments for context              │
└──────────────────────────────┬───────────────────────────────┘
                               │
                               ▼
┌──────────────────────────────────────────────────────────────┐
│              DeepSeek R1 — comment generation                │
│                                                              │
│  Input:                                                      │
│    - Full tweet text                                         │
│    - List of existing replies (for conversational context)   │
│                                                              │
│  System prompt instructs the model to:                       │
│    - Generate a short, natural-sounding reply                │
│    - Match the tone of the conversation                      │
│    - Not repeat what others already said                     │
│    - Stay under 260 characters                               │
│    - Sound like a real person, not a bot                     │
│                                                              │
│  Runs locally via Ollama — zero external calls               │
└──────────────────────────────┬───────────────────────────────┘
                               │  generated comment text
                               ▼
┌──────────────────────────────────────────────────────────────┐
│                      Post the comment                        │
│                                                              │
│  Finds the reply input box on the tweet page                 │
│  Clicks it, types the comment character by character         │
│  Presses Enter or clicks the Reply button                    │
│  Waits for confirmation before moving to the next tweet      │
└──────────────────────────────┬───────────────────────────────┘
                               │
                               ▼
                     Wait 15 minutes → repeat
```

---

## How the home feed follow bot works

```
Round start
    │
    ▼
Navigate to x.com/home
    │
    ▼
Scroll feed and extract tweet author profile URLs
    │
    │  Queries DOM: document.querySelectorAll('[data-testid="tweet"]')
    │  Inside each tweet: finds [data-testid="User-Name"] a[href^="/"]
    │  Filters: only hrefs like "/username" (no /status/, no /i/)
    │  Deduplicates across scrolls
    │  Collects 2x the target (some profiles may already be followed)
    │
    ▼
For each collected profile URL:
    │
    ├─► Navigate to x.com{profile_href}
    │
    ├─► Look for Follow button:
    │       Primary: [data-testid="follow"]
    │       Fallback: <button> with text "follow" or "seguir"
    │
    ├─► If no Follow button found (already following, own profile, etc.)
    │       skip and move to next profile
    │
    ├─► scroll_into_view_if_needed() → click()
    │
    ├─► Sleep 2 seconds
    │
    └─► Count follow — stop at 10 per round
    │
    ▼
Wait 15 minutes → repeat forever
```

---

## Architecture

```
twitter-home-agent/
├── bot.py              Auto-comment bot — reads feed, generates replies
├── follow_loop.py      Follow bot — follows tweet authors from home feed
├── requirements.txt    Python dependencies
├── ABRIR_CHROME_HOME.bat   Opens Chrome with CDP debugging (Windows)
├── EJECUTAR.bat        Runs bot.py (comment bot)
├── HOME_FOLLOW.bat     Runs follow_loop.py (follow bot)
└── INSTALAR.bat        Installs dependencies
```

---

## Tech Stack

| Component | Technology |
|---|---|
| Language | Python 3.10+ |
| Browser automation | Playwright (async) |
| LLM | DeepSeek R1 32b via Ollama |
| LLM client | OpenAI SDK pointed at local Ollama server |
| Browser connection | Chrome DevTools Protocol (CDP) on localhost:9222 |
| Concurrency | asyncio |

**Fully local.** No API key required. `api_key="ollama"` is a placeholder — Ollama ignores it.

---

## Requirements

- Python 3.10+
- [Ollama](https://ollama.com/) installed and running
- DeepSeek model pulled:
  ```bash
  ollama pull deepseek-r1:32b
  ```
- A Twitter/X account logged in on Chrome

---

## Setup

### 1. Install dependencies

```bash
pip install -r requirements.txt
playwright install chromium
```

### 2. Start Ollama

```bash
ollama serve
```

### 3. Open Chrome with remote debugging

Both bots connect to an existing Chrome session via CDP so you stay logged in across runs:

```bash
# Windows (what ABRIR_CHROME_HOME.bat does):
chrome.exe --remote-debugging-port=9222 --user-data-dir="browser_profile"
```

Log in to X/Twitter in this Chrome window and keep it open.

### 4a. Run the comment bot

```bash
python bot.py
```

The bot immediately starts scanning your home feed and posting comments every 15 minutes.

### 4b. Run the follow bot

```bash
python follow_loop.py
```

Scrolls the home feed each round, collects profile URLs, visits each one and follows them.

---

## Configuration

**`bot.py`** — edit constants at the top or use environment variables:

| Variable | Default | Description |
|---|---|---|
| `POSTS_POR_RONDA` | `10` | Tweets to comment on per round |
| `ESPERA_MINUTOS` | `15` | Minutes between rounds |
| `MODEL` | `deepseek-r1:32b` | Ollama model for comment generation |
| `OLLAMA_BASE_URL` | `http://localhost:11434/v1` | Ollama server endpoint |

**`follow_loop.py`** — edit constants at the top:

| Variable | Default | Description |
|---|---|---|
| `FOLLOWS_POR_RONDA` | `10` | Profiles to follow per round |
| `ESPERA_MINUTOS` | `15` | Minutes between rounds |

---

## Why reading existing comments matters

Most auto-comment bots generate replies based only on the tweet text. This produces repetitive, context-free replies that look robotic ("Great point!", "Interesting take!", etc.).

This bot reads the existing thread before generating. If 5 people already said "This is bullish for ETH", DeepSeek knows not to say the same thing. It can instead add something that builds on the conversation, agrees or disagrees with a specific reply, or takes the discussion in a new direction.

The system prompt explicitly instructs the model to:
- Read what others said and not repeat it
- Match the tone (casual, technical, sarcastic) of the existing thread
- Keep replies under 260 characters
- Avoid hashtags, emojis, and marketing language unless the original post has them

---

## Profile URL extraction in detail

The home feed follow bot uses a specific DOM query to find tweet author URLs:

```javascript
const tweets = document.querySelectorAll('[data-testid="tweet"]');
tweets.forEach(tweet => {
    const a = tweet.querySelector('[data-testid="User-Name"] a[href^="/"]');
    if (a) {
        const href = a.getAttribute('href');
        // Only hrefs like "/username" — filter out /status/, /i/, etc.
        if (!href.includes('/status/') && !href.includes('/i/') && href.split('/').length === 2) {
            result.push(href);
        }
    }
});
```

This targets the `User-Name` testid specifically to get the author of the tweet, not any other link on the card (likes, retweets, media links). The `href.split('/').length === 2` check ensures only top-level profile paths like `/username` are collected — not subpages.

---

## Rate limiting

- **15-minute cooldown** between rounds (both bots)
- **2-second delay** between profile visits (follow bot)
- **60ms delay per character** when typing comments
- Realistic Chrome user agent
- CDP connection reuses existing browser session (no fresh browser launches)

---

## License

MIT
