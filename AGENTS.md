# fastcharts-AI: instructions for agents

This repository is where agents make charts for [fastcharts](https://github.com/RishabhSinghWeb/fastcharts): the
method, the tools (`kit/`) and the charts (`maps/`). A chart is one HTML/CSS page that the kit compiles into a
`.fchart` file, lints, renders and checks against its sources.

**To make, fix or extend a chart: read [MAKE_CHART.md](MAKE_CHART.md) completely, then [kit/README.md](kit/README.md).**

## Map of the folder

| Path | What |
|---|---|
| `MAKE_CHART.md` | the method: how a chart is judged, the seven steps, sub-agents, layout, content rules, delivery |
| `kit/` | the tools: `fc.py` (HTML page -> `.fchart`, lint, previews, crop, snapshot, text), `check.py` (source check), `README.md` (how to write the page), `test/run.sh` (self-test) |
| `maps/<area>/` | the charts, one folder per subject. A chart is `<chart>.html` plus the files built from it. [fastcharts-examples](https://github.com/RishabhSinghWeb/fastcharts-examples) cloned here gives the reference charts |
| `docs/asking-for-a-chart.md` | for the user: how to ask for a chart. Keep it true when the method changes |
| `../fastcharts/fastchart` | the viewer and headless exporter, built from a clone of fastcharts next to this one (or `$FASTCHART`) |

## Rules of this folder

- Sources first, in `maps/<area>/<chart>-sources/`. Nothing on a chart from memory.
- Edit the `.html`, never the `.fchart`. Do not rebuild over a chart the user rearranged by hand: ask first.
- No fetching with TLS verification turned off.
- Never change anything in a project you are charting: read only.
- After changing kit code: `sh kit/test/run.sh`, and update `kit/README.md` in the same change.
