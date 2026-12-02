"""Build the KWGT weather card (weather-card.kwgt) from code.

The card reads two things live, so it only ever has to be imported once:
  - the weather, from the wx-widget Worker (worker/wx-widget.js) for the phone's location;
  - its LOOK, from kwgt/weather-card.style.json on GitHub (colors, sizes, which lines show, labels,
    two spare lines). Edit that file and push: the widget picks it up on its next refresh.
The values in the style file are also baked in here as fallbacks for when the phone is offline.

Layout: temp + icon, conditions · place, high/low at the top; dew + wind (and WBGT/wind chill, precip,
when present) pinned above a bottom pill that shows the single most relevant thing.
Sizes are fractions of the widget (si(rwidth), shrunk on short widgets), so it fills any widget size.

Format reference: KWGT 3.82 preset files, see github.com/sohambagchi/SKILLS (kustom/...).
Run:  python kwgt/build_card.py  -> kwgt/weather-card.kwgt
Only re-import the .kwgt for STRUCTURAL changes (new kinds of elements); everything else is the style file.
"""
import json
import time
import uuid
import zipfile
from pathlib import Path

HERE = Path(__file__).parent
OUT = HERE / "weather-card.kwgt"
STYLE_FILE = HERE / "weather-card.style.json"
WORKER = "https://wx-widget.hayden1234g.workers.dev/"
STYLE_URL = "https://raw.githubusercontent.com/hayden1234g/weather/main/kwgt/weather-card.style.json"
STYLE = json.loads(STYLE_FILE.read_text(encoding="utf-8"))


# ---- formula pieces (no surrounding $) ----
def lit(v):
    return str(v) if isinstance(v, (int, float)) else f'"{v}"'


def S(path):
    """A style value from the live style file, falling back to the baked-in value."""
    d = STYLE
    for k in path.split("."):
        d = d[k]
    q = f'wg(gv(st), json, ".{path}")'
    return f'if({q}="", {lit(d)}, {q})'


def F(path):
    """A weather field from the Worker."""
    return f'wg(gv(wx), json, ".{path}")'


UNIT = "if(si(rwidth) < si(rheight)*0.9, si(rwidth), si(rheight)*0.9)"


def U(expr):  # font / vertical size: fraction of the unit
    return f"${UNIT}*({expr})$"


def W(expr):  # horizontal size: fraction of the width
    return f"$si(rwidth)*({expr})$"


MX = S("size.margin_x")
LINE = S("size.line")
BODY_W = W(f"1 - 2*{MX}")


def bind(module, **formulas):
    """Drive properties from formulas (toggle 10). Static values stay as fallbacks."""
    module.setdefault("internal_toggles", {}).update({k: 10 for k in formulas})
    module.setdefault("internal_formulas", {}).update(formulas)
    return module


def text(expr, size, color, title, one_line=True, **extra):
    m = {"internal_type": "TextModule", "internal_title": title, "text_expression": expr,
         "text_size": 30, "paint_color": "#FFFFFFFF", **extra}
    f = {"text_size": U(size), "paint_color": color}
    if one_line:  # cut off with … if it's too long
        m.update(text_size_type="FIXED_WIDTH", text_lines=1, text_width=300)
        f["text_width"] = BODY_W
    return bind(m, **f)


def visible(cond_hidden, child, title, **extra):
    """Wrap a module in an Overlap that is removed (takes no space) when `cond_hidden` is true."""
    return bind({"internal_type": "OverlapLayerModule", "internal_title": title, "viewgroup_items": [child], **extra},
                config_visible=f"$if({cond_hidden}, REMOVE, ALWAYS)$")


def off(key):
    return f"{S('show.' + key)}=0"


def empty(field):
    return f'{F(field)}=""'


def C(key):
    return f"${S('colors.' + key)}$"


# ---- pieces of the card ----
gust = f'$if({empty("gust")}, "", " G" + {F("gust")})$'
place = f'$if({off("place")}, "", " · " + {F("place")})$'


def spare(which, title):
    path = S(f"spare.{which}.path")
    return visible(f'{path}=""',
                   text(f"${S(f'spare.{which}.prefix')}$$wg(gv(wx), json, {path})$", LINE,
                        f"${S(f'spare.{which}.color')}$", title), title + " (spare)")


