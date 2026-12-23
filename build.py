#!/usr/bin/env python3
"""
Honest Sans — OpenType Color Font Builder

Builds Honest Sans from Geist Regular (SIL OFL 1.1) using pure OpenType tables:
  - GSUB `calt`: Case-insensitive, word-boundary-guarded corporate BS -> honest translations
  - GSUB `ss12`: Switches translated glyphs to COLRv0 highlighted variants (zero layout shift)
  - COLRv0 + CPAL v1: Soft translucent highlight pill + accent ink with Light & Dark palettes

Usage:
  uv run --with fonttools --with brotli --with uharfbuzz python build.py
"""

from __future__ import annotations

import io
import json
import os
import re
import shutil
import urllib.request
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

import uharfbuzz as hb
from fontTools.colorLib import builder as colorBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables import otTables as ot
from fontTools.varLib.instancer import instantiateVariableFont

ROOT = Path(__file__).resolve().parent
SHARED_BASE_DIR = ROOT.parent / "_base-fonts"
CACHE_DIR = ROOT / ".cache"
DIST_DIR = ROOT / "dist"
DOCS_DIR = ROOT / "docs"

GEIST_VAR_URL = (
    "https://raw.githubusercontent.com/google/fonts/main/ofl/geist/Geist%5Bwght%5D.ttf"
)
GEIST_OFL_URL = (
    "https://raw.githubusercontent.com/google/fonts/main/ofl/geist/OFL.txt"
)

