#!/usr/bin/env python3
"""
Honest Sans — HarfBuzz & fontTools Verification Suite

  1. Both dist fonts load without a single fontTools warning, carry valid GSUB (calt, ss12),
     COLR, CPAL (light + dark) and name tables, and stay inside the size budget.
  2. Every spelling of every phrase translates in lowercase (`honest.<id>`), Sentence case,
     Title Case and ALL CAPS (`honest.<id>.cap`), inside a sentence, with straight or curly
     apostrophes, and with hyphens or spaces. With calt=0 nothing fires.
  3. Turning on ss12 changes no advance width, glyph by glyph, in either case.
  4. No hidden space survives shaping (WebKit would give it a full space of width).
  5. test_sentences.txt: whole sentences read exactly as written there, in TTF and WOFF2,
     every phrase has at least one, and "a" / "an" still agree with what follows.
  6. Word-boundary and clause-boundary controls stay untouched.
  7. Longer phrases win over the shorter ones inside them.
  8. Text outside the phrases keeps Geist's ligatures, and shaping stays fast.
  9. phrases.json, the demo page and the README agree with the font.

Usage:
  uv run --with fonttools --with brotli --with uharfbuzz python test_font.py
"""

from __future__ import annotations

import io
import json
import logging
import re
import sys
import time
from pathlib import Path
from typing import Dict, Iterator, List, Tuple

import uharfbuzz as hb
from fontTools.ttLib import TTFont

import build

ROOT = Path(__file__).resolve().parent
TTF_PATH = ROOT / "dist" / "HonestSans-Regular.ttf"
WOFF2_PATH = ROOT / "dist" / "HonestSans-Regular.woff2"
SENTENCES_PATH = ROOT / "test_sentences.txt"
MAX_TTF_KB, MAX_WOFF2_KB = 220, 80

BLANKS = {"zblank", "zblank_sp"}
VOWEL_SOUND = re.compile(r"(?:[aeio]|u(?!ni|se)|hour|honest )", re.I)


class Shaper:
    """Shapes text with one font file and can read the resulting glyphs back as words."""

    def __init__(self, ttf: TTFont, phrases: List[dict]):
        data = io.BytesIO()
        ttf.flavor = None
        ttf.save(data)
        self.font = hb.Font(hb.Face(data.getvalue()))
        self.names = ttf.getGlyphOrder()
        self.words: Dict[str, str] = {}
        for p in phrases:
            text = p["replacement"]
            capitalized = p.get("capitalized", text[0].upper() + text[1:])
            for suffix in ("", ".hl"):
                self.words[f"honest.{p['id']}{suffix}"] = text
                self.words[f"honest.{p['id']}.cap{suffix}"] = capitalized

    def shape(self, text: str, calt=True, ss12=False) -> List[Tuple[str, int, int]]:
        """(glyph name, advance, index of its first character)"""
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(self.font, buf, {"calt": calt, "ss12": ss12})
        return [
            (self.names[i.codepoint], pos.x_advance, i.cluster)
            for i, pos in zip(buf.glyph_infos, buf.glyph_positions)
        ]

    def read(self, text: str, **features) -> str:
        glyphs = self.shape(text, **features)
        ends = [g[2] for g in glyphs[1:]] + [len(text)]
        return "".join(
            "" if name in BLANKS else self.words.get(name, text[start:end])
            for (name, _, start), end in zip(glyphs, ends)
        )

    def honest(self, text: str, **features) -> List[str]:
        return [name for name, *_ in self.shape(text, **features) if name.startswith("honest.")]


def spellings(phrases: List[dict]) -> Iterator[Tuple[dict, str]]:
    for p in phrases:
        for spelling in (p, *p.get("variants", ())):
            yield p, spelling["trigger"]