top = bind({
    "internal_type": "StackLayerModule", "internal_title": "Now", "config_stacking": "VERTICAL_LEFT",
    "position_anchor": "TOPLEFT", "viewgroup_items": [
        text(f"${F('temp')}$°", S("size.temp"), C("temp"), "Temperature", one_line=False),
        text(f"${F('cond')}${place}", LINE, C("soft"), "Conditions"),
        visible(off("hilo"), text(f"${F('hilo.text')}$", LINE, C("soft"), "High low"), "High low line"),
        spare("top", "Top extra"),
    ]}, position_offset_x=W(MX), position_offset_y=U(S("size.margin_top")))

pill_on = f"if({off('pill')}, 0, 1)"
details = bind({
    "internal_type": "StackLayerModule", "internal_title": "Details", "config_stacking": "VERTICAL_LEFT",
    "position_anchor": "BOTTOMLEFT", "viewgroup_items": [
        spare("bottom", "Bottom extra"),
        visible(f"{off('feel')} | {empty('feel.text')}",
                text(f"${F('feel.text')}$", LINE, f"$if({empty('feel.color')}, {S('colors.detail')}, {F('feel.color')})$",
                     "WBGT or wind chill"), "Feel line"),
        visible(f"{off('precip')} | {empty('popRow')}",
                text(f"${F('popRow')}$", LINE, C("rain"), "Precip"), "Precip line"),
        visible(off("dew_wind"),
                text(f"${S('text.dew_label')}$ ${F('dew')}$° · ${F('wind')}${gust}", LINE, C("detail"), "Dew and wind"),
                "Dew and wind line"),
    ]}, position_offset_x=W(MX),
    position_offset_y=U(f"{S('size.margin_bottom')} + {pill_on}*({S('size.pill_height')} + {S('size.gap_above_pill')})"))

PH = S("size.pill_height")
pill = visible(f"{off('pill')} | {empty('bottom.text')}", {
    "internal_type": "OverlapLayerModule", "internal_title": "Bottom pill", "viewgroup_items": [
        bind({"internal_type": "ShapeModule", "internal_title": "Pill", "shape_type": "RECT",
              "shape_width": 300, "shape_height": 40, "shape_corners": 20, "paint_color": "#FF262C44",
              "position_anchor": "CENTERLEFT"},
             shape_width=BODY_W, shape_height=U(PH), shape_corners=U(f"({PH})/2"), paint_color=C("pill")),
        bind(text(f"${F('bottom.icon')}$ ${F('bottom.text')}$", S("size.pill_text"),
                  f"$if({empty('bottom.color')}, {S('colors.muted')}, {F('bottom.color')})$",
                  "Bottom text", position_anchor="CENTERLEFT"),
             position_padding_left=W("0.04")),
    ]}, "Bottom line", position_anchor="BOTTOMLEFT")
pill = bind(pill, position_offset_x=W(MX), position_offset_y=U(S("size.margin_bottom")))

icon = bind(visible(off("icon"), text(f"${F('emoji')}$", S("size.icon"), C("temp"), "Icon", one_line=False),
                    "Icon", position_anchor="TOPRIGHT"),
            position_offset_x=W(f"{MX} - 0.005"), position_offset_y=U(f"{S('size.margin_top')} + 0.025"))

background = bind({"internal_type": "ShapeModule", "internal_title": "Card", "shape_type": "RECT",
                   "shape_width": 400, "shape_height": 400, "shape_corners": 44, "paint_color": "#E61B2033",
                   "position_anchor": "CENTER"},
                  shape_width="$si(rwidth)$", shape_height="$si(rheight)$", shape_corners=W(S("size.corner")),
                  paint_color=C("card"))

