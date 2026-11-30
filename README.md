# fastcharts-AI

A method and a toolkit with which a coding agent (Claude Code, Codex CLI, or any agent that can run shell commands)
makes large, sourced diagrams for [fastcharts](https://github.com/RishabhSinghWeb/fastcharts), an infinite-canvas
diagram viewer.

Language models lay out a page in HTML and CSS far better than they place boxes by typing coordinates. So the agent
writes each chart as one HTML/CSS page, and the kit compiles what the browser made of it: headless Chrome lays the
page out, libavoid routes every connection around the boxes, and the result is a native `.fchart` file that keeps
the browser's line breaks. A lint then judges the layout, `check.py` checks every quotation, number, reference and
name on the chart against the chart's sources, and an agent that did not write the chart reviews it.

![Part of a chart at 100%: cards that cite file, lines and function, joined by routed and labelled connections](docs/img/change-to-pixels-100.png)

*Part of `fastcharts/change-to-pixels` at 100%. A label is the verb of a sentence that starts at the card the arrow
leaves: card 5, "true: rebuild", card 6a.*

The whole chart has 329 boxes and 41 connections and was made from the fastcharts source code. Open it as an
[SVG](https://github.com/RishabhSinghWeb/fastcharts-examples/blob/main/fastcharts/change-to-pixels.svg), or see the
other charts in [fastcharts-examples](https://github.com/RishabhSinghWeb/fastcharts-examples).

![Overview of the same chart](docs/img/change-to-pixels-overview.png)

## How a chart is made

The agent follows [`MAKE_CHART.md`](MAKE_CHART.md). In short:

1. Settle the question and the reader in one sentence.
2. Put the sources in `maps/<area>/<chart>-sources/` as text: one file per page of a document, code frozen at one
   commit (`fc.py snapshot`), measurements with the command that produced them.
3. Write the statements and the connections as a list, each connection a sentence with a verb, before any layout.
4. Decide what position means for this content (time, start order, stages of an argument, layers) and design the
   grid for it.
5. Write the page and build it: `python3 kit/fc.py build maps/<area>/<chart>.html`.
6. Run the source check: `python3 kit/check.py`.
7. Have an independent agent check every card and every arrow against the sources, and apply its findings.

## Setup

Requirements: Linux, Python 3.12 or newer (standard library only), Google Chrome or Chromium on `PATH` (or
`$CHROME`), Node.js with npm for the router ([libavoid-js](https://www.npmjs.com/package/libavoid-js), the only
dependency), and a build of [fastcharts](https://github.com/RishabhSinghWeb/fastcharts) next to this repository.
Tested with Python 3.12 and 3.13, Node 23 and Chrome 157.

```bash
git clone https://github.com/RishabhSinghWeb/fastcharts
git clone https://github.com/RishabhSinghWeb/fastcharts-AI
(cd fastcharts && make -j)
cd fastcharts-AI
(cd kit && npm install)
sh kit/test/run.sh
```

The kit looks for the binary at `../fastcharts/fastchart`; `$FASTCHART` overrides that. The self-test builds
[`kit/test/selftest.html`](kit/test/selftest.html), a six-card chart, and checks the counts, the routed edges, the
picture, the dotted edge, the text dump and the source check:

```
ok    5 edges, 5 routed around boxes, 0 crossings
ok    38 boxes (25 text), 5 arrows
ok    (0 errors, 0 warnings)
ok    picture written with a relative path
ok    dotted edge written
ok    6 nodes, 5 edges
ok    source check: 0 items flagged
kit self-test passed
```

To have the example charts as pages to read and rebuild, clone them into `maps/`:

```bash
git clone https://github.com/RishabhSinghWeb/fastcharts-examples maps
```

## Asking for a chart

Start the agent in the root of this repository. `AGENTS.md` (and `CLAUDE.md`, which includes it) tells it to read
`MAKE_CHART.md` and `kit/README.md` before it starts. A request names the question, the reader, the sources and what
you will check first:

```text
Read MAKE_CHART.md and follow it.
Chart: what happens in ../fastcharts between a change to the document and the pixels on screen, and why it stays fast with 1M boxes.
Reader: a developer new to the code. After reading they must know where to look when a change does not show up on screen.
Sources: the code at the current commit. Every card names file, lines and function. Read only. Change nothing there.
I will check first: the fast paths and the things that break if somebody changes them.
```

[`docs/asking-for-a-chart.md`](docs/asking-for-a-chart.md) has request forms for a book chapter, a system from its
docs, a comparison, an analysis and a correction, what a vague request causes, and how to check a chart in five
minutes.

## What comes back

All files of one chart sit next to each other in `maps/<area>/`:

| File | What it is |
|---|---|
| `<chart>.html` | the page the agent wrote, the only file that is edited |
| `<chart>.fchart` | the built chart; open it with `../fastcharts/fastchart maps/<area>/<chart>.fchart` |
| `<chart>.svg` | the same chart as a picture, exported by fastcharts |
| `<chart>-sources/` | the material every fact on the chart comes from |
| `<chart>-check.md` | the source check report |
| `<chart>-nodes.txt` | every card with its code and every arrow as a sentence "A --[label]--> B", for the reviewer |
| `<chart>-review.md` | the independent reviewer's findings, one line each: ERROR, FIX or NOTE with card code and source line |
| `.preview/<chart>/` | `overview.png`, 50% and 100% tiles of 2000 x 1200 px, and `INDEX.txt` with the world rectangle of each |

## The two automatic checks

The lint runs with every build. On `change-to-pixels` it reports:

```
info: connections: 41 edges, 41 routed around boxes, 10 crossings, 2.0 bends per edge, longest detour x1.1 (obj -> text)
info: page 8370 x 5281 world units, 329 boxes (268 text), 41 arrows, text sizes: 17 20 24 30 66 150
info: whole chart on laptop 1920x1080: zoom 18%, text must be >= 50px to be readable there: 14 of 268 blocks are (fastchart: from a change to ; Rows; 1; 2; 3; 4)
info: whole chart on TV 4K at 175%: zoom 21%, text must be >= 43px to be readable there: 14 of 268 blocks are (fastchart: from a change to ; Rows; 1; 2; 3; 4)
warning: 10 edge crossings for 41 edges, most on t_pan -> need (3), t_move -> need (2), d_chunk -> refit (2), need -> draw (2): reorder or regroup the nodes so connected ones sit next to each other; an edge that is meant to cut across the flow (a skip, a feedback loop) can be marked cross="ok"
```

Errors are overlapping texts or boxes, text that spills out of its box, labels that sit on text, and edges that
could not be routed. Warnings cover crossings, detours, unlabelled edges, walks that claim an arrow the chart does not
have, codes that name no card, dead space, low contrast and landmarks too small to read when the whole chart is on
screen.

The source check reads the built chart and the sources folder. It works by matching text: every quoted run of three
or more words, every number, every reference such as "Fig. 5.2", every capitalised name and every code citation
(`file:lines name`) on the chart must occur in the sources, and the report lists, the other way round, what the
sources name that the chart never mentions. For `change-to-pixels` the sources are the fastcharts code itself, so
with the examples cloned into `maps/` the check can be repeated:

```bash
python3 kit/fc.py snapshot maps/fastcharts/change-to-pixels.html ../fastcharts \
    "$(git -C ../fastcharts rev-list --max-parents=0 HEAD)" \
    src/doc.h src/doc.cpp src/render.h src/render.cpp src/main.cpp src/settings.cpp src/canvas.cpp src/ui.cpp src/app.h README.md
python3 kit/check.py maps/fastcharts/change-to-pixels.fchart maps/fastcharts/change-to-pixels-sources \
    maps/fastcharts/change-to-pixels-check.md
```

```
# Source check: change-to-pixels.fchart

268 text boxes checked against 11 source pages in `maps/fastcharts/change-to-pixels-sources`. **8 items flagged.**

## 2. Numbers (72 different numbers on the chart)

**Not in the sources:**
- **254,096** in: "...ch. At more than boxes.size() / 4 + 4096 entries (254,096 at 1M boxes) the list is dropped and allBoxesDirty i..."
- **3,907** in: "...1M boxes + 1M arrows are 3,907 + 3,907 chunks. Over 256 chunks in reach: up to 8 thre..."

## 6. Code citations (98 file:line ranges)

**Wrong:**
none
```

The first command copies the cited files as they are at the first commit of fastcharts; the second writes the
report, of which this is an excerpt. The eight flagged items are numbers the chart computes from the code, such as
3,907 chunks for 1,000,000 boxes in chunks of 256, and the chart marks them as derived. A derived number is always
flagged, so `check.py` exits with code 1 here. Each of the 98 code citations (`render.cpp:1400-1409 needBuild`) was
matched against the file, the line range and the name in it.

Neither check can tell whether a sentence in the agent's own words is right. That is what the independent review in
step 7 is for.

## Commands

All commands run from the root of this repository.

| Command | What it does |
|---|---|
| `python3 kit/fc.py build maps/x/chart.html` | compile to `chart.fchart`, lint, write previews to `maps/x/.preview/chart/` |
| `python3 kit/fc.py build maps/x/chart.html --no-shots` | the same without previews, for fixing lint |
| `python3 kit/fc.py lint maps/x/chart.html` | the lint report only, writes nothing |
| `python3 kit/fc.py shots maps/x/chart.fchart` | previews only |
| `python3 kit/fc.py crop maps/x/chart.fchart X Y W H [SCALE] [out.png]` | one world rectangle as a PNG |
| `python3 kit/fc.py snapshot maps/x/chart.html REPO COMMIT file ...` | copy files as they are at one commit into `maps/x/chart-sources/` |
| `python3 kit/fc.py text maps/x/chart.html maps/x/chart-nodes.txt` | every node and edge as text, for the reviewer |
| `python3 kit/check.py maps/x/chart.fchart maps/x/chart-sources maps/x/chart-check.md` | the source check; exit code 1 if anything is flagged |
| `../fastcharts/fastchart maps/x/chart.fchart -export maps/x/chart.svg` | SVG (or PNG by extension), without a window |
| `sh kit/test/run.sh` | self-test of the kit |

How to write the page (boxes, nodes and containers, `<fc-arrow>`, walks, pictures, channel widths) is in
[`kit/README.md`](kit/README.md).

## Limits

- Nodes are placed by the agent on a CSS grid; there is no automatic graph layout. This works well up to about 100
  connected nodes and gets slow to design beyond that.
- A routed label's position is chosen by the kit and cannot be set by hand. The fixes are a shorter label, forced
  sides on the arrow, or aligned nodes.
- Every box the kit writes carries style keys, so a kit chart is drawn by the styled path of fastcharts rather than
  the sprite path that its 1M-object benchmark measures. For charts of a few thousand boxes this makes no difference.
- `check.py` does not read `.json` sources, and it flags every derived number as unsourced.
- An SVG embeds its pictures: a chart with 28 pictures gives an SVG of about 6 MB.
- The kit was tested on Linux only.

## Related repositories

- [fastcharts](https://github.com/RishabhSinghWeb/fastcharts): the editor and viewer (C++20, SDL2, OpenGL), the
  `.fchart` format and the windowless export the kit uses.
- [fastcharts-examples](https://github.com/RishabhSinghWeb/fastcharts-examples): finished charts, including the five
  reference charts that `MAKE_CHART.md` discusses, each with its HTML page, `.fchart` and SVG.

## License

MIT. See [LICENSE](LICENSE).
