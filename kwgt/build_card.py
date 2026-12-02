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
# No font files: KWGT's built-in default font is used, so the preset references nothing outside itself.
FONT = None
FONT_LIGHT = None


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
         "text_size": 30, "paint_color": color, **extra}
    if font:
        m["text_family"] = font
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
        # no width/height on purpose: the card is resizable (sizes come from si(rwidth)), and
        # KWGT reads a missing size from the landscape thumbnail, which is why both thumbs ship
        "author": "hayden1234g", "id": str(uuid.uuid4()), "version": 13, "release": 382621115,
        "features": "LOCATION DOWNLOAD", "pflags": 0, "locked": False,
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

def thumbnail(w, h):
    """A preview of the card as a real JPEG (KWGT's picker and its size lookup read these entries)."""
    from io import BytesIO
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB", (w, h), "#2f3542")
    d = ImageDraw.Draw(img)
    s = min(w, h) * 0.9
    x0, y0 = (w - s) / 2, (h - s) / 2
    rgb = lambda c: "#" + c[3:]
    d.rounded_rectangle([x0, y0, x0 + s, y0 + s], radius=s * 0.11, fill=rgb(BG))
    try:
        big, small = ImageFont.truetype("arial.ttf", int(s * 0.22)), ImageFont.truetype("arial.ttf", int(s * 0.062))
    except OSError:
        big = small = ImageFont.load_default()
    d.text((x0 + s * 0.075, y0 + s * 0.055), "73°", fill=rgb(WHITE), font=big)
    for i, (t, c) in enumerate([("Clear · Austin, TX", SOFT), ("H 79° · L 65°", SOFT)]):
        d.text((x0 + s * 0.075, y0 + s * (0.33 + i * 0.08)), t, fill=rgb(c), font=small)
    d.text((x0 + s * 0.075, y0 + s * 0.52), "Dew 59° · SSE 10 G22", fill=rgb(MID), font=small)
    py = y0 + s * (1 - 0.065 - 0.12)
    d.rounded_rectangle([x0 + s * 0.07, py, x0 + s * 0.93, py + s * 0.12], radius=s * 0.06, fill=rgb(PILL))
    d.text((x0 + s * 0.11, py + s * 0.03), "Sunset 5:31 PM", fill=rgb(MUTED), font=small)
    out = BytesIO()
    img.save(out, "JPEG", quality=80)
    return out.getvalue()


with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    z.writestr("preset.json", json.dumps(preset, ensure_ascii=False, indent=1))
    z.writestr("preset_thumb_portrait.jpg", thumbnail(1024, 1024))
    z.writestr("preset_thumb_landscape.jpg", thumbnail(1024, 1024))
print(f"wrote {OUT} ({OUT.stat().st_size} bytes)")
