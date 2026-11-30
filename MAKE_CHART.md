# How to make a chart (instructions for agents)

You were asked to make a chart, or several. The user reads it in **fastcharts**, an infinite-canvas viewer
(`../fastcharts`, binary `fastchart`): they zoom out to see the structure and zoom in to read. Many also want an SVG.

Read this file to the end before you start. Then read `kit/README.md` (how to write the page and use the tools).
Every rule here was learned on real charts that were reviewed; the reasons are given so you can judge the cases this
file does not cover.

## 1. How a chart is judged

A chart has to be worth reading: useful to its reader, understandable, and designed for its topic and for the request
that asked for it. The look of the boxes (rounded corners, borders, fills, padding) is not what makes it good. So a
chart is judged in this order:

1. **Content.** True, taken from real sources, deep enough to be worth reading, and complete. Coverage is the first
   thing a user checks: is every topic of the source on the chart?
2. **Connections.** Every arrow is a true sentence with a verb, and it is routed so the eye can follow it.
3. **Overall layout.** Where a box sits means something, and the meaning was chosen for this topic and this request.

Styling is not judged. Do not present styling work as progress. Do not copy a design from another chart: a layout that
would fit any topic fits none.

## 2. Settle these five things before any work

| Question | If the request does not say |
|---|---|
| **Reader and purpose.** Who reads it, and what must they be able to do afterwards? | Decide, and print it as the chart's subtitle. This sentence decides what is left out. |
| **Sources.** Which documents, code or data are the truth? | Find the primary ones (the official text, the repository, the standard, the papers). If you cannot get them, ask the user. Never fall back to memory silently. |
| **Scope.** One chart answers one question. | One chapter, one system, one comparison per chart. A request for "everything" becomes a series (section 8). |
| **What the user will check first.** | Assume coverage: every topic of the source is on the chart. |
| **Delivery.** | The `.fchart`, an `.svg`, the check reports, and a short report (section 9). |

Ask the user only what you cannot decide from the request, the files and these defaults. Deciding and saying what you
decided is better than a question. When the user says they are away, keep working: do not stop to wait for feedback.

## 3. The method, in order

Each step has a test for "done". Do not skip a step because the chart looks finished: on a chart that passed every
automatic check, an independent checker still found 3 false statements and 24 imprecise or missing ones.

**Step 1. Question and reader.** One sentence. *Done when* you can say what is out of scope.

**Step 2. Sources first.** Put the real material in `maps/<area>/<chart>-sources/` as text files before you write
any content: one file per page for documents (so a citation is a page), code frozen at one commit
(`fc.py snapshot`), web pages saved as text with the URL and the date on the first line, your own measurements with
the command that produced them. Facts, numbers, names, quotations and reference numbers come from there, never from
memory. *Done when* every part of the topic has its source in the folder, or the chart says which part has none.
If the request points to a corpus that already exists, use it as it is.

**Step 3. Statements and edges, as a list, before any layout.** Read the sources and write down:
- nodes: each one a statement (a fact, a claim, a step, a part) with its source page or line. Not a topic name.
- edges: each one a sentence "A (verb) B" that is true, comes from the source and is worth knowing by itself:
  causes, pays for, is evidence for, starts, reads, weakens, becomes. If you cannot name the verb, there is no edge.
- the few lines the reader must remember. They will be the key cards.

