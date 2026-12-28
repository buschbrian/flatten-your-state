# Flatten your state

A mile on a map is rarely a mile on the ground. The projection stretches it and the height of the land shrinks it. The National Geodetic Survey (NGS) has drafted new State Plane zones, SPCS2022, that fit the ground more closely. They are a beta design and are not in official use. This cookbook measures the difference for a state and draws a poster.

It is written so that you can hand it to a coding agent. The agent fills in a short settings file, a script does the math, and the script stops when something doesn't add up.

| Utah, 11 regional zones | Colorado, 35 regional zones |
|---|---|
| ![Poster of Utah](examples/utah/poster.jpg) | ![Poster of Colorado](examples/colorado/poster.jpg) |

## Start

You need [uv](https://docs.astral.sh/uv/) and a coding agent. Open this folder in the agent and say:

> Read AGENTS.md and make the poster for Ohio.

Or run it yourself:

```
uv sync
uv run python -m flatten all utah
```

That takes about half a minute for Utah and writes `output/utah/figures.json` and `output/utah/poster.png`.

## Does my state have data?

Yes. NGS publishes zones for every state, in the public domain, so your state doesn't have to have published anything. Some states have dozens of zones and some have one. See [the list](docs/states.md).

It has been run for Utah and Colorado, and tried on Oregon, Ohio, Connecticut and Idaho. Florida stops until you look up the 1983 zone of Miami-Dade, which the registry still calls Dade. **Alaska doesn't work yet.** It crosses the 180th meridian, and its 1983 zones aren't listed by county. Hawaii and the territories haven't been tried.

## What it checks

The run stops unless:

- the downloaded files are unchanged,
- the zones and their parameters match the NGS definitions,
- the projections land within 2 mm of the NGS example point in every zone,
- the statewide and regional zones cover the whole state, with almost no overlap,
- every county has a 1983 zone,
- the figures match the ones a person has reviewed, if there are any,
- no number in the poster text was typed by hand.

## Where the data comes from

| Data | Source |
|---|---|
| 2022 zones, definitions and example points | [NGS beta SPCS2022](https://beta.ngs.noaa.gov/SPCS/) |
| 1983 zones | County lists in the EPSG registry, which comes with PROJ |
| Elevation | USGS 3D Elevation Program, 1 arc-second |
| Counties and water | U.S. Census Bureau TIGERweb |
| Geoid height | NGS GEOID18 grid, from the PROJ data site |

`figures.json` records the date and a checksum of each download.

## Limits

- SPCS2022 is a beta design. It isn't in official use, and NGS can still change it.
- The figures are on a 1 km grid with elevation averaged over 500 m, so the highest peaks and deepest canyons go a little beyond the ranges shown.
- One geoid height stands for the whole state. That changes the result by about 0.01 foot per mile or less in most states.
- The comparison uses only projections and height. It ignores the shift between NAD 83 and the new reference frames.
- This is for explaining maps, not for survey work.

## More

- [How to choose the story](docs/story.md)
- [The 3D version](docs/3d-scene.md)

The idea comes from [79 Ways to Flatten Utah](https://buschbrian.github.io/notes/79-ways-to-flatten-utah/), made for the 2026 30 Day Map Challenge. Thanks to NGS and the states for the zones, and to the Utah Geospatial Resource Center, whose copy of the Utah zones started it.