preset = {
    "preset_info": {
        "title": "Weather card", "description": "NWS weather for where you are; look is live from GitHub",
        # no width/height on purpose: the card is resizable, and KWGT reads a missing size from the
        # landscape thumbnail, which is why both thumbs ship (without them: "File not found")
        "author": "hayden1234g", "id": str(uuid.uuid4()), "version": 13, "release": 382621115,
        "features": "LOCATION DOWNLOAD", "pflags": 0, "locked": False,
        "ts": int(time.time() * 1000),
    },
    "preset_root": {
        "internal_type": "RootLayerModule",
        "globals_list": {
            "wx": {"index": 0, "type": "TEXT", "title": "Weather data URL",
                   "value": WORKER + "?lat=$mu(round, li(lat), 2)$&lon=$mu(round, li(lon), 2)$"},
            "st": {"index": 1, "type": "TEXT", "title": "Style URL (edit the file on GitHub)", "value": STYLE_URL},
        },
        # tap anywhere opens the full forecast for where you are
        "internal_events": [{"type": "SINGLE_TAP", "action": "OPEN_LINK", "url": f"${F('link')}$"}],
        "viewgroup_items": [background, icon, top, details, pill],
    },
}


def thumbnail(w, h, aspect=447 / 398, extra=()):
    """A preview of the card as a real JPEG (KWGT's picker and its size lookup read these entries).
    Mirrors the layout math above with the style file's values (line height ≈ 1.17 × font size);
    `aspect` is height/width of the widget, `extra` adds optional detail lines (text, color)."""
    from io import BytesIO
    from PIL import Image, ImageDraw, ImageFont
    c, s = STYLE["colors"], STYLE["size"]
    rgb = lambda v: "#" + v[3:]
    img = Image.new("RGB", (w, h), "#2f3542")
    d = ImageDraw.Draw(img)
    ch = min(h, w / aspect) * 0.92
    cw = ch / aspect
    x0, y0 = (w - cw) / 2, (h - ch) / 2
    u = min(cw, ch * 0.9)
    f = lambda size: ImageFont.truetype("arial.ttf", int(u * size))
    lh = lambda size: u * size * 1.17
    d.rounded_rectangle([x0, y0, x0 + cw, y0 + ch], radius=cw * s["corner"], fill=rgb(c["card"]))
    x = x0 + cw * s["margin_x"]
    y = y0 + u * s["margin_top"]
    d.text((x, y), "76°", fill=rgb(c["temp"]), font=f(s["temp"])); y += lh(s["temp"])
    for t in ("Sunny · Austin, TX", "H 77° · L 65°"):
        d.text((x, y), t, fill=rgb(c["soft"]), font=f(s["line"])); y += lh(s["line"])
    ix = x0 + cw - cw * (s["margin_x"] - 0.005)
    iy = y0 + u * (s["margin_top"] + 0.025)
    d.ellipse([ix - u * s["icon"] * 0.9, iy + u * 0.02, ix, iy + u * s["icon"] * 0.9 + u * 0.02], fill="#f6c343")
    lines = list(extra) + [("Dew 60° · SSE 15 G25", c["detail"])]
    bottom = u * (s["margin_bottom"] + s["pill_height"] + s["gap_above_pill"])
    y = y0 + ch - bottom - lh(s["line"]) * len(lines)
    for t, col in lines:
        d.text((x, y), t, fill=rgb(col), font=f(s["line"])); y += lh(s["line"])
    py = y0 + ch - u * (s["margin_bottom"] + s["pill_height"])
    d.rounded_rectangle([x, py, x0 + cw - cw * s["margin_x"], py + u * s["pill_height"]],
                        radius=u * s["pill_height"] / 2, fill=rgb(c["pill"]))
    d.text((x + cw * 0.04, py + u * (s["pill_height"] - s["pill_text"] * 1.17) / 2), "Rain 30% after 3 AM",
           fill=rgb(c["rain"]), font=f(s["pill_text"]))
    out = BytesIO()
    img.save(out, "JPEG", quality=80)
    return out.getvalue()


if __name__ == "__main__":
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("preset.json", json.dumps(preset, ensure_ascii=False, indent=1))
        z.writestr("preset_thumb_portrait.jpg", thumbnail(1024, 1024))
        z.writestr("preset_thumb_landscape.jpg", thumbnail(1024, 1024))
    print(f"wrote {OUT} ({OUT.stat().st_size} bytes)")
