# kit: the tools (authoring reference)

A chart is written as one HTML/CSS page. `fc.py` lets headless Chrome lay it out, routes the connections around the
boxes (libavoid), writes a `.fchart` for fastcharts, lints it and renders previews. `check.py` checks the chart's text
against its sources.

**What to make and in which order is in [`../MAKE_CHART.md`](../MAKE_CHART.md): read that first.** This file is how
to write the page and use the tools. All commands run from the repository root.

Why HTML: models design far better in HTML/CSS than with typed coordinates, the browser breaks the lines, and a real
router gives clean connections.

## Commands

```bash
python3 kit/fc.py build maps/x/chart.html              # compile -> chart.fchart, lint, previews in maps/x/.preview/chart/
python3 kit/fc.py build maps/x/chart.html --no-shots   # without previews: use while fixing lint (about 2 s)
python3 kit/fc.py lint  maps/x/chart.html              # report only, writes nothing
python3 kit/fc.py shots maps/x/chart.fchart            # previews only
python3 kit/fc.py crop  maps/x/chart.fchart X Y W H [SCALE] [out.png]   # one region (world units) as PNG
python3 kit/fc.py snapshot maps/x/chart.html REPO COMMIT file ...       # files at one commit -> maps/x/chart-sources/
python3 kit/fc.py text  maps/x/chart.html maps/x/chart-nodes.txt        # every node and edge as text, for the checker
python3 kit/check.py maps/x/chart.fchart maps/x/chart-sources [more_dirs] maps/x/chart-check.md   # source check
../fastcharts/fastchart maps/x/chart.fchart -export maps/x/chart.svg   # SVG (or .png)
../fastcharts/fastchart maps/x/chart.fchart &                          # open it
sh kit/test/run.sh                                     # self-test of the kit (after changing kit code)
```

