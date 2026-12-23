# Honest Sans

**An OpenType color font that translates corporate & LinkedIn BS into brutal honesty live as you type. Zero JavaScript.**

![Honest Sans preview — Per my last email, let's circle back. Kind regards. -> can you read?, never. whatever.](./docs/og-image.png)

**[Try the live playground →](https://edeyow.github.io/honest-sans/)**

Type `"Per my last email, let's circle back. Kind regards."` in any app or browser using Honest Sans, and it renders as **`can you read?, never. whatever.`** — while the underlying Unicode text remains 100% polite corporate English. Copy-paste it into Gmail, Slack, or LinkedIn and HR will never find a thing.

---

## Highlights

- **82 corporate, email, Slack, LinkedIn & HR clichés** translated live inside the font file itself (`calt`, on by default).
- **Color highlight mode (`ss12`)** powered by `COLRv0` + `CPAL v1` — adds crisp translucent highlight pills with **zero layout shift** and native `font-palette: light` / `font-palette: dark` support.
- **Zero JavaScript** — works in browsers, Figma, Word, Pages, Keynote, VS Code, and anywhere OpenType contextual alternates are supported.
- **Rock-solid OpenType rules**:
  - Case-insensitive (`per my last email`, `Per My Last Email`, `PER MY LAST EMAIL`)
  - Supports straight `'` and curly `’` apostrophes, plus hyphenated and spaced variants (`game-changer` / `game changer`)
  - Word-boundary guarded (`synergyland`, `pivotingly`, `misalignment` never misfire)
  - Longest-phrase-first precedence (`let's circle back` wins over `circle back`)
  - Preserves base Geist ligatures (`fi`, `fl`, `->`) on normal text
- **Tiny footprint**: `45.6 KB` WOFF2 · `128.5 KB` TTF · Built on [Geist](https://github.com/vercel/geist-font) (SIL OFL 1.1).

---

## Sample Dictionary (82 Phrases Total)

| You type (`calt = 0`) | Honest Sans renders (`calt = 1`) |
| --- | --- |
| `per my last email` | `can you read?` |
| `hope this finds you well` | `i don’t care` |
| `let's circle back` | `never` |
| `quick sync` | `pointless meeting` |
| `thrilled to announce` | `please clap` |
| `excited to share` | `humblebragging` |
| `going forward` | `don’t do that again` |
| `touch base` | `bother you` |
| `synergy` | `layoffs` |
| `low-hanging fruit` | `bare minimum` |
| `unpack this` | `overthink this` |
| `take this offline` | `stop talking` |
| `fast-paced environment` | `total chaos` |
| `competitive salary` | `underpaid` |
| `we're a family` | `unpaid overtime` |
| `kind regards` | `whatever` |
| `best regards` | `bye` |
| `just checking in` | `reply already` |
| `friendly reminder` | `do your job` |
| `as discussed` | `you forgot` |
| `thought leader` | `posts all day` |
| `game-changer` | `mid update` |
| `deep dive` | `google it` |
| `please advise` | `fix your mess` |
| `pivoting` | `failing` |
| `open to work` | `desperate` |

See all 82 phrases in [`phrases.json`](./phrases.json) or test them interactively on the [live demo](https://edeyow.github.io/honest-sans/).

---

## Quick Start

### Download

- **Web (WOFF2, 45.6 KB):** [`dist/HonestSans-Regular.woff2`](./dist/HonestSans-Regular.woff2)
- **Desktop (TTF, 128.5 KB):** [`dist/HonestSans-Regular.ttf`](./dist/HonestSans-Regular.ttf)

### CSS Usage

```css
@font-face {
  font-family: "Honest Sans";
  src: url("./HonestSans-Regular.woff2") format("woff2"),
       url("./HonestSans-Regular.ttf") format("truetype");
  font-weight: 400;
  font-style: normal;
  font-display: swap;
}

.honest {
  font-family: "Honest Sans", sans-serif;
  /* calt translates, ss12 enables COLR highlight pills */
  font-feature-settings: "calt" 1, "ss12" 1;
  font-palette: light;
  letter-spacing: 0;
}

@media (prefers-color-scheme: dark) {
  .honest {
    font-palette: dark;
  }
}
```

Turn honesty off at any time with:

```css
.corporate {
  font-feature-settings: "calt" 0, "ss12" 0;
}
```

---

## How It Works (Zero JavaScript)

1. **`GSUB calt` (Contextual Alternates):** 82 longest-first `ChainContextSubst` lookups match each phrase case-insensitively with letter-class backtrack/lookahead word-boundary guards. Character `0` substitutes to a kerning-exact TrueType composite glyph (`honest.<id>`), while characters `1..N-1` substitute to zero-width blanks (with a final `LigatureSubst` collapsing internal blank spaces cleanly across WebKit/Safari and Blink/HarfBuzz).
2. **`GSUB ss12` + `COLRv0` / `CPAL v1`:** Enabling stylistic set `ss12` swaps every `honest.<id>` for `honest.<id>.hl`, a two-layer `COLRv0` color glyph (rounded highlight pill + WCAG AA crimson/rose ink) with the exact same advance width for zero layout shift. `CPAL v1` exposes native `light` and `dark` palettes.
3. **Untouched Unicode:** OpenType only alters glyph shaping, never character codes. Selection, clipboard, screen readers, and outgoing emails stay 100% polite.

---

## Build & Test From Source

`build.py` is completely self-contained (it automatically downloads Geist from Google Fonts if no local base font is present).

```bash
# Build dist/HonestSans-Regular.{ttf,woff2} and sync docs/
uv run --with fonttools --with brotli --with uharfbuzz python build.py

# Run the HarfBuzz + fontTools verification suite (all 82 phrases, casings, boundaries, calt/ss12)
uv run --with fonttools --with brotli --with uharfbuzz python test_font.py
```

---

## License

Honest Sans is derived from [Geist](https://github.com/vercel/geist-font) by Vercel and basement.studio, and is released under the **SIL Open Font License 1.1** ([`OFL.txt`](./OFL.txt)). Free for personal and commercial use.
