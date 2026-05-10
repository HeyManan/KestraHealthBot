# Health Bot

Every Tuesday and Friday at 9am, this thing generates a ~45-second health related video in my native language (Gujarati) and sends it to my mother on Telegram. Built for the [WeMakeDevs Kestra Challenge](https://wemakedevs.com), shipped on Mother's Day.

## What it does

Picks a topic from a curated list (common health myths, vitamins, healthy recipes, daily habits), asks Claude Sonnet to write a script in Gujarati, converts that script to natural Gujarati speech via Sarvam AI, stitches the audio over Pexels stock photos using MoviePy, and delivers the MP4 to a Telegram chat.

```
┌────────────┐  ┌─────────────┐  ┌────────────┐  ┌──────────┐  ┌──────────┐
│ pick topic │→ │ Claude      │→ │ Sarvam TTS │→ │ MoviePy  │→ │ Telegram │
│ from list  │  │ writes      │  │ Gujarati   │  │ assembly │  │ delivery │
│            │  │ Gujarati    │  │ narration  │  │          │  │          │
│            │  │ script      │  │            │  │          │  │          │
└────────────┘  └─────────────┘  └────────────┘  └──────────┘  └──────────┘
                              orchestrated by Kestra
```

Topics live in `topics.json` and can be edited without touching code.

The content is deliberately basic and easily verifiable — "how to read a food label", "Vitamin B12 sources for vegetarians", "myth vs fact: cracking knuckles". Not medical or diagnostic advice.

## Why Kestra

Could've written this as a Python script on a cron job. Used Kestra because:

- **Open source, self-hosted.** No per-run pricing as it scales.
- **Failure recovery.** When a step fails, the UI shows what went wrong and I can re-run just that step — not the whole flow.
- Scales without a rewrite. One recipient today, ten tomorrow, same flow.

## Stack

| Component | Purpose |
|-----------|---------|
| Claude Sonnet 4.6 | Writes the Gujarati script |
| Sarvam AI (Bulbul v2) | Gujarati text-to-speech |
| Pexels | Stock photography |
| MoviePy + FFmpeg + Pillow | Video assembly with Gujarati subtitles |
| Telegram Bot API | Delivery |
| Kestra | Orchestration and scheduling |

## Setup

You'll need: Docker, ~30 minutes, and API keys from Anthropic, Sarvam AI, Pexels, plus a Telegram bot token.

### 1. Get the keys

- **Anthropic** — [console.anthropic.com](https://console.anthropic.com), add ~$5 credit, create an API key.
- **Sarvam AI** — [dashboard.sarvam.ai](https://dashboard.sarvam.ai), grab the API subscription key.
- **Pexels** — [pexels.com/api](https://www.pexels.com/api/), generate a key. Free, no card.
- **Telegram bot** — message `@BotFather` on Telegram, send `/newbot`, follow prompts. Copy the HTTP API token.
- **Telegram chat ID** — recipient sends any message to your new bot, then visit `https://api.telegram.org/bot<TOKEN>/getUpdates` and find `"chat":{"id": ...}` in the JSON.

See [`.env.example`](.env.example) for the full list of keys you'll need.

### 2. Run Kestra

```bash
git clone https://github.com/<you>/<repo>.git
cd <repo>
docker compose up -d
```

UI: http://localhost:8080.

### 3. Build the video-builder image

```bash
cd video_builder
docker build -t gujarati-video-builder:latest .
cd ..
```

### 4. Configure Kestra

In the UI:

1. **Namespaces → family → health → KV Store** — add each key from `.env.example` as a KV pair.
2. **Namespaces → family → health → Namespace Files** — upload `topics.json` to the root.
3. **Flows → Create** — paste the contents of `flow.yml`.

### 5. Run

Open the flow → **Execute**. The flow pauses at the `review` step so you can download `video.mp4`, watch it, then click **Resume** to send.

Once you trust the output, remove the `review` task from `flow.yml` and the flow runs hands-off on its `0 9 * * 2,5` schedule (Tuesdays and Fridays, 9am server time).

## Cost

Roughly $0.05 per video at current API pricing. Two videos a week is ~$0.40 a month. A small VPS to host Kestra is the dominant cost (~$5/month).

## Customizing for someone else

- **Different language?** Change `target_language_code` and `speaker` in the `generate_voice` task. Sarvam supports Hindi, Bengali, Tamil, Telugu, Marathi, Kannada, Malayalam, Punjabi, Odia, and English. The prompt's Gujarati-script instructions need to be updated to match.
- **Different topics?** Edit `topics.json` — categories and topic lists.
- **Multiple recipients?** Comma-separate chat IDs in `TELEGRAM_CHAT_ID` and loop over them in the `send_telegram` script.
- **Different schedule?** Edit the `cron:` line in `flow.yml`. Standard cron syntax.

## Known limitations

- Sarvam's `bulbul:v2` truncates at ~1500 characters per request. The flow chunks long scripts at sentence boundaries and concatenates the WAV files; joins are usually inaudible but not always.
- Pexels has limited India-specific stock photography. Generic queries work better than specific ones — "vegetables" beats "methi thepla".
- The model occasionally mixes English words into a Gujarati script. A re-run usually fixes it.

## License

MIT. Do what you want with it.

## Acknowledgments

Built for the [WeMakeDevs Kestra Challenge](https://wemakedevs.com). Not affiliated with Anthropic, Sarvam, Pexels, Telegram, or Kestra — just a fan of all of them.