# ---------------------------------------------------------------------------
# Curated Dictionary of Corporate / Email / Slack / LinkedIn BS (80 phrases)
# Tuple: (trigger, replacement, category)
#
# Notes:
# - Matching is case-insensitive.
# - Apostrophes `'` in triggers match both straight `'` (U+0027) and curly `’` (U+2019).
# - Hyphens `-` in triggers match both hyphen `-` (U+002D) and space ` ` (U+0020).
# - Word-boundary guards prevent partial-word misfires (e.g., "synergyland").
# - Rules are automatically sorted longest-first so longer phrases always win.
# ---------------------------------------------------------------------------
PHRASES: List[Tuple[str, str, str]] = [
    # Email Passive-Aggression
    ("hope this email finds you well", "i truly don’t care", "Email"),
    ("hope this finds you well", "i don’t care", "Email"),
    ("as per my last email", "can you read?", "Email"),
    ("per my last email", "can you read?", "Email"),
    ("as previously mentioned", "i already told you", "Email"),
    ("not sure if you saw this", "you saw this", "Email"),
    ("correct me if i'm wrong", "i’m not wrong", "Email"),
    ("apologies for the delay", "i ignored this", "Email"),
    ("sorry for the delay", "i ignored this", "Email"),
    ("with all due respect", "you’re wrong", "Email"),
    ("thanks in advance", "not optional", "Email"),
    ("just following up", "stop ignoring me", "Email"),
    ("just checking in", "reply already", "Email"),
    ("friendly reminder", "do your job", "Email"),
    ("gentle reminder", "do your job", "Email"),
    ("to be transparent", "bad news", "Email"),
    ("please advise", "fix your mess", "Email"),
    ("as discussed", "you forgot", "Email"),
    ("kind regards", "whatever", "Email"),
    ("warm regards", "whatever", "Email"),
    ("best regards", "bye", "Email"),
    ("looping in", "snitching to", "Email"),
    ("cc'ing", "tattling to", "Email"),
    # Meetings & Slack
    ("at the end of the day", "obviously", "Meetings & Slack"),
    ("keep me in the loop", "let me micromanage", "Meetings & Slack"),
    ("let's circle back", "never", "Meetings & Slack"),
    ("take this offline", "stop talking", "Meetings & Slack"),
    ("take it offline", "stop talking", "Meetings & Slack"),
    ("double click on", "overanalyze", "Meetings & Slack"),
    ("pick your brain", "use you for free", "Meetings & Slack"),
    ("moving forward", "don’t do that again", "Meetings & Slack"),
    ("going forward", "don’t do that again", "Meetings & Slack"),
    ("put a pin in", "forget about", "Meetings & Slack"),
    ("action items", "your homework", "Meetings & Slack"),
    ("circle back", "never", "Meetings & Slack"),
    ("let's align", "agree with me", "Meetings & Slack"),
    ("on my radar", "being ignored", "Meetings & Slack"),
    ("unpack this", "overthink this", "Meetings & Slack"),
    ("quick sync", "pointless meeting", "Meetings & Slack"),
    ("quick chat", "30-min ambush", "Meetings & Slack"),
    ("touch base", "bother you", "Meetings & Slack"),
    ("deep dive", "google it", "Meetings & Slack"),
    ("alignment", "agree with me", "Meetings & Slack"),
    ("hard stop", "done with you", "Meetings & Slack"),
    ("bio break", "peeing", "Meetings & Slack"),
    ("ping me", "interrupt me", "Meetings & Slack"),
    # LinkedIn Cringe
    ("thrilled to announce", "please clap", "LinkedIn"),
    ("actionable insights", "obvious stuff", "LinkedIn"),
    ("low-hanging fruit", "bare minimum", "LinkedIn"),
    ("excited to share", "humblebragging", "LinkedIn"),
    ("move the needle", "do anything", "LinkedIn"),
    ("mission-critical", "barely working", "LinkedIn"),
    ("boil the ocean", "waste time", "LinkedIn"),
    ("thought leader", "posts all day", "LinkedIn"),
    ("paradigm shift", "new logo", "LinkedIn"),
    ("best-in-class", "overpriced", "LinkedIn"),
    ("open to work", "desperate", "LinkedIn"),
    ("game-changer", "mid update", "LinkedIn"),
    ("crushing it", "burning out", "LinkedIn"),
    ("data-driven", "cherry-picked", "LinkedIn"),
    ("humbled to", "bragging that i", "LinkedIn"),
    ("honored to", "bragging that i", "LinkedIn"),
    ("north star", "vague guess", "LinkedIn"),
    ("disruptive", "probably illegal", "LinkedIn"),
    ("disrupting", "copying", "LinkedIn"),
    ("bandwidth", "energy", "LinkedIn"),
    ("value-add", "filler", "LinkedIn"),
    ("pivoting", "failing", "LinkedIn"),
    ("synergy", "layoffs", "LinkedIn"),
    # Job Listings & HR Speak
    ("fast-paced environment", "total chaos", "Jobs & HR"),
    ("work hard, play hard", "burnout culture", "Jobs & HR"),
    ("work hard play hard", "burnout culture", "Jobs & HR"),
    ("competitive salary", "underpaid", "Jobs & HR"),
    ("we are a family", "unpaid overtime", "Jobs & HR"),
    ("we're a family", "unpaid overtime", "Jobs & HR"),
    ("wear many hats", "do 3 jobs", "Jobs & HR"),
    ("unlimited pto", "guilt-trip pto", "Jobs & HR"),
    ("restructuring", "layoffs", "Jobs & HR"),
    ("self-starter", "zero training", "Jobs & HR"),
    ("rightsizing", "layoffs", "Jobs & HR"),
    ("rockstar", "overworked", "Jobs & HR"),
    ("ninja", "underpaid", "Jobs & HR"),
]


def slugify(text: str) -> str:
    s = text.lower().replace("'", "").replace(",", "_c")
    s = re.sub(r"[^a-z0-9]+", "_", s).strip("_")
    return s


def ensure_base_font() -> Tuple[Path, Path]:
    """Locate shared base font & OFL license, or download automatically."""
    local_ttf = SHARED_BASE_DIR / "Geist-Variable.ttf"
    local_ofl = SHARED_BASE_DIR / "Geist-OFL.txt"

    if local_ttf.exists():
        ttf_path = local_ttf
    else:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        ttf_path = CACHE_DIR / "Geist-Variable.ttf"
        if not ttf_path.exists():
            print(f"Downloading Geist variable font from {GEIST_VAR_URL} ...")
            urllib.request.urlretrieve(GEIST_VAR_URL, ttf_path)

    if local_ofl.exists():
        ofl_path = local_ofl
    else:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        ofl_path = CACHE_DIR / "Geist-OFL.txt"
        if not ofl_path.exists():
            print(f"Downloading Geist OFL license from {GEIST_OFL_URL} ...")
            urllib.request.urlretrieve(GEIST_OFL_URL, ofl_path)

    return ttf_path, ofl_path