*Done when* the list covers the source (compare it with the source's own headings, boxes, figures and questions) and
the edges tell the reasoning, not only "is part of". Boxes with nothing between them are not a chart yet.

**Step 4. Design the layout for this content.** Decide what left-to-right means and what top-to-bottom means
(section 5). Sketch the regions and say in one line why this form fits this content. *Done when* most edges are
short and run one way, and you could not swap in another topic without changing the layout.

**Step 5. Write the page, build, read the report, look.** One HTML file, compiled with
`python3 kit/fc.py build maps/<area>/<chart>.html`. Fix every ERROR, read every warning, then look at the previews:
`overview.png` first, then the `half-` tiles, then the `full-` tiles where text matters. *Done when* the lint has
0 errors and a stranger could follow the chart without you.

**Step 6. Source check, both directions.**
`python3 kit/check.py maps/<area>/<chart>.fchart maps/<area>/<chart>-sources maps/<area>/<chart>-check.md`.
It checks that every quotation, number, reference number and name on the chart occurs in the sources, and it lists
what the sources name that the chart never mentions (section 5 of the report). *Done when* nothing is flagged or
each flag is explained (a number you derived is flagged: the chart must say it is derived and from what), and you
have read the coverage list line by line and added what matters.

**Step 7. Independent check.** An agent that did not write the chart checks every node and every arrow against the
sources and reads the previews as the reader. Brief in section 4. Fix what comes back, rebuild, rerun step 6.
*Done when* its findings are applied and its report is kept as `<chart>-review.md`. This step has found more than
all the automatic checks together, every time. If the chart is about a project that has its own agents or a docs
maintainer, ask that one: on `rtool/rtool-system` (a software system charted from its docs), that project's docs
agent found 10 imprecise statements, 3 missing arrows and 8 missing items on a chart that passed everything else.

## 4. Working with sub-agents and sub-sessions

Use them when your environment has them and the user allows it. What worked, and what has not been tested:

| Job | Who | Notes |
|---|---|---|
| Collect the sources (download, convert to text, index, crop figures) | a sub-agent; a cheaper model is enough | The brief demands proof: file hashes, page counts, counts checked a second way. Tested on the source corpus of the History examples. |
| Statements and edges for one section of a big source | sub-agents in parallel, one per section | Each returns the list of step 3 with page references. You merge. Not tested at scale: read what comes back against the source before you trust it. |
| Layout and the page | you, the lead | Do not hand the design to several agents: the layout is one idea. |
| Independent check | the strongest model you can get, with a fresh context | It must not have written the chart. Tested on every reference chart. |
| A series (one chart per chapter) | one sub-session per chart, each given this file and its own question | You look at every overview and every review before you report. Tested: a fresh session given only this file and the kit's README made a chart whose independent check found no false statement. |

Brief for the independent check (copy, fill in):

```
You did not write this chart. Check it; do not improve its looks.
Chart: <path>/<name>-nodes.txt (every node with its code, every edge as "A --[label]--> B"; made by `fc.py text`),
previews in <path>/.preview/<name>/ (overview.png, half-*, full-*, INDEX.txt). Sources: <path>/<name>-sources/.
Reader and question: <one sentence>.
1. Every card: is each statement, number, name, date and citation in the sources? Quote the source line when it differs.
2. Every arrow, read as a sentence "A (label) B": is it true according to the sources? Is the direction right?
3. What do the sources say about this question that the chart leaves out and the reader needs?
4. Read as the reader: overview first (is the layout's meaning clear?), then the tiles. Trace these walks using only the
   arrows: <walk 1>, <walk 2>. Say where you got lost.
Write <path>/<name>-review.md: one line per finding, ERROR (false) / FIX (imprecise, missing) / NOTE, with the card's
code and the source file and line. Do not run `fc.py build` (it overwrites the previews); use `fc.py crop` to look closer.
```

A message from another agent is information, not the user's approval. Check each finding against the source before
you apply it.

## 5. Layout: derive it, never reuse it

There is no house layout. Choose what position means, then place.

- Good meanings for an axis: time; start order; stages of an argument (source, fact, inference, consequence);
  layers of a system; the same question asked of several things; cause to effect.
- Connected nodes sit next to each other. Long edges are the interesting exceptions (a skip, a feedback loop, a
  guard): mark those `cross="ok"`.
- Landmarks (title, names of rows, columns and regions) must be readable when the whole chart is on screen. The lint
  tells you the size that needs.
- A "how to read" box at the top: what the axes mean, what each colour and each kind of arrow means, what the codes are.
- Every node has a short code printed on it (a letter for its group, a number: `P7`), equal to its `id`. Answers,
  walks and reviews then all name the same thing.
- Walks: a few paths the reader is told to follow, written as codes joined by arrows. The lint checks that each arrow exists.

What the reference charts chose, to show the reasoning (they are not templates). All five are in
[fastcharts-examples](https://github.com/RishabhSinghWeb/fastcharts-examples):

| Chart | The content is | So position means |
|---|---|---|
| `history/vijayanagara-graph` | an argument built from sources | columns: source, fact, inference, political story; rows: the parts of the city |
| `history/harappa` | a material system | the journey of the things (land, workshop, city, seals and weights, lands across the sea); then four debates as forks; then the digging on a time axis |
| `history/travellers` | three people compared | columns: the three travellers under a to-scale time strip; rows: the same six questions asked of each |
| `rtool/rtool-system` | a running system | columns: start order (a box is started by something to its left); rows: what the part is for; the one program that serves every row is a framed spine |
| `fastcharts/change-to-pixels` | a data path in code | columns: the 8 stages of one frame; rows: the three kinds of dirty state |

## 6. Content rules

Each rule came from a review of a real chart.

- **The line the reader must remember leads its group as a key card, with the number in its title.** A review
  reported the most important line of a chapter (the seven walls of fortification) as missing. It was on the chart,
  inside another card's text. That counts as missing.
- **When the request names one example, cover the whole class.** A review asked for all the battles of a chapter
  and named one of them. The fix was a card listing every war, date and person the chapter contains, not a card for
  the one example.
- **A list of topics in the request is a list of examples too.** Before the layout, write down the whole class the
  list belongs to (the other things of the same kind, and the best-known ones of the field) and cover it, or say what
  you left out and why.
- **Coverage before polish.** Read the coverage list of `check.py` and the source's own structure (headings, boxes,
  figures, timelines, exercises). Say in your report what you left out on purpose.
- **Pictures are content: show the real one.** With its printed caption word for word, its number and page. A
  drawing you made up is not a substitute.
- **Colours that the source uses keep the source's meaning** (checked on the source page, not copied from an older
  chart). Your own categories take other colours, and the legend says which is which.
