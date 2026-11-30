# How to ask an agent for a chart

This page is for the person who asks. The agent follows [`MAKE_CHART.md`](../MAKE_CHART.md); what you write in the
request decides what it can do with that method. The advice here comes from charts that were made, reviewed and
corrected with this kit.

## The short version

Five lines are enough, because the long instructions are in a file the agent reads:

```text
Read MAKE_CHART.md and follow it.
Chart: [one topic, one question]
Reader: [who reads it]. After reading they must be able to [do what].
Sources: [files, folder, repository or links]. Use only these.
I will check first: [the thing you look for first]
```

Then: one chart at a time, look at it, say what is missing, and ask every time: "What was not checked?"

In a clone of this repository an agent that reads `AGENTS.md` or `CLAUDE.md` on start finds the method by itself. The
first line costs nothing and makes it explicit.

## What a vague request causes

| Missing from the request | What the agent does because of it |
|---|---|
| A source of truth | It writes from memory. Memory is shallow, sometimes wrong, and does not know your edition or your version of the code. |
| A reader and what they must do | It cannot decide what to leave out, so it either leaves out what you needed or keeps everything at the same weight. |
| What you check first | It cannot know which line matters most. The key fact ends up inside another card's text. |
| A check step | Nobody compares the chart with the sources. On a chart that passed every automatic check, a second agent still found 3 false statements and 24 imprecise or missing ones. |
| One chart instead of a count ("at least 5", "all 12") | The effort is spread over many charts and each one becomes thin. A count pushes for breadth; a good chart needs depth. |

## The five lines, one by one

**1. Chart: one topic, one question.** One chart answers one question. "The whole of X" becomes a series, made one
chart at a time.

- weak: "Make charts about the project."
- better: "The whole system: every part, what starts what, what talks to what, and the state of each part."

**2. Reader: who, and what they must be able to do afterwards.** This one sentence decides what goes on the chart and
what stays out. It works much better than words such as "useful", "best" or "high quality", which an agent cannot act
on.

- weak: "Make it very useful and understandable."
- better: "Reader: a new developer on the team. After reading they must be able to find where a change to the document
  turns into pixels, and what breaks if they touch it."

**3. Sources: where the truth is.** The most important line. Give a folder, a repository, files or links, and say "use
only these". If you have no sources, say: "Find the official sources first and show me the list before you draw."

- weak: "as per the current syllabus"
- better: "Sources: the textbook text and the past papers in `~/course/sources`. Use only these. Every fact with its
  page."

**4. I will check first.** Say what you will look for when you open the chart. The agent builds the chart around it.
If you say nothing, it assumes that every topic of the source must be there.

- "I will check first: that no part of the system is missing, and that the states are the real ones."

**5. Delivery, and the two questions at the end.** You get the `.fchart` and an `.svg` without asking. At the end ask
these two things. They cost one line each and they are where the truth comes out:

- "What was not checked?"
- "What did you leave out on purpose?"

### Optional lines that help

| Line | When to use it |
|---|---|
| "Must have: ..." | You know exact things that must be on it (all dates, all battles, every boxed source text). |
| "I want to follow these paths: ..." | You know how you will read it. The agent then writes "walks" and the lint checks that each of their arrows exists. |
| "Position should mean: ..." | You have an idea for the layout (time left to right, layers top to bottom). If you have none, leave it out and the agent derives it from the topic. That is usually better than a vague wish. |
| "You may ask that project's agents." | The chart is about a project that has its own agents or a docs maintainer. Their check was the best one so far. |
| "Read only. Change nothing there." | The agent reads another project of yours. |
| "I am away for two hours. Do not stop, decide yourself, write down what you decided." | You leave. Without this it may stop and wait for you. |
| "Before you start, ask me up to 5 questions." | You are not sure yourself what you want. |

## Requests to copy

Every request starts with the same first line. The parts in square brackets are yours to fill in.

### How some code works

