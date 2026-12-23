#!/usr/bin/env python3
"""
Honest Sans — Comprehensive HarfBuzz & fontTools Verification Suite

Verifies:
  1. Both dist/HonestSans-Regular.ttf and dist/HonestSans-Regular.woff2 load cleanly
     and contain valid GSUB (calt, ss12), COLR, CPAL (light + dark), and name tables.
  2. Every single phrase triggers its `honest.<id>` glyph when calt=1 in:
       - lowercase
       - Title Case
       - ALL CAPS
       - embedded in a sentence with punctuation
  3. Contractions with curly apostrophe `’` and hyphenated phrases with spaces also trigger.
  4. When calt=0, NO honest.<id> glyphs fire (even if ss12=1).
  5. Word-boundary controls do NOT misfire (prefix letter, suffix letter, both).
  6. Longest-phrase-first precedence works (e.g. "let's circle back" vs "circle back",
     "as per my last email" vs "per my last email", "hope this email finds you well" vs
     "hope this finds you well").
  7. When calt=1 & ss12=1, every translated glyph switches to `honest.<id>.hl` with
     EXACTLY the same advance width (zero layout shift) and valid COLRv0 layers.
  8. Non-translated words still retain Geist's standard `liga` ligatures (e.g. "office", "->").
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Dict, List, Tuple

import uharfbuzz as hb
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent
TTF_PATH = ROOT / "dist" / "HonestSans-Regular.ttf"
WOFF2_PATH = ROOT / "dist" / "HonestSans-Regular.woff2"
PHRASES_PATH = ROOT / "phrases.json"


def shape(
    hb_font: hb.Font, glyph_order: List[str], text: str, features: Dict[str, bool]
) -> Tuple[List[str], List[int]]:
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(hb_font, buf, features)
    names = [glyph_order[info.codepoint] for info in buf.glyph_infos]
    advances = [pos.x_advance for pos in buf.glyph_positions]
    return names, advances


def main() -> None:
    assert TTF_PATH.exists(), f"Missing {TTF_PATH}"
    assert WOFF2_PATH.exists(), f"Missing {WOFF2_PATH}"
    assert PHRASES_PATH.exists(), f"Missing {PHRASES_PATH}"

    phrases = json.loads(PHRASES_PATH.read_text(encoding="utf-8"))
    print(f"Loaded {len(phrases)} phrases from phrases.json")

    # 1. Verify TTF & WOFF2 load cleanly in fontTools
    ttf = TTFont(TTF_PATH)
    woff2 = TTFont(WOFF2_PATH)
    for label, f in (("TTF", ttf), ("WOFF2", woff2)):
        for required_table in ("GSUB", "COLR", "CPAL", "glyf", "hmtx", "GDEF", "name"):
            assert required_table in f, f"{label} missing table {required_table}"
        assert f["name"].getDebugName(1) == "Honest Sans", f"{label} bad family name"
        assert f["name"].getDebugName(6) == "HonestSans-Regular", f"{label} bad PS name"
        assert f["CPAL"].version == 1, f"{label} CPAL should be v1"
        assert f["CPAL"].numPaletteEntries == 2
        assert len(f["CPAL"].palettes) == 2, f"{label} expected Light + Dark palettes"
        assert f["CPAL"].paletteTypes == [1, 2], f"{label} bad CPAL paletteTypes"
        tags = [fr.FeatureTag for fr in f["GSUB"].table.FeatureList.FeatureRecord]
        assert tags == sorted(tags), f"{label} GSUB FeatureList is not alphabetically sorted!"
        assert "calt" in tags and "ss12" in tags, f"{label} missing calt/ss12"
    print("[PASS] TTF & WOFF2 fontTools table integrity & CPAL light/dark palettes")

    # Prepare HarfBuzz shaper on TTF
    glyph_order = list(ttf.getGlyphOrder())
    hb_blob = hb.Blob(TTF_PATH.read_bytes())
    hb_face = hb.Face(hb_blob)
    hb_font = hb.Font(hb_face)

    colr_map = ttf["COLR"].ColorLayers
    hmtx = ttf["hmtx"]

    # 2. Test every single phrase across casings, punctuation, calt=0, ss12=1
    for entry in phrases:
        pid = entry["id"]
        trigger = entry["trigger"]
        expected_main = f"honest.{pid}"
        expected_hl = f"honest.{pid}.hl"

        # Verify COLR layer exists and advance width matches exactly
        assert expected_hl in colr_map, f"Missing COLR entry for {expected_hl}"
        assert len(colr_map[expected_hl]) == 2, f"Expected 2 COLR layers for {expected_hl}"
        assert hmtx[expected_main][0] == hmtx[expected_hl][0], (
            f"Advance width mismatch between {expected_main} and {expected_hl}"
        )

        # Variants: lowercase, Title Case, ALL CAPS, embedded in sentence
        variants = [
            trigger.lower(),
            trigger.title(),
            trigger.upper(),
            f"Well, {trigger}, obviously.",
        ]
        # Curly apostrophe variant
        if "'" in trigger:
            variants.append(trigger.replace("'", "\u2019"))
        # Space variant for hyphenated triggers
        if "-" in trigger:
            variants.append(trigger.replace("-", " "))

        for sample in variants:
            # calt=1, ss12=0
            g_calt, adv_calt = shape(hb_font, glyph_order, sample, {"calt": True, "ss12": False})
            assert expected_main in g_calt, (
                f"calt=1 failed for {sample!r}: expected {expected_main}, got {g_calt}"
            )
            assert expected_hl not in g_calt, (
                f"ss12=0 unexpectedly produced {expected_hl} for {sample!r}"
            )

            # calt=1, ss12=1
            g_hl, adv_hl = shape(hb_font, glyph_order, sample, {"calt": True, "ss12": True})
            assert expected_hl in g_hl, (
                f"ss12=1 failed for {sample!r}: expected {expected_hl}, got {g_hl}"
            )
            assert expected_main not in g_hl, (
                f"ss12=1 left unhighlighted {expected_main} for {sample!r}"
            )
            assert sum(adv_calt) == sum(adv_hl), (
                f"Layout shift detected when toggling ss12 for {sample!r}: "
                f"{sum(adv_calt)} != {sum(adv_hl)}"
            )

            # calt=0, ss12=0 and calt=0, ss12=1
            for ss12_flag in (False, True):
                g_off, _ = shape(hb_font, glyph_order, sample, {"calt": False, "ss12": ss12_flag})
                honest_leaks = [
                    g for g in g_off if g.startswith("honest.") or g in ("zblank", "zblank_sp")
                ]
                assert not honest_leaks, (
                    f"calt=0 leaked {honest_leaks} for {sample!r} (ss12={ss12_flag})"
                )

    print(f"[PASS] All {len(phrases)} phrases trigger cleanly across casings, variants, calt=0, and ss12=1 (zero layout shift)")

    # 3. Word-boundary false-positive controls
    boundary_controls = [
        "synergyland",
        "asynergy",
        "antiSynergyism",
        "pivotingly",
        "repivoting",
        "bandwidths",
        "misalignment",
        "rockstars",
        "ninjas",
        "unrestructuring",
        "deep dives",
        "circle backing",
        "encircle back",
        "quick syncs",
        "touch bases",
        "ping messages",
        "as discussedly",
        "kind regardss",
        "hard stops",
        "bio breaks",
        "rightsizingly",
        "looping into",
        "thought leaders",
    ]
    for ctrl in boundary_controls:
        g_ctrl, _ = shape(hb_font, glyph_order, ctrl, {"calt": True, "ss12": False})
        leaks = [g for g in g_ctrl if g.startswith("honest.")]
        assert not leaks, f"Word-boundary misfire on {ctrl!r}: produced {leaks}"
    print(f"[PASS] All {len(boundary_controls)} word-boundary negative controls stayed clean")

    # 4. Longest-phrase-first precedence checks
    precedence_cases = [
        ("Let's circle back tomorrow.", "honest.lets_circle_back", "honest.circle_back"),
        ("As per my last email, fix it.", "honest.as_per_my_last_email", "honest.per_my_last_email"),
        ("Hope this email finds you well!", "honest.hope_this_email_finds_you_well", "honest.hope_this_finds_you_well"),
    ]
    for text, winner, loser in precedence_cases:
        g_out, _ = shape(hb_font, glyph_order, text, {"calt": True, "ss12": False})
        assert winner in g_out and loser not in g_out, (
            f"Precedence failed for {text!r}: expected {winner} (not {loser}), got {g_out}"
        )
    print("[PASS] Longest-phrase-first precedence verified")

    # 5. Geist base ligatures still work on non-translated words
    g_lig, _ = shape(hb_font, glyph_order, "office -> flow", {"calt": True, "liga": True})
    assert "hyphen_greater.liga" in g_lig, f"Expected -> ligature in {g_lig}"
    assert "fl" in g_lig or "f_f.liga" in g_lig, f"Expected f-ligature in {g_lig}"
    print("[PASS] Base Geist ligatures preserved on normal text")

    # 6. Shaping performance smoke test on a realistic multi-paragraph corporate email
    big_email = (
        "Hi team, Hope this email finds you well! Just checking in — per my last email, "
        "let's circle back on our quick sync to unpack this low-hanging fruit and drive synergy. "
        "Going forward, we need alignment on actionable insights in this fast-paced environment. "
        "I'm thrilled to announce we're pivoting our mission-critical, best-in-class north star. "
        "We're a family here, so please advise on your bandwidth before we take this offline. "
        "Friendly reminder: as discussed, this is a game-changer. Kind regards!\n"
    ) * 10
    t0 = time.perf_counter()
    g_big, _ = shape(hb_font, glyph_order, big_email, {"calt": True, "ss12": True})
    dt_ms = (time.perf_counter() - t0) * 1000
    hl_count = sum(1 for g in g_big if g.endswith(".hl"))
    assert hl_count >= 150, f"Expected >=150 translations in big email, got {hl_count}"
    print(f"[PASS] Shaped {len(big_email)} chars ({hl_count} live translations) in {dt_ms:.2f} ms")


if __name__ == "__main__":
    main()
