#!/usr/bin/env bash
# Guard's work (.github/workflows/guard.yml): is the real site well after this release? If it isn't, the code goes back to the tag `good`. Picks, results and everything
# people made stay as they are. SITE can point it somewhere else for a drill.
set -e; SITE=${SITE:-https://nodpicks.pages.dev}
CODE="public/js public/app.css public/index.html public/sw.js public/_headers functions people desk/public desk/functions build.mjs"
mark() { rm -rf /tmp/out; node build.mjs public /tmp/out > /dev/null; grep -o -- '--mark: *[a-z0-9-]*' /tmp/out/app.css | sed 's/.*: *//'; }
tell() { git pull -q --rebase origin main; python3 -m brain.clock --did guard "$1" "$2"; git add public/robot.json; git commit -qm "Guard: $2"; for i in 1 2 3 4; do git push -q origin HEAD:main && break; git pull -q --rebase origin main; done; }
if WHY=$(python3 tests/live.py $SITE "$(mark)" 2>&1); then
  git rev-parse -q --verify refs/tags/good > /dev/null && git diff --quiet good HEAD -- $CODE && exit 0
  git tag -f good > /dev/null; git push -qf origin refs/tags/good; tell fine "A new version is up and every screen opens"; exit 0
fi
WHY=$(echo "$WHY" | tail -1 | cut -c1-160); echo "$WHY"
git fetch -q --tags; git rev-parse -q --verify refs/tags/good || { tell wrong "The site is unwell and there is no earlier version to go back to: $WHY"; exit 1; }
if git diff --quiet good HEAD -- $CODE; then tell wrong "The site is unwell, and it isn't the code: $WHY"; exit 1; fi
git rm -rq --cached $CODE; rm -rf $CODE; git checkout good -- $CODE; npm ci --silent --no-audit --no-fund; OLD=$(mark)
git add -A $CODE; git commit -qm "Guard: back to the last version that worked"; git pull -q --rebase origin main; git push -q origin HEAD:main
tell wrong "The new version broke Nod, so the last one that worked is back. It said: $(echo "$WHY" | cut -d";" -f1 | cut -c1-90)"
python3 tests/live.py $SITE "$OLD" && tell fine "The old version is up again and every screen opens"
