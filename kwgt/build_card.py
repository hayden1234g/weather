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
    """A horizontal size: `frac` of the widget's width."""
    return f"$si(rwidth)*{frac}$"


def U(frac):
    """A font or vertical size: `frac` of the width, shrunk on widgets shorter than they are wide."""
    return f"$if(si(rwidth) < si(rheight)*0.9, si(rwidth), si(rheight)*0.9)*{frac}$"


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
    f = {"text_size": U(size)}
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

LINE = 0.076  # body text size

# top group: the headline numbers, pinned to the top
top = bind({
    "internal_type": "StackLayerModule", "internal_title": "Now", "config_stacking": "VERTICAL_LEFT",
    "position_anchor": "TOPLEFT", "viewgroup_items": [
        text(f'$wg(gv(wx), json, ".temp")$°', 0.28, WHITE, "Temperature", font=FONT_LIGHT),
        text(f'$wg(gv(wx), json, ".cond")$ · $wg(gv(wx), json, ".place")$', LINE, SOFT, "Conditions", width=0.84),
        text('$wg(gv(wx), json, ".hilo.text")$', LINE, SOFT, "High low"),
    ]}, position_offset_x=W(0.075), position_offset_y=U(0.05))

# lower group: details, pinned just above the bottom pill; the optional lines grow upward
details = bind({
    "internal_type": "StackLayerModule", "internal_title": "Details", "config_stacking": "VERTICAL_LEFT",
    "position_anchor": "BOTTOMLEFT", "viewgroup_items": [
        only_if(".feel.text", bind(text('$wg(gv(wx), json, ".feel.text")$', LINE, MID, "WBGT or wind chill",
                                        width=0.84), paint_color=color_or(".feel.color", "#FFD4D9E8")), "Feel"),
        only_if(".popRow", text('$wg(gv(wx), json, ".popRow")$', LINE, RAIN, "Precip", width=0.84), "Precip row"),
        text(f'Dew $wg(gv(wx), json, ".dew")$° · $wg(gv(wx), json, ".wind")${gust}', LINE, MID,
             "Dew and wind", width=0.84),
    ]}, position_offset_x=W(0.075), position_offset_y=U(0.065 + 0.145 + 0.04))

icon = bind(text('$wg(gv(wx), json, ".emoji")$', 0.18, WHITE, "Icon", position_anchor="TOPRIGHT"),
            position_offset_x=W(0.07), position_offset_y=U(0.075))

pill = only_if(".bottom.text", {
    "internal_type": "OverlapLayerModule", "internal_title": "Bottom pill", "viewgroup_items": [
        bind({"internal_type": "ShapeModule", "internal_title": "Pill", "shape_type": "RECT",
              "shape_width": 300, "shape_height": 40, "shape_corners": 20, "paint_color": PILL,
              "position_anchor": "CENTERLEFT"},
             shape_width=W(0.86), shape_height=U(0.145), shape_corners=U(0.0725)),
        bind(text('$wg(gv(wx), json, ".bottom.icon")$ $wg(gv(wx), json, ".bottom.text")$', 0.07, MUTED,
                  "Bottom text", width=0.82, position_anchor="CENTERLEFT"),
             position_padding_left=W(0.045), paint_color=color_or(".bottom.color", MUTED)),
    ]}, "Bottom line")
pill = bind({**pill, "position_anchor": "BOTTOMLEFT"}, position_offset_x=W(0.07), position_offset_y=U(0.065))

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
        "viewgroup_items": [background, icon, top, details, pill],
    },
}

def thumbnail(w, h, aspect=447 / 398, extra=()):
    """A preview of the card as a real JPEG (KWGT's picker and its size lookup read these entries).
    Mirrors the layout math above (line height ≈ 1.17 × font size); `aspect` is height/width of the
    widget, `extra` adds optional detail lines (text, color) to check the tight case."""
    from io import BytesIO
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB", (w, h), "#2f3542")
    d = ImageDraw.Draw(img)
    ch = min(h, w / aspect) * 0.92
    cw = ch / aspect
    x0, y0 = (w - cw) / 2, (h - ch) / 2
    u = min(cw, ch * 0.9)
    rgb = lambda c: "#" + c[3:]
    f = lambda size: ImageFont.truetype("arial.ttf", int(u * size))
    lh = lambda size: u * size * 1.17
    d.rounded_rectangle([x0, y0, x0 + cw, y0 + ch], radius=cw * 0.11, fill=rgb(BG))
    x = x0 + cw * 0.075
    y = y0 + u * 0.05
    d.text((x, y), "76°", fill=rgb(WHITE), font=f(0.28)); y += lh(0.28)
    for t in ("Sunny · Austin, TX", "H 77° · L 65°"):
        d.text((x, y), t, fill=rgb(SOFT), font=f(LINE)); y += lh(LINE)
    d.ellipse([x0 + cw - cw * 0.07 - u * 0.16, y0 + u * 0.085, x0 + cw - cw * 0.07, y0 + u * 0.245], fill="#f6c343")
    lines = list(extra) + [("Dew 60° · SSE 15 G25", MID)]
    y = y0 + ch - u * (0.065 + 0.145 + 0.04) - lh(LINE) * len(lines)
    for t, c in lines:
        d.text((x, y), t, fill=rgb(c), font=f(LINE)); y += lh(LINE)
    py = y0 + ch - u * (0.065 + 0.145)
    d.rounded_rectangle([x0 + cw * 0.07, py, x0 + cw * 0.93, py + u * 0.145], radius=u * 0.0725, fill=rgb(PILL))
    d.text((x0 + cw * 0.115, py + u * 0.035), "Rain 30% after 3 AM", fill=rgb(RAIN), font=f(0.07))
    out = BytesIO()
    img.save(out, "JPEG", quality=80)
    return out.getvalue()


with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    z.writestr("preset.json", json.dumps(preset, ensure_ascii=False, indent=1))
    z.writestr("preset_thumb_portrait.jpg", thumbnail(1024, 1024))
    z.writestr("preset_thumb_landscape.jpg", thumbnail(1024, 1024))
print(f"wrote {OUT} ({OUT.stat().st_size} bytes)")
