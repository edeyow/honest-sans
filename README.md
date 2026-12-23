# Honest Sans

**An OpenType color font that translates corporate and LinkedIn jargon into brutal honesty live, as you type. Zero JavaScript.**

![Honest Sans preview. You type: Per my last email, let’s circle back. Kind regards. They read: Since you can’t read, let’s give up. Mild contempt.](./docs/og-image.png)

**[Try the live playground →](https://edeyow.github.io/honest-sans/)**

Type `Per my last email, let's circle back. Kind regards.` in any app or browser set in Honest Sans, and it reads **Since you can’t read, let's give up. Mild contempt.** The text underneath stays 100% polite corporate English. Copy it into Gmail, Slack or LinkedIn and HR will never find a thing.

---

## Highlights

- **182 corporate clichés** from email, Slack, LinkedIn, job ads and all-hands memos, plus 51 common variants (`as per my last email`, `we are a family`, `LGTM`), translated inside the font file itself (`calt`, on by default).
- **Translations that fit the sentence.** Each one does the same grammatical job as the phrase it replaces, so whatever you type around it still reads right: “Can we **circle back** on this next week?” becomes “Can we **give up** on this next week?”
- **Sentence case.** `Per my last email` becomes `Since you can’t read`, `per my last email` becomes `since you can’t read`. “I”, “PTO” and “CEO” stay capitalized either way.
- **It checks the neighbors.** `Sounds good.` gets translated, `The guitar sounds good` doesn’t. `synergyland` is safe too.
- **Color highlights (`ss12`)** with `COLRv0` + `CPAL v1`: soft pills, WCAG AA contrast, native `font-palette: light` / `dark`, and zero layout shift when you toggle them.
- **Forgiving input.** Straight `'` and curly `’` apostrophes, hyphens or spaces (`game-changer`, `game changer`), no-break spaces, any casing.
- **Works anywhere** contextual alternates do: browsers, Figma, Word, Pages, Keynote, VS Code.
- **Small.** `70.0 KB` WOFF2, `219.7 KB` TTF. Built on [Geist](https://github.com/vercel/geist-font), whose ligatures (`fi`, `->`) keep working on normal text.

---

## In real sentences

| You type | They read |
| --- | --- |
| Hi Dave, I hope this email finds you well. | Hi Dave, I couldn’t care less. |
| Per my last email, the deck was due Monday. | Since you can’t read, the deck was due Monday. |
| Just a gentle reminder that the kitchen is shared. | Just a thinly veiled threat that the kitchen is shared. |
| Please send it at your earliest convenience. | Please send it before I lose my mind. |
| Please don't hesitate to contact me. | Please do hesitate to contact me. |
| Thank you for your patience. | Thank you for having no choice. |
| I am currently out of the office with limited access to email. | I am currently ignoring you with full access to email. |
| I have a hard stop at 4. | I have a fake meeting at 4. |
| Do you have bandwidth for a quick sync? | Do you have patience for a pointless meeting? |
| Let's make sure we're all on the same page. | Let's make sure we're all equally confused. |
| Sounds good! | I wasn’t listening! |
| I'm thrilled to announce my new role. | I'm desperate to announce my new role. |
| She is a thought leader in AI. | She is a full-time poster in AI. |
| Congratulations, Dave! Well deserved! | Congratulations, Dave! Should’ve been me! |
| You thrive in a fast-paced environment. | You thrive in a dumpster fire. |
| What we offer: competitive salary, unlimited PTO. | What we offer: salary we won’t mention, imaginary PTO. |
| We're a family. Our onboarding takes two weeks. | We’re a cult. Our obedience training takes two weeks. |
| We are passionate about logistics. | We are paid to care about logistics. |
| We have decided to move forward with other candidates. | We have decided to hire the CEO’s nephew. |
| We are pivoting from retail to AI. | We are fleeing from retail to AI. |
| We value your privacy. | We sell your data. |
| Kind regards, | Mild contempt, |

All 182 phrases are in [`phrases.json`](./phrases.json), and [`test_sentences.txt`](./test_sentences.txt) has over 300 more sentences like these.

---

## Quick start

### Download

- **Web (WOFF2, 70.0 KB):** [`dist/HonestSans-Regular.woff2`](./dist/HonestSans-Regular.woff2)
- **Desktop (TTF, 219.7 KB):** [`dist/HonestSans-Regular.ttf`](./dist/HonestSans-Regular.ttf)

### CSS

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
  /* calt translates, ss12 adds the highlight pills */
  font-feature-settings: "calt" 1, "ss12" 1;
  font-palette: light;
  letter-spacing: 0;
}

@media (prefers-color-scheme: dark) {
  .honest { font-palette: dark; }
}
```

Turn honesty off at any time:

```css
.corporate {
  font-feature-settings: "calt" 0, "ss12" 0;
}
```

One tip for web pages: a line break in the middle of a phrase turns it polite again. Put `white-space: nowrap` around a phrase, or swap the spaces inside it for narrow no-break ones (U+202F, drawn like normal spaces in this font) as the demo page does. Safari also measures the phrase correctly that way.

---

## How it works

1. **`GSUB calt` does the translating.** One `ChainContextSubst` lookup per spelling, longest first, matches the phrase in any casing. The first letter becomes one composite glyph that draws the whole translation with exact kerning, and every other letter becomes a zero-width blank. A lowercase first letter picks `honest.<id>`, an uppercase one picks `honest.<id>.cap`, which costs no extra lookups.
2. **Guards keep it out of trouble.** Extra subtables that match and do nothing protect longer words (`synergyland`) and phrases that only make sense on their own (`Sounds good.`).
3. **`ss12` + `COLRv0` / `CPAL v1` do the highlighting.** Each translation swaps to a two-layer color glyph, pill then ink, with the same advance width.
4. **Unicode stays polite.** OpenType changes shapes, never characters. Selection, clipboard, search, screen readers and the email you send keep the original words.

---

## Build and test

`build.py` is self-contained. It downloads Geist from Google Fonts if there is no local copy.

```bash
# Build dist/, sync docs/ and phrases.json
uv run --with fonttools --with brotli --with uharfbuzz python build.py

# Every phrase in every casing, 300+ whole sentences, false-positive controls, zero layout shift
uv run --with fonttools --with brotli --with uharfbuzz python test_font.py
```

### Add a phrase

1. Add a line to `PHRASES` in [`build.py`](./build.py). The comment above it has the few rules that keep sentences grammatical.
2. Add at least one sentence to [`test_sentences.txt`](./test_sentences.txt) and read the right side aloud.
3. Build, then test.

---

## License

Honest Sans is derived from [Geist](https://github.com/vercel/geist-font) by Vercel and basement.studio, and is released under the **SIL Open Font License 1.1** ([`OFL.txt`](./OFL.txt)). Free for personal and commercial use.