def ways_to_type(trigger: str) -> Iterator[Tuple[str, bool]]:
    """Every casing and punctuation variant, and whether it should read capitalized."""
    lower = trigger.lower()
    looks = {lower}
    if "'" in lower:
        looks.add(lower.replace("'", "’"))
    if "-" in lower:
        looks.add(lower.replace("-", " "))
    for look in sorted(looks):
        yield look, False
        yield f"Well, {look}, obviously.", False
        for no_break_space in "\u00a0\u202f":
            yield look.replace(" ", no_break_space).replace("-", "\u2011"), False
        yield look[0].upper() + look[1:], True
        yield look.title(), True
        yield look.upper(), True
        yield f"Right. {look[0].upper()}{look[1:]}, obviously.", True


def check_tables(label: str, font: TTFont) -> None:
    for table in ("GSUB", "COLR", "CPAL", "glyf", "hmtx", "GDEF", "name"):
        assert table in font, f"{label} missing table {table}"
    assert font["name"].getDebugName(1) == "Honest Sans", f"{label} bad family name"
    assert font["name"].getDebugName(6) == "HonestSans-Regular", f"{label} bad PS name"
    assert "Open Font License" in font["name"].getDebugName(13), f"{label} lost the OFL notice"
    assert "fvar" not in font and "STAT" not in font, f"{label} should be a static instance"
    cpal = font["CPAL"]
    assert cpal.version == 1 and cpal.numPaletteEntries == 2, f"{label} CPAL should be v1"
    assert cpal.paletteTypes == [1, 2], f"{label} expected Light + Dark palettes"
    gsub = font["GSUB"].table
    tags = [fr.FeatureTag for fr in gsub.FeatureList.FeatureRecord]
    assert tags == sorted(tags), f"{label} GSUB FeatureList is not alphabetically sorted"
    first = {
        fr.FeatureTag: (min(fr.Feature.LookupListIndex), max(fr.Feature.LookupListIndex))
        for fr in gsub.FeatureList.FeatureRecord
    }
    assert first["calt"][1] < first["liga"][0], f"{label}: calt must run before liga"
    assert first["calt"][1] < first["ss12"][0], f"{label}: ss12 must run after calt"


def contrast(front: Tuple[int, ...], back: Tuple[int, ...]) -> float:
    def luminance(rgb):
        linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
        return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]

    a, b = sorted((luminance(front), luminance(back)), reverse=True)
    return (a + 0.05) / (b + 0.05)


