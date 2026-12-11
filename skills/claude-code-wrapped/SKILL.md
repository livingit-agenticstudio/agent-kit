---
name: claude-code-wrapped
description: Build a Spotify-Wrapped-style, animated HTML year recap of the user's own Claude Code usage (sessions, tokens, busiest day, streak, hours, projects, models, tools, shipped PRs, personality type) from local data in ~/.claude. Use when the user asks for "Claude Code Wrapped", a year in review, a usage recap or their year with Claude, in any language. Pass the year as an argument, default the current year.
---

# Claude Code Wrapped

Turn the user's real local Claude Code data into one animated, scroll-snap HTML page. Everything is read-only and local.
Never send the data anywhere except publishing the finished page as a private artifact, if an artifact tool exists.

## Steps

1. **Scan.** Run the bundled script. It merges `stats-cache.json`, `history.jsonl` and the session transcripts without
   double counting, dedupes streamed messages, converts to local time, and reports coverage gaps.

   ```bash
   python3 -I "${CLAUDE_SKILL_DIR}/scripts/scan.py" --year <YEAR> --out <scratch-dir>/wrapped-stats.json
   ```

   Add `--tz Europe/Stockholm` style only if the detected timezone is wrong. Read the printed summary and then the JSON.

2. **Check the data before writing copy.**
   - `coverage.gap` and `notes`: any hole means totals and streaks are minimums. Say so on the page ("at least", a
     footnote on the affected slide and on the last slide).
   - `coverage.cache`, `coverage.transcripts`, `history`: name the date range each number comes from in a note.
     `shipped` (commits, pushes, PRs) and tool, extension and word counts cover the transcript period only.
   - Busiest day is ranked by tool calls, the one unit that is comparable between cache and transcripts. Do not rank by
     message count or mix units.
   - If `totals.sessions` is tiny or the year has almost no data, tell the user instead of building an empty recap.

3. **Build the page** from [reference/template.html](reference/template.html). It is a finished design with 16 slides,
   filled with invented sample data. Keep its structure, CSS and JS, and replace all of the content:
   - Rewrite every number, bar height (`--h` as a percent of the max), bar width (`--w`), label and `data-count` from
     the JSON. Format numbers the way the page's language does (`11,061` in English, `11&nbsp;061` in Swedish).
   - Write copy in the user's language and set `<html lang>` to match: the animated counters format by it. Keep it short
     and a little funny, never mean.
   - Adapt, drop or add slides to fit the data (no streak worth showing, no PRs, a different top language). Keep one
     idea per slide and 12 to 16 slides.
   - Derive the personality type from the data and justify it with three real numbers. Examples: the Orchestrator (many
     subagents and skills), the Night Owl (many prompts from 22:00 to 04:00), the Shipper (many PRs and commits), the
     Explorer (many Read, Grep and Bash calls and few edits), the Builder (mostly Write and Edit). Name it in the page's
     language.
   - Keep the bundled design rules: loud per-slide colors with AA contrast, content visible without JS, animations that
     start from a visible resting state, `prefers-reduced-motion` respected, phone width works, chart label text at
     least 11px.
   - Privacy: no prompt text, file contents, secrets or other people's names. Filter first names and colleagues out of
     `top_words`. Project folder names are fine, but ask first if a name looks sensitive or like a client.

4. **Deliver.** Save as `claude-code-wrapped-<YEAR>.html` in the scratch directory. If an artifact tool is available,
   read its guide first and publish privately, then give the link. Otherwise open the file in the browser. Look at the
   rendered page once, fix clipped or unreadable text, then finish with a short note on date ranges and gaps. Do not
   share the page publicly.

## Notes on the data (why the script is built this way)

- `stats-cache.json` goes stale. Its `lastComputedDate` marks where cache numbers stop, and transcript numbers start
  the day after.
- Old transcripts may have been auto-deleted, which is what creates gaps.
- `history.jsonl` can miss prompts typed in the desktop app, so the script uses it for hour, weekday and project charts
  only when it holds at least as many prompts as the transcripts.
- Per-model token totals in the cache are cumulative for the cache period, not strictly one year.
