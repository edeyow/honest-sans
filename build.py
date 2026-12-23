#!/usr/bin/env python3
"""
Honest Sans — OpenType Color Font Builder

Builds Honest Sans from Geist Regular (SIL OFL 1.1) using pure OpenType tables:
  - GSUB `calt`: Case-aware, boundary-guarded corporate BS -> honest translations
  - GSUB `ss12`: Switches translated glyphs to COLRv0 highlighted variants (zero layout shift)
  - COLRv0 + CPAL v1: Soft translucent highlight pill + accent ink with Light & Dark palettes

Usage:
  uv run --with fonttools --with brotli --with uharfbuzz python build.py
"""

from __future__ import annotations

import io
import json
import re
import shutil
import urllib.request
from dataclasses import dataclass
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
# The dictionary: (phrase, honest translation, *other ways to type the phrase)
#
# The words around a phrase stay on the page, so a translation has to do the same grammatical
# job as the phrase it replaces, whatever comes before or after it:
#   "Can we circle back on this next week?"  ->  "Can we give up on this next week?"
#   "It's a deep dive into the data."        ->  "It's a three-hour detour into the data."
#
# - Write translations as they read mid-sentence. The capitalized version is drawn for you.
# - Nouns that can follow "a" or "an" need a translation that takes the same article.
# - The sentence brings its own punctuation, so a translation never ends in any.
# - `^` translates only at the start of a clause and `$` only at the end of one. That keeps
#   "Sounds good." away from "The guitar sounds good", and "as discussed," away from
#   "as discussed in section 3".
# - Apostrophes match both ' and ’. Hyphens match both a hyphen and a space. No-break spaces
#   and hyphens count as normal ones.
# - Longer phrases always win, so list "circle back to" as well when "circle back" won't do.
# - test_font.py wants at least one example sentence for every phrase.
# ---------------------------------------------------------------------------
PHRASES: Dict[str, List[Tuple[str, ...]]] = {
    "Email": [
        ("per my last email", "since you can’t read", "as per my last email"),
        (
            "hope this email finds you well",
            "couldn’t care less",
            "hope this finds you well",
            "hope this message finds you well",
            "hope you're doing well",
        ),
        ("please advise$", "make this your problem"),
        ("kind regards", "mild contempt"),
        ("for your visibility", "so you can’t blame me"),
        ("feel free to", "don’t you dare", "please feel free to"),
        ("sent from my iPhone", "sent from the toilet"),
        ("at your earliest convenience", "before I lose my mind"),
        ("as previously mentioned", "for the last time"),
        ("as discussed$", "since you forgot"),
        ("not sure if you saw this", "pretty sure you saw this"),
        ("correct me if I'm wrong", "correct me, I dare you"),
        (
            "sorry for the delay$",
            "sorry you noticed",
            "^apologies for the delay$",
            "sorry for the late reply",
        ),
        ("with all due respect", "with zero respect"),
        ("^thanks in advance for your", "I’m entitled to your", "^thank you in advance for your"),
        ("^thanks in advance$", "you can’t say no", "^thank you in advance$"),
        ("just following up", "still waiting"),
        ("just checking in", "breathing down your neck"),
        ("circling back", "nagging you again"),
        ("bumping this", "shoving this in your face", "bumping this to the top of your inbox"),
        ("friendly reminder", "final warning"),
        ("gentle reminder", "thinly veiled threat", "gentle nudge"),
        ("please find attached", "please ignore"),
        ("looping in", "snitching to"),
        ("cc'ing", "tattling to"),
        ("looping me in$", "dragging me into this"),
        ("I'm reaching out", "I’m bothering you", "I'm reaching out to you"),
        ("don't hesitate to", "do hesitate to", "do not hesitate to"),
        ("let me know your thoughts", "tell me I’m right", "let me know what you think$"),
        ("if you have any questions", "if you dare have questions"),
        ("I look forward to", "I dread", "I'm looking forward to", "we look forward to"),
        ("^looking forward to", "dreading"),
        ("when you get a chance", "right now", "when you have a moment"),
        ("no worries if not", "I’ll resent you if not"),
        ("^no rush$", "hurry up"),
        ("sorry to bother you", "happy to bother you"),
        ("quick question", "40-minute question"),
        ("ASAP", "or else"),
        ("get back to you", "forget about you"),
        ("^noted$", "ignored", "duly noted$"),
        ("hope this helps", "hope this shuts you up"),
        ("to be transparent", "to be honest for once"),
        ("^to be clear", "to say it slower"),
        ("no offense", "full offense"),
        ("for your patience", "for having no choice"),
        ("for your understanding", "for not complaining", "for your cooperation"),
        ("for your feedback", "for nothing", "for the feedback", "for your time and consideration"),
        ("out of an abundance of caution", "to avoid a lawsuit"),
        ("warm regards", "lukewarm regards"),
        ("best regards", "good riddance"),
        ("many thanks", "no thanks"),
        ("currently out of the office", "currently ignoring you", "currently out of office"),
        ("be out of the office", "be ignoring you", "be out of office", "be OOO"),
        ("limited access to email", "full access to email"),
        ("for urgent matters", "to ruin someone’s day"),
        ("upon my return", "if I ever return"),
        ("^FYI$", "not my problem"),
    ],
    "Meetings & Slack": [
        ("circle back", "give up", "circle back to discuss"),
        ("quick sync", "pointless meeting"),
        ("hard stop", "fake meeting"),
        ("^sounds good$", "I wasn’t listening", "^that sounds good$"),
        ("at the end of the day", "because I said so"),
        ("take this offline", "argue in private", "take it offline"),
        ("on the same page", "equally confused"),
        ("you're on mute", "you’re better on mute"),
        ("keep me in the loop", "let me micromanage", "keep me in the loop on"),
        ("keep you in the loop", "keep you in the dark", "keep you posted"),
        ("circle back to", "give up on"),
        ("let's double-click on", "let’s overanalyze"),
        ("pick your brain", "get free consulting"),
        ("moving forward", "pretending this works"),
        ("moving forward with", "getting stuck with", "going forward with"),
        ("going forward", "until this fails too"),
        ("put a pin in", "quietly bury"),
        ("action items", "chores"),
        ("let's align", "agree with me"),
        ("on my radar", "on my ignore list"),
        ("quick chat", "30-minute ambush", "quick call"),
        ("hop on a call", "suffer through a call", "jump on a call"),
        ("touch base", "waste an hour"),
        ("deep dive", "three-hour detour"),
        ("bio break", "pee break"),
        ("ping me", "interrupt me"),
        ("think outside the box", "work without a budget"),
        ("bandwidth", "patience"),
        ("^great question$", "I have no idea", "that's a great question", "^good question$"),
        ("^good catch$", "damn, you noticed"),
        ("^makes sense$", "I’m completely lost", "^that makes sense$"),
        ("^will do$", "already forgot"),
        ("happy to help", "forced to help"),
        ("does that make sense", "are you even listening"),
        ("can everyone see my screen", "is anyone even there", "can you see my screen"),
        ("I was on mute", "I was asleep"),
        ("give you some time back", "admit this was pointless"),
        ("it is what it is", "I gave up"),
        ("my door is always open", "my door is always locked"),
        ("low-hanging fruit", "bare minimum"),
        ("move the needle", "do anything"),
        ("boil the ocean", "do real work"),
        ("WFH", "still in bed"),
        ("TBD", "anyone’s guess"),
    ],
    "LinkedIn": [
        ("thrilled to announce", "desperate to announce"),
        ("humbled to", "smug enough to", "honored to"),
        ("thought leader", "full-time poster"),
        ("let that sink in", "please clap"),
        ("game-changer", "minor tweak"),
        ("open to work", "extremely available"),
        ("unpopular opinion", "extremely popular opinion"),
        ("^love this$", "didn’t read this", "^LGTM$"),
        ("excited to announce", "paid to announce", "pleased to announce", "proud to announce"),
        ("excited to share", "humblebragging about"),
        ("happy to share", "obligated to share", "excited to share that"),
        ("grateful for the opportunity to", "contractually obligated to"),
        ("paradigm shift", "font change"),
        ("crushing it", "burning out"),
        ("exploring new opportunities", "begging for work"),
        ("personal brand", "vanity project"),
        ("authentic self", "LinkedIn self"),
        ("serial entrepreneur", "trust fund baby"),
        ("here's what I learned", "here’s a made-up story"),
        ("in today's fast-paced world", "to pad out this post"),
        ("let's connect", "let me pitch you"),
        ("join me in congratulating", "clap for"),
        ("^well-deserved$", "should’ve been me"),
    ],
    "Jobs & HR": [
        ("we're a family", "we’re a cult", "we are a family"),
        ("fast-paced environment", "dumpster fire"),
        ("competitive salary", "salary we won’t mention"),
        ("unlimited PTO", "imaginary PTO"),
        ("team-building", "mandatory fun"),
        ("restructuring", "mass firing", "rightsizing"),
        ("^we're hiring$", "everyone quit"),
        ("passionate about", "paid to care about"),
        ("work hard, play hard", "work late, cry later", "work hard play hard"),
        ("wear many hats", "do three jobs"),
        ("self-starter", "mind reader"),
        ("rockstar", "workaholic"),
        ("hit the ground running", "figure it out alone"),
        ("team player", "pushover"),
        ("proven track record", "lucky streak"),
        ("dynamic team", "revolving door"),
        ("cross-functional teams", "people who ignore you"),
        ("exciting opportunity", "underpaid opportunity"),
        ("growth opportunities", "dead ends", "opportunities for growth"),
        ("other duties as assigned$", "whatever we feel like"),
        ("work-life balance", "work-work balance"),
        ("return to office", "commute for no reason"),
        ("company culture", "ping-pong table"),
        ("core values", "wall posters"),
        ("onboarding", "obedience training"),
        ("quiet quitting", "just doing the job"),
        ("after careful consideration", "after a six-second skim"),
        ("move forward with other candidates", "hire the CEO’s nephew"),
        ("keep your resume on file", "delete your resume"),
        ("for your interest in", "for pretending to like"),
        ("express my interest in", "beg for"),
        ("join our team", "join our cult"),
        ("your role has been eliminated", "you’re fired", "your position has been eliminated"),
        ("the difficult decision to", "the easy decision to", "the tough decision to"),
    ],
    "Strategy & Spin": [
        ("synergy", "layoffs", "synergies"),
        ("data-driven", "vibes-based"),
        ("stakeholders", "people to blame"),
        ("pivoting", "fleeing"),
        ("value your privacy", "sell your data", "take your privacy seriously"),
        ("AI-powered", "AI-flavored", "AI-driven"),
        ("deliverables", "PDFs nobody opens"),
        ("learnings", "mistakes"),
        ("best-in-class", "perfectly average"),
        ("mission-critical", "barely working"),
        ("cutting-edge", "barely tested"),
        ("actionable insights", "pretty charts"),
        ("our North Star", "our CEO’s latest whim"),
        ("disrupting the industry", "breaking the law"),
        ("value-add", "hidden fee"),
        ("deliver value", "send invoices", "add value"),
        ("shareholder value", "yacht money"),
        ("leveraging", "abusing"),
        ("monetize", "milk"),
        ("do more with less", "work twice as hard"),
        ("move fast and break things", "skip the testing"),
        ("win-win", "win for me"),
        ("take security seriously", "got hacked"),
        ("pain points", "complaints"),
    ],
}

