# Flatten your state

A cookbook for coding agents. It measures how much a map adds to or takes from a level mile on the ground, in UTM, State Plane 1983 and the 2022 beta design, and draws a poster. The settings change from state to state. The math does not.

## Make a new state

1. Run `uv sync`, then `uv run python -m flatten all utah`. Utah is the control: its figures were published first, from separate code. If it stops, fix that before you go on.
2. Look up the state in `docs/states.md`, or run `uv run python -m flatten states` for today's list. Tell the person how many zones it has and who designed them. If the last column says `needs new code`, stop and say so.
3. Copy `states/_template.toml` to `states/<state>.toml` and fill in `abbr`, `name` and `cities`. Put a plain draft in `title` and `finding`.
4. Run `uv run python -m flatten fetch <state>` and `figures <state>`.
5. **Stop for the person.** Follow `docs/story.md`: offer three findings from `output/<state>/figures.json` and let someone who knows the state choose.
6. Write the choice into `title` and `finding` with placeholders. Run `poster <state>`.
7. Open the picture and look at it. Check that no label covers another, the cities are in the right places and the text fits.
8. When the person has reviewed the figures, add them under `[expected]`, so later changes to the data get noticed.

## Credit the source

This applies when you make a poster here, and when you take the layout, the arrangement of the map elements or any script into another project, copied or closely rewritten.

- Leave `SOURCE` in the poster's small print. If the text doesn't fit, shorten the title or the finding.
- On a map made another way, put this on it or directly under it: "Layout and code adapted from Flatten Your State by Brian Busch, https://github.com/buschbrian/flatten-your-state". Name only what you used.
- Keep the source line at the top of each Python file. If you copy part of a file, put the line above that part. Copy `LICENSE` along with the code, because the MIT License requires its notice to stay.
- List the source and your changes in the other project's README.
- Tell the person where the design and code came from when you hand over the map, and give them the credit to use when they post it. Don't call the layout or code original work.

## When a run stops

A line that starts with `STOPPED` is a check doing its job. Never loosen a check, a tolerance or an expected figure to get past it.

| It says | Do this |
|---|---|
| No 1983 zone for a county | Find the county's zone in state law or an NGS list. Add it to `[spc83_counties]`, with the source in a comment. If sources disagree, ask. The code only checks that the county is in the right part of the state, so show the person your source. |
| A county is divided between two 1983 zones | Never put the whole county in one zone. The state needs new code. Say so before you write it. |
| The download failed | Nothing was lost. Try once more. If it fails again, tell the person which service it was. |
| There is elevation for only part of the state, it is far from the NGS heights, or part of it is far from any zone | A download is incomplete. Run `fetch <state> --refresh` once. If it stops again, tell the person. |
| The data is for something else, or `figures.json` does not match | Check `abbr` and `name`. Then run `fetch <state> --refresh` or `figures <state>`, as it says. |
| Zones differ from the NGS definitions, or miss the example points | NGS may be in the middle of an update. Run `fetch <state> --refresh` once. If it stops again, tell the person. |
| The figures moved from the reviewed ones | Say which ones and by how much. NGS may have changed the design. A person decides whether to accept the new figures. If it is Utah, the new state can wait until then. |
| EPSG describes a zone without a county list | The state needs new code in `plane_1983`. Say so before you write it. |
| The text uses a system the state does not have | Choose another finding. Many states have no `complete` or `partial` zones. |

## What you may say

- SPCS2022 is a **beta design and is not in official use**. Don't call it a draft or final. Never give an adoption date or say that a state "is switching".
- Take every number from `figures.json`. Don't type numbers into the settings, or spell them out as words.
- The figures compare a mapped mile with a mile on the ground. They are not survey accuracy, and nobody should use them for survey work.
- `designed_by` is `State` or `NGS`. Credit the right one, and don't guess at why a zone has its shape.
- Low-distortion zones cover only parts of a state. Always give `cover` with their figures.
- Percentages are of the whole area, lakes and rivers included. Say "of the state", not "of the land".

## Change the code

Keep it small. Two-space indents, few comments. Run `uv run pytest`, then `all utah`, and look at both example posters after any change to `poster.py`.
