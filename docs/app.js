/* Honest Sans demo page.
   Nothing here translates text. The font does that. This file flips two
   data attributes on <html>, fills the textarea, tidies its line wraps and lists the phrases. */
(function () {
  "use strict";

  // Copied verbatim from phrases.json so the page also works from file://.
  // `replacement` is used for search and screen reader labels, never displayed.
  const PHRASES = [
    { trigger: "hope this email finds you well", replacement: "i truly don’t care", category: "Email" },
    { trigger: "hope this finds you well", replacement: "i don’t care", category: "Email" },
    { trigger: "as per my last email", replacement: "can you read?", category: "Email" },
    { trigger: "per my last email", replacement: "can you read?", category: "Email" },
    { trigger: "as previously mentioned", replacement: "i already told you", category: "Email" },
    { trigger: "not sure if you saw this", replacement: "you saw this", category: "Email" },
    { trigger: "correct me if i'm wrong", replacement: "i’m not wrong", category: "Email" },
    { trigger: "apologies for the delay", replacement: "i ignored this", category: "Email" },
    { trigger: "sorry for the delay", replacement: "i ignored this", category: "Email" },
    { trigger: "with all due respect", replacement: "you’re wrong", category: "Email" },
    { trigger: "thanks in advance", replacement: "not optional", category: "Email" },
    { trigger: "just following up", replacement: "stop ignoring me", category: "Email" },
    { trigger: "just checking in", replacement: "reply already", category: "Email" },
    { trigger: "friendly reminder", replacement: "do your job", category: "Email" },
    { trigger: "gentle reminder", replacement: "do your job", category: "Email" },
    { trigger: "to be transparent", replacement: "bad news", category: "Email" },
    { trigger: "please advise", replacement: "fix your mess", category: "Email" },
    { trigger: "as discussed", replacement: "you forgot", category: "Email" },
    { trigger: "kind regards", replacement: "whatever", category: "Email" },
    { trigger: "warm regards", replacement: "whatever", category: "Email" },
    { trigger: "best regards", replacement: "bye", category: "Email" },
    { trigger: "looping in", replacement: "snitching to", category: "Email" },
    { trigger: "cc'ing", replacement: "tattling to", category: "Email" },
    { trigger: "at the end of the day", replacement: "obviously", category: "Meetings & Slack" },
    { trigger: "keep me in the loop", replacement: "let me micromanage", category: "Meetings & Slack" },
    { trigger: "let's circle back", replacement: "never", category: "Meetings & Slack" },
    { trigger: "take this offline", replacement: "stop talking", category: "Meetings & Slack" },
    { trigger: "take it offline", replacement: "stop talking", category: "Meetings & Slack" },
    { trigger: "double click on", replacement: "overanalyze", category: "Meetings & Slack" },
    { trigger: "pick your brain", replacement: "use you for free", category: "Meetings & Slack" },
    { trigger: "moving forward", replacement: "don’t do that again", category: "Meetings & Slack" },
    { trigger: "going forward", replacement: "don’t do that again", category: "Meetings & Slack" },
    { trigger: "put a pin in", replacement: "forget about", category: "Meetings & Slack" },
    { trigger: "action items", replacement: "your homework", category: "Meetings & Slack" },
    { trigger: "circle back", replacement: "never", category: "Meetings & Slack" },
    { trigger: "let's align", replacement: "agree with me", category: "Meetings & Slack" },
    { trigger: "on my radar", replacement: "being ignored", category: "Meetings & Slack" },
    { trigger: "unpack this", replacement: "overthink this", category: "Meetings & Slack" },
    { trigger: "quick sync", replacement: "pointless meeting", category: "Meetings & Slack" },
    { trigger: "quick chat", replacement: "30-min ambush", category: "Meetings & Slack" },
    { trigger: "touch base", replacement: "bother you", category: "Meetings & Slack" },
    { trigger: "deep dive", replacement: "google it", category: "Meetings & Slack" },
    { trigger: "alignment", replacement: "agree with me", category: "Meetings & Slack" },
    { trigger: "hard stop", replacement: "done with you", category: "Meetings & Slack" },
    { trigger: "bio break", replacement: "peeing", category: "Meetings & Slack" },
    { trigger: "ping me", replacement: "interrupt me", category: "Meetings & Slack" },
    { trigger: "thrilled to announce", replacement: "please clap", category: "LinkedIn" },
    { trigger: "actionable insights", replacement: "obvious stuff", category: "LinkedIn" },
    { trigger: "low-hanging fruit", replacement: "bare minimum", category: "LinkedIn" },
    { trigger: "excited to share", replacement: "humblebragging", category: "LinkedIn" },
    { trigger: "move the needle", replacement: "do anything", category: "LinkedIn" },
    { trigger: "mission-critical", replacement: "barely working", category: "LinkedIn" },
    { trigger: "boil the ocean", replacement: "waste time", category: "LinkedIn" },
    { trigger: "thought leader", replacement: "posts all day", category: "LinkedIn" },
    { trigger: "paradigm shift", replacement: "new logo", category: "LinkedIn" },
    { trigger: "best-in-class", replacement: "overpriced", category: "LinkedIn" },
    { trigger: "open to work", replacement: "desperate", category: "LinkedIn" },
    { trigger: "game-changer", replacement: "mid update", category: "LinkedIn" },
    { trigger: "crushing it", replacement: "burning out", category: "LinkedIn" },
    { trigger: "data-driven", replacement: "cherry-picked", category: "LinkedIn" },
    { trigger: "humbled to", replacement: "bragging that i", category: "LinkedIn" },
    { trigger: "honored to", replacement: "bragging that i", category: "LinkedIn" },
    { trigger: "north star", replacement: "vague guess", category: "LinkedIn" },
    { trigger: "disruptive", replacement: "probably illegal", category: "LinkedIn" },
    { trigger: "disrupting", replacement: "copying", category: "LinkedIn" },
    { trigger: "bandwidth", replacement: "energy", category: "LinkedIn" },
    { trigger: "value-add", replacement: "filler", category: "LinkedIn" },
    { trigger: "pivoting", replacement: "failing", category: "LinkedIn" },
    { trigger: "synergy", replacement: "layoffs", category: "LinkedIn" },
    { trigger: "fast-paced environment", replacement: "total chaos", category: "Jobs & HR" },
    { trigger: "work hard, play hard", replacement: "burnout culture", category: "Jobs & HR" },
    { trigger: "work hard play hard", replacement: "burnout culture", category: "Jobs & HR" },
    { trigger: "competitive salary", replacement: "underpaid", category: "Jobs & HR" },
    { trigger: "we are a family", replacement: "unpaid overtime", category: "Jobs & HR" },
    { trigger: "we're a family", replacement: "unpaid overtime", category: "Jobs & HR" },
    { trigger: "wear many hats", replacement: "do 3 jobs", category: "Jobs & HR" },
    { trigger: "unlimited pto", replacement: "guilt-trip pto", category: "Jobs & HR" },
    { trigger: "restructuring", replacement: "layoffs", category: "Jobs & HR" },
    { trigger: "self-starter", replacement: "zero training", category: "Jobs & HR" },
    { trigger: "rightsizing", replacement: "layoffs", category: "Jobs & HR" },
    { trigger: "rockstar", replacement: "overworked", category: "Jobs & HR" },
    { trigger: "ninja", replacement: "underpaid", category: "Jobs & HR" }
  ];

  const PRESETS = {
    email: `Hi Dave,

Hope this finds you well.
Per my last email the deck was due Monday.
Just following up.

As discussed, it was your job.
Correct me if I'm wrong, but it still is.
Looping in your manager.
Thanks in advance.

Warm regards,
Linda`,

    linkedin: `Thrilled to announce:
my mornings are a game-changer.

Humbled to lead a paradigm shift.
The team is crushing it.
We are data-driven.
Our North Star: synergy.

Thought leader. Rockstar.
Open to work.`,

    job: `Now hiring: rockstar developer.
Entry level, 8 years of experience.

What we need:
self-starter, happy to wear many hats.

What we offer:
competitive salary, unlimited PTO,
fast-paced environment.

We're a family.
Work hard, play hard.`,

    pivot: `Team,

To be transparent, we are pivoting.
Old app: mission-critical.
New app: best-in-class.

There will be no restructuring, only rightsizing and synergy.

At the end of the day,
we are a family.`,

    slack: `Yesterday: quick sync about the quick sync.
Today: deep dive, then a quick chat.
Blockers: no bandwidth.

Outage: on my radar.
Let's take it offline.
Hard stop at 4:00. Bio break at 4:01.
Ping me if it's urgent.`
  };

  // Shuffle writes a new memo from these, one or more lines per slot.
  const SHUFFLE = {
    open: [
      "Hope this email finds you well.",
      "Apologies for the delay.",
      "Just checking in.",
      "Friendly reminder.",
      "Sorry for the delay.",
      "Not sure if you saw this."
    ],
    body: [
      "Can I pick your brain over coffee?",
      "Let's unpack this in a quick chat.",
      "I wanted to touch base before the restructuring.",
      "Do you have bandwidth for a quick sync?",
      "Your promotion is on my radar.",
      "Let's put a pin in the budget.",
      "As previously mentioned, the deadline was yesterday.",
      "Let's start with the low-hanging fruit.",
      "Nobody here wants to boil the ocean.",
      "This won't move the needle.",
      "With all due respect, I read the doc.",
      "Let's double click on slide 4.",
      "The deck is full of actionable insights.",
      "I'm cc'ing your manager.",
      "Our lawyers call the product disruptive."
    ],
    close: [
      "Please advise.",
      "Thanks in advance.",
      "Let's circle back.",
      "Keep me in the loop.",
      "Moving forward, read the doc."
    ],
    sign: ["Kind regards,", "Warm regards,", "Best regards,"],
    name: ["Linda", "Dave", "Your manager", "The leadership team"]
  };

  const root = document.documentElement;
  const $ = (id) => document.getElementById(id);
  const editor = $("editor");
  const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");

  /* ---------- Toast ---------- */
  const toastEl = $("toast");
  const undoBtn = $("toast-undo");
  let toastTimer = 0;
  let undoFn = null;

  function toast(message, undo) {
    undoFn = undo || null;
    $("toast-msg").textContent = message;
    undoBtn.hidden = !undo;
    toastEl.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toastEl.classList.remove("show"), undo ? 6500 : 4200);
  }
  undoBtn.addEventListener("click", () => {
    toastEl.classList.remove("show");
    if (undoFn) undoFn();
    undoFn = null;
  });

  /* ---------- Honesty and Highlight ---------- */
  const endIntro = () => root.classList.remove("intro");

  function setFeature(name, on) {
    endIntro();
    root.dataset[name] = on ? "on" : "off";
    const honest = root.dataset.honesty === "on";
    const lit = root.dataset.highlight === "on";

    document.querySelectorAll("[data-toggle]").forEach((el) => {
      const isHighlight = el.dataset.toggle === "highlight";
      el.setAttribute("aria-checked", String(isHighlight ? honest && lit : honest));
      if (isHighlight) el.disabled = !honest;
    });
    $("readout").textContent = `"calt" ${honest ? 1 : 0}, "ss12" ${honest && lit ? 1 : 0}`;
    $("flip").textContent = honest ? "Show the polite original" : "Translate it again";
    $("flip-note").textContent = honest
      ? "This whole page is written in polite corporate. The font is translating it."
      : "This is what the page says in the source code. Same characters, one font feature off.";
    fitEditor();
  }
  const toggle = (name) => setFeature(name, root.dataset[name] !== "on");

  document.querySelectorAll("[data-toggle]").forEach((el) =>
    el.addEventListener("click", () => toggle(el.dataset.toggle))
  );
  $("flip").addEventListener("click", () => toggle("honesty"));

  // Alt+H everywhere, including inside the textarea. AltGr reports ctrlKey, so it is left alone.
  addEventListener("keydown", (e) => {
    if (e.altKey && !e.ctrlKey && !e.metaKey && !e.shiftKey && !e.repeat && e.code === "KeyH") {
      e.preventDefault();
      toggle("honesty");
    }
  });

  // First visit: the headline loads polite, then the font kicks in once.
  if (root.classList.contains("intro")) {
    const fontsReady = document.fonts ? document.fonts.ready : Promise.resolve();
    Promise.race([fontsReady, new Promise((r) => setTimeout(r, 2500))]).then(() => setTimeout(endIntro, 1100));
  }

  /* ---------- Theme ---------- */
  const themeBtn = $("theme");
  const systemDark = matchMedia("(prefers-color-scheme: dark)");

  function setTheme(theme) {
    root.dataset.theme = theme;
    themeBtn.setAttribute("aria-label", `Switch to ${theme === "dark" ? "light" : "dark"} mode`);
    document.querySelector('meta[name="theme-color"]').content = theme === "dark" ? "#000000" : "#ffffff";
  }
  themeBtn.addEventListener("click", () => {
    const next = root.dataset.theme === "dark" ? "light" : "dark";
    setTheme(next);
    try { localStorage.setItem("honest-sans-theme", next); } catch (e) { /* private mode */ }
  });
  systemDark.addEventListener("change", (e) => {
    let saved = null;
    try { saved = localStorage.getItem("honest-sans-theme"); } catch (err) { /* private mode */ }
    if (!saved) setTheme(e.matches ? "dark" : "light");
  });
  setTheme(root.dataset.theme);

  /* ---------- Playground ---------- */
  const slider = $("size");
  const autoGrows = window.CSS && CSS.supports("field-sizing", "content");
  let wantedSize = innerWidth <= 600 ? 28 : 44;
  let pristine = "";

  // A translated phrase still contains zero-width spaces, and the browser may wrap at one
  // when the phrase fits on the line but the comma after it does not. That splits the phrase.
  // A textarea cannot hold a nowrap span, so look for split phrases in an off-screen copy
  // and nudge the column width a few pixels until there are none. The text is never touched.
  const letter = "A-Za-z\\u00C0-\\u024F";
  const triggerPattern = new RegExp(
    `(?<![${letter}])(?:` +
      PHRASES.map((p) => p.trigger).sort((a, b) => b.length - a.length)
        .map((t) => t.replace(/'/g, "['’]").replace(/-/g, "[- ]")).join("|") +
      `)(?![${letter}])`, "gi");
  const mirror = document.createElement("div");
  mirror.className = "mirror";
  mirror.setAttribute("aria-hidden", "true");
  editor.after(mirror);

  function keepPhrasesWhole() {
    editor.style.paddingRight = "";
    if (root.dataset.honesty !== "on") return;
    const found = [...editor.value.matchAll(triggerPattern)];
    if (!found.length) return;

    mirror.textContent = editor.value;
    mirror.style.width = editor.clientWidth + "px";
    const text = mirror.firstChild;
    const range = document.createRange();
    const countSplits = () => found.filter((m) => {
      range.setStart(text, m.index);
      range.setEnd(text, m.index + m[0].length);
      const lines = [...range.getClientRects()].filter((r) => r.width > 0.5).map((r) => Math.round(r.top));
      return new Set(lines).size > 1;
    }).length;
    const base = parseFloat(getComputedStyle(editor).paddingRight);
    const step = Math.max(2, parseFloat(getComputedStyle(editor).fontSize) / 8);
    let best = 0;
    let fewest = Infinity;
    // Smallest nudge first, in either direction. Widening stays inside the page gutter.
    // Most text needs none. WebKit can need a wide one because it wraps by the original words.
    const widest = editor.clientWidth * 0.35;
    const nudges = [0, 1, -1, 2, -2, 3, -3];
    for (let i = 4; i * step < widest; i++) nudges.push(i);
    for (const i of nudges) {
      if (base + i * step < 4) continue;
      mirror.style.paddingRight = base + i * step + "px";
      const splits = countSplits();
      if (splits < fewest) { fewest = splits; best = i; }
      if (!fewest) break;
    }
    if (best) editor.style.paddingRight = base + best * step + "px";
    mirror.textContent = "";
  }

  function fitEditor() {
    keepPhrasesWhole();
    if (autoGrows) return;
    editor.style.height = "0";
    editor.style.height = editor.scrollHeight + "px";
  }

  // A translation is a single glyph and cannot wrap. The widest one is about 9.2em,
  // so cap the slider at the largest size that still fits this screen.
  function fitSlider() {
    const style = getComputedStyle(editor);
    const room = editor.clientWidth - 2 * parseFloat(style.paddingLeft);
    const max = Math.max(24, Math.min(72, Math.floor(room / 9.4)));
    slider.max = max;
    setSize(Math.min(wantedSize, max));
  }
  function setSize(px) {
    slider.value = px;
    $("size-out").textContent = px + "px";
    root.style.setProperty("--size", px + "px");
    fitEditor();
  }
  slider.addEventListener("input", () => {
    wantedSize = Number(slider.value);
    setSize(wantedSize);
  });
  addEventListener("resize", fitSlider);

  const presetButtons = document.querySelectorAll("[data-preset]");
  function markPreset(key) {
    presetButtons.forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.preset === key)));
  }

  function setText(text, key) {
    editor.value = text;
    pristine = text;
    markPreset(key);
    fitEditor();
  }
  // Swapping out something the visitor typed is always undoable.
  function replaceText(text, key, message) {
    const before = editor.value;
    const typed = before !== "" && before !== pristine;
    setText(text, key);
    if (typed || message) {
      toast(message || "Replaced your draft.", before ? () => { setText(before, null); pristine = ""; } : null);
    }
  }

  presetButtons.forEach((b) =>
    b.addEventListener("click", () => replaceText(PRESETS[b.dataset.preset], b.dataset.preset))
  );

  const pick = (list, n) => {
    const pool = list.slice();
    const out = [];
    while (out.length < n) out.push(pool.splice(Math.floor(Math.random() * pool.length), 1)[0]);
    return out;
  };
  $("shuffle").addEventListener("click", () => {
    const body = pick(SHUFFLE.body, 4);
    const [open] = pick(SHUFFLE.open, 1);
    const [close] = pick(SHUFFLE.close, 1);
    const [sign] = pick(SHUFFLE.sign, 1);
    const [name] = pick(SHUFFLE.name, 1);
    replaceText(`${open} ${body[0]} ${body[1]}\n\n${body[2]} ${body[3]} ${close}\n\n${sign}\n${name}`, null);
  });

  editor.addEventListener("input", () => { markPreset(null); fitEditor(); });

  $("clear").addEventListener("click", () => {
    if (editor.value) replaceText("", null, "Cleared.");
    editor.focus();
  });

  async function copy(text) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch (e) {
      // The async clipboard is unavailable on some file:// and http:// pages.
      const back = document.activeElement;
      const tmp = document.createElement("textarea");
      tmp.value = text;
      tmp.style.cssText = "position:fixed;top:0;left:0;opacity:0";
      document.body.append(tmp);
      tmp.select();
      let ok = false;
      try { ok = document.execCommand("copy"); } catch (err) { /* reported below */ }
      tmp.remove();
      if (back) back.focus({ preventScroll: true });
      return ok;
    }
  }
  const COPY_FAILED = "Your browser blocked the clipboard. Select the text and copy it by hand.";

  $("copy-raw").addEventListener("click", async () => {
    if (!editor.value) return toast("Nothing to copy yet. Type something, or load an example.");
    toast((await copy(editor.value))
      ? "Copied raw text! Paste it anywhere. It’s still your polite corporate email."
      : COPY_FAILED);
  });
  $("copy-css").addEventListener("click", async () => {
    toast((await copy($("css").textContent)) ? "Copied CSS. Use it on your company’s homepage." : COPY_FAILED);
  });

  function insertPhrase(trigger) {
    const v = editor.value;
    const phrase = !v || /[.!?:]\s*$|\n\s*$/.test(v) ? trigger[0].toUpperCase() + trigger.slice(1) : trigger;
    editor.value = v + (v && !/\s$/.test(v) ? " " : "") + phrase;
    markPreset(null);
    fitEditor();
    editor.setSelectionRange(editor.value.length, editor.value.length);

    // Bring the end of the text, where the phrase landed, into view.
    const y = scrollY + editor.getBoundingClientRect().bottom - innerHeight + 90;
    const top = scrollY + $("playground").querySelector(".desk").getBoundingClientRect().top - 120;
    scrollTo({ top: Math.max(top, y), behavior: reducedMotion.matches ? "auto" : "smooth" });
    toast(`Added “${trigger}” to your draft.`, () => { editor.value = v; fitEditor(); });
  }

  /* ---------- Dictionary ---------- */
  const rows = $("rows");
  const moreBtn = $("more");
  const smallScreen = matchMedia("(max-width: 860px)");
  const SHORT_LIST = 20;
  let category = "All";
  let expanded = false;

  const items = PHRASES.map((p) => {
    const li = document.createElement("li");
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "row";
    btn.setAttribute("aria-label", `Add “${p.trigger}” to the playground. It reads “${p.replacement}”.`);
    // Both cells hold the identical string. Only font-feature-settings differs.
    for (const cls of ["raw", "honest"]) {
      const cell = document.createElement("span");
      cell.className = cls;
      cell.textContent = p.trigger;
      btn.append(cell);
    }
    btn.addEventListener("click", () => insertPhrase(p.trigger));
    li.append(btn);
    rows.append(li);
    return { li, p, text: normalize(p.trigger + " " + p.replacement) };
  });

  function normalize(s) {
    return s.toLowerCase().replace(/[‘’]/g, "'").replace(/-/g, " ");
  }

  const categories = ["All", ...new Set(PHRASES.map((p) => p.category))];
  const filterButtons = categories.map((name) => {
    const b = document.createElement("button");
    b.type = "button";
    b.textContent = name === "All" ? `All (${PHRASES.length})` : name;
    b.addEventListener("click", () => { category = name; renderRows(); });
    $("filters").append(b);
    return { b, name };
  });

  function renderRows() {
    const q = normalize($("search").value.trim());
    const matches = items.filter((it) => (category === "All" || it.p.category === category) && it.text.includes(q));
    const short = smallScreen.matches && !expanded && !q && category === "All";
    const shown = new Set(short ? matches.slice(0, SHORT_LIST) : matches);
    // Detach rather than hide so the two-column borders keep alternating.
    rows.replaceChildren(...items.filter((it) => shown.has(it)).map((it) => it.li));
    rows.hidden = matches.length === 0;
    document.querySelector(".dict-cols").hidden = matches.length === 0;
    $("empty").hidden = matches.length > 0;
    moreBtn.hidden = !short;
    filterButtons.forEach(({ b, name }) => b.setAttribute("aria-pressed", String(name === category)));
    $("dict-count").textContent = `${matches.length} ${matches.length === 1 ? "phrase" : "phrases"}`;
  }
  $("search").addEventListener("input", renderRows);
  $("reset-search").addEventListener("click", () => {
    $("search").value = "";
    category = "All";
    renderRows();
    $("search").focus();
  });
  moreBtn.addEventListener("click", () => {
    expanded = true;
    renderRows();
    rows.children[SHORT_LIST].firstChild.focus({ preventScroll: true });
  });
  smallScreen.addEventListener("change", renderRows);

  /* ---------- Page copy: line wraps ---------- */
  // Same split problem as the playground, but page copy can hold markup: keep each phrase
  // and its punctuation on one line. WebKit also reserves the width of the original words,
  // which leaves a gap after a shorter translation, so there the phrase gets its true width.
  function bindPhrases() {
    const probe = document.createElement("span");
    probe.style.cssText = "position:absolute;visibility:hidden;white-space:nowrap;font-size:100px";
    document.body.append(probe);
    const width = (text, cls) => {
      probe.className = cls;
      probe.textContent = text;
      return probe.getBoundingClientRect().width / 100;
    };
    const reservesOriginal = Math.abs(width("per my last email", "raw") - width("per my last email", "honest")) < 0.01;
    const meaning = new Map(PHRASES.map((p) => [normalize(p.trigger), p.replacement]));
    const span = (cls, ...kids) => {
      const el = document.createElement("span");
      el.className = cls;
      el.append(...kids);
      return el;
    };

    document.querySelectorAll("h1 > span, h2, .lede, .fields dd, .notice").forEach((el) => {
      for (const node of [...el.childNodes].filter((n) => n.nodeType === 3)) {
        const out = [];
        let at = 0;
        for (const m of node.data.matchAll(triggerPattern)) {
          const end = m.index + m[0].length;
          const tail = node.data.slice(end).match(/^[.,:;!?]*/)[0];
          let phrase = m[0];
          if (reservesOriginal) {
            phrase = span("w", m[0]);
            phrase.style.setProperty("--w", width(meaning.get(normalize(m[0])), "raw") + "em");
          }
          out.push(node.data.slice(at, m.index), span("t", phrase, tail));
          at = end + tail.length;
        }
        if (out.length) node.replaceWith(...out, node.data.slice(at));
      }
    });
    probe.remove();
  }

  /* ---------- Start ---------- */
  setText(PRESETS.email, "email");
  fitSlider();
  renderRows();
  if (document.fonts) {
    document.fonts.load('16px "Honest Sans"').then((faces) => {
      if (faces.length) bindPhrases();
      fitEditor();
    });
  }
})();
