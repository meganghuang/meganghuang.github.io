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

`.github/workflows/busy.yml` rebuilds `busy.json` every 30 minutes and commits it
when it changed. Nothing needs to be installed locally - it runs on GitHub's
machines. It needs exactly one thing from you:

**Settings -> Secrets and variables -> Actions -> New repository secret**

- Name: `ICAL_URLS`
- Value: one secret iCal URL per line, one line per calendar:

```
https://calendar.google.com/calendar/ical/.../private-.../basic.ics
https://calendar.google.com/calendar/ical/.../private-.../basic.ics
```

A single calendar is just a single line. Repository secrets are write-only once
saved - GitHub will not show the value again, and it is masked in workflow logs.

Then run it once by hand: **Actions -> refresh busy.json -> Run workflow**. The
log prints how many calendars it read and how many busy blocks it wrote, never a
URL. `make_busy.py` deliberately catches feed errors and reports only
`--url #2 could not be read: HTTPError`, because the full exception text would
contain the secret address and these logs are public.

Two things to know about scheduled Actions: GitHub runs `*/30` on a best-effort
basis and often later than requested under load, and it disables scheduled
workflows on public repositories after 60 days with no commits. A single
`workflow_dispatch` run or any push re-arms it.

If the secret is missing or empty the run fails with a message saying so, rather
than quietly publishing an empty calendar.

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