Needs: Python 3.12 or newer (standard library only), `google-chrome` or `chromium` (or `$CHROME`), `node` with
`npm install` run once in `kit/` (routing; without it edges are plain curves), and the fastchart binary:
`../fastcharts/fastchart`, a clone of [fastcharts](https://github.com/RishabhSinghWeb/fastcharts) built next to this
repository, or `$FASTCHART`.

On a laptop with hybrid graphics fastcharts starts on the NVIDIA GPU when its driver is loaded. If a shell cannot
reach that GPU, the binary says so on stderr and starts again on the default one; nothing needs to be configured.
`$FASTCHART` may point at a wrapper script when a build needs fixed flags.

Previews: `overview.png` (whole chart), `half-rRcC.png` (50%), `full-rRcC.png` (100%, each 2000 x 1200 px so a vision
model sees it unscaled); `INDEX.txt` lists the world rectangle of each. Opening the HTML in a browser also works for
a quick look: there the connections are plain curves, the build routes them.

Files of one chart, all in `maps/<area>/`: `<chart>.html` (the source, the only file you edit), `<chart>.fchart`
(built, never edited by hand), `<chart>-sources/`, `<chart>-check.md` (from `check.py`), `<chart>-nodes.txt` (from
`fc.py text`), `<chart>-review.md` (the independent checker's report), `.preview/<chart>/`, and exports (`.svg`, `.png`).

## Writing the page

`<link rel="stylesheet" href="../../kit/fc.css">` first, your own `<style>` after it, and
`<script src="../../kit/fc.js"></script>` at the end of `<body>`. Give the chart root an explicit width in px: 1 CSS
px = 1 fastcharts world unit. Lay out with CSS grid and flex; never type coordinates except through a formula (a time
strip: `left: calc((var(--y) - 1190) * var(--k))`). [`test/selftest.html`](test/selftest.html) is a complete small
page that uses most of what follows (it sits inside `kit/`, so it links `../fc.css` and `../fc.js`).

- Every element with a background or border becomes a box; every block of text becomes a text box with the browser's
  line breaks. Elements that hold other boxes (rows, panels) become locked background boxes.
- Kept: background-color, border, border-radius, color, font-size, bold, italic, monospace (`code`, `.mono`),
  text-align, line-height, opacity, `<img>` (PNG or JPG; written as a path relative to the chart, so a chart and its
  pictures move together). Lost (the build warns): gradients, shadows, `::before/::after` text, rotation,
  letter-spacing, underline, clipping, inline `<svg>`, dashed borders (drawn solid). Bullets must be real elements.
- Font: DejaVu Sans, the default of fastcharts. `<body class="inter">` switches the chart to Inter on both sides
  (`fc.css` loads it from `../fastcharts/assets/fonts/`).
- **Node or container.** A box that says most of its text itself is a node: edges go around it. A box whose text is
  mostly inside the boxes it holds (a lane, a panel, a section) is a container: edges may cross it. Put
  `data-fc-node` or `data-fc-container` on an element to decide it yourself.
- Give every node an `id` equal to the code printed on it (`id="P7"` for the card that shows P7). Arrows, walks and
  the lint then speak about the same thing; the lint warns when a text names a code that no node has.
  `data-fc-code="P7"` on an element says its code when the id must be something else.
- A note attached to a card (a second box right under or beside it, closer than 20 px) closes that side of the card:
  edges leave from the other sides. Leave 40 px or more between two cards if edges should pass between them.
- **Partners on one line.** When rows compare the same question across columns, put all columns and channels of a
  row in ONE CSS grid and place every node on an explicit grid row. Then a node and the node it is compared with sit
  at the same height, the edge between them is straight and its label has a run to sit beside. Separate flex
  stacks per column put partners at different heights: edges bend and labels lose their place.
- Free text is an obstacle too. A title that spans the full width of a row blocks every edge from that row to the
  next: put row titles in a header column at the left, or keep them short.
- Nodes stacked one above the other and joined by a labelled edge need about 70 px between them. Nodes in a grid cell
  that must be joined to each other need a gap in that cell (90 px worked) or the edge cannot be routed.
- Inline chips (a `<span>` or `<i>` with a background inside a sentence) are drawn under the text of their block.
- The contrast check takes the background from the DOM parent: an element drawn on top of a box must be inside
  that box in the HTML, not a positioned sibling.
- Text sizes: one scale, for example 17, 20, 24, 30, 40, 66, 110, 150. Body text 20 at line-height 1.36.
  Landmarks (title, column and row names) must be readable when the whole chart is on screen: take the size from the
  lint's "whole chart on laptop" line, which says how many px that needs. 66 to 110 is enough for a chart about 6000
  wide; a chart 16000 tall needs 155 or more.
- `data-fc-group` on an element puts its boxes into one fastcharts group (they select and move together);
  `data-fc-lock` locks them.

### Connections

```html
<fc-arrow from="idA" to="idB" label="pays for the horses" class="e-pay" sides="b-t" dash="1" heads="end"></fc-arrow>
```

- `from` / `to`: element ids. The edge is routed around every node and every free text (orthogonal, rounded
  corners); edges that share a side are spread along it; parallel runs are kept apart. One connection becomes a chain
  of arrow pieces in one fastcharts group, drawn as one line.
- `label`: the verb. Placed beside a run of the edge, near its start. Style all labels with `.fc-label` (and the
  arrow's classes, which are copied to it). Keep labels under about 4 words, and set `.fc-label{max-width:150px}` so
  a long one wraps: a label must fit beside its edge, so the channel has to be wider than the label plus 32 px.
  Because the classes are copied, name edge classes differently from node classes (`e-cause`, not `cause`), or the
  label takes the node's look. A label is a statement with a verb ("likens the coconut to a head"), not a noun.
- `class`: your edge types. Colour and width come from CSS: `fc-arrow.e-pay{color:#1c1917;--fc-width:5}`. Explain the
  types once in an element marked `data-fc-legend`; then unlabeled edges are accepted.
- `sides="r-l"` (source side - target side: r l t b) forces the sides; without it the router picks.
  `from-at` / `to-at` (0..1) move the end along a forced side. `heads`: end, start, both, none. `dash`: 1 dashed, 2 dotted.
- `route="curve"` keeps a plain bezier attached to both boxes instead of a routed chain.
- `cross="ok"` marks an edge that is meant to cut across the flow (a skip, a feedback loop, a guard). Its crossings
  are counted apart and do not raise the crossings warning. Use it for the few long edges that are the point.
- `<body data-fc-gap="20">` changes the clearance between edges and boxes (default 16).
- Leave channels: 250 px between columns carries about 10 parallel edges; a channel that also holds labels needs
  300 to 400 with labels limited to 150 px. CSS `column-gap` is the same everywhere: for channels of different
  widths, write them as empty columns in `grid-template-columns`. Keep 300 px of padding on a chart edge that edges
  run along.

### Walks

```html
<p data-fc-walk>Type a letter: T1 → D2 → U1 → B3 → G1</p>
```

A walk is a path the reader is told to follow. In an element marked `data-fc-walk`, every `A → B` between two node
codes must be an arrow on the chart; the lint lists the pairs that are not joined. Write `,` or "then" where the reader
only reads the next card and no arrow is claimed.

### Pictures

`<img src="relative/path.jpg" style="width:..;height:..">` becomes a box with the `img=` key of the `.fchart` format.
Use the real picture from the sources folder, with its printed caption, number and page. SVG export embeds the
pictures, so a chart with 28 pictures gives an SVG of about 6 MB.

## The lint report

`fc.py build` and `fc.py lint` print it. This is the lint of `fastcharts/change-to-pixels` from the examples
repository, a chart of 329 boxes and 41 routed edges:

```
info: connections: 41 edges, 41 routed around boxes, 10 crossings, 2.0 bends per edge, longest detour x1.1 (obj -> text)
info: page 8370 x 5281 world units, 329 boxes (268 text), 41 arrows, text sizes: 17 20 24 30 66 150
info: whole chart on laptop 1920x1080: zoom 18%, text must be >= 50px to be readable there: 14 of 268 blocks are (fastchart: from a change to ; Rows; 1; 2; 3; 4)
info: whole chart on TV 4K at 175%: zoom 21%, text must be >= 43px to be readable there: 14 of 268 blocks are (fastchart: from a change to ; Rows; 1; 2; 3; 4)
warning: 10 edge crossings for 41 edges, most on t_pan -> need (3), t_move -> need (2), d_chunk -> refit (2), need -> draw (2): reorder or regroup the nodes so connected ones sit next to each other; an edge that is meant to cut across the flow (a skip, a feedback loop) can be marked cross="ok"
```

What it reports:

- ERROR text spills out of its box / two texts overlap / two boxes overlap: layout bugs, always fix.
- ERROR the label of an edge sits on a text: that edge has no room for its label. Widen its channel, shorten the
  label, or force `sides=` so it runs where there is room.
- `edge A -> B could not be routed`: its two nodes have no free path between them (see the grid cell gap above).
  The edge is then drawn as a plain curve across whatever is in the way: always fix.
- `connections:` line: edges, crossings, bends per edge, longest detour. Warnings when crossings exceed 20% of the
  edges (it names the edges with the most; mark the intended ones `cross="ok"`), when an edge takes a long way
  round, when most edges have neither label nor legend, when no free place exists for a label, when an edge runs
  over text.
- A text names a code no node has; a walk claims an arrow that does not exist.
- Dead space: a container under 45% used (not reported for containers that hold connected nodes: their free space
  is the channels; a to-scale time strip is sparse on purpose and may keep the warning). Low contrast, text under
  11 px, more than 9 text sizes.
- A sudden drop in bends or crossings between two builds of the same page means a bad run: build again.
- "whole chart on laptop / TV": for a 1920x1080 screen and a 4K screen at 175% scaling, the zoom at which the whole
  chart fits and which texts are readable there. A chart where nothing is readable at that zoom has no landmarks:
  add big row / region titles.

The lint judges layout only. A chart with 0 errors can be full of false statements: that is what the two checks are for.

## The source check (`check.py`)

`python3 kit/check.py chart.fchart sources_dir [more_dirs] report.md` reads every text box of the built chart and
every text file under the source folders (`.txt`, `.md`, code; it skips `.json`, `.pdf` and images, so give it
documents as text, one file per page). Exit code 1 if anything is flagged. The report has six sections:

1. quotations: every quoted run of 3+ words must appear in a source, words in order;
2. numbers: every number on the chart must occur in the sources;
3. references: every "Source N", "Fig. N.M", "Timeline N" must be printed in the sources;
4. names: every capitalised word inside a sentence must occur in the sources;
5. coverage, the other way round: what the FIRST source folder names that the chart never mentions. Advice, not
   flags: read it line by line. On the History charts it caught a temple asked about in a real 2024 exam question,
   and a whole timeline of the textbook, both missing from the chart;
6. code citations (below).

It cannot judge paraphrase or reasoning. A number the chart derives (3,907 chunks from 1M boxes) is flagged: keep
the flag, say "derived" on the chart, and let the independent checker verify the sum.

Code and other sources that change: `fc.py snapshot chart.html REPO COMMIT file ...` copies the files as they are
at one commit into `chart-sources/` and writes `SNAPSHOT.txt`. Print the commit on the chart. A citation is
`file:lines name`, more ranges after commas: `render.cpp:1160-1201 ensureCap, uploadArray, 1903-1924 renderUpload`.
The check verifies that the file is in the sources, the lines exist, and each name occurs in or shortly above them.

## How it works (for maintainers)

- `fc.py layout()` injects `extract.js` into a copy of the page (`.fcbuild-<pid>-<name>` next to it, so relative
  paths hold) and runs headless Chrome (`--dump-dom`). `extract.js` walks the DOM and dumps shapes, text tokens with
  their rectangles (so line breaks are the browser's), images and the `<fc-arrow>` list made by `fc.js`.
- `route_all()` picks the obstacles (nodes, plus free text), calls `node route.mjs` (libavoid-js from `node_modules/`;
  `npm install` in `kit/` restores it), drops small jogs (`straighten`), and moves each label next to its route.
- `compile_page()` writes boxes (`fill` with alpha, `radius`, `border`, `bw`, and for text `pad=0 wrap=0 lh=`), then
  the arrow chains. `lint()` works on the same data. Previews use `fastchart -export-list` (headless).
- What it needs from fastcharts: the box keys `radius border bw pad lh wrap img fit`, fill alpha, the rich text tags
  `[b] [i] [m] [color] [size]`, arrow `dash=` and `group=`, `lock=1`, and the command line `-export`, `-export-list`,
  `-export-scale`, `-export-region`, `-export-bg`, `-theme`. Text boxes are written with the browser's line breaks,
  so the glyph advances and the line height of DejaVu Sans and Inter must match between Chrome and fastcharts.
- `caps()` runs `fastchart -help`: a build that lists `-export-scale` gets the full output. An older build gets a
  file without the style keys, and `--legacy` forces that file. `$FASTCHART` may be a wrapper script.
- `test/run.sh` builds `test/selftest.html` and compares the counts; run it after any change to the kit.

## Open items

- No automatic placement of nodes (an elkjs layered layout with lanes was considered): the author assigns nodes to
  grid cells. Fine up to about 100 nodes; slow to design beyond that.
- Where a routed label goes cannot be set by hand (`label-at` only moves the browser preview): shorten the label,
  force `sides=`, or align the nodes.
- Every kit box carries style keys, so a kit chart is drawn by the styled path of fastcharts, not the sprite path of
  the 1M-object benchmark. No matter for a chart of a few thousand boxes; a kit chart of tens of thousands would need
  an "unstyled where possible" output.
- `check.py` does not read `.json` sources and treats every derived number as unsourced.