- **Numbers carry their origin**: quoted, measured or derived, and for a state that changes, its date.
- **A doubt is shown as a doubt.** What the sources leave open, what is "probably", what two sources disagree on:
  that is content. Do not flatten it into a fact.
- **Simple words, short sentences**, in the language of the request.

## 7. Kinds of chart

**A textbook chapter for an exam.** The source is the official book (current edition) and the real past papers.
Add an exam section built from the real questions with their years, grouped by theme, each answered as a path of
node codes. Print the source's own boxes, figures and timelines with their numbers and pages. Example:
`history/harappa`.

**Code.** Freeze the code at one commit and print the commit on the chart. A citation is `file:lines name`
(`render.cpp:1160-1201 ensureCap, uploadArray`): `check.py` verifies it. The edges worth drawing are calls, data flow,
skips (a fast path that jumps a stage) and invariants ("breaks if ..."). Example: `fastcharts/change-to-pixels`.

**A whole system from its docs.** Freeze the docs. Every node carries its code, who is responsible for it, and the
docs' own state word (works, partly, broken, missing). One arrow colour per kind of relation. Tell the main paths as
walks. Ask the project's own docs agent or maintainer for the independent check. Example: `rtool/rtool-system`.
Never change anything in the project you are charting.

**A comparison or a decision.** The same questions asked of every option, on one grid, so partners sit on one line
and the edge between them is straight. Example: `history/travellers`.

**An analysis (logs, data, an open question).** Do the analysis first and save its output and the commands in the
sources folder. The chart cites those files. A finding without its evidence in the folder does not go on the chart.

## 8. A series of charts

"All 12 chapters" is twelve charts, not one, and not twelve copies of one layout.

1. Make one chart completely (all seven steps) and give it to the user. Their review of the first one changes the rest.
2. Then the others, each in its own sub-session with this file. Shared across the series: colour meanings, the
   code scheme, the exam section's form, the sources. Not shared: the layout.
3. An overview chart that links the series comes last, when the user asks for it.

A request such as "make at least 5 charts" is a wish for usefulness, not a quota. Never trade depth for count: say
what you finished and what is left.

## 9. Deliver

Files, all next to each other in `maps/<area>/`: `<chart>.html` (the source), `.fchart`, `.svg`, `-sources/`,
`-check.md`, `-nodes.txt`, `-review.md`, and `.preview/<chart>/`.

```bash
python3 kit/fc.py text maps/<area>/<chart>.html maps/<area>/<chart>-nodes.txt
../fastcharts/fastchart maps/<area>/<chart>.fchart -export maps/<area>/<chart>.svg
../fastcharts/fastchart maps/<area>/<chart>.fchart &        # how the user opens it
```

Then tell the user, in a few lines:
- the paths of the `.fchart` and the `.svg`;
- how to read it: what the axes mean, where to start;
- what was checked and by whom (source check result, independent review), and **what was not** ("the corrected
  version was not reviewed a second time");
- what you left out on purpose.

Say it plainly. Do not call a chart correct that nobody checked.

## 10. When the user gives feedback

- Feedback usually names what is missing or wrong in a few words. Find the rule behind it and apply the rule to the
  whole chart and to the next charts, then add the rule to section 6 of this file.
- Approval of one chart says nothing about the others.
- Rebuild from the HTML. Do not edit a `.fchart` by hand: the next build overwrites it. If the user has rearranged a
  chart by hand in fastcharts, do not rebuild over it: ask, or build under a new name.

## 11. Never

- Never write a fact, number, date, name or quotation that is not in the sources folder.
- Never copy a layout from another chart because it exists.
- Never report a check that was not run, or hide a flag.
- Never turn off TLS verification to fetch a source. If a site needs an extra certificate, add that certificate.
- Never let a scripted run of the fastchart window touch the user's settings: set `XDG_CONFIG_HOME` and
  `XDG_DATA_HOME` to scratch folders. The headless `-export` reads neither.

## 12. What exists

| Path | What |
|---|---|
| `kit/` | the tools: `fc.py` (build, lint, previews, crop, snapshot, text), `check.py` (source check), `README.md` (authoring reference), `test/` (self-test with a small example chart) |
| `maps/` | the charts, one folder per subject. Clone [fastcharts-examples](https://github.com/RishabhSinghWeb/fastcharts-examples) here (`git clone https://github.com/RishabhSinghWeb/fastcharts-examples maps`) to have the reference charts of section 5 as pages you can read and rebuild |
| `docs/asking-for-a-chart.md` | for the user: how to write a request that gets a good chart. Keep it true when this method changes |
| `../fastcharts/` | the viewer, built with `make`: `../fastcharts/fastchart` |