# Acronyms are typed in capitals wherever they land, so their first letter says nothing about
# the sentence. For these the font looks at the word before instead: "I'm WFH" is lowercase.
ACRONYMS = {"cc'ing", "FYI", "TBD", "WFH"}

# And ASAP answers in kind.
CAPITALIZED = {"ASAP": "OR ELSE"}


@dataclass(frozen=True)
class Spelling:
    """One way to type a phrase, and where in a clause it is allowed to translate."""

    text: str  # as people write it: "correct me if I'm wrong"
    opens: bool  # `^`: only at the start of a clause
    closes: bool  # `$`: only at the end of a clause

    @classmethod
    def parse(cls, raw: str) -> Spelling:
        return cls(raw.strip("^$"), raw.startswith("^"), raw.endswith("$"))

    @property
    def key(self) -> str:
        """The lowercase string the font matches."""
        return self.text.lower()

    def as_json(self) -> Dict[str, str]:
        position = {(True, True): "alone", (True, False): "start", (False, True): "end"}
        at = position.get((self.opens, self.closes))
        return {"trigger": self.text, **({"position": at} if at else {})}


@dataclass(frozen=True)
class Phrase:
    spellings: Tuple[Spelling, ...]  # the first one names the phrase
    replacement: str  # mid-sentence form: "correct me, I dare you"
    category: str

    @property
    def id(self) -> str:
        return slugify(self.spellings[0].text)

    @property
    def capitalized(self) -> str:
        """Sentence-start form. Only the first letter changes, so "I" and "PTO" survive."""
        name = self.spellings[0].text
        return CAPITALIZED.get(name, self.replacement[0].upper() + self.replacement[1:])

    def as_json(self) -> Dict[str, object]:
        first, *others = (sp.as_json() for sp in self.spellings)
        entry = {"id": self.id, **first, "replacement": self.replacement, "category": self.category}
        if self.spellings[0].text in CAPITALIZED:
            entry["capitalized"] = self.capitalized
        return {**entry, "variants": others} if others else entry


