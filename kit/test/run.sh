#!/bin/sh
# Self-test of the kit: builds test/selftest.html and checks what must stay true.   Run from the repository root:  sh kit/test/run.sh
# Covers: Chrome layout, extract.js, routing (node + libavoid), compile, lint, node/edge text dump, source check.
# It does not render previews (run `python3 kit/fc.py shots kit/test/selftest.fchart` and look, after touching those).
cd "$(dirname "$0")/../.." || exit 1
fail=0
out=$(python3 kit/fc.py build kit/test/selftest.html --no-shots 2>&1)
want() { echo "$out" | grep -qF "$1" && echo "ok    $1" || { echo "FAIL  expected: $1"; fail=1; }; }
want "5 edges, 5 routed around boxes, 0 crossings"
want "38 boxes (25 text), 5 arrows"
want "(0 errors, 0 warnings)"
grep -q 'img="dot.png"' kit/test/selftest.fchart && echo "ok    picture written with a relative path" || { echo "FAIL  no img= in the chart"; fail=1; }
grep -q 'dash=2' kit/test/selftest.fchart && echo "ok    dotted edge written" || { echo "FAIL  no dash=2 in the chart"; fail=1; }
t=$(python3 kit/fc.py text kit/test/selftest.html kit/test/selftest-nodes.txt 2>&1)
echo "$t" | grep -qF "6 nodes, 5 edges" && echo "ok    6 nodes, 5 edges" || { echo "FAIL  text dump: $t"; fail=1; }
c=$(python3 kit/check.py kit/test/selftest.fchart kit/test/selftest-sources kit/test/selftest-check.md 2>&1)
echo "$c" | grep -qF "0 items flagged" && echo "ok    source check: 0 items flagged" || { echo "FAIL  source check: $c"; fail=1; }
[ $fail = 0 ] && echo "kit self-test passed" || { echo "kit self-test FAILED"; echo "$out" | tail -15; }
exit $fail
