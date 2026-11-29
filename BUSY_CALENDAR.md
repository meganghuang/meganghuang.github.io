# Availability calendar (intro panel)

The intro panel shows a read-only week grid of **when I'm busy**. It never shows
what an event is, and visitors cannot add, edit or request anything.

- `busy.json` - the published data: start/end times only, nothing else.
- `make_busy.py` - builds `busy.json` from the calendar's private iCal feed.
- the widget itself lives in `index.html` (CSS near the end of `<style>`,
  markup inside `<section id="intro">`, script before `</body>`).

`busy.json` is currently a placeholder with an empty `busy` list, so the grid
renders empty and the caption reads "nothing published for these weeks."

## Publishing real availability

Get the feed URL from Google Calendar: **Settings -> your calendar -> Integrate
calendar -> Secret address in iCal format**. That URL grants full read access to
the calendar, details and all, so treat it as a password: it must never be
committed to this repository or appear in `index.html`.

```
pip install icalendar recurring-ical-events
python make_busy.py --url "<secret ical url>" --tz America/Los_Angeles -o busy.json
```

### Several calendars at once

Each calendar has its own secret address, so fetch one per calendar and repeat
the flag. Busy blocks from all of them are pooled and merged:

```
python make_busy.py \
  --url "<teaching calendar ical url>" \
  --url "<personal calendar ical url>" \
  --tz America/Los_Angeles -o busy.json
```

`--url` and `--file` can be mixed freely, so a calendar whose secret address is
disabled can be exported by hand and passed with `--file` alongside the rest.

Merging across calendars is a privacy gain, not just convenience: once blocks
from different calendars are pooled and overlapping ones fused, a visitor cannot
tell which calendar a block came from, or whether one block is two meetings.
The run prints a per-calendar occurrence count so you can confirm each source
was actually read - a typo'd URL that returns an empty feed shows up as `0`.

Commit the regenerated `busy.json`. Only timestamps are ever written to it -
titles, locations, descriptions, guests and organizers are dropped by the script
and never reach the file. Overlapping and back-to-back events are merged, so the
file does not reveal how many meetings a busy stretch contains.

Useful flags: `--weeks 8` (how far ahead), `--busy-start 9 --busy-end 18` (clip
to working hours), `--min-minutes 15` (drop very short blocks), `--include-free`
(also publish events marked Free in Google; off by default).

## Keeping it current automatically

`busy.json` is a snapshot and goes stale. To refresh it on a schedule, store the
feed URL as a repository secret named `ICAL_URL` (Settings -> Secrets and
variables -> Actions) and add `.github/workflows/busy.yml`:

```yaml
name: refresh busy.json
on:
  schedule:
    - cron: "*/30 * * * *"
  workflow_dispatch:
permissions:
  contents: write
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: pip install icalendar recurring-ical-events
      - run: python make_busy.py --url "$ICAL_URL" --tz America/Los_Angeles -o busy.json
        env:
          ICAL_URL: ${{ secrets.ICAL_URL }}
      - run: |
          git config user.name  "github-actions"
          git config user.email "github-actions@users.noreply.github.com"
          git add busy.json
          git diff --staged --quiet || git commit -m "refresh busy.json"
          git push
```

The secret stays in the repository secret; only timestamps get committed.

## Adjusting the widget

On the `<div class="bz" id="busyCal">` in `index.html`:

| attribute | meaning |
|---|---|
| `data-day-start` / `data-day-end` | first and last hour shown (currently 9 and 18) |
| `data-days` | 5 for Mon-Fri, 7 for the full week |
| `data-label` | text inside each block (currently "busy") |
| `data-src` | path to the data file |

The grid is drawn in the timezone named in `busy.json`, not the visitor's, so
"9am" always means 9am where I am. Block colour follows `--c-intro`; sizing uses
the page's `--u` slide unit, so it scales with the window like everything else.

## What a visitor can still infer

Which hours are occupied, and that a block is at least one meeting. If that is
too much, narrow the window with `--busy-start` / `--busy-end` or raise
`--min-minutes`.
