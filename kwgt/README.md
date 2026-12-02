# Weather card (KWGT)

`weather-card.kwgt` is imported into KWGT **once**. After that, the card reads two things live:

- **Weather** from the wx-widget Worker (`../worker/`), for the phone's location.
- **Its look** from [`weather-card.style.json`](weather-card.style.json), straight from GitHub (`main` branch).

To change the look, edit `weather-card.style.json` and push. The phone picks it up on KWGT's next
web refresh (KWGT settings, about 15–30 min, plus up to 5 min of GitHub's raw-file cache). No new download.

| Key | What it does |
|---|---|
| `colors.*` | `#AARRGGBB` (alpha first). `card` background, `pill`, `temp` (also the icon), `soft` (conditions, high/low), `detail` (dew/wind, WBGT fallback), `rain` (precip line), `muted` (bottom line when it's just sunrise/sunset) |
| `size.*` | Fractions of the widget's width (shrunk on short widgets): `temp`, `line` (body text), `icon`, `pill_text`, `pill_height`, `corner`, `margin_x`, `margin_top`, `margin_bottom`, `gap_above_pill` |
| `show.*` | `1` shows, `0` hides: `icon`, `place`, `hilo`, `dew_wind`, `feel` (WBGT/wind chill), `precip`, `pill` |
| `text.dew_label` | The word before the dew point |
| `spare.top` / `spare.bottom` | Two hidden extra lines (top group / above the pill). Set `path` to any field of the Worker's JSON, e.g. `.observed` or `.updated`, plus a `prefix` and `color`. Empty `path` = hidden |

The fallbacks baked into the `.kwgt` are this file's values at build time, used only when the phone
can't reach GitHub.

Re-import is only needed for **structural** changes (a new kind of element). Then run
`python kwgt/build_card.py`, delete the old `weather-card.kwgt` from the phone's Kustom `widgets`
folder, and import the new one.