def update_name_table(font: TTFont) -> int:
    """Set clean Honest Sans name records (preserving OFL copyright) and add ss12 UI name."""
    name_table = font["name"]

    # Remove old records that still reference Geist as the primary/family/postscript name
    ids_to_replace = {0, 1, 2, 3, 4, 5, 6, 8, 9, 10, 11, 12, 13, 14, 16, 17, 25}
    name_table.names = [
        nr for nr in name_table.names if nr.nameID not in ids_to_replace
    ]

    entries = {
        0: "Copyright 2024 The Geist Project Authors; Honest Sans OpenType modifications 2026 edeyow (SIL OFL 1.1)",
        1: "Honest Sans",
        2: "Regular",
        3: "1.000;HNST;HonestSans-Regular",
        4: "Honest Sans Regular",
        5: "Version 1.000",
        6: "HonestSans-Regular",
        8: "edeyow (derived from Geist by Vercel)",
        9: "edeyow (OpenType engineering); Geist by Basement.studio & Vercel",
        10: "An OpenType color font that translates corporate and LinkedIn jargon into brutal honesty live as you type, with zero JavaScript.",
        11: "https://github.com/edeyow/honest-sans",
        12: "https://github.com/edeyow/honest-sans",
        13: "This Font Software is licensed under the SIL Open Font License, Version 1.1. This license is available with a FAQ at: https://openfontlicense.org",
        14: "https://openfontlicense.org",
    }

    for name_id, value in entries.items():
        # Windows Unicode BMP (platformID=3, platEncID=1, langID=0x0409)
        name_table.setName(value, name_id, 3, 1, 0x0409)
        # Macintosh Roman (platformID=1, platEncID=0, langID=0) for max compatibility
        mac_val = value.encode("ascii", "replace").decode("ascii")
        name_table.setName(mac_val, name_id, 1, 0, 0)

    # Add UI nameID for ss12 (CPAL palette/entry names are added by colorBuilder.buildCPAL)
    ss12_name_id = name_table.addName("Highlight honest translations")

    return ss12_name_id