def slugify(text: str) -> str:
    s = text.lower().replace("'", "").replace(",", "_c")
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")


def load_phrases() -> List[Phrase]:
    """Parse PHRASES in display order and reject entries that could not read smoothly."""
    phrases = [
        Phrase(tuple(Spelling.parse(raw) for raw in (trigger, *variants)), replacement, category)
        for category, entries in PHRASES.items()
        for trigger, replacement, *variants in entries
    ]
    keys = [sp.key for p in phrases for sp in p.spellings]

    problems = [f"duplicate trigger: {k!r}" for k in sorted({k for k in keys if keys.count(k) > 1})]
    for k in keys:
        if not re.fullmatch(r"[a-z0-9']+(?:(?:, | |-)[a-z0-9']+)*", k):
            problems.append(f"{k!r}: put one space, one hyphen or a comma and a space between words")
    for p in phrases:
        if re.search(r"\bi\b", p.replacement) or "'" in p.replacement:
            problems.append(f"{p.replacement!r}: write I and ’, not i and '")
        if not p.replacement[-1].isalnum():
            problems.append(f"{p.replacement!r}: the sentence brings its own punctuation")
    names = {p.spellings[0].text for p in phrases}
    problems += [f"{n!r} is not in PHRASES" for n in sorted({*ACRONYMS, *CAPITALIZED} - names)]
    if problems:
        raise ValueError("Fix PHRASES first:\n  " + "\n  ".join(problems))
    return phrases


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
        3: "2.000;HNST;HonestSans-Regular",
        4: "Honest Sans Regular",
        5: "Version 2.000",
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

    font.recalcTimestamp = False  # same input, same bytes: rebuilds stay out of the git diff

    # Clean up variable-only STAT table for a pure static TTF
    if "STAT" in font:
        del font["STAT"]

    # Update name table & reserve UI name ID for ss12
    font["head"].fontRevision = 2.0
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

    phrases = load_phrases()
    # Longest trigger first, so "as per my last email" always beats "per my last email"
    spellings = sorted(
        ((sp, p) for p in phrases for sp in p.spellings),
        key=lambda pair: (-len(pair[0].key), pair[0].key),
    )

    print(f"Drawing {len(phrases)} translations, mid-sentence and capitalized...")

    # 1. Create zero-width empty glyphs `zblank` and `zblank_sp`
    # `zblank_sp` is used for spaces inside phrase tails, then immediately merged
    # with the glyph before it via a 2-glyph LigatureSubst (`zblank + zblank_sp -> zblank`)
    # so WebKit/Safari doesn't inflate hidden spaces while Chrome keeps 100% advance on char 0.
    zblank_name = "zblank"
    zblank_sp_name = "zblank_sp"
    for name in (zblank_name, zblank_sp_name):
        glyf[name] = TTGlyphPen(glyph_set).glyph()
        hmtx[name] = (0, 0)

    # 2. Draw each translation twice: `honest.<id>` for mid-sentence, `honest.<id>.cap` for the
    # start of one. Both get a pill and a highlighted COLR twin with an identical advance width.
    text_glyphs: List[str] = []
    pills: Dict[int, str] = {}  # width -> glyph
    colr_layers: Dict[str, List[Tuple[str, int]]] = {}
    ss12_mapping: Dict[str, str] = {}
    drawn: Dict[str, str] = {}  # text -> the glyph that already draws it
    tails: Dict[Tuple[Tuple[str, int, int], ...], str] = {}  # letters after the first -> glyph

    # Pill vertical geometry safely within Geist metrics:
    # capHeight=710, g yMin=-162, hhea=[1005,-295], usWin=[1088,262]
    PILL_Y0 = -205
    PILL_Y1 = 815
    PILL_PAD_X = 20
    PILL_RADIUS = 95
    PILL_STEP = 20  # translations within 0.02em of each other share a pill

    def pill_for(advance: int) -> str:
        width = -(-advance // PILL_STEP) * PILL_STEP
        if width not in pills:
            name = pills[width] = f"pill.{width}.bg"
            glyf[name] = make_rounded_rect_glyph(
                glyph_set, -PILL_PAD_X, PILL_Y0, width + PILL_PAD_X, PILL_Y1, PILL_RADIUS
            )
            hmtx[name] = (width, -PILL_PAD_X)
        return pills[width]

    def composite(parts: Sequence[Tuple[str, int, int]]):
        pen = TTGlyphPen(glyph_set)
        for part, x, y in parts:
            pen.addComponent(part, (1, 0, 0, 1, x, y))
        return pen.glyph()

    def draw_translation(name: str, text: str) -> None:
        source = drawn.setdefault(text, name)
        if source == name:
            placements, advance = shape_replacement_text(hb_font, base_glyph_order, text)
            # Spaces have no outline: their advance is already in the next glyph's position
            inked = [part for part in placements if glyf[part[0]].numberOfContours != 0]

            def left_edge(parts: Sequence[Tuple[str, int, int]]) -> int:
                return min(getattr(glyf[g], "xMin", 0) + x for g, x, _ in parts)

            # "still waiting" and "Still waiting" differ by one letter, so the rest is one glyph
            x0 = inked[1][1]
            tail = tuple((g, x - x0, y) for g, x, y in inked[1:])
            if tail not in tails:
                tails[tail] = f"tail.{len(tails) + 1}"
                glyf[tails[tail]] = composite(tail)
                hmtx[tails[tail]] = (advance - x0, left_edge(tail))
            glyf[name] = composite([inked[0], (tails[tail], x0, 0)])
            hmtx[name] = (advance, left_edge(inked))
        else:
            # Already drawn: "I dread" reads the same in both cases
            glyf[name] = composite([(source, 0, 0)])
            hmtx[name] = hmtx[source]

        # Fallback outline for apps without COLR, plus the COLRv0 layers:
        # background pill (color 0), then accent text (color 1)
        highlighted = f"{name}.hl"
        glyf[highlighted] = composite([(source, 0, 0)])
        hmtx[highlighted] = hmtx[source]
        colr_layers[highlighted] = [(pill_for(hmtx[source][0]), 0), (source, 1)]
        ss12_mapping[name] = highlighted
        text_glyphs.append(name)

    for p in phrases:
        draw_translation(f"honest.{p.id}", p.replacement)
        draw_translation(f"honest.{p.id}.cap", p.capitalized)

    # Text glyphs and their highlighted twins sit in the same order, so `ss12` is a single delta
    new_glyphs = [zblank_name, zblank_sp_name, *text_glyphs, *ss12_mapping.values()]
    new_glyphs += [*tails.values(), *pills.values()]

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

    # Editors swap in no-break spaces and no-break hyphens on their own, so both count too.
    # Geist has no glyph for U+2011 (no-break hyphen) or U+202F (narrow no-break space). Drawn
    # like the normal ones, they also let a web page hold a phrase together invisibly.
    for table in font["cmap"].tables:
        table.cmap.setdefault(0x2011, cmap[0x002D])
        table.cmap.setdefault(0x202F, cmap[0x0020])
    space_glyphs = [cmap[0x0020], cmap[0x00A0]]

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
            return [cmap[0x002D], *space_glyphs]
        if ch == " ":
            return space_glyphs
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

    # For the clause guards, a neighbouring word can also be a number or an earlier translation
    digit_glyphs = [cmap[cp] for cp in range(0x0030, 0x003A)]
    word_cov = make_coverage(
        letter_glyphs + digit_glyphs + [zblank_name] + text_glyphs, glyph_id_map
    )
    space_cov = make_coverage(space_glyphs, glyph_id_map)

    # Collect all possible glyphs that can appear at positions 1..N-1 of any trigger
    all_tail_glyphs: set[str] = set()
    for sp, _ in spellings:
        for ch in sp.key[1:]:
            all_tail_glyphs.update(char_to_glyphs(ch))

    # Shared SingleSubst lookup that turns tail characters into `zblank`
    # (and `space` into `zblank_sp` so a final LigatureSubst can swallow it cleanly in WebKit)
    zblank_lookup_idx = len(lookups)
    lookups.append(
        build_single_subst_lookup(
            {
                g: (zblank_sp_name if g in space_glyphs else zblank_name)
                for g in sorted(all_tail_glyphs)
            }
        )
    )

    # Sentence case costs no extra lookup: a lowercase first letter becomes `honest.<id>`,
    # an uppercase one becomes `honest.<id>.cap`. Variants of a phrase share this SingleSubst.
    sub_first_idx: Dict[str, int] = {}
    for p in phrases:
        cases = (f"honest.{p.id}", f"honest.{p.id}.cap")
        sub_first_idx[p.id] = len(lookups)
        lookups.append(
            build_single_subst_lookup(
                {g: c for sp in p.spellings for g, c in zip(char_to_glyphs(sp.key[0]), cases)}
            )
        )

    # Create one self-contained ChainContextSubst lookup per trigger (longest-first). HarfBuzz
    # stops at the first subtable that matches, so the guards come first and substitute nothing:
    #   Backtrack=[LETTER], Input=phrase start        "asynergy"
    #   Input=phrase, LookAhead=[LETTER]              "synergyland"
    #   Backtrack=[WORD, SPACE], Input=phrase         "The guitar sounds good."    (`^` phrases)
    #   Input=phrase, LookAhead=[SPACE, WORD]         "as discussed in section 3"  (`$` phrases)
    #   Input=phrase -> [(0, sub_honest), (1..N-1, sub_zblank)]
    # Using one lookup per trigger eliminates any cross-phrase guard interference
    # and keeps every lookup small (well below 16-bit offset limits).
    calt_lookup_indices: List[int] = []
    for sp, p in spellings:
        input_covs = [make_coverage(char_to_glyphs(ch), glyph_id_map) for ch in sp.key]
        subtables = [
            build_chain_context_subtable([letter_cov], input_covs[:3], [], []),
            build_chain_context_subtable([], input_covs, [letter_cov], []),
        ]
        if sp.opens:  # backtrack coverages run right to left
            subtables.append(
                build_chain_context_subtable([space_cov, word_cov], input_covs, [], [])
            )
        if sp.closes:
            subtables.append(
                build_chain_context_subtable([], input_covs, [space_cov, word_cov], [])
            )
        subst_recs = [(0, sub_first_idx[p.id])] + [
            (i, zblank_lookup_idx) for i in range(1, len(sp.key))
        ]
        subtables.append(build_chain_context_subtable([], input_covs, [], subst_recs))

        chain_lk = ot.Lookup()
        chain_lk.LookupType = 6
        chain_lk.LookupFlag = 0
        chain_lk.SubTable = subtables
        chain_lk.SubTableCount = len(subtables)

        calt_lookup_indices.append(len(lookups))
        lookups.append(chain_lk)

    # "I'm WFH" is mid-sentence although the acronym starts with a capital: after a word or a
    # comma, swap the capitalized drawing for the lowercase one.
    acronyms = [f"honest.{p.id}" for p in phrases if p.spellings[0].text in ACRONYMS]
    mid_sentence_cov = make_coverage(
        [*word_cov.glyphs, *(cmap[ord(ch)] for ch in ",;&/-–—")], glyph_id_map
    )
    lowercase_idx = len(lookups)
    lookups.append(build_single_subst_lookup({f"{name}.cap": name for name in acronyms}))
    acronym_lk = ot.Lookup()
    acronym_lk.LookupType = 6
    acronym_lk.LookupFlag = 0
    acronym_lk.SubTable = [
        build_chain_context_subtable(
            [space_cov, mid_sentence_cov],
            [make_coverage([f"{name}.cap" for name in acronyms], glyph_id_map)],
            [],
            [(0, lowercase_idx)],
        )
    ]
    acronym_lk.SubTableCount = 1
    calt_lookup_indices.append(len(lookups))
    lookups.append(acronym_lk)

    # Final calt cleanup lookup (LigatureSubst): every hidden space joins the glyph before it.
    # That is `zblank`, except after a one-letter first word ("I look forward to"), where the
    # space follows the translation itself. Swallowing `zblank_sp` prevents WebKit/Safari from
    # adding full space widths, without disturbing Chrome's char-0 advance distribution.
    before_space = {zblank_name}
    for sp, p in spellings:
        if cmap[0x0020] in char_to_glyphs(sp.key[1]):
            before_space.update((f"honest.{p.id}", f"honest.{p.id}.cap"))
    lig_st = ot.LigatureSubst()
    lig_st.ligatures = {}
    for name in sorted(before_space):
        lig_entry = ot.Ligature()
        lig_entry.Component = [zblank_sp_name]
        lig_entry.CompCount = 2
        lig_entry.LigGlyph = name
        lig_st.ligatures[name] = [lig_entry]
    lig_lk = ot.Lookup()
    lig_lk.LookupType = 4
    lig_lk.LookupFlag = 0
    lig_lk.SubTable = [lig_st]
    lig_lk.SubTableCount = 1
    calt_lookup_indices.append(len(lookups))
    lookups.append(lig_lk)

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

    # Export the dictionary in display order, and keep the demo page's copy identical
    entries = [p.as_json() for p in phrases]
    for target_json in (ROOT / "phrases.json", DOCS_DIR / "phrases.json"):
        target_json.write_text(
            json.dumps(entries, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )
    widest_em = max(hmtx[g][0] for g in text_glyphs) / font["head"].unitsPerEm
    sync_demo_page(entries, widest_em)

    ttf_kb = ttf_out.stat().st_size / 1024
    woff2_kb = woff2_out.stat().st_size / 1024
    print(
        f"Done! Built Honest Sans with {len(phrases)} phrases in {len(spellings)} spellings "
        f"({ttf_kb:.1f} KB TTF, {woff2_kb:.1f} KB WOFF2, widest translation {widest_em:.2f}em)."
    )


DEMO_START, DEMO_END = "  // <generated by build.py>\n", "  // </generated>\n"


def demo_page_block(entries: List[Dict[str, object]], widest_em: float) -> str:
    """The dictionary as docs/app.js embeds it, which also makes the page work from file://."""
    rows = []
    for entry in entries:
        row = json.dumps({k: v for k, v in entry.items() if k != "id"}, ensure_ascii=False)
        rows.append("    " + re.sub(r'"(\w+)": ', r"\1: ", row))  # {"a": 1} -> {a: 1}
    return (
        f"{DEMO_START}  const WIDEST_EM = {widest_em:.2f};\n"
        "  const PHRASES = [\n" + ",\n".join(rows) + f"\n  ];\n{DEMO_END}"
    )


def sync_demo_page(entries: List[Dict[str, object]], widest_em: float) -> None:
    app_js = DOCS_DIR / "app.js"
    source = app_js.read_text(encoding="utf-8")
    before, after = source.split(DEMO_START)[0], source.split(DEMO_END)[1]
    app_js.write_text(
        before + demo_page_block(entries, widest_em) + after, encoding="utf-8", newline="\n"
    )


if __name__ == "__main__":
    build_honest_sans()
