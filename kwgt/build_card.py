"""Build the KWGT weather card (weather-card.kwgt) from code.

The card reads the wx-widget Worker (worker/wx-widget.js) for the phone's location and lays out:
  temp + icon, conditions · place, high/low, dew + wind, WBGT/wind chill, precip (when a caution
  holds the bottom line), and a bottom pill with the single most relevant thing.

Every size is a fraction of the widget's own width (si(rwidth)), so the card fills any widget size.
Format reference: KWGT 3.82 preset files (zip with preset.json), see github.com/sohambagchi/SKILLS
(kustom/1-format, 2-modules, 3-bindings). Run:  python kwgt/build_card.py  -> kwgt/weather-card.kwgt
"""
import json
import time
import uuid
import zipfile
from pathlib import Path

OUT = Path(__file__).with_name("weather-card.kwgt")
WORKER = "https://wx-widget.hayden1234g.workers.dev/"

# ---- look ----
BG = "#E61B2033"          # card, slightly see-through
PILL = "#FF262C44"        # bottom line background
WHITE = "#FFF3F5FB"
SOFT = "#FFAEB6CC"        # conditions, high/low
MID = "#FFD4D9E8"         # dew / wind
MUTED = "#FF9AA3B8"       # bottom line when it's just sunrise/sunset
RAIN = "#FF7FB6EE"
FONT = "kfile://org.kustom.provider/fonts/Roboto-Regular.ttf"
FONT_LIGHT = "kfile://org.kustom.provider/fonts/Roboto-Light.ttf"


def W(frac):
    """A size that is `frac` of the widget's width."""
    return f"$si(rwidth)*{frac}$"


def field(path):
    return f'wg(gv(wx), json, "{path}")'


def bind(module, **formulas):
    """Drive properties from formulas (toggle 10). Static values stay as fallbacks."""
    module.setdefault("internal_toggles", {}).update({k: 10 for k in formulas})
    module.setdefault("internal_formulas", {}).update(formulas)
    return module


def text(expr, size, color, title, font=FONT, width=None, **extra):
    m = {"internal_type": "TextModule", "internal_title": title, "text_expression": expr,
         "text_family": font, "text_size": 30, "paint_color": color, **extra}
    f = {"text_size": W(size)}
    if width:  # one line, cut off with … if it's too long
        m.update(text_size_type="FIXED_WIDTH", text_lines=1, text_width=300)
        f["text_width"] = W(width)
    return bind(m, **f)


def only_if(path, child, title):
    """Wrap a module so it disappears (and takes no space) when the field is empty."""
    return bind({"internal_type": "OverlapLayerModule", "internal_title": title, "viewgroup_items": [child]},
                config_visible=f'$if({field(path)}="", REMOVE, ALWAYS)$')


def color_or(path, fallback):
    return f'$if({field(path)}="", "{fallback}", {field(path)})$'


gust = f'$if({field(".gust")}="", "", " G" + {field(".gust")})$'

stack = bind({
    "internal_type": "StackLayerModule", "internal_title": "Details", "config_stacking": "VERTICAL_LEFT",
    "position_anchor": "TOPLEFT", "viewgroup_items": [
        text(f'$wg(gv(wx), json, ".temp")$°', 0.22, WHITE, "Temperature", font=FONT_LIGHT),
        text(f'$wg(gv(wx), json, ".cond")$ · $wg(gv(wx), json, ".place")$', 0.062, SOFT, "Conditions", width=0.84),
        text('$wg(gv(wx), json, ".hilo.text")$', 0.062, SOFT, "High low"),
        bind(text(f'Dew $wg(gv(wx), json, ".dew")$° · $wg(gv(wx), json, ".wind")${gust}', 0.062, MID,
                  "Dew and wind", width=0.84), position_padding_top=W(0.035)),
        only_if(".feel.text", bind(text('$wg(gv(wx), json, ".feel.text")$', 0.062, MID, "WBGT or wind chill",
                                        width=0.84), paint_color=color_or(".feel.color", "#FFD4D9E8")), "Feel"),
        only_if(".popRow", text('$wg(gv(wx), json, ".popRow")$', 0.062, RAIN, "Precip", width=0.84), "Precip row"),
    ]}, position_offset_x=W(0.075), position_offset_y=W(0.055))

icon = bind(text('$wg(gv(wx), json, ".emoji")$', 0.15, WHITE, "Icon", position_anchor="TOPRIGHT"),
            position_offset_x=W(0.07), position_offset_y=W(0.075))

pill = only_if(".bottom.text", {
    "internal_type": "OverlapLayerModule", "internal_title": "Bottom pill", "viewgroup_items": [
        bind({"internal_type": "ShapeModule", "internal_title": "Pill", "shape_type": "RECT",
              "shape_width": 300, "shape_height": 40, "shape_corners": 20, "paint_color": PILL,
              "position_anchor": "CENTERLEFT"},
             shape_width=W(0.86), shape_height=W(0.12), shape_corners=W(0.06)),
        bind(text('$wg(gv(wx), json, ".bottom.icon")$ $wg(gv(wx), json, ".bottom.text")$', 0.058, MUTED,
                  "Bottom text", width=0.82, position_anchor="CENTERLEFT"),
             position_padding_left=W(0.04), paint_color=color_or(".bottom.color", MUTED)),
    ]}, "Bottom line")
pill = bind({**pill, "position_anchor": "BOTTOMLEFT"}, position_offset_x=W(0.07), position_offset_y=W(0.065))

background = bind({"internal_type": "ShapeModule", "internal_title": "Card", "shape_type": "RECT",
                   "shape_width": 400, "shape_height": 400, "shape_corners": 44, "paint_color": BG,
                   "position_anchor": "CENTER"},
                  shape_width="$si(rwidth)$", shape_height="$si(rheight)$", shape_corners=W(0.11))

preset = {
    "preset_info": {
        "title": "Weather card", "description": "NWS weather for where you are, from wx-widget",
        "author": "hayden1234g", "id": str(uuid.uuid4()), "version": 17, "release": 382621115,
        "width": 0, "height": 0, "features": "LOCATION DOWNLOAD", "pflags": 0, "locked": False,
        "ts": int(time.time() * 1000),
    },
    "preset_root": {
        "internal_type": "RootLayerModule",
        "globals_list": {
            "wx": {"index": 0, "type": "TEXT", "title": "Weather data URL",
                   "value": WORKER + "?lat=$mu(round, li(lat), 2)$&lon=$mu(round, li(lon), 2)$"},
        },
        # tap anywhere opens the full forecast for where you are
        "internal_events": [{"type": "SINGLE_TAP", "action": "OPEN_LINK",
                             "url": '$wg(gv(wx), json, ".link")$'}],
        "viewgroup_items": [background, icon, stack, pill],
    },
}

with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    z.writestr("preset.json", json.dumps(preset, ensure_ascii=False, indent=1))
print(f"wrote {OUT} ({OUT.stat().st_size} bytes)")