def make_rounded_rect_glyph(
    glyph_set,
    x0: int,
    y0: int,
    x1: int,
    y1: int,
    radius: int,
):
    """Build a crisp clockwise TrueType rounded-rectangle glyph."""
    r = max(1, min(radius, (x1 - x0) // 2, (y1 - y0) // 2))
    pen = TTGlyphPen(glyph_set)
    # TrueType outer contours wind clockwise:
    # start bottom-left after corner -> left edge up -> top-left corner -> top edge -> ...
    pen.moveTo((x0, y0 + r))
    pen.lineTo((x0, y1 - r))
    pen.qCurveTo((x0, y1), (x0 + r, y1))
    pen.lineTo((x1 - r, y1))
    pen.qCurveTo((x1, y1), (x1, y1 - r))
    pen.lineTo((x1, y0 + r))
    pen.qCurveTo((x1, y0), (x1 - r, y0))
    pen.lineTo((x0 + r, y0))
    pen.qCurveTo((x0, y0), (x0, y0 + r))
    pen.closePath()
    return pen.glyph()


def shape_replacement_text(
    hb_font: hb.Font, glyph_order: Sequence[str], text: str
) -> Tuple[List[Tuple[str, int, int]], int]:
    """Shape replacement text using uharfbuzz on base Geist Regular for exact kerning."""
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(hb_font, buf, {"liga": True, "kern": True})

    placements: List[Tuple[str, int, int]] = []
    cursor_x = 0
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
        gname = glyph_order[info.codepoint]
        placements.append((gname, cursor_x + pos.x_offset, pos.y_offset))
        cursor_x += pos.x_advance
    return placements, cursor_x


def make_coverage(glyphs: Sequence[str], glyph_id_map: Dict[str, int]) -> ot.Coverage:
    cov = ot.Coverage()
    cov.glyphs = sorted(dict.fromkeys(glyphs), key=lambda g: glyph_id_map[g])
    return cov


def build_single_subst_lookup(mapping: Dict[str, str]) -> ot.Lookup:
    st = ot.SingleSubst()
    st.mapping = dict(mapping)
    lk = ot.Lookup()
    lk.LookupType = 1
    lk.LookupFlag = 0
    lk.SubTable = [st]
    lk.SubTableCount = 1
    return lk


def build_chain_context_subtable(
    backtrack_covs: List[ot.Coverage],
    input_covs: List[ot.Coverage],
    lookahead_covs: List[ot.Coverage],
    subst_records: List[Tuple[int, int]],
) -> ot.ChainContextSubst:
    st = ot.ChainContextSubst()
    st.Format = 3
    st.BacktrackCoverage = backtrack_covs
    st.BacktrackGlyphCount = len(backtrack_covs)
    st.InputCoverage = input_covs
    st.InputGlyphCount = len(input_covs)
    st.LookAheadCoverage = lookahead_covs
    st.LookAheadGlyphCount = len(lookahead_covs)

    records = []
    for seq_idx, lookup_idx in subst_records:
        rec = ot.SubstLookupRecord()
        rec.SequenceIndex = seq_idx
        rec.LookupListIndex = lookup_idx
        records.append(rec)
    st.SubstLookupRecord = records
    st.SubstCount = len(records)
    return st


def build_honest_sans() -> None:
    ttf_path, ofl_path = ensure_base_font()
    print(f"Loading base variable font: {ttf_path}")
    var_font = TTFont(ttf_path)

    print("Instantiating static Regular (wght=400)...")
    font = instantiateVariableFont(var_font, {"wght": 400})

    # Clean up variable-only STAT table for a pure static TTF
    if "STAT" in font:
        del font["STAT"]

    # Update name table & reserve UI name ID for ss12
    ss12_name_id = update_name_table(font)

    # Serialize base static font to memory so uharfbuzz can shape replacement strings
    base_bytes = io.BytesIO()
    font.save(base_bytes)
    hb_blob = hb.Blob(base_bytes.getvalue())
    hb_face = hb.Face(hb_blob)
    hb_font = hb.Font(hb_face)
    base_glyph_order = list(font.getGlyphOrder())

    cmap = font.getBestCmap()
    glyf = font["glyf"]
    hmtx = font["hmtx"]
    glyph_set = font.getGlyphSet()

    # Deduplicate and sort phrases longest-first (tie-break alphabetically for determinism)
    seen_triggers = set()
    entries = []
    for trigger, replacement, category in PHRASES:
        key = trigger.lower()
        if key in seen_triggers:
            raise ValueError(f"Duplicate trigger phrase: {trigger!r}")
        seen_triggers.add(key)
        entries.append(
            {
                "id": slugify(trigger),
                "trigger": trigger,
                "replacement": replacement,
                "category": category,
            }
        )

    # Ensure unique IDs
    ids = [e["id"] for e in entries]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate slug IDs detected in PHRASES")

    # Sort longest trigger first so e.g. "let's circle back" wins over "circle back"
    entries.sort(key=lambda e: (-len(e["trigger"]), e["trigger"]))

    print(f"Building composite & COLR glyphs for {len(entries)} phrases...")

    new_glyphs: List[str] = []

    # 1. Create zero-width empty glyphs `zblank` and `zblank_sp`
    # `zblank_sp` is used for spaces inside phrase tails, then immediately merged
    # with the preceding `zblank` via a 2-glyph LigatureSubst (`zblank + zblank_sp -> zblank`)
    # so WebKit/Safari doesn't inflate hidden spaces while Chrome keeps 100% advance on char 0.
    zblank_name = "zblank"
    zblank_sp_name = "zblank_sp"
    glyf[zblank_name] = TTGlyphPen(glyph_set).glyph()
    hmtx[zblank_name] = (0, 0)
    glyf[zblank_sp_name] = TTGlyphPen(glyph_set).glyph()
    hmtx[zblank_sp_name] = (0, 0)
    new_glyphs.extend([zblank_name, zblank_sp_name])

    # 2. Build composite text glyph, pill background glyph, and highlighted COLR glyph
    colr_layers: Dict[str, List[Tuple[str, int]]] = {}
    ss12_mapping: Dict[str, str] = {}

    # Pill vertical geometry safely within Geist metrics:
    # capHeight=710, g yMin=-162, hhea=[1005,-295], usWin=[1088,262]
    PILL_Y0 = -205
    PILL_Y1 = 815
    PILL_PAD_X = 20
    PILL_RADIUS = 95

    for entry in entries:
        pid = entry["id"]
        repl = entry["replacement"]
        main_gname = f"honest.{pid}"
        bg_gname = f"honest.{pid}.bg"
        hl_gname = f"honest.{pid}.hl"

        placements, total_adv = shape_replacement_text(hb_font, base_glyph_order, repl)

        # Build composite glyph for the honest text
        pen = TTGlyphPen(glyph_set)
        first_x_min = None
        for gname, x_pos, y_pos in placements:
            # Skip empty glyphs (like `space`) — only add components for glyphs with outlines
            g = glyf[gname]
            if g.numberOfContours == 0:
                continue
            pen.addComponent(gname, (1, 0, 0, 1, int(round(x_pos)), int(round(y_pos))))
            gx_min = getattr(g, "xMin", 0) + int(round(x_pos))
            if first_x_min is None or gx_min < first_x_min:
                first_x_min = gx_min

        lsb = first_x_min if first_x_min is not None else 0
        glyf[main_gname] = pen.glyph()
        hmtx[main_gname] = (int(round(total_adv)), int(round(lsb)))

        # Build rounded highlight pill background glyph
        glyf[bg_gname] = make_rounded_rect_glyph(
            glyph_set,
            -PILL_PAD_X,
            PILL_Y0,
            int(round(total_adv)) + PILL_PAD_X,
            PILL_Y1,
            PILL_RADIUS,
        )
        hmtx[bg_gname] = (int(round(total_adv)), -PILL_PAD_X)

        # Build fallback glyph for highlighted variant (identical advance width -> zero layout shift)
        hl_pen = TTGlyphPen(glyph_set)
        hl_pen.addComponent(main_gname, (1, 0, 0, 1, 0, 0))
        glyf[hl_gname] = hl_pen.glyph()
        hmtx[hl_gname] = (int(round(total_adv)), int(round(lsb)))

        # Register COLRv0 layers: background pill (color 0) + accent text (color 1)
        colr_layers[hl_gname] = [
            (bg_gname, 0),
            (main_gname, 1),
        ]
        ss12_mapping[main_gname] = hl_gname

        new_glyphs.extend([main_gname, bg_gname, hl_gname])

    # Update GlyphOrder and build glyph->ID map for sorted OpenType Coverage tables
    final_glyph_order = base_glyph_order + new_glyphs
    font.setGlyphOrder(final_glyph_order)
    glyph_id_map = {g: i for i, g in enumerate(final_glyph_order)}

    # Register new glyphs as Base glyphs (class 1) in GDEF
    if "GDEF" in font and getattr(font["GDEF"].table, "GlyphClassDef", None):
        class_defs = font["GDEF"].table.GlyphClassDef.classDefs
        for gname in new_glyphs:
            class_defs[gname] = 1

    # 3. Build COLRv0 + CPAL v1 (Light & Dark palettes)
    # Light palette (usable with light background = 0x0001):
    #   0: soft rose blush pill (#FDE8EA @ 92% alpha)
    #   1: deep editorial crimson text (#B91C1C @ 100%, >5.2:1 WCAG AA contrast)
    # Dark palette (usable with dark background = 0x0002):
    #   0: translucent rose glow pill (rgba(244, 63, 94, 0.24))
    #   1: luminous coral-rose text (#FB7185 @ 100%)
    palettes = [
        [
            (0.992, 0.910, 0.918, 0.92),
            (0.725, 0.110, 0.110, 1.00),
        ],
        [
            (0.96, 0.25, 0.37, 0.24),
            (0.99, 0.45, 0.52, 1.00),
        ],
    ]
    font["CPAL"] = colorBuilder.buildCPAL(
        palettes,
        paletteTypes=[
            colorBuilder.ColorPaletteType.USABLE_WITH_LIGHT_BACKGROUND,
            colorBuilder.ColorPaletteType.USABLE_WITH_DARK_BACKGROUND,
        ],
        paletteLabels=["Light", "Dark"],
        paletteEntryLabels=["Highlight background", "Highlight text"],
        nameTable=font["name"],
    )
    font["COLR"] = colorBuilder.buildCOLR(colr_layers, version=0)

    # 4. Build GSUB `calt` and `ss12` lookups
    print("Compiling OpenType GSUB calt & ss12 contextual rules...")
    gsub = font["GSUB"].table
    lookups = gsub.LookupList.Lookup

    # Build character -> glyph-class helper
    # Letters match case-insensitively; apostrophe matches ' and ’; hyphen matches - and space.
    def char_to_glyphs(ch: str) -> List[str]:
        if ch.isalpha():
            lo = cmap[ord(ch.lower())]
            hi = cmap[ord(ch.upper())]
            return [lo, hi] if lo != hi else [lo]
        if ch == "'":
            return [cmap[0x0027], cmap[0x2019]]
        if ch == "-":
            return [cmap[0x002D], cmap[0x0020]]
        return [cmap[ord(ch)]]

    # Build word-boundary letter class (A-Z, a-z, plus common accented Latin & digits/underscore?
    # Keep letters A-Z, a-z, Latin-1 letters, and standard fi/fl/ff/tt ligatures as defensive guard)
    letter_glyphs: List[str] = []
    for cp in range(0x0041, 0x005B):
        if cp in cmap:
            letter_glyphs.append(cmap[cp])
    for cp in range(0x0061, 0x007B):
        if cp in cmap:
            letter_glyphs.append(cmap[cp])
    for cp in range(0x00C0, 0x0250):
        if cp in cmap and chr(cp).isalpha():
            letter_glyphs.append(cmap[cp])
    for extra in ("fi", "fl", "f_f.liga", "t_t.liga"):
        if extra in glyf:
            letter_glyphs.append(extra)
    letter_cov = make_coverage(letter_glyphs, glyph_id_map)

    # Collect all possible glyphs that can appear at positions 1..N-1 of any trigger
    all_tail_glyphs: set[str] = set()
    for entry in entries:
        for ch in entry["trigger"][1:]:
            all_tail_glyphs.update(char_to_glyphs(ch))

    # Shared SingleSubst lookup that turns tail characters into `zblank`
    # (and `space` into `zblank_sp` so a final LigatureSubst can swallow it cleanly in WebKit)
    space_gname = cmap[0x0020]
    zblank_lookup_idx = len(lookups)
    lookups.append(
        build_single_subst_lookup(
            {
                g: (zblank_sp_name if g == space_gname else zblank_name)
                for g in sorted(all_tail_glyphs)
            }
        )
    )

    # Create one self-contained ChainContextSubst lookup per phrase (longest-first).
    # Each phrase lookup has 3 Format-3 subtables:
    #   [0] Backtrack=[LETTER], Input=phrase -> Subst=[]  (guard: preceded by a letter)
    #   [1] Input=phrase, LookAhead=[LETTER] -> Subst=[]  (guard: followed by a letter)
    #   [2] Input=phrase -> Subst=[(0, sub_honest), (1..N-1, sub_zblank)]
    # Using one lookup per phrase eliminates any cross-phrase guard interference
    # and keeps every lookup small (well below 16-bit offset limits).
    calt_lookup_indices: List[int] = []
    for entry in entries:
        pid = entry["id"]
        trigger = entry["trigger"]
        main_gname = f"honest.{pid}"

        input_covs = [make_coverage(char_to_glyphs(ch), glyph_id_map) for ch in trigger]

        # SingleSubst for position 0 -> honest.<pid>
        first_glyphs = char_to_glyphs(trigger[0])
        sub_first_idx = len(lookups)
        lookups.append(
            build_single_subst_lookup({g: main_gname for g in first_glyphs})
        )

        # Build the 3 subtables (guard before, guard after, match)
        st_guard_before = build_chain_context_subtable(
            backtrack_covs=[letter_cov],
            input_covs=input_covs,
            lookahead_covs=[],
            subst_records=[],
        )
        st_guard_after = build_chain_context_subtable(
            backtrack_covs=[],
            input_covs=input_covs,
            lookahead_covs=[letter_cov],
            subst_records=[],
        )
        subst_recs = [(0, sub_first_idx)] + [
            (i, zblank_lookup_idx) for i in range(1, len(trigger))
        ]
        st_match = build_chain_context_subtable(
            backtrack_covs=[],
            input_covs=input_covs,
            lookahead_covs=[],
            subst_records=subst_recs,
        )

        chain_lk = ot.Lookup()
        chain_lk.LookupType = 6
        chain_lk.LookupFlag = 0
        chain_lk.SubTable = [st_guard_before, st_guard_after, st_match]
        chain_lk.SubTableCount = 3

        chain_idx = len(lookups)
        lookups.append(chain_lk)
        calt_lookup_indices.append(chain_idx)

    # Final calt cleanup lookup: merge `zblank + zblank_sp -> zblank` (LigatureSubst)
    # Every phrase's first word is >= 2 chars, so every internal space is preceded by `zblank`.
    # Swallowing `zblank_sp` into a ligature prevents WebKit/Safari from adding full space
    # widths to hidden spaces, without disturbing Chrome's char-0 advance distribution.
    lig_st = ot.LigatureSubst()
    lig_entry = ot.Ligature()
    lig_entry.Component = [zblank_sp_name]
    lig_entry.CompCount = 2
    lig_entry.LigGlyph = zblank_name
    lig_st.ligatures = {zblank_name: [lig_entry]}
    lig_lk = ot.Lookup()
    lig_lk.LookupType = 4
    lig_lk.LookupFlag = 0
    lig_lk.SubTable = [lig_st]
    lig_lk.SubTableCount = 1
    lig_cleanup_idx = len(lookups)
    lookups.append(lig_lk)
    calt_lookup_indices.append(lig_cleanup_idx)

    # IMPORTANT: Move `liga` lookups AFTER `calt` in LookupList execution order so
    # Geist's `fi`/`fl`/`ff`/`tt` ligatures don't swallow letters inside triggers like
    # "hope this finds you well" or "take this offline", while non-translated words
    # still keep Geist's ligatures!
    for fr in gsub.FeatureList.FeatureRecord:
        if fr.FeatureTag == "liga":
            new_liga_indices = []
            for old_idx in fr.Feature.LookupListIndex:
                new_idx = len(lookups)
                lookups.append(lookups[old_idx])
                new_liga_indices.append(new_idx)
            fr.Feature.LookupListIndex = new_liga_indices
            fr.Feature.LookupCount = len(new_liga_indices)

    # Build `ss12` SingleSubst lookup (honest.<id> -> honest.<id>.hl) AFTER `calt`
    ss12_lookup_idx = len(lookups)
    lookups.append(build_single_subst_lookup(ss12_mapping))
    gsub.LookupList.LookupCount = len(lookups)

    # Create FeatureRecords for `calt` and `ss12`
    calt_feat = ot.Feature()
    calt_feat.FeatureParams = None
    calt_feat.LookupListIndex = calt_lookup_indices
    calt_feat.LookupCount = len(calt_lookup_indices)
    calt_rec = ot.FeatureRecord()
    calt_rec.FeatureTag = "calt"
    calt_rec.Feature = calt_feat

    ss12_params = ot.FeatureParamsStylisticSet()
    ss12_params.Version = 0
    ss12_params.UINameID = ss12_name_id
    ss12_feat = ot.Feature()
    ss12_feat.FeatureParams = ss12_params
    ss12_feat.LookupListIndex = [ss12_lookup_idx]
    ss12_feat.LookupCount = 1
    ss12_rec = ot.FeatureRecord()
    ss12_rec.FeatureTag = "ss12"
    ss12_rec.Feature = ss12_feat

    # Insert `calt` and `ss12` into FeatureList keeping strict alphabetical order
    # and remapping all ScriptList LangSys feature indices cleanly.
    old_records = list(gsub.FeatureList.FeatureRecord)
    indexed_records = [(i, rec) for i, rec in enumerate(old_records)]
    indexed_records.append((-1, calt_rec))
    indexed_records.append((-2, ss12_rec))
    indexed_records.sort(key=lambda pair: pair[1].FeatureTag)

    old_to_new: Dict[int, int] = {}
    new_records: List[ot.FeatureRecord] = []
    calt_new_idx = -1
    ss12_new_idx = -1
    for new_i, (old_i, rec) in enumerate(indexed_records):
        new_records.append(rec)
        if old_i >= 0:
            old_to_new[old_i] = new_i
        elif old_i == -1:
            calt_new_idx = new_i
        elif old_i == -2:
            ss12_new_idx = new_i

    gsub.FeatureList.FeatureRecord = new_records
    gsub.FeatureList.FeatureCount = len(new_records)

    def remap_langsys(ls: ot.LangSys) -> None:
        remapped = [old_to_new[idx] for idx in ls.FeatureIndex]
        if calt_new_idx not in remapped:
            remapped.append(calt_new_idx)
        if ss12_new_idx not in remapped:
            remapped.append(ss12_new_idx)
        remapped.sort()
        ls.FeatureIndex = remapped
        ls.FeatureCount = len(remapped)
        if ls.ReqFeatureIndex != 0xFFFF:
            ls.ReqFeatureIndex = old_to_new[ls.ReqFeatureIndex]

    for sr in gsub.ScriptList.ScriptRecord:
        if sr.Script.DefaultLangSys is not None:
            remap_langsys(sr.Script.DefaultLangSys)
        for lsr in sr.Script.LangSysRecord:
            remap_langsys(lsr.LangSys)

    # 5. Save TTF and WOFF2 to dist/ and docs/, plus OFL.txt and phrases.json
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    DOCS_DIR.mkdir(parents=True, exist_ok=True)

    ttf_out = DIST_DIR / "HonestSans-Regular.ttf"
    woff2_out = DIST_DIR / "HonestSans-Regular.woff2"

    print(f"Saving {ttf_out} ...")
    font.flavor = None
    font.save(ttf_out)

    print(f"Saving {woff2_out} ...")
    font.flavor = "woff2"
    font.save(woff2_out)

    # Copy font artifacts and OFL license to docs/ and repo root
    shutil.copy2(ttf_out, DOCS_DIR / "HonestSans-Regular.ttf")
    shutil.copy2(woff2_out, DOCS_DIR / "HonestSans-Regular.woff2")
    shutil.copy2(ofl_path, ROOT / "OFL.txt")
    shutil.copy2(ofl_path, DOCS_DIR / "OFL.txt")

    # Export canonical phrase dictionary (preserving display order by category)
    display_entries = [
        {
            "id": slugify(trigger),
            "trigger": trigger,
            "replacement": replacement,
            "category": category,
        }
        for trigger, replacement, category in PHRASES
    ]
    for target_json in (ROOT / "phrases.json", DOCS_DIR / "phrases.json"):
        target_json.write_text(
            json.dumps(display_entries, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    ttf_kb = ttf_out.stat().st_size / 1024
    woff2_kb = woff2_out.stat().st_size / 1024
    print(
        f"Done! Built Honest Sans with {len(entries)} phrases "
        f"({ttf_kb:.1f} KB TTF, {woff2_kb:.1f} KB WOFF2)."
    )


if __name__ == "__main__":
    build_honest_sans()
