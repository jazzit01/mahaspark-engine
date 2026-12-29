# MahaSpark Engine: maintenance guide

A scheduled pipeline that turns one verified Marathi news story per run into a prime-time news video and delivers it to Telegram: a 16:9 video of about one minute (1920x1080, 30 fps, shared 8 s outro) when the sources are rich, otherwise a 9:16 Short (1080x1920, no outro).

```
RSS -> Sheet queue -> article text -> 5W1H + phonetic script (Gemini) -> Gemini TTS voiceover
    -> faster-whisper word timings -> Remotion render (studio chosen by visual_theme)
    -> out/mahaspark_reel.mp4 -> Telegram (video without caption, then the message: 5W1H, source URL, SEO title/description/keywords/tags) -> Sheet DONE
```

## Layout

| Path | Role |
|---|---|
| `scripts/pipeline.py` | Orchestrator. `python scripts/pipeline.py` (scheduled), or `--text "<title>\n<article>" --url ... [--skip-render] [--skip-telegram]` for a local one-off that does not touch the Sheet. |
| `scripts/fetch_news.py` | RSS feeds, Google News link resolution (`googlenewsdecoder`), article text extraction. Items whose publisher article can't be read are still queued (written from headline + RSS summary) unless title + summary are under 80 characters. |
| `scripts/sheet_queue.py` | Google Sheet job queue. Columns A-M legacy, N `Source_URL`, O `Visual_Theme`, P `Summary_5W1H`. |
| `scripts/editorial_prompts.py` | The editorial system prompt (Marathi voice, 5W1H, phonetic rules). Edit wording here. |
| `scripts/editorial_engine.py` | Pydantic schema, deterministic validators, `write_story`, `synthesize_voiceover`. |
| `scripts/llm_providers.py` | Gemini first, then Groq, Cerebras, OpenRouter. Quota/auth/404 handling, one repair attempt. |
| `scripts/align_timings.py` | `faster-whisper` (`small`, `int8`, CPU) timestamps aligned to the known script words. |
| `scripts/send_telegram.py` | Video + 5W1H summary + source URL. Credentials from environment only. |
| `scripts/media_fetch.py` | Per-scene visuals: a freely licensed Wikimedia Commons photo of `public_figure` (hook + closing scene), optional Pexels portrait stock video (`PEXELS_API_KEY`, not required) and, with no key, a Commons photo of the scene topic (`visual_query` + `visual_place`). Writes `scenes[i].media` + `media_credits` into `story.json`; every failure just leaves the studio background. |
| `scripts/make_whoosh.py` | Regenerates `remotion/public/whoosh.wav` (the committed file is its output). |
| `scripts/bulletin.py` | The long 16:9 **news bulletin** orchestrator (see News bulletin). `python scripts/bulletin.py [--skip-render] [--skip-upload] [--skip-telegram]`. |
| `scripts/bulletin_editorial.py` | One bulletin item (headline + ONE context line + spoken sentences). Reuses the reel prompt's fact and phonetic sections verbatim. |
| `scripts/youtube_upload.py` | YouTube Data API resumable upload with an OAuth refresh token (env only). |
| `scripts/longform.py` | Shared engine of the explainer and quiz: per-scene TTS, Whisper word times, `cue_times` (a graphic appears on the word that names it; `cue_index` = exact word position), `assemble`, chapters, render, thumbnail. Writes `remotion/public/long.json`. |
| `scripts/explainer.py` | ~3 min 16:9 EVERGREEN explainer of ONE topic from `topic_bank.py` (Maharashtra + general knowledge, never today's news; scene kinds title/points/steps/compare/timeline/stat/quote/summary). Facts, numbers and quotes validated against the Wikipedia reference text. `python scripts/explainer.py [--text ... --url ...]`. |
| `scripts/wiki_sources.py` | Wikipedia reference text (Marathi article first for names/terms, then English), `credit_line` (CC BY-SA credit for the YouTube description). |
| `scripts/topic_bank.py` | ~178 topics (group `mh` Maharashtra / `gk` general knowledge, by category). `pick` yields unused topics (known = lower-cased en.wikipedia URLs in the `LongForm` sheet), categories rotating daily. Add topics there. |
| `scripts/quiz.py` | ~5 min daily GK + Maharashtra quiz (NOT news): 10 questions from 4 `mh` + 2 `gk` Wikipedia topics, 4 options, 5 s silent countdown, answer + explanation. A bad question is dropped; fewer than 6 good ones = model repair. |
| `scripts/drafts.py` | Script approval for the explainer and quiz: `draft` writes an editable `.txt` in `drafts/` (git-ignored) from the person's topic/URLs, `produce` reads the approved (or self-written) `.txt`. Parsers refuse only what would break the voice/layout (non-Devanagari speech, bad kinds, missing items) and list every line to fix; approved text is not fact-checked again. |
| `scripts/voices.py` | Voice roles of the long videos (explainer, quote, quiz_read, quiz_cheer): voice + delivery style per scene kind, env-overridable (`EXPLAINER_TTS_VOICE`, `QUOTE_TTS_VOICE`, `QUIZ_TTS_VOICE`, `*_TTS_STYLE`). Reels and bulletins keep the plain anchor. `scripts/voice_samples.py` writes samples to `out/voices/` to choose by ear. |
| `scripts/thumbnails.py` | YouTube thumbnails: 2-3 variants per video from composition `MahaSparkThumbnail` (styles bold / question / figure / alert; one short punchy line, one focal element, red tag). The first is uploaded, all are kept in `out/thumbs/` for a manual swap or YouTube Studio's Test & compare. Used by reels, bulletin, explainer and quiz. |
| `remotion/` | Remotion v4 TypeScript project (see Broadcast design). `src/bulletin/` is the 16:9 bulletin. |
| `assets/archive/` | Retired static backgrounds (`bg1-6`). Not used by the pipeline. |
| `tests/` | `python -m pytest -q`. No network or API keys needed. |

Generated, git-ignored: `remotion/public/media/`, `remotion/public/voiceover.wav`, `remotion/public/story.json`, `out/`, `credentials.json`.

## Editorial standards (the #1 priority)

All of these are in `editorial_prompts.py` AND enforced by `validate_story` in `editorial_engine.py`.
A model slip is caught and the model gets one repair attempt with the exact error.

- **Facts only.** Use only the source text. Rumours, unattributed "sources say" leaks and opinion pieces return
  `approved: false` (the row becomes `REJECTED`). A thin source is still written (shorter, 3 scenes) from the headline
  and context; only sources under 60 characters are rejected before any model call. Allegations are attributed to the named person or institution.
- **5W1H.** `five_w_one_h` must answer `what`; when/who/where/why/how are filled only if the source states them and
  are left empty otherwise (never invented, never blocks the story).
- **Voice.** Prime-time anchor Marathi. No creator/YouTuber slang or clickbait. Scene 1 is a 3-4 second hook
  (at most 14 spoken words). Short active sentences. Name the institution or leader inside the sentence.
- **Banned phrases** (`FORBIDDEN_PHRASES`): अधिकृत माहितीनुसार, वृत्तानुसार, सूत्रांनी दिलेल्या माहितीनुसार and similar
  agency clichés, plus old filler/clickbait lines. Extend that list rather than adding prompt-only rules.
- **On-screen numbers** in `headline`/`description` must appear in the source text (no invented figures).
- **Length.** Reels are about one minute: 140-185 spoken words (`REEL_MIN_WORDS`; `validate_story(min_words=...)`), 2-8 scenes, headline at most 56 characters, description at most 92. A story whose sources cannot fill that (source text under `THIN_SOURCE_CHARS`, or a long attempt that still comes out short) is written as a **9:16 Short** instead (`story["format"] == "portrait"`): hook + 1-3 scenes, 25-100 words (`SHORT_MAX_WORDS`, `SHORT_MAX_SCENES`), prompt override via `build_user_prompt(short=True)`; the Short renders as composition `MahaSparkShort`, has no outro and goes to Telegram only (no YouTube upload). A thin source (under `THIN_SOURCE_CHARS`) first gets up to two other reports of the same event via `fetch_news.enrich_thin_source` (Google News search on the headline, labelled in the source text). Bulletin items keep their short length.
- **Visuals (reels: OFF by default).** `pipeline.add_visuals` does nothing unless `REEL_VISUALS=1`: reels use the animated studios only because photos did not match the news. The rest of this bullet and `media_fetch.py` still describe the optional/bulletin path. The model writes a generic English `visual_query` per scene and, only for a named public figure acting in
  their public role, `public_figure`. `clean_public_figure` drops it for serious/crime/breaking stories (never a
  face for victims or accused). Stock footage is representative, never presented as the event; the Telegram summary
  says so and lists credits. Footage reels render at CRF 21 (Telegram's 50 MB limit); the light studio is swapped
  for `GlassNewsroomDepth` when footage is attached.
- **Motion graphics.** Per scene the model may add one `motion` graphic: `stat` (a figure that is in the source) or `quote` (words verbatim from the source plus the named speaker).
  `clean_motion` drops anything the source does not back, silently (no repair churn). Rendered by `MotionGraphic.tsx`.
- **SEO output** (Telegram only): `social_title` (prompt asks 55-90 chars, validator minimum 35, keyword first, no ? or !), `social_caption` (3-4 sentences),
  `seo_keywords` (8-12, Marathi + English), `hashtags` (10-15, always starting `#MahaSpark`).
- **Gemini keys.** `GEMINI_API_KEY` plus optional `GEMINI_API_KEYS` (comma separated, keys from different Google Cloud projects). Text: every model is tried with every key (`gemini`, `gemini-key2`, ...); a spent or rejected key is skipped alone. Voice: model-major over keys, spent (model, key) pairs are remembered for the run (`_TTS_SPENT`).
- **Sampling.** `temperature=0.15`, structured JSON output through the `Story` pydantic schema.
  Models: `GEMINI_MODELS` when set; otherwise `discover_gemini_models` asks Google which text models the key can use (newest first, up to 6; `GEMINI_AUTO_MODELS=0` turns it off) and `gemini-2.5-pro,gemini-2.5-flash` are appended as a last resort.

## Phonetic TTS engineering (dual-text output)

`story.json` carries two texts per scene:

- `headline` / `description`: crisp on-screen Marathi with sharp digits (`85%`, `₹1,200 कोटी`).
- `tts_text` (joined into `tts_narration_script`): what the voice reads. It may contain ONLY Devanagari letters,
  spaces, commas and full stops. `tts_problems()` rejects digits (including ०-९), Latin letters, symbols
  and `? !`.
  - Numbers, dates, money, percentages: the MODEL WRITES DIGITS in `tts_text` (`35000`, `₹1,200 कोटी`, `85%`) and `marathi_numbers.numbers_to_words` spells them as correct Marathi (`पस्तीस हजार`, `एक हजार दोनशे कोटी रुपये`, `पंच्याऐंशी टक्के`) inside `validate_story` / `validate_item`, before `tts_problems`. Marathi 11-99 are irregular and the model got them wrong on air (35000 was read as "तीस पॉइंट पाच हजार"), so never ask the model to spell numbers. Times like 10:30 and numbers over 99 crore stay digits and are rejected (the model repairs them in words). Extend the converter and its tests rather than the prompt.
  - Acronyms are spelled letter by letter ("पी एम आर डी ए", "एफ आय आर"); borrowed words are transliterated
    ("मेट्रो", "हायकोर्ट").
  - No heavy Sanskritised compounds; a comma wherever the anchor breathes; every scene ends with a full stop.

Voiceover (`editorial_engine.synthesize_voiceover`): the engine asks Google which TTS models the API key can see
(`discover_tts_models`, logged as "TTS models visible to this API key"), then tries `GEMINI_TTS_MODEL` (optional, one name
or a comma list), the visible known models and the built-in list (`TTS_MODELS_DEFAULT`: `gemini-3.8-flash-tts`,
`gemini-3.8-flash-lite-tts`, `gemini-3.1-flash-tts-preview`, `gemini-2.5-pro-preview-tts`,
`gemini-2.5-flash-preview-tts`). Each model is tried over two routes: the Interactions API
(`client.interactions.create` with an `annotations: speech_metadata` style block, `ANCHOR_STYLE`; needs
`google-genai>=2.25.0`) and plain REST `generateContent` (`_tts_generate_content`). A missing model, request error or
exhausted per-model quota moves to the next model; transient errors retry; only an invalid key stops the chain.
The spoken text part is ONLY the script (never an instruction line, or the voice reads it aloud); the anchor style goes in the Interactions `annotations` or, on REST, `systemInstruction` (retried without it on HTTP 400). Override voice with `GEMINI_TTS_VOICE`. Output is 24 kHz mono WAV at `remotion/public/voiceover.wav`.

**Voiceless fallback:** if no TTS model works, `pipeline.add_voice_and_timings` does NOT drop the story. It builds
estimated word/scene timings from the script (`align_timings.main_voiceless`, about 2.4 words/s plus pauses), sets
`audio: false` in `story.json`, and renders the full reel (studio, cards, karaoke captions, whoosh SFX, studio bed)
without the voiceover. The Sheet note reads `SUCCESS (voiceless)` and the Telegram summary says the voiceover was
unavailable. If Google changes a TTS API, `_tts_interactions` / `_tts_generate_content` are the only functions to adjust.

## Word timing

Whisper is fed a 16 kHz float array loaded with `load_audio_16k` (not a file path), so faster-whisper never calls PyAV's
`av.open`, which crashed on some installed versions. Whisper's Marathi spelling differs from the script, so its text is never shown. `align_timings.py` fuzzy-matches
Whisper's words to the script words (order-preserving) and uses Whisper's times for matches; unmatched words
are interpolated between neighbours. If Whisper fails, captions fall back to proportional timing. The output
adds `words[]` (`text,start,end,scene`), per-scene `start/end`, `duration_seconds` and `alignment_match` to
`story.json`. Scene texts must add up exactly to `tts_narration_script` or alignment refuses to run.

## Broadcast design (`remotion/`)

- Two formats from the same components: `MahaSparkReel` 1920x1080 (16:9) and `MahaSparkShort` 1080x1920 (9:16, original vertical layout, no outro). `src/layout.ts` (`useLayout`, from the composition size) holds every size that differs (safe zones 175/56/80 landscape vs 290/450/60 portrait, logo plate, headline/caption sizes); studios read `useVideoConfig()`.
- 1920x1080 (16:9), 30 fps; the story is followed by the shared bulletin outro (`OUTRO_SECONDS` = 8). Scripts are ~150-175 words, 2-8 scenes, total cap 185 words. Font: Noto Sans Devanagari through `@remotion/google-fonts` (loaded in `src/fonts.ts`).
- `story.json` -> props (`--props=public/story.json`). `Root.tsx` sets the video length from
  `duration_seconds + 1s`. Preview compositions `Preview-<theme>` exist for `npm run studio`.
- `visual_theme` (`pick_theme`: grave moods -> Breaking; otherwise rotated over the other four by a hash of the story, skipping the previous reel's studio read from Sheet column O; the model's own pick is ignored for variety) selects one of five full-motion studios in `src/studios/`: `PrimeGridStudio` (navy
  `#080E1A`, 3D grid, gold/cyan rules), `BreakingNewsStudio` (charcoal, crimson waves, scanlines),
  `EditorialDeskLight` (ivory `#F8FAFC`, geometric lines, red bars), `DataTelemetryStudio` (midnight blue,
  radar rings, telemetry nodes), `GlassNewsroomDepth` (indigo depth, light mesh, frosted-glass cards).
  Colours for text and cards per theme live in `src/theme.ts`. No static backgrounds.
- **Branding rules (`SharedOverlay.tsx`, never break these; the only exception is the owner-approved book promotion, see "Book promotion" below):** only the MahaSpark logo file
  (`public/logo.png`) at top-left with NO extra brand text and NO category pill (removed on request); on one top-level
  `<AbsoluteFill>` above all scenes so it never moves across cuts. **No date, time or timestamp
  badges anywhere.**
- **Safe zones** (`src/constants.ts`): headlines (84-108 px bold, `headlineSize` by length; was 74 px until the owner asked for a bigger headline), the 46 px sub-heading and captions stay
  inside `SAFE_TOP=175` / `SAFE_BOTTOM=56` / `SAFE_SIDE=80` (`src/constants.ts`).
- Scene layout (`SceneCard.tsx`): progress bar (one segment per scene, no number), then a vertically centred stack: big main headline with an animated accent bar, the context line as a 46 px sub-heading, and the optional motion graphic. No boxes, no 5W1H chips on screen (the 5W1H stays in the Telegram summary). Captions unchanged.
- Footage (`Backdrop.tsx`): per-scene video/photo behind the text with a slow zoom, 9-frame cross-fade and a dark scrim (`overMedia` in `theme.ts` gives light text). Portrait video fills the screen; landscape photos are framed (sharp near-square crop over a blurred, darkened copy). Videos are muted and looped.
- Motion: spring card entrances, animated vertical accent bar, scale/fade exits, word-by-word karaoke captions
  (`Captions.tsx`), `whoosh.wav` on every scene cut, mood bed (`public/bed/<audio_mood>.mp3`, `BED_VOLUME` 0.26, ducked to `BED_DUCK` 45% while the anchor speaks)
  with a 1 s fade-out.
- The white studio `EditorialDeskLight` is retired (not in `CALM_THEMES`, not offered to the model); its component stays only so old story files still render.
- **Backgrounds:** `bg_hue` in `story.json` (and `bulletin.json`, +18 deg per item) hue-rotates only the studio layer, from a hash of the story, so no two videos look alike. Breaking keeps its crimson (`bg_hue` 0).
- **Numbers on screen** are Devanagari digits (`१२`, `₹१,२०० कोटी`, `८५%`) via `marathi_numbers.py`: `words_to_digits` for headline/description/stat, `caption_words` (merged spoken numbers with first-start/last-end timings, stored as `caption_words` in `story.json`) for karaoke captions. `tts_text` is never touched.
- **Music:** the beds in `public/bed/` are generated by `scripts/make_beds.py` (original synthesis, no samples) because the old ripped tracks caused a Content ID claim. Never add third-party music; use the YouTube Audio Library only with attribution rules checked.

## Running locally

```bash
pip install -r requirements.txt
cd remotion && npm install && npx remotion browser ensure && cd ..
# optional, once: install Remotion's official agent skills into the project
cd remotion && npx remotion skills add
cp .env.example .env   # fill in keys; the Sheet also needs credentials.json (service account)
python scripts/pipeline.py --text "$(cat article.txt)" --url https://source --skip-telegram
cd remotion && npm run studio   # edit visuals against the sample story
```

## News bulletin (16:9, YouTube)

Separate from the reels (the reel pipeline is untouched). Twice a day, live at 05:00 and 17:00 IST (`bulletin.yml`: cron `45 22` and `45 10` UTC = 04:15 / 16:15 IST, 45 min early; the finished video is held until the exact time by `schedule.hold_for_times`, `force` input = upload now), one job:

```
RSS (round-robin over feeds, de-duplicated) -> 10 items (bulletin_editorial) -> one Gemini TTS clip per item
 -> Commons photo per item (figure, else topic) -> remotion/public/bulletin.json -> ONE Remotion render (MahaSparkBulletin, 1920x1080)
 -> YouTube upload (title, chapters, tags) -> Telegram link -> Sheet worksheet "Bulletins"
```

- Each item shows a big headline (<= 56 chars) and ONE context line (<= 100 chars) beside a photo (layout: text left, photo right behind a gold cut line,
  animated rings when there is no photo), a bottom ticker with the next headlines and a bulletin progress line. No intro; one fixed outro (`Outro.tsx`,
  8 s) is reused by every bulletin. The logo sits on one steady layer above all items. No date/time badges, no slide numbers, no category pill.
- Items use the same fact discipline, banned phrases and phonetic TTS rules as reels (`FACT_RULES`/`PHONETIC_RULES` are sliced from `SYSTEM_INSTRUCTION`,
  so they cannot drift). `validate_item` enforces lengths, `tts_problems`, forbidden phrases and numbers-in-source.
- Item length is max(10 s, 0.5 s + voice + 0.9 s) so every YouTube chapter is >= 10 s. Fewer than `MIN_ITEMS` (5) usable stories = no bulletin (exit 1).
  If the voice quota runs out the bulletin keeps the items voiced so far.
- Bulletin photos are strict: a Commons photo of the `public_figure` (file name contains the surname), or a photo whose file name contains the story's `visual_place`. Loosely related "topic" photos are NOT used (about 80% were wrong). Items without a photo get a designed panel: the key figure of the story (`highlight_for`, e.g. ५० लाख) in large gold type over animated rings, else the category word.
- Duplicate events are dropped: each item carries an English `event_key` and `same_event` skips a second report of the same event. After a successful upload a 1280x720 thumbnail (`BulletinThumbnail`, top story + photo + "आजच्या N मोठ्या बातम्या") is rendered with `remotion still` and set via `thumbnails.set` (best effort; needs a verified channel).
- The YouTube description has chapters, key points, photo credits and the follow/subscribe CTA with `@MahaSparkOfficial`; it has NO source links. Reel captions and the Telegram description block end with the same CTA (`send_telegram.CTA_TEXT`); the outro shows the handle.
- Sheet worksheet `Bulletins` (created on first run) stores used headlines/URLs so the next bulletin only has new stories.
- YouTube: `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, `YOUTUBE_REFRESH_TOKEN` (scope `youtube.upload`), `YOUTUBE_PRIVACY` (default `private`; unaudited API
  projects can only upload private videos). Without credentials the video is only kept as the `bulletin` workflow artifact (2 days) and Telegram says so.
- GitHub minutes: one render job per bulletin (about 15-25 min on the 2-core runner), twice a day, in addition to the 16 hourly reel runs.
- Not verified here (no network): live Commons photos, the YouTube upload, the real Remotion render. Check the first run's logs.

## YouTube upload of the 16:9 videos

After Telegram, `pipeline.upload_reel_to_youtube` uploads the video (and sets a 1280x720 thumbnail from the `BulletinThumbnail` composition: hook headline, red tag, key figure; best effort) (title `social_title`, description from `youtube_upload.build_reel_description`: caption, main point, CTA, AI-voice note, hashtags; NO source link; tags from `seo_keywords`). Best effort: a failure never fails the story. A default YouTube API project has 10,000 quota units/day and an upload costs 1,600, so only ~6 uploads/day fit and the two bulletins must always get in: single-story 16:9 videos upload up to `DAILY_REEL_UPLOADS` = 6 a day (env `YOUTUBE_DAILY_UPLOADS`), counted from `YouTube: OK <date>` in the Sheet note (superseded: see "YouTube: single stories only"). `YOUTUBE_UPLOAD_REELS=0` turns it off; `YOUTUBE_SYNTHETIC_FLAG=1` also ticks YouTube's altered/synthetic box (the AI voice is always disclosed in the description via `AI_NOTE`). Privacy follows `YOUTUBE_PRIVACY`.

## CI (`.github/workflows/runner.yml`)

Ten runs a day, one per fixed posting slot (see "Ten reels a day" below) + manual dispatch (input `force`), 100 min timeout, one run at a time. It caches pip, `~/.npm`, Remotion's browser
(`remotion/node_modules/.remotion`), the Whisper model (`~/.cache/huggingface`) and `~/.cache/ms-playwright`
(kept as requested; Playwright is no longer used, so it stays empty). It runs the unit tests, then
`python scripts/pipeline.py`. Secrets: `GCP_CREDENTIALS`, `GEMINI_API_KEY`, `TELEGRAM_BOT_TOKEN`,
optional `TELEGRAM_CHAT_ID` (defaults to the project's existing chat), optional `PEXELS_API_KEY` (stock footage; without it reels keep the studio backgrounds), optional `GROQ_/CEREBRAS_/OPENROUTER_API_KEY`.
Variables: `GEMINI_MODELS`, `GEMINI_TTS_MODEL`, `GEMINI_TTS_VOICE`.

`MAX_STORIES_PER_RUN` (default 2, the number queued per run) counts every story attempted, failures included, so one broken story can't burn
through the queue and the TTS quota. No new story is started once `RUN_BUDGET_SECONDS` (default 1800) is used; the rest stay PENDING. A run where the attempted story failed exits with code 1 (red in Actions).

Sheet status flow: `PENDING -> PROCESSING -> DONE | ERROR | REJECTED`. If no AI provider is usable, the row
returns to `PENDING` and is retried next run; `ERROR` rows are never retried.

## Rules for future changes

- Never hard-code tokens. Credentials come from the environment only (`tests/test_send_telegram.py` scans for them).
- Add or change an editorial rule in BOTH the prompt and the validator, and add a test.
- Keep `tts_text` free of digits, Latin letters and symbols. Keep on-screen text separate from spoken text.
- Do not add date badges or extra brand text to the overlay.
- Keep new visual text inside the `src/constants.ts` safe zone.
- Not verified here (no network in the build environment): the live Pexels/Commons calls and a real footage render, the live Gemini TTS call, the Remotion render and
  `npx remotion skills add`. Check the first CI run's logs after any dependency or API change.

## Subject-based bulletin photos

Each bulletin item carries `photo_query` (English subject, e.g. "IndiGo Airbus A320") and `photo_keywords` (lowercase words that must appear in the Commons file name; `clean_photo_subject` validates). Person photos need EVERY name part in the file name. No match = the key-figure panel. Not verified here: live Commons results and the 16:9 render; check the first CI run.

## Explainer and daily quiz (16:9, YouTube)

Two more long videos on the shared engine `longform.py` and ONE composition, `MahaSparkLong` (`remotion/src/long/`, props `remotion/public/long.json`, outro shared with the bulletin). Each scene has its own voice clip; word times are relative to the scene start and the graphics are cued to spoken words, so nothing appears before it is said. Scene components: `ExplainerScenes.tsx` (kinds), `QuizScenes.tsx` (intro, question with countdown ring, answer reveal, end), `LongCaptions.tsx` (karaoke), `LongVideo.tsx` (sequencing, bed ducking, whoosh, progress line, logo layer). Same rules as everywhere: facts only, digits on screen / spelled in `tts_text`, no date or category badges.

- Workflows `explainer.yml` and `quiz.yml` are `workflow_dispatch` only (GitHub's schedule runs hours late). Start them from cron-job.org like the bulletin (POST `https://api.github.com/repos/jazzit01/mahaspark-engine/actions/workflows/<file>/dispatches`, body `{"ref":"main"}`).
- Sheet worksheet `LongForm` (created on first run) stores used Wikipedia URLs so a topic is not explained or quizzed twice.
- YouTube quota: 2 bulletins + explainer + quiz + 2 reels = 6 uploads a day (`REEL_UPLOAD_SLOTS` was cut to 12 and 19 IST for this).
- Not verified here (no network): the real Remotion render of `MahaSparkLong`, live Gemini output for the explainer/quiz schemas, TTS of the option letters. Check the first runs' logs and look at the first videos.

### Your own topic and script approval (laptop)

`python scripts/explainer.py draft --topic "..." [--url ...]` and `python scripts/quiz.py draft [--topic "..." --url ...]` write `drafts/<kind>-<time>.txt` (the quiz without `--topic` uses the next unused Maharashtra/GK topics; `--topic` reads Wikipedia first, then your `--url` links, a news search only if both are empty). Edit it, save, then `python scripts/explainer.py produce drafts/<file>.txt` / `python scripts/quiz.py produce drafts/<file>.txt` (same `--skip-render/--skip-upload/--skip-telegram`). A script written from scratch in the same format works too. With no sub-command both scripts stay fully automatic (what `explainer.yml` / `quiz.yml` run). Format and rules: the comment block at the top of every draft, `drafts.py`.

### Voices and thumbnails

- Long videos voice each scene in the role of its kind (`voices.role_for_scene`): explainer = default voice with a warm explaining style, `quote` scenes = a second (deeper) voice, quiz questions = a host voice reading clearly, quiz intro/answer/closing = the same voice livelier. `synthesize_voiceover(..., voice=, style=)`; the style only ever travels in the style field (never the spoken text). Not verified here: how each voice sounds in Marathi; run `voice_samples.py` and listen.
- Thumbnails: the explainer model also writes `thumb_text` (3-5 words, a question or the hook; dropped silently if long or if a number is not in the source; editable as `THUMB:` in the draft file). Other videos shorten their headline (`thumbnails.short_text`). Not verified here: the real still render of `MahaSparkThumbnail`.

### Owner rules, answer checking, approval workflows, setup check

- `scripts/content_rules.py` (one place): Savarkar is always written plainly (`plain_names`: no "स्वातंत्र्यवीर"/"वीर" before the name; applied to every model reply in `generate_json`, to `ee.clean_tts_text`, to approved draft files); quizzes never ask about or offer Savarkar, the RSS, Godse (`blocked_in_quiz`) and the topic bank never offers them (`blocked_topic`); news (reels, bulletin) naming Savarkar is skipped in `fetch_news.iter_candidates` (`SAVARKAR_NEWS=plain` publishes it with the plain name instead).
- `scripts/factcheck.py`: every quiz question carries `evidence` (a phrase copied from the reference text, checked in `check_question`) and then an independent model call answers each question blind (`verify_questions`); a question stays only if that checker finds the same single answer stated outright. The explainer script is checked statement by statement (`unsupported_statements`); one rewrite, leftovers appear as `# FACT-CHECK NOTE` lines in the draft file.
- Nothing is published without approval: `explainer.py` / `quiz.py` with no sub-command only write a draft (`--auto` is the old unattended mode). Workflows `explainer.yml` / `quiz.yml` have input `step`: `draft` (writes `approvals/<kind>-<time>.txt`, commits it to main, sends the file and an edit link to Telegram) and `produce` (input `file` = that path; voice, render, YouTube, Telegram). cron-job.org without inputs can only draft.
- Quiz layout: no karaoke captions on question/answer scenes (the explanation sits in its own box under the options).
- `scripts/check_setup.py` / workflow "Check my setup": tests the Gemini, Telegram, Google Sheet and YouTube secrets and says which one is wrong. YouTube `invalid_grant` ("expired or revoked") almost always means the OAuth consent screen is still in Testing (refresh tokens die after 7 days) or the refresh token was made with another client id/secret.
- Not verified here: live Gemini behaviour of the checker, the real render of the changed quiz layout, the draft/produce workflows on GitHub.

### Explainer visuals, manual YouTube kit, simpler approval

- `scripts/topic_images.py`: freely licensed photos (CC / public domain, >= 900 px, no maps/logos/icons) from the topic's English Wikipedia article (lead image first), up to 6, downloaded to `remotion/public/long/photos/`; `longform.attach_photos` spreads them over the scenes (`scenes[i].media`, `props.credits`); `LongBackdrop.tsx` shows each with a slow Ken Burns move, a cross-fade over the previous photo and a dark brand-blue scrim. The description lists the credits. `EXPLAINER_PHOTOS=0` turns photos off; with none found the animated studio is used.
- `longform.pick_studio` rotates the animated studio per video (`props.studio`: PrimeGrid / DataTelemetry / GlassNewsroom) for explainer and quiz. Stat scenes count their figure up (`countUp`, years stay still).
- `scripts/manual_kit.py`: when the YouTube upload fails or is not configured (bulletin, explainer, quiz) the title, description and tags are written to `out/youtube_metadata.txt` (kept as an artifact) and sent to Telegram with the video when it fits the bot limit.
- Approval workflows: `produce` with an empty `file` uses the newest `approvals/<kind>-*.txt`; the Telegram notice lists STEP 1 (edit link) and STEP 2 (what to run).
- Not verified here: live Wikipedia image lookups and the real render of the photo backdrops; check the first explainer video.

### YouTube refresh token on your computer

`python scripts/get_youtube_token.py <CLIENT_ID> <CLIENT_SECRET>` opens the Google sign-in page (loopback redirect, works with a "Desktop app" client) and prints the refresh token. The token only works with the client id/secret it was made with (a mismatch gives `unauthorized_client`), so put all three in the GitHub secrets together.


### Kinetic headlines, Maharashtra map, Shorts cuts

- `kit.tsx` `KineticText`: headline words spring in one after another; the key word (first word with a figure, else the longest word of 3+ words, min 5 chars) is gold. Used by `Headline`, the title scene and the Shorts title.
- `scripts/geo.py` (`PLACES`, keyed by lower-cased en.wikipedia title = topic-bank entries; `pin_for`, `attach_map`) adds `props.map` `{lat, lon, label}` for place topics. `GeoMap.tsx` draws the schematic Maharashtra outline (`MAHARASHTRA_OUTLINE`, hand-simplified, not survey data), a pulsing pin and Mumbai/Pune/Nagpur for orientation on the explainer TITLE scene (replaces the glowing ring). Topics not in `PLACES` keep the ring. Add a place = one line in `PLACES` (a test checks it is a bank topic and inside the map frame).
- `scripts/shorts.py`: after the long video, `pick_clip` chooses a run of whole scenes of 28-58 s (explainer: prefers the hook, stat/quote/compare scenes; quiz: starts on a question, ends on its answer) and `make_short` renders `MahaSparkLongShort` (`LongShort.tsx`: 1080x1920, title on top, the 16:9 video scaled to full width via `LongVideo` with `props.clip`, big karaoke captions below, no outro) from `public/long_short.json`. Telegram only (the YouTube quota is used by the long videos). `LONG_SHORTS=0` turns it off; any failure is a warning only.
- Not verified here (no real render): the look of the map, the kinetic words in Devanagari, the scaled-video Short and its audio offset (`Sequence from={-start}`); check the first explainer/quiz Short.

### Visual pack 2 (long videos), voice quota, thumbnail swap

- **Voice quota (explainer, quiz, bulletin):** a per-minute Gemini 429 no longer marks a (model, key) pair spent for the whole run. `quota_cooldown` reads `retryDelay` (else 65 s) and the pair cools down in `_TTS_COOLDOWN`; only daily (`PerDay`) or `limit: 0` errors are permanent (`_TTS_SPENT`). `allow_tts_wait(seconds)` (called by `longform.voice_all`, 1200 s, and `bulletin.add_voices`, 900 s; env `TTS_WAIT_SECONDS`) lets `synthesize_voiceover` sleep until the earliest pair is free instead of failing. Reels keep a wait budget of 0 and fall back to the voiceless video. `longform.voice_scene` caches each clip in `remotion/public/long/cache/` by hash(text, voice, style); `explainer.yml`/`quiz.yml` restore and save that folder with `actions/cache`, so a retry only voices what is missing. A failed voice step also sends a Telegram notice.
- **Scene kinds:** `chart` (explainer, 2-5 items, `label` + numeric `value` in ONE unit; the figure must be in the source; animated bars + count-up in `ExplainerScenes.tsx`). Drafts accept `=== SCENE n | chart ===`.
- **Per-cut motion:** `Transitions.tsx` rotates wipe / zoom-through / light streak by scene number (14 frames, first scene has none). `LowerThird.tsx`: the topic title (text before ` | `) slides in for 3.4 s at the start of each explainer scene after the title (it is the topic, not a category badge).
- **Opener:** `Sting.tsx` = logo punch-in with ring flash over the first 1.35 s plus `public/sting.wav` (`scripts/make_sting.py`, original synthesis). No time is added (it overlays scene 1). Not in Shorts cuts.
- **Style packs:** `props.pack` (`longform.PACKS`: explainer = knowledge gold/red, quiz = cyan/orange) sets CSS variables `--accent`/`--accent2` on the video root (`kit.tsx` `PACKS`, `packVars`, `ACCENT`, `ACCENT2`); long components use those instead of `COLORS.gold/red`.
- **Quiz polish:** countdown ring shifts cyan -> amber -> red and pulses in the last 2 s, the correct option glows, a dot row shows progress (`QuizDots`).
- **Photo depth:** landscape photos in `LongBackdrop.tsx` are two layers (blurred far layer drifting against a feathered sharp near layer) plus faint motes. It is a layered parallax, NOT a subject cut-out (no segmentation model is used).
- **Timeline photos:** timeline cards show the video's topic photos (`gallery`, unique `scenes[i].media`) in round frames; no photos = the old dot.
- **Loop backgrounds:** `.mp4` files in `remotion/public/loops/` (for example made with lemo-opuscar) are picked per video (`longform.pick_loop`, `LONG_LOOPS=0` off) and play muted under a dark scrim (`LoopBackdrop.tsx`); photo scenes cover them. Empty folder = animated studio only. Keep clips small (Telegram's 50 MB limit).
- **Thumbnail swap:** `python scripts/thumb_ab.py swap <video id or URL> [--name long-explainer] [--style bold]` sets the next variant from `out/thumbs/`; it only rotates (no click-rate reading). Use YouTube Studio's Test & compare to measure.
- Not verified here (no real render): all of the above visually (transition overlays, lower third position against captions, chart bar sizes, depth mask, sting timing against the first voice, `color-mix` borders), and the live voice-wait behaviour.

### Line-art studios (look families "Sketch & Board", "Line Diagrams", "Data & Maps", "Light & Lines")

- Inspired by the look families of lemo-opuscar, written as ORIGINAL Remotion/SVG code. Its code is MIT but its style prompts/docs are CC BY-NC 4.0, so they are never copied into this monetised project.
- Explainer and quiz: `ChalkboardStudio` (slate board, self-drawing chalk doodles, dust), `BlueprintStudio` (blueprint grid, meshing gears, isometric cube, dimension lines), `DataMapStudio` (contours, graticule, transit-style routes with stations). Helpers in `studios/lines.tsx` (`DrawPath`, `drawn`, `cycleOpacity`). All are dark so the existing light text, captions and scrims stay readable; palettes are in `theme.ts`. `longform.LINE_STUDIOS` joins `pick_studio` (rotates with the three older studios; Breaking is still never used).
- News bulletin: `bulletin/LightLines.tsx` replaces the plain grid background (circuit traces with travelling light pulses, flow-field lines, drifting light points); `bg_hue` still applies.
- Real lemo films can still be dropped into `remotion/public/loops/*.mp4` (`pick_loop`).
- Not verified here (no real render): the look and motion of all four, SVG filter cost per frame (chalk displacement, glow); check the first renders and drop the filter if rendering is slow.

### Office titles (never promote or demote a leader)

- `content_rules.OFFICES` lists leaders whose office is certain (Eknath Shinde = उपमुख्यमंत्री, Devendra Fadnavis = मुख्यमंत्री). `office_error` flags "मुख्यमंत्री"/"Chief Minister"/"CM" directly before Shinde (and "उपमुख्यमंत्री"/"Deputy CM" before Fadnavis); "माजी", "तत्कालीन", "भावी" in front are allowed. `ee.check_offices` raises a ValueError (the model's one repair) in reel `validate_story`, bulletin `validate_item`, explainer scenes and quiz questions; `drafts.parse_*` lists it as a problem for hand-edited scripts. The prompt's fact section carries the same table (`office_prompt_line`). **Update `OFFICES` (and `tests/test_office_titles.py`) whenever an office changes**; only add people whose office is certain.
- Limit: only a title directly in front of the name is checked ("मुख्यमंत्री एकनाथ शिंदे", "Chief Minister Shinde"); a title that follows the name or a leader not in the table is not.

### Licensing rule (owner decision)

Anything that needs a licence fee, attribution/credit, or forbids commercial use is NOT used in this monetised project. Use only original code and assets (own synthesis, own drawings) or material that needs no credit. The lemo-opuscar style prompts (CC BY-NC) and its CC BY demo films are therefore not used. Wikipedia/Commons photos in the explainer already carry their credit lines in the video description by law; do not add new sources that need credit.

### Quiz: upload only (no new voice, no new render)

Workflow `quiz.yml` step `upload` + input `run_id` (number at the end of an earlier produce run's URL): downloads that run's `quiz` artifact (`out/mahaspark_long.mp4`, `remotion/public/long.json`), then `python scripts/quiz.py upload <approved file>` calls `quiz.publish` (YouTube upload, thumbnail, Telegram, Sheet record; no Short). Use it when a produce run rendered fine but the upload failed. Artifacts live 2 days. Not verified here: the cross-run artifact download on GitHub (needs `actions: read`, already in the workflow).

### Radio "chirr" after a spoken line: what is ruled out (still open)

Heard after the end of every line in all video types, about 470-480 ms after the speech ends. Ruled out: the transition whoosh (listening test: clean) and the Gemini voice clips themselves (a tail cleaner was built in #51/#52 and reverted: real runs logged "0 ms removed", so the clips carry nothing after the speech). Main suspect: the music bed ducking in `LongVideo.tsx` / `BulletinReel.tsx` (`duck()`: the bed gain rises from 45% to 100% over exactly 0.45 s after each word, applied as one gain per frame at 30 fps = 0.75 dB steps, which can sound like zipper noise). Check this before anything else; the fix would be to mix the ducked bed offline with a sample-accurate smooth gain instead of a per-frame `volume` callback.

### Sound stems (diagnostic for the "chirr")

Workflow `quiz.yml` step `stems` (same `file` input as produce; no upload, no Telegram): voices come from the cache, then `MahaSparkLong` is rendered audio-only (`--codec=mp3`) five times with `props.mute` (`voice`/`bed`/`whoosh`/`sting`, honoured only in `LongVideo.tsx`): `full`, `voice_only`, `bed_only`, `whoosh_only`, `sting_only`. Artifact `quiz-stems` (2 days). Listen to each: the chirr is in the part that has it. Not verified here: the audio-only Remotion render on GitHub.

### Explainer motion pack (original code)

- Two more explainer-only studios: `AuroraStudio` ("Aurora Flow": navy with slow colour glows, silky light ribbons, drifting stars) and `OrbitStudio` ("Knowledge Graph": drifting nodes joined by thin lines with light pulses and slow dashed orbit rings). They are in `LINE_STUDIOS["explainer"]` (not the quiz) so `pick_studio` rotates them in. Palettes in `theme.ts`.
- `long/SceneSweep.tsx`: on every explainer scene after the first (not in Shorts cuts) a soft light sweep crosses the frame and four corner brackets draw in and fade over 1.8 s. No text, never over captions.
- All original SVG/React written for this project; nothing from lemo-opuscar's CC BY-NC prompts is used (licensing rule above).
- Not verified here (no real render, `tsc` needs `npm install`): the look and timing of the three additions, SVG blur cost per frame (drop the `filter`s if rendering is slow).

### Instagram Reels (back on, opt-in)

- `scripts/publish_instagram.py` posts the finished video (16:9 reels and 9:16 Shorts) as an Instagram Reel through Meta's resumable upload (no public link needed): container -> upload -> poll `status_code` -> `media_publish`. `pipeline.post_reel_to_instagram` runs after Telegram and YouTube, best effort (a failure only writes `Instagram: FAIL ...` in the Sheet note). Caption = `social_caption` + follow line + up to 30 hashtags, cut to 2200 characters.
- Off unless the repository VARIABLE `ENABLE_INSTAGRAM` is exactly `true`. Secrets: `INSTAGRAM_USER_ID` (Instagram Business/Creator account id), `INSTAGRAM_ACCESS_TOKEN` (long-lived, `instagram_content_publish`; it expires after about 60 days unless refreshed, and an expired token is named in the error). Only the 16:9 reels get the YouTube slot limit; Instagram has no slot limit here (Meta allows 100 API posts a day).
- Not verified here (no network, no account): the live Meta calls and how a 16:9 video looks as a Reel; check the first run's log lines starting `[Instagram]`.

### YouTube Shorts upload (9:16)

- `pipeline.upload_reel_to_youtube` now uploads the 9:16 Shorts too (before: Telegram only). A Short gets `#Shorts` in the description and tags (`build_reel_description(story, short=True)`) and no custom 16:9 thumbnail. Shorts SHARE the reel slots (`REEL_UPLOAD_SLOTS` 12 and 19 IST, one upload per slot hour, counted from `YouTube: OK <date>`), so the daily quota (6 uploads of 1,600 units) is not exceeded: a slot goes to whichever reel or Short is finished first after the slot hour. `YOUTUBE_UPLOAD_SHORTS=0` turns Shorts off, `YOUTUBE_UPLOAD_REELS=0` turns all reel/Short uploads off. More uploads per day need a YouTube API quota increase; then add slot hours.
- Not verified here (no network): the live upload and that YouTube lists the video under Shorts.

### Facebook Page Reels (on) and Instagram (paused)

- `scripts/publish_facebook.py` posts the 9:16 Shorts as Facebook Page Reels (Graph API `video_reels`: start -> rupload -> poll `status.video_status` -> finish `PUBLISHED`, `is_ai_generated: true`). Facebook Reels must be 9:16 and 3-90 s, so 16:9 videos are skipped (`reel_skip_reason`). `pipeline.post_reel_to_facebook` runs after Instagram, best effort (`Facebook: OK/FAIL ...` in the Sheet note); the caption is the same as Instagram's.
- Off unless the repository VARIABLE `ENABLE_FACEBOOK` is exactly `true`. Secrets: `FACEBOOK_PAGE_ID`, `FACEBOOK_PAGE_ACCESS_TOKEN` (a Page access token with `pages_show_list`, `pages_read_engagement`, `pages_manage_posts`; a long-lived one does not expire). Limit: 30 API posts per Page per 24 h.
- **Instagram is resumed**: `runner.yml` passes `ENABLE_INSTAGRAM: ${{ vars.ENABLE_INSTAGRAM }}`; set the repository variable to `true` (and the secrets `INSTAGRAM_USER_ID`, `INSTAGRAM_ACCESS_TOKEN`) to post, set it to anything else to pause.
- Not verified here (no network, no account): the live Meta calls; check the first run's `[Facebook]` log lines.

### Motion behind the headline (reels)

- `remotion/src/HeadlineMotion.tsx` is rendered inside every scene's Sequence, BEHIND the `SceneCard` text and above the studio/footage: two soft colour glows drifting at different speeds (a slow parallax, direction alternates by scene), one light sweep as the scene arrives (about 1.5 s) and a glow right behind the headline that swells with the anchor's voice (`speechEnvelope`: 1 on a spoken word, easing to 0 over 0.35 s of silence; a continuous function of time, so no flicker). Pure CSS gradients (cheap), deterministic (`random(seed)`, no `Math.random`), no text and no badge. Over footage/photos (`overMedia`) everything is about half as strong so the picture stays clean. It uses the story's `words`, so it also works for the voiceless fallback (estimated timings).
- Not verified here (no real render): how strong the glows and the sweep look on each studio; tune the opacities in `HeadlineMotion.tsx` (0.05-0.2 range) if too busy.

### Key-figure illustrations (reels)

- A `stat` motion graphic now draws an original line icon next to the figure (`remotion/src/FigureIcon.tsx`: percent ring that fills to the figure, rupee coin, people, road, water drop, bolt, health cross, wheat, building, generic burst), drawn in with SVG stroke animation. The icon is chosen deterministically in Python: `editorial_engine.figure_icon(value, label)` over the ordered `FIGURE_ICONS` table (percent first, no match = `burst`), saved as `motion["icon"]` by `clean_motion` (stat only). Extend the table and its test, not the prompt. Wide video: icon beside the number; vertical video: icon above it. The old thin percent bar is replaced by the ring.
- The map pin ("place") stays removed on request; no maps are drawn in reels. People icons are generic outlines (no faces).
- Not verified here (no real render, `tsc` needs `npm install`): how the icons and the longer stat row fit the safe zones, especially long figures like `₹१,२०० कोटी` in the vertical Short.

### Story-type looks (reels)

- Six dedicated, original SVG studios in `remotion/src/studios/`, one per kind of story: `CivicWavesStudio` (politics: indigo, gold light fan, rolling waves), `NoirSearchlightStudio` (crime: charcoal, slow searchlight beams, light rain, a gentle 3 s red/blue edge glow, never a flash), `SkyWeatherStudio` (weather: dusk sky, drifting clouds, rain), `SpeedStripesStudio` (sports: floodlights, speed stripes, lane lines), `MarketLinesStudio` (business: grid, scrolling gold trend line, candlesticks; no real data), `PulseCareStudio` (health: teal ripples and a heartbeat line). All dark, so the light text and captions stay readable; palettes in `theme.ts`.
- `editorial_engine.story_type(category, text, mood)` decides the kind deterministically (mood `crime` wins; else the keyword table `STORY_TYPE_KEYWORDS`, the model's `category` counting 3x; else `general`). It is saved as `story["story_type"]`. `pick_theme(..., kind)`: grave moods still get `BreakingNewsStudio`; a typed story gets its studio unless it equals the previous reel's studio (`AVOID_THEME`), then the calm rotation applies, so two reels in a row never look alike. `general` stories rotate over `CALM_THEMES` as before. The typed studios and Breaking keep their own colours (`bg_hue` 0). Extend the keyword table (and `tests/test_story_type_looks.py`) rather than the prompt.
- Not verified here (no real render, `tsc` needs `npm install`): how each studio looks in 9:16 and 16:9, SVG blur cost per frame (the weather clouds and crime glow use blur filters; drop them if rendering is slow).

### Duplicate guard (reels and Shorts)

- `scripts/dedup.py` runs in `pipeline.run_scheduled` BEFORE any script, voice or render. A source URL already published is a duplicate with no model call; otherwise ONE model call compares the candidate with the titles of the newest published stories (last 40 DONE reels/Shorts, 25 Bulletins, 10 long news) and answers `same_event`, `match`, `new_development`. The same event with a different headline, wording, language or publisher is blocked; a real new development (decision, arrest, verdict, order) passes. A duplicate row becomes `REJECTED` and does not use up the run's story allowance.
- History is read from the Sheet itself (DONE rows, `Bulletins`, `LongForm`); nothing else to keep in sync. A Sheet error in the guard is only a warning (production continues); an AI outage returns the row to PENDING like any other step.
- Not verified here (no network): the live model verdicts. Check the first runs' `🚫 Row N rejected: Same event as ...` lines.
- The heavier P0 engine (event ledger, reservations, 4-a-day cap, fact-check pass) was rolled back on purpose (it used up the free AI quota and produced no videos); it stays in git history (PRs #63-#67).

### Editorial desk (reels and Shorts): categories, discovery, ranking, context

- `scripts/editorial_desk.py` runs inside `pipeline.queue_new_items` (off with `EDITORIAL_DESK=0`) and uses NO AI call, so it costs no quota. RSS is DISCOVERY only: items are classified into four core categories (`CATEGORIES`: politics महाराष्ट्र राजकारण, crime गुन्हे आणि अपघात, government शासकीय निर्णय, public जनहिताच्या बातम्या; sport and film news are kept as public-interest stories, owner decision), grouped with the same story from other publishers (coverage = demand), scored and ranked. Passing the desk only QUEUES a story; publishing still needs article text, validators and the duplicate guard.
- Score = 0.25 relevance + 0.25 public impact + 0.20 demand + 0.15 freshness + 0.15 explanatory potential, times the category weight from `data/audience.json` and a balance factor (a category absent from the recent stories is lifted, a dominant one cut). Hard rejections: low-value (`LOW_VALUE`), unverified/rumour (`UNVERIFIED`), opinion (`OPINION`), clickbait, too little text, a story that repeats a recent one, score below `MIN_SCORE` (0.30). Extend the keyword tables and `tests/test_editorial_desk.py`, not the prompt.
- Audience-driven: `data/audience.json` (`category_weights`, `topic_boosts` = words viewers ask for, `explainer_requests` = topics the automatic explainer takes BEFORE the topic bank). Edit it by hand; there is no analytics feed yet.
- Original context: the story carries `context` {background, timeline (up to 4), comparison, consequence}. `ee.clean_context` keeps a line only when its numbers are in the source, nothing banned or loaded is in it and at least 60% of its words come from the source; the rest is dropped silently. Neutrality: `FORBIDDEN_PHRASES` now also bans sensational wording (खळबळजनक, सणसणाटी, लाजिरवाणे, निंदनीय). The Telegram summary shows the context and `desk_category`.
- Custom explainer topic: `explainer.py draft --topic` NEVER falls back to a bank topic; on any failure it stops and sends a Telegram notice saying why. A Marathi topic is looked up on Marathi Wikipedia (English article through the language link); a short Wikipedia text is topped up with news reports about the same topic.
- Thumbnails: an explainer thumbnail uses the topic's lead photo (`longform.lead_photo`), photo styles first (`thumbnails.styles_for`); with no photo the old styles remain. Reels have no photos by design.
- Telegram: the hashtags are now the last part of the Description block (no separate Tags block).
- Not verified here (no network): live feed ranking, live Wikipedia lookups, the real thumbnail render with a photo. Check the first run's `🗞️ Desk` log lines.

### Trending explainer (current topics)

- `scripts/trending_topics.py` (no AI call) reads Google Trends India plus Google News feeds for India, world, Maharashtra, entertainment talk and upcoming events, ranks topics by distinct publishers + search traffic, drops rumours/opinion/clickbait and Savarkar, and caps 3 per kind. `explainer.trending_story` takes the first topic with at least two readable reports and writes it with `TRENDING_INSTRUCTION` (current event framing; every claim attributed; gossip/rumour never stated as fact; no private individuals, minors or victims). Order for the automatic explainer: viewer requests in `data/audience.json` -> trending -> topic bank. `EXPLAINER_TRENDING=0` restores the evergreen-only behaviour. Unattended runs drop a script the fact-checker still flags; `draft` keeps the notes for you. The draft-approval step stays: nothing is voiced until you approve.
- Not verified here (no network): live Trends/News feeds and the quality of scripts from reports. Check the first draft before approving.

### More looks: four studios, two thumbnail styles

- Four more original SVG studios in `remotion/src/studios/`: `ControlRoomStudio` (monitor wall that lights panel by panel, scan line), `PrintEditionStudio` (maroon-indigo halftone dots, column rules, gold rule), `GlobeArcsStudio` (turning wireframe globe, travelling arcs), `DawnBroadcastStudio` (saffron-indigo dawn, rising sun, Sahyadri hill layers). All dark, palettes in `theme.ts`, deterministic (no random).
- Rotation: `ControlRoomStudio` and `DawnBroadcastStudio` joined `CALM_THEMES` (and `editorial_prompts.THEMES`); two new story types in `STORY_TYPE_THEMES`: `government` -> `PrintEditionStudio` (शासन निर्णय, जीआर, मंत्रिमंडळ, अध्यादेश ...) and `world` -> `GlobeArcsStudio` (अमेरिका, चीन, युद्ध ...). New kinds are listed after the old ones, so older kinds win a keyword tie.
- Thumbnails: styles `spotlight` (full-bleed photo under a dark gradient; only used when a real photo exists, `thumbnails.NEEDS_PHOTO`) and `paper` (newspaper front page: dark masthead, ivory page, red focus word). Headline text now has a dark outline for small-size legibility. Style order per kind is in `thumbnails.STYLES` (the first is uploaded, 3 variants are rendered).
- Not verified here (no real render, `tsc` needs `npm install`): how every new studio and thumbnail looks. Render the `Preview-<studio>` compositions in `npm run studio` and a thumbnail still before relying on them; tune opacities if text is hard to read.

### Bulletin backgrounds and four more thumbnail layouts

- `remotion/src/bulletin/Backgrounds.tsx`: six more original bulletin backgrounds next to `LightLines`: `SkylineDusk` (`skyline`), `NewsprintColumns` (`newsprint`), `SignalWaves` (`signal`), `RadarSweep` (`radar`), `MosaicTiles` (`mosaic`), `RibbonFlow` (`ribbon`). `bulletin.pick_bg_style` chooses one per bulletin from a hash of its headlines and stores it as `bulletin.json` `bg_style`; `ItemScreen` looks it up in `BACKGROUNDS` (unknown = `lightlines`); `bg_hue` still rotates the colours. Add a background = a component, an entry in `BACKGROUNDS` and in `bulletin.BG_STYLES` (a test checks they match).
- Thumbnail layouts `split`, `countdown`, `plate`, `duotone` (in `Thumb.tsx`); `plate` and `duotone` need a photo (`NEEDS_PHOTO`), `countdown` needs a figure and otherwise falls back to Bold. `thumbnails.styles_for` keeps the first style steady per kind (the one uploaded) and rotates the others daily.
- Not verified here (no real render, `tsc` needs `npm install`): the look of the backgrounds behind headline and photo, and of the four layouts (mix-blend-mode in `duotone`). Preview before relying on them.

### Twelve more studios (reels, explainer, quiz) and the thumbnail photo rule

- Original SVG studios, all dark and deterministic: reels/Shorts `TickerStreamStudio`, `PaperCutStudio`, `CityGridStudio`, `PrismBeamsStudio` (in `CALM_THEMES` and `editorial_prompts.THEMES`); explainer `NotebookStudio`, `TimelineRailStudio`, `MindMapStudio`, `StarfieldStudio`; quiz `ArcadeGridStudio`, `ConfettiStudio`, `SpotlightStageStudio`, `BuzzerRingsStudio` (in `longform.LINE_STUDIOS`). The component code is grouped in `ReelExtras.tsx`, `ExplainerExtras.tsx`, `QuizExtras.tsx`; one-line re-export files keep one file per studio name. `longform.pick_studio(seed, kind)` now gives the quiz its own pool.
- **Thumbnail photo rule (bulletin):** `bulletin.thumbnail_props` uses a photo only if it belongs to the TOP story and is a named public figure's photo (`is_figure`). Never another item's photo, never a loosely matched subject photo (a snowman once appeared on a UPI story). No photo = a designed thumbnail.
- Not verified here (no real render, `tsc` needs `npm install`): the look of the twelve studios. Preview `Preview-<studio>` in `npm run studio` before relying on them.

### Desk was too strict (fix)

- Real stories (HPV vaccination, wage/working-hours rules, private medical fees) were rejected as "outside the four core categories" or by `MIN_SCORE`. Now: keyword tables cover health, labour/wage and medical-fee words; sport and film news are kept (no `OFF_TOPIC` list any more); anything else with no keyword match becomes `public` instead of being dropped; `MIN_SCORE` is 0.22. Extend `KEYWORDS`, not the prompt.

### Explainer on any topic: Gemini research and the required structure

- `scripts/research.py`: for a topic YOU give (`explainer.py draft --topic`), Gemini writes a research dossier (Google Search grounding when the model supports it, else its own knowledge; lines it marks `UNVERIFIED:` are dropped; source urls come from the grounding metadata). `drafts.topic_sources(..., research=True)` puts it FIRST, then Wikipedia, then your links. A topic without a Wikipedia page is no longer a failure; a custom topic needs only `CUSTOM_MIN_CHARS` (900) of reference text and the writer is told never to reject it (`custom=True`). Bank/trending topics keep the old 2,400-character rule.
- Required structure (`explainer.SECTIONS`): every scene carries a `section` and the video must run hook -> definition -> relevance -> mechanism -> context -> wrapup, each at least once, scene 1 = hook, last = wrapup (`validate_explainer(..., require_sections=True)` from `write_explainer`; hand-written drafts are not forced). The prompt and the validator both say it.
- Limit: numbers and facts in the video are checked against the research dossier, which is Gemini's own research, so they are only as reliable as that research. The independent fact-check still flags statements the dossier does not state; read the draft before approving.
- Not verified here (no network, no Gemini key): the live grounded call and the real quality of the dossier; check the first custom-topic draft.

### Fresh data for ongoing topics, and a calmer, more professional look

- **Freshness:** the research prompt and the explainer prompt carry TODAY'S DATE (`research.today_text`, IST). Gemini first writes `TOPIC TYPE: CURRENT|EVERGREEN`; a CURRENT topic (scheme, relief package, crisis, case) gets a `LATEST:` section (newest developments with dates, status as of today) and `drafts.topic_sources` also adds dated Google News headlines of the last 60 days (`research.latest_headlines`, newest first). `FRESHNESS_RULES` tells the writer to lead relevance/context with the latest developments, say "as of <month year>", never present an old status as current, and say so plainly when nothing newer than a few months exists. Evergreen/historical topics keep their real historical dates. Limit: freshness depends on what Google Search and the news feed return; a quiet or poorly covered topic can still end up with an old latest update (the script then says so).
- **Look (owner feedback: text placement, glow behind text, childish editing):** header sizes were reworked so a 2-line headline plus a 1-line subtitle never reaches the body (`BODY_TOP` 470, `headlineFontSize` 88/76/66, `subtitleFontSize`); a plain dark top gradient replaces glow behind the headline; words fade up with no bounce, scale or gold glow; the light sweep and corner brackets (`SceneSweep`) are no longer used; every cut is one calm dissolve (`transitionKind` is always 0; the old wipe/zoom/streak code stays unused); the opener is a calm logo fade; `WHOOSH_VOLUME` 0.22; karaoke captions no longer pulse in size; reels' voice-swelling headline glow is off (`HEADLINE_MOTION_ENABLED = false`); quiz intro/end have no wobbling ?/star glyph; the correct option glows steadily. Quiz: question 92/80/70 px by length, options 64/54/46 px, option cards 150 px, explanation box moved below them. The arcade and confetti quiz looks are out of the pool (too playful).
- Not verified here (no real render, `tsc` needs `npm install`): all of the visual changes, especially that the quiz question + four option cards + explanation box fit between y=196 and y=1020 for the longest question (96 characters). Preview a quiz and an explainer before relying on them.

### Smart copy (hook, title, caption, thumbnail) and spoken years

- Years and round hundreds are spoken the anchor's way: `marathi_numbers.spoken_number` reads 1100-1999 written without a comma as hundreds (1858 = अठराशे अठ्ठावन्न, 1947 = एकोणीसशे सत्तेचाळीस, 1500 = पंधराशे); 2000+ and comma amounts (`₹1,200 कोटी`) keep the thousand style. Captions turn them back into digits (`१८५८`).
- `editorial_engine.copy_problems` (reel `validate_story`): social_title under 35 characters or with `?`/`!` and a hook opening with a weak opener (`HOOK_WEAK_OPENERS`) trigger the model's one repair; `?`/`!` in the caption are replaced by full stops. `FORBIDDEN_PHRASES` gained clickbait (धक्कादायक, विश्वास बसणार नाही, मोठा खुलासा ...). The prompt asks for keyword-first titles with the strongest fact, a caption that adds a new angle in sentence two, and a hook like an editor's top line. Explainer: documentary-style hook, title 30-95 (keyword first, answers the viewer's question), `thumb_text` = one focal idea that names the subject.
- Not verified here (no live Gemini): how much better the real titles, captions and hooks read. Check the first runs' Telegram titles.

### Seven more studios and an agriculture story type (style ideas only)

- Looked at lemo-opuscar (style families such as Graphic & Type, Light & Lines, Data & Maps, Edit & Documentary) and OpenMontage (pipelines and style playbooks such as Clean Professional / Flat Motion Graphics / Minimalist Diagram) for IDEAS ONLY. OpenMontage is AGPL-3.0 (copyleft), so none of its code, prompts or assets may enter this monetised project; lemo-opuscar's prompts are CC BY-NC. Everything below is original SVG/CSS (licensing rule above). Do not copy from either repo.
- Reels/Shorts (`NewStudios.tsx`, in `CALM_THEMES` and `editorial_prompts.THEMES`): `SwissGridStudio` (strict column grid, stepping bars), `NeonTubesStudio` (breathing glow tubes), `TelestratorStudio` (dark pitch board, arrows/circles that draw themselves). New story type `agri` (`STORY_TYPE_THEMES`, keywords शेती, शेतकरी, पीक, कापूस, ऊस, कांदा, हमीभाव, खरीप ...; listed last so older kinds win a tie, e.g. a drought story stays `weather`) -> `FieldRowsStudio` (crop rows in perspective under warm light, own file).
- Explainer only (`longform.LINE_STUDIOS["explainer"]`): `OscilloscopeStudio` (scope traces), `IsometricBlocksStudio` (wave of isometric cubes), `NewsreelGrainStudio` (sepia film grain, flicker, rare scratch; grain is a deterministic hash of the frame, no `Math.random`).
- Palettes in `theme.ts`; one-line re-export files keep one file per studio name. Not verified here (no real render, `tsc` needs `npm install`): the look and SVG cost of all seven (the isometric field draws about 300 cubes per frame; thin it if rendering is slow). Preview `Preview-<studio>` in `npm run studio` first.

### Thumbnail fix: complete headline, no empty rings, one brand blue

- Owner feedback (screenshot of the bulletin thumbnails): headlines were cut to their first 5 words ("फ्लॅटधारकांना मिळणार स्वतंत्र"), half the frame was an empty red ring when there was no photo or figure, every thumbnail had a different random colour, and the small context was missing. Now: `thumbnails.short_text` keeps a headline WHOLE when it has at most 8 words / 60 characters (`MAX_WORDS`, `MAX_CHARS`), else cuts at its last comma/colon/dash (a complete clause with at least 3 words), else at the word limit. `Thumb.tsx` `Bold` with no photo and no figure is a full-width layout (gold rule, headline, one 46 px context line = `sub`, from the bulletin item's `context`); `Split` with neither falls back to it; the ring decoration is gone. The focus (gold) word is the first word with a figure, else the longest word. `HUE_STEPS` are all 0: thumbnails always use the brand navy. `textSize` has smaller tiers for 40-60 character lines.
- Not verified here (no real render, `tsc` needs `npm install`): the look of the full-width layout and whether a 56-character headline fits in 3 lines at 98-150 px. Render a still (`npx remotion still src/index.ts MahaSparkThumbnail out.jpg --props=...`) before relying on it.


### Book promotion (owner decision, Dec 2026): "शतमार्ग" on every video

- The channel sells its own Marathi book "शतमार्ग" (100+ ways to earn: self-employment and business, gig work and skills, in 10 categories of people: women, villagers, urban, elders, teenagers, less and more educated ...; cover `remotion/public/promo/shatmarg-cover.jpg`). `scripts/promo.py` is the one place for the name, hooks, rules and link. **The link is the repository VARIABLE `PRODUCT_URL`** (never in code); with no `PRODUCT_URL` nothing is promoted at all (a banner saying "link in the description" without a link would only annoy viewers). `PROMO_ENABLED=0` switches it off. `save_story`, `bulletin.write_props` and `longform.write_props` attach `promo` to story.json / bulletin.json / long.json.
- On screen (`remotion/src/promo/PromoBanner.tsx`, original design): `PromoTop` sits in the top band beside the logo (landscape y < 175, portrait y < 290, where no headline or caption lives): a small floating cover chip from 1 s, and a ribbon (cover + hook line + "शतमार्ग · पुस्तकाची लिंक डिस्क्रिप्शनमध्ये" + bobbing chevron) that slides in twice for 6 s (about 3 s in and at about 60 %; a short video gets only the first), each time with a different hook. `PromoCard`: the first 4 s of the 8 s shared outro (`Outro promo=`) are a full sales card (large cover, "आमचं नवं पुस्तक", name, tagline, hook, gold call-to-action pill); the follow/subscribe call then plays after it, unchanged. Used by reels, Shorts (no outro, so ribbon + chip only), bulletins, explainers and quizzes; not in the Shorts cuts of long videos.
- Descriptions: `promo.description_block()` (name, tagline, "पुस्तक मिळवा: <link>") sits right under the caption (YouTube reels, bulletin, explainer, quiz), in the Telegram description block and the Facebook caption; Instagram captions cannot hold a clickable link, so they say "पुस्तकाची लिंक बायोमध्ये" (put the link in the bio).
- Wording (owner): everyday spoken 2026 Marathi, not formal "शुद्ध" Marathi, human and hook-like. Rules: no income figures or guarantees ("लाख", "हजार", "हमखास", "गॅरंटी", ... = `BANNED_CLAIMS`, checked by `tests/test_promo.py`); hooks are at most 60 characters and have no Latin letters; claims only repeat what the book is. Every description carries `DISCLAIMER` (ideas, no income guarantee). **No category list is shown anywhere** (owner: pills and "१० कॅटेगरीत" removed from the end card, tagline and descriptions).
- **Launch offer (owner, Dec 2026):** ₹४९ instead of ₹४९० (90% off) "for a limited period", Devanagari digits, from `promo.offer()` (`promo.offer` in props; `offer_line()` in every description). Gold price badge in the ribbon, big price row on the end card. Repository variables: `PRODUCT_PRICE` / `PRODUCT_MRP` (defaults 49 / 490), `PROMO_OFFER=0` hides it, `PROMO_OFFER_UNTIL=YYYY-MM-DD` ends the "limited period" claim automatically (set it: an expired offer must not keep running). Hooks are now relatable pain-point lines (पगार पुरत नाही? ...).
- Tracking: `promo.product_url(source)` appends `utm_source=<youtube|telegram|facebook>&utm_medium=video&utm_campaign=shatmarg`, so the shop's analytics shows which platform sells; Instagram points to the bio link. Add or change a hook in `HOOKS` and keep the test green.
- Workflows pass `PRODUCT_URL` and `PROMO_ENABLED` from repository variables (runner, bulletin, explainer, quiz).
- Not verified here (no real render, `tsc` needs `npm install`): the animation and exact fit of the ribbon on real scenes in 16:9 and 9:16 and the end card. A static HTML mock of the layouts at full size looked right (cover readable, hook wraps to 2-3 lines, nothing enters the headline zone). Preview with `npm run studio` and check that the ribbon never covers the logo and that YouTube Shorts' own buttons do not hide the portrait chip (it sits top-right).

### White-panel news frame (reels and Shorts, opt-in)

- The owner's own artwork `remotion/public/frames/news-landscape.jpg` (1920x1080) and `news-portrait.jpg` (1080x1920): logo and the "मुख्य बातमी" tab are part of the picture, so the steady logo layer is NOT drawn on top of it. Switch: repository VARIABLE `NEWS_FRAME=1` (workflow `runner.yml` passes it) -> `scripts/news_frame.py` sets `story["frame"] = "news"` in `save_story` (never without the two image files). Off = the animated studios, unchanged.
- `remotion/src/NewsFrame.tsx`: pixel geometry measured from the artwork (`FRAME_LANDSCAPE`, `FRAME_PORTRAIT`: card box inside the white panel clear of the label tab, caption rectangle, book strip, cover chip), `framePalette` (dark navy type, red accent), `FrameBackground` (the picture plus a slow red light sweep over the dark borders), `FrameReveal` (each scene's content wipes in from the left under a thin red edge), `FramePromo`. `SceneCard` takes `box`/`typeScale`, `Captions` takes `rect`. Landscape: captions in the middle of the red bar, the book strip (price, then the call to action, alternating every 4 s) in its right section; portrait: captions inside the panel at the bottom, the strip below the panel; the cover chip floats in the top-right dark corner. The book promotion stays on every framed video (chip + price strip; the sales end card is unchanged).
- Owner rules kept: no date/time badge, no extra brand text. The artwork was upscaled from about 941x1672 / 1672x941; send higher-resolution originals to replace the two JPGs (same file names).
- Not done yet: bulletins, explainer and quiz still use their own looks; recoloured variants of the frame. Not verified here (no real render): the animation and the look in the actual Remotion render. A static HTML mock of both frames with sample Marathi text fitted correctly. The `frame`/`typeScale`/`rect` changes type-check with `tsc` (missing package types ignored); run `npm run studio` before turning it on.

### News frame layout v2 (owner feedback after the first real Instagram post)

- Problems seen on a real phone: small headline with a big empty panel, context lines replacing each other, and the book chip/strip hidden under Instagram's own buttons and caption. Now `FrameStory` (in `NewsFrame.tsx`) draws the story in ONE piece: the headline of scene 1 (big, `fitHeadline`, up to `headlineMaxH`, key word red) with the context lines (`description` of each scene) stacked right under it as each scene is reached (the last `visible` stay; the newest is tinted). Per-scene cards, the progress bar and per-scene stat graphics are NOT drawn in the framed look (stats still show in the unframed studios). Captions stay last.
- Portrait keeps EVERYTHING inside the white panel and above y=1535 (Instagram/Reels hide about 150 px at the top, 385 px at the bottom and 130 px on the right): the cover chip is gone in portrait; the book message is a navy card with the cover inside the panel. Landscape: the message sits in the right section of the red bar and a cover chip floats top-right.
- Book message lines are short, human and rotate every 4 s: `promo.frame_lines()` (what it is, who it is for, price + limited period, where the link is: "बायो / डिस्क्रिप्शनमध्ये" because the same video goes to YouTube and Instagram). Max 46 characters a line, no Latin letters, no income claims (test). Edit the wording there.
- Not verified here (no real render): the animation; a static mock with the real artwork and the app safe zones overlaid fitted. Check the first framed reel on the phone.

### Frame colour variants and the framed bulletin

- `scripts/make_frame_variants.py` recolours only the saturated reds of the two originals into `news-<landscape|portrait>-<blue|green|saffron|purple>.jpg` (white panel, black and grey untouched); re-run it after replacing the originals with higher-resolution artwork. `news_frame.variant_for(kind, seed)` picks the colour by story kind (`TYPE_VARIANT`: crime red, politics/weather/world blue, government purple, agri/health green, sports/business saffron), otherwise by a hash of the headlines; `story["frame_variant"]` / `bulletin["frame_variant"]` carry it, `NewsFrame.tsx` `frameFor(w, h, variant)` and `VARIANT_ACCENT` use it (accent of the headline key word, bullets and captions).
- Bulletin (`NEWS_FRAME=1` in `bulletin.yml` as well, `news_frame.attach_bulletin` from `bulletin.write_props`): `FrameBackground` once for the whole bulletin, per item `FrameBulletinItem` (big headline, the context line under it, the photo on the right when the item has one, a faint key figure otherwise, a red wipe on every cut) and `FrameTicker` (the next headlines scroll in the middle of the red bar, a short label on its left); the book message sits in the bar's right section (`FramePromo`). The explainer and quiz keep their own looks.
- Not verified here (no real render): all of it visually. The recolouring was checked on a contact sheet of the five frames.

### Book promotion v3: big cover, offer wording, FOMO lines (owner feedback)

- Landscape frame: the free left column (`FrameGeometry.side`, x 12-258) holds a big floating book cover (212 px wide, slight tilt, light shine every 3.5 s) with a pulsing red "९०% सूट" sticker on its lower corner and, under it, a price block (struck ₹४९०, large gold ₹४९/-, "मर्यादित काळासाठी"). The top-right chip is gone in landscape. Portrait: the navy card in the panel is 185 px tall with a 148 px cover that breaks out of its top edge and the same sticker; the story area was shortened (2 visible context lines) so the card ends above y=1530.
- Offer wording is fixed by the owner: "मर्यादित काळासाठी ऑफर:" / "₹४९० फक्त ₹४९/- (९०% सूट)"; `FramePromo` draws ₹४९० struck through and ₹४९/- in a gold chip when the line contains the MRP. `promo.offer_line()` (descriptions) uses the same words. `frame_lines()` now has 5 pairs (pain-point hook, what/who, the offer, "ऑफर संपण्याआधी पुस्तक मिळवा", "आज ठरवा, उद्या सुरू करा"); with the offer off, the urgency/offer lines disappear (no fake scarcity).
- Not verified here (no real render): the animation. A static mock of both orientations with the app safe zones fitted.

### Frame fixes: headline clip, bigger animated cover

- Headline top was clipped (Devanagari top matras + slide-up inside an `overflow: hidden` box with line-height 1.18): the headline box now starts 24 px higher with 24 px padding, line-height 1.3, and `fitHeadline` assumes 1.36 per line. Same in the bulletin item.
- Cover: portrait 180 px (breaks out of the card top, news area keeps its size (headline max 450, story 425-1214), captions at y 1214-1296, the card sits lower (y 1372-1550) so the 180 px cover never covers the captions), landscape 218 px (sticker inside the cover edge, story text starts at x 296 so nothing touches the headline). It pops in with a small overshoot, sways slightly and has a pulsing gold glow. `frame_lines()` entries may be one line; the "who it is for" line is now one line: "शतमार्ग: प्रत्येकासाठी यात एक मार्ग आहे".
- Not verified here (no real render): the animation.

### Portrait layout v4 (owner feedback on real Instagram), cover frame

- Real phone check: Instagram's bottom UI (account row) starts at about y 1710 of the 1920 px video, so the book card now sits at y 1520-1695, just above the bottom of the white panel; the captions have their own 172 px area (y 1268-1440, three lines at 40 px, line-height 1.32 so Devanagari matras are not clipped; they were clipped at 82 px); the news area is 425-1268. The cover (180 px) pokes above the card to about y 1446, below the captions.
- Instagram cover frame: container field `thumb_offset` (`publish_instagram.thumb_offset_ms`, default 2000 ms, env `INSTAGRAM_THUMB_OFFSET_MS`), because the framed video is empty at 0 s and the profile grid showed blank tiles. Not set for Facebook/YouTube/Telegram (their covers are chosen differently).
- Not verified here (no real render): the layout on a phone.

### Book promotion on the explainer and quiz (landscape `PromoTop`)

- The explainer, quiz and unframed landscape reels use `PromoTop` (top band y < 205, right side, never over the headline). Landscape now uses `CoverArt` (gold border, glow, light band crossing it, gentle sway, pulsing red "९०% सूट" sticker): the persistent chip is a 142 px cover with a struck-₹४९० / gold ₹४९/- tag under it; the 6 s ribbon (twice per video) has a 158 px cover, the hook line and the owner's offer row "शतमार्ग · मर्यादित काळासाठी ऑफर: ₹४९० फक्त ₹४९/- (९०% सूट)" (₹४९० struck, ₹४९/- in a gold chip). Portrait ribbon/chip are unchanged. Without an offer the old cta row shows and no sticker is drawn.
- Not verified here (no real render; the layout was checked in a static mock): animation and fit against real headlines in `MahaSparkLong`.


### Bulletin lead story (title and thumbnail)

- The bulletin title and thumbnail no longer use item 1 by default: `bulletin.lead_item` picks the most engaging, most Maharashtra-relevant of the items with `lead_score` (no AI call): Maharashtra relevance from `scripts/maharashtra.py` (`maharashtra_score`: stems of all 36 districts, big towns/talukas, regions, state bodies and leaders so "पुण्यात" or "नाशिकजवळ" count without the word महाराष्ट्र; a story with no place is neutral because the feeds are Maharashtra's; only a clear other-state/foreign marker pushes it down; everyday local words add a little), impact words, a figure in the headline, a named public figure, a face photo, a category bonus (government/politics/crime/public);  Ties keep the earliest item. The video order and chapters are unchanged. `thumbnail_props` and `build_title` both use it, so they always show the same story. Tune `LEAD_CATEGORY_BONUS` / the weights and `tests/test_bulletin.py` rather than the prompt.
- Product link (owner decision, Dec 14): `promo.product_url()` is the plain real `PRODUCT_URL` with `https://`, NO tracking parameters (UTM only if the variable `PRODUCT_UTM=1`); in descriptions the link stands alone on the line after "पुस्तक मिळवा:" so YouTube/Telegram/Facebook make it clickable. The earlier "UTM per platform" paragraphs above are superseded.

### Cover frame (reels and Shorts): never a blank thumbnail

- The framed videos animate their headline in, so frame 0 is empty and platforms that take the auto cover from the start showed blank tiles. `scripts/poster_frame.py` `add_poster_frame` (called in `pipeline` right after `render_reel`, both the scheduled and the one-off path) copies the picture at 1.0 s (`POSTER_FRAME_SECONDS`) over the first 2 frames with ffmpeg (audio copied, same length and CRF; one ~60 ms blink of the headline before the animation). `POSTER_FRAME=0` turns it off; any failure keeps the original video. Instagram's `thumb_offset` default is now 1000 ms. Not verified here: a real framed render (tested on a synthetic clip); check that the file stays under Telegram's 50 MB.

### Headline fit by real measurement (framed reels and bulletin)

- Owner screenshot: the first headline word "आसनसोलमध्ये" ran past the white panel and was cut ("आसनसोलमध"). `fitHeadline` guessed the size from the character count (0.43 em per character), but Devanagari conjuncts are much wider. `remotion/src/fitText.ts` `fitByMeasure` now measures every word with the loaded font through a canvas (`makeCanvasMeasure`) and picks the largest size (150 down in steps of 2, floor 40) where no word is wider than the box (4 % margin) and the wrapped lines fit the height; `NewsFrame.fitHeadline` returns the SMALLER of the old estimate and the measured size, so a headline that already fitted keeps its size and only a long text or very long word shrinks. A word that cannot fit even at 40 px goes down to 24 rather than being cut. Used by `FrameStory` (reels, Shorts) and `FrameBulletinItem`. Not covered: the unframed studios' `SceneCard` (size from the character count). Not verified here (no real render, the Noto font is only available in Remotion): check a long-word headline in the next framed reel; pure-logic check with a fake measure passed.


### Old news guard (reels and Shorts)

- Cause of old stories on air: rows queued earlier stayed PENDING (run cap of 2, AI outages) and were produced days later, because the 36 h age check only ran when the RSS feed was read. Now `pipeline.run_scheduled` checks the row's Created_At (column L, `sheet_queue.age_hours_of`, IST) and marks a row older than `fetch_news.max_news_age_hours()` as `REJECTED` ("Stale: queued N h ago"); it does not use up the run's story allowance. The default limit is 18 h (was 36; env `MAX_NEWS_AGE_HOURS`), and the desk freshness score now decays over 18 h.
- Limits: feed entries with no date still pass (their age is unknown), and a Google News item's feed time is not always the article's real publish date. Rows with an unreadable Created_At are not blocked.
### Daily sheet cleanup

- At the start of every scheduled run `pipeline.run_scheduled` calls `SheetQueue.purge_old_rows(days)`: rows of the main news sheet whose Created_At (column L) is older than 7 days (env `SHEET_KEEP_DAYS`) are deleted (bottom block first so row numbers stay valid). The header and rows with no readable date are kept; the `Bulletins` and `LongForm` worksheets are not touched. Any error is only a warning. The duplicate guard reads recent history, so it is not affected (stale stories are blocked by the 18 h age limit anyway).


### Ten reels a day at fixed times, caption template, news mix, strict no-repeat (owner decision, Dec 20 2026)

- **Slots** (`scripts/schedule.py`): reels/Shorts go out at 07:30, 09:00, 11:00, 13:00, 15:30, 17:30, 19:00, 20:00, 21:00, 22:00 IST, one per slot. `runner.yml` has ten crons, each 45 min BEFORE its slot (`SLOT_LEAD_MINUTES`); the run fills the queue, picks the open slot (`pick_slot`: from 45 min before to 40 min after, `SLOT_GRACE_MINUTES`; earliest untaken first), writes `Slot: <date> <HH:MM>` into the row's Sheet note (`SheetQueue.slot_taken` reads it, so GitHub cron, cron-job.org and retries never take a slot twice), makes ONE reel, then `wait_until` holds the finished video until the slot time (max 70 min) before Telegram/YouTube/Instagram/Facebook. A failed row loses its note, so the slot is retried by the next trigger inside the grace window. No open slot = the run only queues and exits 0. `SLOT_SCHEDULE=0` or a manual run with `force` = publish now. If the Sheet cannot answer `slot_taken` the run stops (exit 1) rather than risk a double post. GitHub minutes: each run is up to ~70 min including the hold.
- YouTube quota is unchanged: only ~6 uploads a day fit (1,600 of 10,000 units each) and the bulletins, explainer and quiz take four, so only the reels after 12:00 and 19:00 IST (`REEL_UPLOAD_SLOTS`) upload; the other reels still go to Telegram, Facebook and Instagram. More YouTube uploads need a quota increase from Google, then add slot hours.
- **Caption template** (`scripts/captions.py`, used by Telegram, YouTube, Facebook, Instagram): headline (`social_title`), at most two sentences of `social_caption`, the model's `engagement_question` + "👇 कमेंट करा" (`ee.clean_question`: one Marathi question, 8-80 characters, no banned wording, no Latin letters, else the neutral default "तुम्हाला याबद्दल काय वाटतं?"), the WhatsApp share line, the follow line, the book in two lines (`promo.caption_block`: name + tagline + offer, then the link; Instagram says "link in bio"), hashtags. YouTube adds the main point, credits, the book disclaimer, the AI-voice note and the handle before the hashtags. Change the wording in `captions.py` / `promo.caption_block`, not in the platform files.
- **News mix** (`fetch_news.DEFAULT_RSS_FEEDS`, `gnews_search` builds percent-encoded Google News queries of the last 12 h): Lokmat, India top stories and trending, Maharashtra politics, crime, accidents/fires/disasters, clashes/protests, state government, central government, and one feed per region (Mumbai-Thane, Pune, Nagpur-Vidarbha, Nashik-North Maharashtra, Marathwada, Western Maharashtra, Konkan). Two desk categories were added: `incident` (clashes, protests, riots, disasters) and `local` (municipal and civic news); central-government words joined `government`; "trending" is the desk's demand signal (how many publishers carry a story). Edit the feed list and `KEYWORDS`, with tests, not the prompt.
- **No repeat news, strictly** (`dedup.py`): before the model is asked, `similar` (3 shared key words or 30 % overlap) rejects a candidate whose headline repeats ANY published headline of the last 120 reels, 25 bulletin and 10 long items; the model call then catches the same event in other words (its prompt says "when in doubt it is the same event"); at queue time a story similar to one already waiting or just queued is skipped (`queue_new_items`). Limit: a genuinely new development of an old story can be blocked by the word-overlap test; that is accepted (strictness first).
- Not verified here (no network): the live Google News queries (some Marathi searches may return few items), the real wait-until-slot behaviour on GitHub, and the new captions on the platforms. Check the first day's logs for `🕒 Posting slot` lines.

### Hot-story priority and on-time bulletins (Dec 20 2026)

- At a posting slot the queue is NOT first-come-first-served: `pipeline.run_scheduled` ranks the waiting PENDING rows with `editorial_desk.row_priority` (the desk score of the row's headline + summary and its age, no AI call) and takes the hottest. The other hot stories simply stay PENDING (never rejected because they lost a slot) and compete again at the next slot, until they pass the 18 h age limit. With 10 slots and up to two new stories queued per run, the best stories go out first and the weakest expire.
- Bulletins are the main YouTube videos and go live exactly at 05:00 and 17:00 IST (`schedule.BULLETIN_TIMES`). Reels may use YouTube only at two slots (`REEL_UPLOAD_SLOTS`), so they can never use up the bulletins' quota. The explainer and quiz are started from cron-job.org / by approval, so their time is whatever you set there (there is no hold for them yet). YouTube's daily quota resets at midnight Pacific time (about 13:30 IST in winter), not at midnight IST.


### YouTube: single stories only (owner decision, Dec 24 2026)

- Channel analytics (28 days): 100 long videos got 2,539 impressions (about 25 each); generic "सकाळच्या/संध्याकाळच्या N मोठ्या बातम्या" roundups got 0-2 views, specific single stories got 14-20 % CTR (one 142 views). So the YouTube uploads now go to single-story videos.
- Policy (`youtube_upload.py`): `allowed_reel_uploads(done_today)` allows up to `daily_upload_limit()` = 6 uploads a day (`YOUTUBE_DAILY_UPLOADS`; 6 x 1,600 = 9,600 of the 10,000 quota units), no slot hours any more (`REEL_UPLOAD_SLOTS` is gone). 9:16 Shorts are NOT uploaded automatically (`shorts_uploads_enabled()` default off, `YOUTUBE_UPLOAD_SHORTS=1` turns it on); they are still made and go to Telegram, Facebook and Instagram. Bulletins are NOT uploaded to YouTube (`bulletin_uploads_enabled()` default off, `YOUTUBE_UPLOAD_BULLETINS=1` turns it on): the bulletin is still rendered and its video + title/description/tags go to Telegram through `manual_kit.deliver`, and it is recorded in the `Bulletins` sheet. Only 16:9 videos exist when the sources are rich, so fewer than 6 may qualify on a day; that is accepted. The explainer and quiz are not used (no quota planning for them). To stop bulletins entirely, stop their cron-job.org triggers.
- Titles, hooks, thumbnails: `social_title` must open with the searchable subject (`TITLE_WEAK_OPENERS` such as "मोठी बातमी", "ब्रेकिंग", "बातमी" trigger the model's repair) and name the city/district when the source does; `HOOK_WEAK_OPENERS` gained "ही बातमी", "आजच्या", "सध्या", "समोर आलेल्या", "जाणून घ्या". New model field `thumb_text` (2-6 words, at most 34 characters, one focal idea; `ee.clean_thumb_text` drops it silently when it has a number not in the source, `!`, banned wording, Latin letters, a wrong office title) is the line printed on the reel thumbnail (fallback: the hook headline). `pipeline.reel_thumbnail_props`: the red tag is the kind of story (`THUMB_TAGS`: गुन्हे वृत्त, राजकारण, शासन निर्णय ...; Breaking studio = ब्रेकिंग; else ताजी बातमी), `sub` = the context line of scene 2. `thumbnails.styles_for(..., has_figure=True)` puts the `figure` style first for a reel with a key figure. `Thumb.tsx`: the tag is an angled red strap with a gold lead-in bar, a soft edge vignette on every style, bold headline up to 168 px, the context line clamped to 2 lines.
- Not verified here (no real render, `tsc` needs `npm install`): the look of the strap, vignette and the figure-first thumbnail; render a still (`npx remotion still src/index.ts MahaSparkThumbnail out.jpg --props=...`) before relying on it. Whether the new titles raise CTR is only known from YouTube Studio's Reach tab after about a week.

### Bulletins switched off (owner decision, Dec 24 2026)

- "We will never post bulletins": `bulletin.yml` has no cron schedule and its job only runs when the repository VARIABLE `ENABLE_BULLETIN` is exactly `true` (a cron-job.org trigger is skipped); `bulletin.main` returns 0 at once, with no Sheet, model, voice or render work, unless `ENABLE_BULLETIN=1` (tests/conftest.py sets it so the bulletin's own tests still run). The `YOUTUBE_UPLOAD_BULLETINS` switch above only matters when the bulletin is turned back on. The daily output is: reels/Shorts (10 slots), 16:9 single-story videos (up to 6 YouTube uploads a day), and the explainer/quiz only if you start them yourself. Remove the two cron-job.org triggers for the bulletin (04:15 and 16:15 IST) so no empty runs are queued.

### YouTube: shared daily budget of 6, long videos guaranteed (owner decision, Dec 25 2026)

- Replaces "Shorts are NOT uploaded automatically" above. After #97 nothing reached YouTube on days when every story came out as a 9:16 Short (a story is 16:9 only when its source text is at least `THIN_SOURCE_CHARS` = 2200 characters). Now 16:9 videos and Shorts share ONE budget of `daily_upload_limit()` = 6 uploads a day (`YOUTUBE_DAILY_UPLOADS`): `youtube_upload.allowed_upload(long_done, short_done, short)`. A 16:9 video may take any free upload. A Short may take one only while `min_long_reserved()` (default 2, env `YOUTUBE_MIN_LONG`) uploads stay free for 16:9 videos (`total + max(0, min_long - long_done) < limit`): 4 long + 2 Shorts fits, a day of only Shorts stops at 4, so the last 2 uploads are always kept for long videos. `YOUTUBE_UPLOAD_SHORTS=0` stops Shorts again. If no 16:9 story appears all day, the 2 reserved uploads stay unused (accepted: long videos come first).
- Counting: the Sheet note of an upload is `YouTube: OK <date> <url>` and a Short gets ` [Short]` after the url; `SheetQueue.youtube_uploads_today(date)` returns (long, short). A skipped story writes `YouTube: skipped (<reason>; N long + M Shorts today)` to the note, so a quiet day can be explained from the Sheet.
- Limit: the budget is counted per IST date while YouTube's quota resets at midnight Pacific (about 13:30 IST), so 6 uploads close to that boundary may briefly exceed the real quota; a failed upload only writes `YouTube: FAIL ...`.


### Thumbnail: bigger, punchier, nothing said twice (owner feedback, Dec 26 2026)

- Owner saw "२५ टक्के मुंबईत २५ टक्के पाणीकपात" on a thumbnail: the key figure was shown big AND again in the headline. Now `ee.dedupe_repeats` drops any number or word (3+ letters) already said earlier in the line (used by `clean_thumb_text`, `thumbnails.short_text` and the fallback headline), and `pipeline.reel_thumbnail_props` leaves out the big figure when the headline already has that number, and the context line when it repeats a number.
- `thumb_text` is a complete, natural Marathi phrase that says what the news is: 3-8 words, at most 45 characters (`THUMB_MIN_WORDS`, `THUMB_MAX_WORDS`, `THUMB_MAX_CHARS`), prompt and validator both (a first 2-5 word limit was too thin; owner wanted a proper sentence); no thumb_text = the hook headline whole up to 8 words / 56 characters.
- `Thumb.tsx`: larger `textSize` tiers; the Bold layout measures the real text (`fitSize` = `fitByMeasure`) and fills the frame up to 250 px; the no-photo Bold has no small context line any more; spotlight/paper/plate/alert/figure caps raised. Not verified here (no real render, `tsc` needs `npm install`): that the longest 30-character line fits in every layout; render a still before relying on it.
### Weekly playlists, and a CORRECTION of the YouTube quota numbers (Dec 25 2026)

- **Quota correction.** Google's quota page (determine_quota_cost, "Last updated 2026-12-03") says: default allocation = 100 `search.list` calls, 100 `videos.insert` calls and 10,000 units a day for ALL OTHER endpoints. So an upload is NOT 1,600 units out of 10,000 (the "6 uploads a day" reasoning above used an old figure): `videos.insert` has its own bucket of 100 uploads a day, and `thumbnails.set`, `playlists.insert`, `playlistItems.insert` cost 50 units each, `playlists.list` 1 (about 100 units per long video). The daily limit of 6 (`DAILY_REEL_UPLOADS`, env `YOUTUBE_DAILY_UPLOADS`) is therefore an editorial choice (do not spread impressions over too many videos), not a quota limit; raise it only on purpose. Unaudited API projects are still forced to Private; that is a separate rule (audit), not the quota.
- **Weekly playlists** (`youtube_upload.py`): every 16:9 video joins the playlist of its week (Monday-Sunday, IST), titled `आठवड्याच्या बातम्या · २१ ते २७ डिसेंबर` (`week_title`). `ensure_week_playlist(day)` finds it by title among the channel's playlists or creates it (public, private when `YOUTUBE_PRIVACY=private`); `pipeline.upload_reel_to_youtube` calls it BEFORE the upload so the description gets the line "▶️ या आठवड्यातील सर्व बातम्या:" + playlist link (`build_reel_description(..., playlist_url=)`), and `add_to_playlist` after the upload. Shorts are not added. Everything is best effort (never raises): an upload-only token gets a warning (`PLAYLIST_SCOPE_HINT`) and the video still goes up. `YOUTUBE_PLAYLISTS=0` turns it off.
- **Token scope:** playlists need `https://www.googleapis.com/auth/youtube` (`get_youtube_token.py` now asks for it; it also covers uploads). An old upload-only refresh token keeps working for uploads but makes no playlists; make a new token with the same client id/secret and replace the `YOUTUBE_REFRESH_TOKEN` secret. `check_setup.py` reports whether the token may create playlists.
- **End screens cannot be automated:** the Data API has no end-screen resource; set one in YouTube Studio and copy it to new videos with "Import from video". A Short's related-video link is manual too.
- Not verified here (no network): the live playlist calls and that YouTube accepts the Marathi title.



### Poster thumbnail: big line + a picture of the topic (owner feedback, Dec 26 2026)

- Owner rejected the old reel thumbnails (a huge number overlapping the headline, "२५ टक्के" shown twice) and shared a reference sheet of YouTube thumbnails: short bold text with one gold word, a red strap and ONE strong picture that explains the topic. New style `poster` (`Thumb.tsx` `Poster`) is now FIRST for reels (`thumbnails.STYLES["reel"]`); `figure` and `countdown` (the overlapping layouts) are no longer in the reel list. Layout: logo top-left, the line (measured fit, up to 210 px, a figure and its unit such as "२५ टक्के" are one gold phrase that never breaks across lines) in the left 690 px with a red slash under it, the picture in the right 470 px over an accent-coloured glow, the story-kind strap bottom-left; a gold badge with the key figure sits on the picture only when the headline does not already say it.
- The pictures are original SVG in `remotion/src/thumbMotifs.ts` (water, court, siren, fire, weather, money, vote, health, farm, transport, power, document, building, trophy, globe, school, news): no stock art, no faces, no logos. `thumbnails.motif_for(text, story_kind)` picks one deterministically from the thumbnail line + title + scene headlines (`MOTIF_WORDS`, specific groups first; stems of 3 letters or fewer only match with at most a 2-letter ending so "कर" never fires on "करणार"; else the picture of the story kind (`KIND_MOTIF`), else the megaphone). Add a picture = an entry in `MOTIFS`, in `MOTIF_WORDS` and a keyword list; a test checks both sides list the same keys.
- Checked here with a static Chrome mock (FreeSans instead of Noto) and a contact sheet of all 17 pictures; NOT verified: the real Remotion render with Noto Sans Devanagari (line wraps can differ a little) and the other styles with `motif`.

### Poster v2: anchor on the right, cinematic look (owner feedback, Dec 27 2026)

- Owner said the first poster looked childish and sent the channel anchor's photo. `remotion/public/anchor/` holds the anchor's four expressions as background-removed RGBA PNGs (GrabCut guided by a hand-drawn hair/shoulder outline, since her black hair blends into the studio; a colour rule removes the red studio stripe from the hair edge): `serious.png` (navy shirt), `surprised.png` (mustard), `smiling.png` (green), `concerned.png` (maroon). `thumbnails.anchor_for(audio_mood, story_type)` picks one: upbeat -> smiling, breaking -> surprised (concerned when the story kind is crime/weather/health: a tragedy is not a surprise), crime/neutral/unknown -> serious. **Death and suicide news shows NO anchor (owner rule):** `audio_mood == serious` (the prompt's "deaths and suicides only") or a death word in the thumbnail line/title/headlines (`DEATH_WORDS`, whole words: मृत्यू, आत्महत्या, ठार, निधन, बळी ...; "बळीराजा" and "अमृत" do not fire) returns "" = no anchor; the poster then is the big headline on the left and the larger topic picture on the right. Extend `DEATH_WORDS` and its test, not the prompt. `pipeline.reel_thumbnail_props` passes it, `variant_props` adds `anchor` for the `poster` style only (missing file = fall back to serious, then to the picture alone). Replace a PNG (same name) to change an expression; keep the person in the frame's right 55 %.
- `Thumb.tsx` `Poster`: headline left (width 600 with the anchor), key phrase (figure + unit, else longest word) on a skewed gold bar, no outline strokes; the topic picture (`thumbMotifs.ts`, drawn WITHOUT its white outlines via `softSvg`) glows behind her right shoulder over light rays; a dark left gradient keeps the text readable where her sleeve reaches it. The big bottom-left red tag is gone: the story kind is a small red kicker above the headline, and a thin red/gold base line closes the frame (no brand text, no date). A figure badge shows top-right only when the headline lacks the number.
- Checked with a static Chrome mock of 4 stories (FreeSans) and `tsc` syntax (React types are missing here); NOT verified in a real Remotion render with Noto Sans Devanagari. The cut-out edge was previewed on a flat colour: clean, slight softness on the hair.

### Realistic AI picture on the poster thumbnail (owner decision, Dec 27 2026)

- Owner rejected the drawn flat pictures ("should be realistic AI generated visuals"). `scripts/image_gen.py` makes ONE photorealistic picture per video with Gemini's image model (same keys as text/voice; `GEMINI_IMAGE_MODEL` = one name or a comma list, else every model the key can see whose id contains "image" and supports generateContent, `gemini-2.5-flash-image` first; `THUMB_AI_IMAGE=0` turns it off). `thumbnails.render_variants` calls it once when a `poster` variant is rendered; the file goes to `remotion/public/thumb_ai/<key>-<hash>.jpg` (git-ignored, cached by prompt hash) and reaches `Thumb.tsx` as `props.image`; `Poster` fills the right side with it (fading into the dark left so the headline stays readable), the anchor stands in front. With no image (no key, quota, error, model refuses) the drawn picture from `thumbMotifs.ts` is used, so a story is never blocked.
- Safety rules (prompt-only, fixed per picture key in `SCENES`, no extra text-model call): a GENERIC illustrative scene, never the story's own details; no recognisable real person, no close-up faces, no text/logo/flag/watermark, no injured people, bodies or blood, even for death and crime stories (only the aftermath from afar). `tests/test_image_gen.py` checks every key has a scene and every prompt carries the rules. Because the picture can look like a real photo, set `YOUTUBE_SYNTHETIC_FLAG=1` (YouTube's "altered or synthetic content" box); the description already discloses the AI voice (`AI_NOTE`).
- Not verified here (no network, no key): the live image call and model names (the discovery and `GEMINI_IMAGE_MODEL` exist for that), how the real pictures look behind the headline. Check the first thumbnails in `out/thumbs/` and the Actions log line `🖼️ AI picture '<key>' made with <model>`.


### Thumbnail year badge fix and more 16:9 videos (Dec 29 2026)

- A real thumbnail showed a gold "२०२४" badge next to a headline that already had "८.८७ लाख": `bulletin.highlight_for` took a bare year as the key figure. It now skips bare years (19xx/20xx), and `pipeline.reel_thumbnail_props` shows NO figure badge when the headline already carries any number (one number per thumbnail).
- Only 1 long video in 3 days: a story is 16:9 only when title + summary + article reach `fetch_news.THIN_SOURCE_CHARS`. It was 2200, which most Marathi publisher pages (or unreadable ones) never reach, so nearly everything became a Short. Now 1600 by default (env/variable `THIN_SOURCE_CHARS`), and up to 3 related reports are added (`MAX_EXTRA_SOURCES`). A long attempt that fails validation still falls back to a Short. Each run logs `📏 Source N characters ... -> landscape|portrait` and the Sheet note starts with `[16:9 src N]` or `[Short src N]`, so the real cause (short sources vs. blocked pages) can be read from the Sheet. Raise the number back if the long scripts come out padded.

### Search-grounded news research and a daily long-video mix (Dec 29 2026)

- `research.news_dossier(title, summary, article)` asks Gemini WITH Google Search to find other publishers' reports of the same event and write a fact sheet (what happened, who, when/where, numbers, attributed statements, background, what next; `NEWS_SYSTEM`). Used only when the call really returned search sources (no sources = memory = refused), a sheet marked "NO FURTHER REPORTS" or `UNVERIFIED:` lines are dropped. `pipeline.research_news` appends it to the article text when title + summary + article are under `NEWS_RESEARCH_BELOW` (4500) characters, before the script is written, so the existing validators (numbers must be in the source, banned phrases, attribution) apply to it unchanged. `NEWS_RESEARCH=0` turns it off. Limit: the facts are only as good as Google Search and Gemini's reading of it; one extra model call per thin story. Not verified here (no network, no key): the live grounded call and how much it lifts the 16:9 share; check the `🔎 News research` and `📏 Source` log lines.
- Daily mix: `pipeline.long_allowed_today` caps 16:9 videos at `LONG_MAX_PER_DAY` (default 5, counted from `[16:9` + `Slot: <date>` in Sheet notes by `SheetQueue.long_videos_today`); later stories that day are written as 9:16 Shorts (`write_story(..., allow_long=False)`) because Facebook Reels only take vertical video. A Sheet error allows long.
- Thumbnail: the gold key-phrase bar was painted OVER the next headline line (transformed element paints above plain text), hiding the top of "कोटींचे". Words now sit on `zIndex` 2, the bar on 1, headline line-height 1.3 and the fit height 330. Not verified in a real render.

### Bulletin workflow deleted (owner decision, Dec 30 2026)

- `.github/workflows/bulletin.yml` is removed: bulletins are never posted, so the workflow only sat there skipped. The code (`scripts/bulletin.py` and friends) stays, so a bulletin can still be made by hand with `ENABLE_BULLETIN=1 python scripts/bulletin.py`. To bring the scheduled bulletin back, restore the file from git history (before this commit). `explainer.yml` and `quiz.yml` are manual-only and were kept.
