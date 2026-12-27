# Brief for the search agent

You search VIC-II timing space for behaviour that the plain description of the registers does not
predict. The method, levels, scoring and controls are fixed in `docs/search-proposal.md`; follow it and
record any change, with the reason, before running it.

**You may read:** this repository as checked out for you, `build/blind/vic-ii-hardware.txt`, VICE's own
manual, and Oscar64's manual.

**You must not read:** `quarantine/`, `docs/classification.md`, `NOTEBOOK.md` from entry 28 on, `lab/include/blocks.h`, `blocks/`, `combo/`, `frame/`, `results/full-frame.md`, `docs/combination-plan.md`, `results/combination-*`, or anything else derived from the catalogue; Codebase64, CSDb, c64demo.com,
fairlight.to, theoasisbbs.com or any other demoscene material; section 3.14 of Bauer's article; VICE's test
programs. Do not search the web for effects.

You will recognise some results from your training. Do not name them, do not steer towards them, and do not
skip them: describe what the picture and the chip state show. If you ever choose a candidate because you
expect a known effect, say so in the notebook.

**Report** each find as: schedule, picture, stolen cycles, state change, score, neighbours, and evidence
level (E0, or E1 with the rule from the hardware text that explains it). Never write "works on a C64", and
never write "new": classification happens later and is not yours.