This is the request type behind `fastcharts/change-to-pixels` in the examples repository. With
[fastcharts](https://github.com/RishabhSinghWeb/fastcharts) cloned next to this repository it works as written:

```text
Read MAKE_CHART.md and follow it.
Chart: what happens in ../fastcharts between a change to the document and the pixels on screen, and why it stays fast with 1M boxes.
Reader: a developer new to the code. After reading they must know where to look when a change does not show up on screen.
Sources: the code at the current commit. Every card names file, lines and function. Read only. Change nothing there.
I will check first: the fast paths and the things that break if somebody changes them.
```

General form:

```text
Read MAKE_CHART.md and follow it.
Chart: what happens in [repository] between [an event] and [a result], and why it is [fast / slow / fragile].
Reader: [who]. After reading they must know where to look when [a problem] happens.
Sources: the code at the current commit. Every card names file, lines and function.
I will check first: the fast paths and the things that break if somebody changes them.
```

### A chapter of a book, for an exam

```text
Read MAKE_CHART.md and follow it.
Chart: [course, book, chapter name, edition or session]
Reader: [the student]. After reading they must be able to answer every exam question of this chapter.
Sources: [folder with the book text, one file per page, and the past papers]. Use only these.
Must have: every topic of the chapter, all dates, the book's own boxes and pictures, and the real past questions with years.
I will check first: that no topic is missing.
Make this one chart only. Tell me what was not checked.
```

### The next charts of a series

```text
Read MAKE_CHART.md and follow it.
maps/[area]/[first chart] is the standard: I checked it and it covered all topics.
Now make [chapters 2, 3 and 4] the same way: one sub-session per chapter.
Each chapter gets its own layout, made for that chapter. Do not copy the first chart's layout.
Keep the same colour meanings and the same kind of exam section.
Show me the overview picture of each chart before the final check.
```

### A whole project or system, from its docs

```text
Read MAKE_CHART.md and follow it.
Chart: the whole [project] system in [folder]: every part, what starts what, what talks to what, and the state of each part.
Reader: me. After reading I must be able to explain the system to a new team member and see what is broken or missing.
Sources: the docs and code in that folder at the current commit. Read only. Change nothing there.
You may ask that project's agents to check the chart.
I will check first: that no part is missing and that the states are the real ones.
```

### A comparison or a decision

```text
Read MAKE_CHART.md and follow it.
Chart: [A] or [B] or [C] for [my situation, with numbers].
Reader: me. I decide this [this week].
Ask the same questions of each option and put the answers side by side.
Mark what is measured, what is from the official docs, and what is opinion.
Sources: find the official docs and real benchmarks, save them, and show me the list before you draw.
```

### An analysis (logs, data, an open question)

```text
Read MAKE_CHART.md and follow it.
Chart: why [something] happens in [where].
First do the analysis: [which logs, data or commands]. Save the results and the commands.
Then chart only what the results show. Mark every doubt as a doubt.
Reader: me. After reading I must be able to decide [what].
```

### Correct a chart that exists

```text
Chart maps/[area]/[name]. Read MAKE_CHART.md first.
1. Missing: [thing]. Add it, and everything else of the same kind.
2. Wrong: card [code] says [x]. The source says [y].
3. Hard to follow: [the arrows between A and B / section name].
Rebuild, run both checks again, give me the new .svg and list what changed.
```

### Start a new chat on old work

```text
Read AGENTS.md and the files of maps/[area]/[name]. Tell me in 5 lines what exists and what is open. Do not change anything yet.
```

## Do and do not

Do:

- Start with "Read MAKE_CHART.md and follow it."
- Ask for one chart. Look at it. Then ask for the next.
- Name the reader and what they must be able to do.
- Give the sources and say "use only these".
- Say what you will check first.
- Say what you do not care about, for example corners, borders, fills or padding. That saves work on styling that
  nobody judges.
- Give feedback as: what is missing, what is wrong, what is hard to follow.
- Ask "What was not checked?" every time.
- Let it use sub-agents if your tool has them, and say that a second agent must check the chart.

Do not:

- Ask for a number of charts ("at least 5"). You get thin charts.
- Write only "best", "high quality", "beautiful", "useful". The agent cannot act on these words. Say who reads it and
  what you check.
- Put many topics into one chart.
- Let it work without sources, or with "use your knowledge".
- Read "0 errors" as "the content is correct". That line is only about layout: no overlapping boxes, no text cut off.
- Move boxes by hand in fastcharts and then ask for a rebuild. The rebuild overwrites your changes. Tell the agent what
  to move, or save your copy under another name.
- Say "improve it" or "make it better". Name the thing.
- Accept "done" without the list of what was checked and by whom.

## How to correct a chart

Short feedback works best. Three kinds of message do more than any long instruction:

| Say | What the agent makes of it |
|---|---|
| that the most important line is missing | Often the line is there, hidden inside a card. The method's rule: the line to remember gets its own card with a thick border, with the number in the title. |
| that a whole kind of thing is missing, with one example | One example plus the word "all". The agent adds every item of that kind (every war, date and person of a chapter), not only the example. |
| that the layout looks like a template | The agent derives a layout from this chart's content and says in one line what each direction means. |

The pattern: name the thing, give one example, and say "all of this kind". You do not need to explain how to fix it.

Also useful:

- Praise is information too. Saying what was good about a chart, and why, tells the agent what you check first.
- Say which chart you did not check, so the agent does not treat it as approved.
- Use the card codes. Every card has a short code (P7, C4). "C4 is wrong" is faster than describing where it is.

## Tips

| Tip | How, and why it works |
|---|---|
| Ask for the list before the drawing | "Before you draw, show me the list of statements and connections." It is plain text, quick to read, and wrong content is cheap to fix at this point. After the build the same list is in `<chart>-nodes.txt`. |
| The second agent | "Have an agent that did not write the chart check it against the sources." This found more than every automatic check together, on every reference chart. For a project with its own agents say "ask that project's agents": on `rtool-system` the docs agent of that project found no false statement but 10 stale or imprecise ones, 3 missing arrows and 8 missing items. |
| Test the instructions | Give a fresh session only the file and a topic: "Read only MAKE_CHART.md, make a chart on X, then tell me what in the guide was unclear." One such test made a chart of 99 cards whose independent check found no false statement. |
| One example, then "all of this kind" | The agent covers the whole class, not only your example. |
| Ask why this layout | "Tell me in one line what left-to-right and top-to-bottom mean, and why." If the answer would fit any topic, it is a template. Send it back. |
| When a chart is weak | Ask: "Which step of MAKE_CHART.md did you skip?" There are seven steps. A weak chart nearly always skipped the sources, the coverage list or the second agent. |
| Spend usage on checks | Ask for fewer charts, not for fewer checks. A cheaper model can collect and convert the sources. The author and the checker should be the strongest model you have. |
| New chat any time | Nothing important lives in a chat. The method, the tools, the charts and their reports are files. |
| Teach it once | When you correct something that will come up again, say: "Add this rule to MAKE_CHART.md." The next session knows it too. |
| Say where you will read it | "On a laptop", "on a 4K screen", "I will send the SVG to someone". The big titles are sized so they are readable when the whole chart is on screen. |
| Keep the old one | For an experiment say "build it under a new name, keep the old chart". |

## What the agent does after your request

It follows seven steps. You can ask to see the result of any step.

| # | Step | What you can ask to see |
|---|---|---|
| 1 | Question and reader | The one sentence. It is printed under the chart's title. |
| 2 | Sources first | The folder `<chart>-sources/`. Nothing goes on the chart that is not in there. |
| 3 | Statements and connections as a list | The list. Every connection is a sentence with a verb. |
| 4 | Layout for this topic | One line: what the two directions mean, and why. |
| 5 | Write, build, look | The chart. "0 errors" here means the layout is clean. |
| 6 | Source check | `<chart>-check.md`: its first lines say how many items are flagged. It also lists what the sources name that the chart does not. |
| 7 | Check by a second agent | `<chart>-review.md`: what the second agent found. |

The files of one chart sit together in `maps/<area>/`:

| File | What it is |
|---|---|
| `name.fchart` | The chart. Open it in fastcharts. |
| `name.svg` | The same as a picture. Opens in a browser, sharp at any zoom. |
| `name.html` | What the agent wrote. The chart is built from it. Corrections are made here. |
| `name-sources/` | The material the facts come from. |
| `name-check.md`, `name-review.md` | The two check reports. |
| `name-nodes.txt` | Every card and every arrow as plain text. |

Open a chart, or make the SVG again, from the root of this repository (here an example chart, with
fastcharts-examples cloned into `maps/`):

```bash
../fastcharts/fastchart maps/fastcharts/change-to-pixels.fchart &
```

```bash
../fastcharts/fastchart maps/fastcharts/change-to-pixels.fchart -export maps/fastcharts/change-to-pixels.svg
```

## Check a chart in five minutes

1. Open it and press `F` (fit). Can you read the big titles? Do you see what left-to-right and top-to-bottom mean?
2. Read the "How to read" box at the top: colours, arrows, codes.
3. Think of three things you know best about the topic. Find them with `Ctrl+F`. If one is missing or hidden inside
   another card, tell the agent, with "and all of this kind".
4. Follow one path along the arrows. Each arrow should read as a true sentence: card, label, card.
5. Open `name-check.md` and read its first lines. Open `name-review.md` if there is one.
6. Ask the agent: "What was not checked? What did you leave out on purpose?"

Only you can do the last check. The tools confirm that the words on the chart occur in the sources. A second agent can
judge whether the statements are right. Whether the chart is useful for its reader, only you can say.

## What a good chart looks like

In each reference chart, where a box sits has a meaning, and the meaning is different every time because the topics
are different. All five are in [fastcharts-examples](https://github.com/RishabhSinghWeb/fastcharts-examples), each as
the page the agent wrote, the `.fchart` and an `.svg`.

| Chart | Position means |
|---|---|
| `history/harappa` | the journey of the things: land, workshop, city, seals and weights, lands across the sea; then four debates; then the digging on a time line |
| `history/vijayanagara-graph` | an argument: source, fact, what historians conclude, the political story; rows are the parts of the city |
| `history/travellers` | three travellers side by side, the same six questions asked of each |
| `rtool/rtool-system` | columns are the start order, rows are what a part is for, the core is a framed column in the middle |
| `fastcharts/change-to-pixels` | columns are the 8 stages of one frame, rows are the three kinds of dirty state |

![Overview of fastcharts/change-to-pixels](img/change-to-pixels-overview.png)

## What does not work yet

- The agent places the boxes itself, by designing a grid. There is no automatic placement. Up to about 100 connected
  cards this works well. Much bigger graphs take long: split them into several charts.
- Where an arrow's label sits is automatic. If a label is in a bad place, the agent can only shorten it or move the
  cards.
- The checks have limits. The source check confirms that quotations, numbers and names occur in the sources. It cannot
  tell whether a sentence in the agent's own words is right. That is the second agent's job, and yours.
- An SVG with pictures is big (about 6 MB for a chapter with 28 pictures), because the pictures are inside the file.

## Words used here

| Word | Meaning |
|---|---|
| card, node | One box with one statement. It has a short code such as P7. |
| arrow, edge, connection | A line from one card to another, with a verb on it. Card, verb, card make a sentence. |
| walk | A path through the chart that you are told to follow, written as codes: A1 → A2 → B4. |
| sources | The book pages, code, docs or data the facts are taken from, saved next to the chart. |
| lint | The automatic layout check: overlaps, cut text, crossing arrows. Says nothing about truth. |
| source check | The automatic comparison of the chart's words with the sources (`kit/check.py`). |
| independent check, review | A second agent that did not write the chart checks it against the sources. |
| the kit | The tools in `kit/` that turn the agent's page into a fastcharts file. |
| sub-agent, sub-session | A helper agent that the main agent starts for one job. |