def main() -> None:
    warnings: List[str] = []
    handler = logging.Handler(logging.WARNING)
    handler.emit = lambda record: warnings.append(record.getMessage())
    logging.getLogger("fontTools").addHandler(handler)

    phrases = json.loads((ROOT / "phrases.json").read_text(encoding="utf-8"))
    total = sum(1 for _ in spellings(phrases))
    print(f"Loaded {len(phrases)} phrases in {total} spellings from phrases.json")

    # 1. Table integrity
    fonts = {"TTF": TTFont(TTF_PATH), "WOFF2": TTFont(WOFF2_PATH)}
    for label, font in fonts.items():
        check_tables(label, font)
        font.ensureDecompiled()
    shapers = {label: Shaper(font, phrases) for label, font in fonts.items()}
    assert not warnings, f"fontTools warnings: {warnings}"
    ttf_kb, woff2_kb = (p.stat().st_size / 1024 for p in (TTF_PATH, WOFF2_PATH))
    assert ttf_kb < MAX_TTF_KB and woff2_kb < MAX_WOFF2_KB, f"{ttf_kb:.1f} / {woff2_kb:.1f} KB"
    print(f"[PASS] TTF ({ttf_kb:.1f} KB) & WOFF2 ({woff2_kb:.1f} KB) tables, no fontTools warnings")

    for name, palette, paper in zip(("light", "dark"), fonts["TTF"]["CPAL"].palettes, (1.0, 0.0)):
        pill, ink = ([c.red / 255, c.green / 255, c.blue / 255, c.alpha / 255] for c in palette)
        blended = [c * pill[3] + paper * (1 - pill[3]) for c in pill[:3]]
        ratio = contrast(ink[:3], blended)
        assert ratio >= 4.5, f"{name} palette contrast is only {ratio:.2f}:1"
        print(f"[PASS] {name} palette contrast {ratio:.2f}:1 (WCAG AA)")

    # 2-4. Every phrase, every casing, both features
    font, shaper = fonts["TTF"], shapers["TTF"]
    layers, hmtx = font["COLR"].ColorLayers, font["hmtx"]
    for p in phrases:
        for base in (f"honest.{p['id']}", f"honest.{p['id']}.cap"):
            assert hmtx[base] == hmtx[f"{base}.hl"], f"{base}.hl has different metrics"
            pill, ink = layers[f"{base}.hl"]
            assert (pill.colorID, ink.colorID) == (0, 1), f"{base}.hl has odd COLR layers"
            slack = hmtx[pill.name][0] - hmtx[ink.name][0]
            assert 0 <= slack < 20, f"{base}: pill is {slack} units wider than its text"

    shaped = 0
    acronyms = {name.lower() for name in build.ACRONYMS}
    for p, trigger in spellings(phrases):
        for sample, capitalized in ways_to_type(trigger):
            expected = f"honest.{p['id']}" + (".cap" if capitalized else "")
            if trigger.lower() in acronyms and re.match(r"\w+[.,]", sample):
                continue  # acronyms look at the word before; test_sentences.txt covers them
            plain, lit = shaper.shape(sample), shaper.shape(sample, ss12=True)
            assert expected in [g for g, *_ in plain], (
                f"{sample!r}: expected {expected}, got {shaper.read(sample)!r}"
            )
            assert [g for g, *_ in lit if g.startswith("honest.")] == [
                f"{g}.hl" for g, *_ in plain if g.startswith("honest.")
            ], f"ss12 did not highlight {sample!r}"
            assert [g[1:] for g in plain] == [g[1:] for g in lit], f"ss12 moves {sample!r}"
            assert "zblank_sp" not in [g for g, *_ in plain], f"hidden space left in {sample!r}"
            for ss12 in (False, True):
                off = {g for g, *_ in shaper.shape(sample, calt=False, ss12=ss12)}
                assert not off & BLANKS and not any(g.startswith("honest.") for g in off), (
                    f"calt=0 still translates {sample!r}"
                )
            shaped += 1
    print(f"[PASS] {shaped} typed variants translate in the right case, calt=0 is silent,")
    print("       and ss12 never moves a glyph (lowercase and capitalized)")

    # 5. Whole sentences
    rows = SENTENCES_PATH.read_text(encoding="utf-8").splitlines()
    sentences = [tuple(row.split(" => ")) for row in rows if row and not row.startswith("#")]
    covered = set()
    for typed, expected in sentences:
        for label, sh in shapers.items():
            for ss12 in (False, True):
                got = sh.read(typed, ss12=ss12)
                assert got == expected, f"{label}: {typed!r}\n  reads {got!r}\n  wanted {expected!r}"
        assert shaper.read(typed, calt=False) == typed
        covered.update(re.sub(r"(\.cap)?$", "", name) for name in shaper.honest(typed))
        for article, word in re.findall(r"\b(an?) (\S+ ?)", expected, re.I):
            wanted = "an" if VOWEL_SOUND.match(word) else "a"
            assert article.lower() == wanted, f"{expected!r}: should be {wanted!r} before {word!r}"
    missing = [p["trigger"] for p in phrases if f"honest.{p['id']}" not in covered]
    assert not missing, f"Add a sentence to test_sentences.txt for {missing}"
    print(f"[PASS] {len(sentences)} sentences read as written, covering all {len(phrases)} phrases")

    # 6. Text that has to stay as typed
    controls = """
        synergyland|asynergy|antiSynergyism|pivotingly|repivoting|bandwidths|rockstars|ninjas
        unrestructuring|deep dives|circle backing|encircle back|quick syncs|touch bases
        ping messages|as discussedly|kind regardss|hard stops|bio breaks|rightsizingly
        looping into|thought leaders|asapxyz|notedly|découpingme|stakeholdership
        That sounds good to them|The guitar sounds good|It makes sense to wait|He noted it
        as discussed in section 3|as discussed above|Please advise me|unanswered question
        thanks in advance for coming|I thank you in advance for reading|not well deserved
        a good catch for the team|the kids are looking forward to it|needs to be clear
        you will do fine|we're hiring a cook|other duties as assigned by Dave|love this job
        a text alignment|disruptive behavior|the ninja turtles|robust and seamless code
        at capacity|the parking lot|an open door|a pivot table|go offline|human in the loop
    """
    samples = [c.strip() for line in controls.strip().splitlines() for c in line.split("|")]
    for sample in samples:
        for text in (sample, sample.capitalize(), f"{sample}."):
            assert not shaper.honest(text), f"{text!r} should not become {shaper.read(text)!r}"
    print(f"[PASS] {len(samples)} word-boundary and clause-boundary controls stayed as typed")

    # 7. Longest phrase first
    for text, winner in (
        ("As per my last email, fix it.", "honest.per_my_last_email.cap"),
        ("Let's circle back to the plan.", "honest.circle_back_to"),
        ("Let's circle back tomorrow.", "honest.circle_back"),
        ("We are moving forward with it.", "honest.moving_forward_with"),
        ("Please keep me in the loop on this.", "honest.keep_me_in_the_loop"),
        ("Please feel free to call.", "honest.feel_free_to.cap"),
        ("I'm looking forward to it.", "honest.i_look_forward_to.cap"),
        ("I'm excited to share that I left.", "honest.happy_to_share"),
        ("Your concerns are duly noted.", "honest.noted"),
        ("Bumping this to the top of your inbox.", "honest.bumping_this.cap"),
    ):
        assert shaper.honest(text) == [winner], f"{text!r} gave {shaper.honest(text)}"
    print("[PASS] Longest-phrase-first precedence")

    # 8. The rest of Geist
    ligatures = {name for name, *_ in shaper.shape("office -> flow")}
    assert "hyphen_greater.liga" in ligatures, f"Expected -> ligature in {ligatures}"
    assert ligatures & {"fl", "f_f.liga"}, f"Expected f-ligature in {ligatures}"
    print("[PASS] Base Geist ligatures preserved on normal text")

    email = "\n".join(typed for typed, _ in sentences) * 4
    start = time.perf_counter()
    count = len(shaper.honest(email, ss12=True))
    ms = (time.perf_counter() - start) * 1000
    assert count > 800 and ms < 250, f"{count} translations in {ms:.0f} ms"
    print(f"[PASS] Shaped {len(email):,} characters ({count} live translations) in {ms:.1f} ms")

    # 9. Everything that quotes the font
    assert phrases == [p.as_json() for p in build.load_phrases()], "Run build.py: phrases.json is old"
    docs = ROOT / "docs"
    for name in ("phrases.json", "OFL.txt"):
        assert (docs / name).read_bytes() == (ROOT / name).read_bytes(), f"docs/{name} differs"
    for path in (TTF_PATH, WOFF2_PATH):
        assert (docs / path.name).read_bytes() == path.read_bytes(), f"docs/{path.name} differs"
    widest = max(hmtx[g][0] for g in shaper.words) / font["head"].unitsPerEm
    block = build.demo_page_block(phrases, widest)
    assert block in (docs / "app.js").read_text(encoding="utf-8"), "docs/app.js phrases differ"
    for path in (docs / "index.html", ROOT / "README.md"):
        text = path.read_text(encoding="utf-8")
        counts = {int(n) for n in re.findall(r"\b(\d+) (?:\w+ )?(?:phrases|clichés|contextual)", text, re.I)}
        assert counts == {len(phrases)}, f"{path.name} mentions {counts} phrases"
        sizes = {float(n) for n in re.findall(r"(\d+\.\d) KB", text)}
        assert sizes and all(min(abs(s - ttf_kb), abs(s - woff2_kb)) < 1 for s in sizes), (
            f"{path.name} quotes {sizes} KB, the files are {ttf_kb:.1f} and {woff2_kb:.1f} KB"
        )
    examples = re.findall(r"^\| (.+?) \| (.+?) \|$", text, re.M)[2:]
    for typed, expected in examples:
        assert shaper.read(typed) == expected, f"README: {typed!r} reads {shaper.read(typed)!r}"
    print(f"[PASS] phrases.json, demo page and README ({len(examples)} examples) match the font")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
