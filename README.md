# Flatten your state

A mile on a map is rarely a mile on the ground. The projection stretches or shrinks it, and the height of the land shrinks it further. The National Geodetic Survey (NGS) has designed new State Plane zones, SPCS2022, that fit the ground more closely. They are a beta design and are not in official use. This cookbook measures the difference for a state and draws a poster.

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

## If you share a map made from this

Please say where it came from. The poster already does: its small print names this repository, so leave that line in. If you use only part of this, such as the poster layout, the arrangement of the map elements or one of the scripts, put this on your map or directly under it, and in the post that shares it:

> Layout and code adapted from Flatten Your State by Brian Busch, https://github.com/buschbrian/flatten-your-state

- Name only what you used. If you kept the layout and wrote your own code, say "Layout adapted from".
- Say so even if a coding agent found this repository and did the copying.
- Say what you changed, and credit the data sources below separately.
- Choose your own [story](docs/story.md) and check your own figures.

The code has an [MIT License](LICENSE). You can use and change it, and copies of it have to keep the copyright and license text. The credit on the map is a request, not a term of the license.

## Does my state have data?

Yes. NGS publishes zones for every state, in the public domain, so your state doesn't have to have published anything. Some states have dozens of zones and some have one. See [the list](docs/states.md).

The comparison with State Plane 1983 needs to know which zone each county is in. That decides how much work your state is:

| States | What to expect |
|---|---|
| 44 states | Nothing to look up |
| Colorado, Nevada, Virginia | A few counties or cities to look up. Colorado's is done. Virginia has 23 |
| Alaska, Hawaii, Washington | They stop. Their 1983 zones follow lines that aren't county lines, so they need new code. So do D.C. and the territories |

This version has run from start to finish for Utah, Colorado, Florida, Kansas, Louisiana, Maine, Michigan, New Mexico, Ohio, Oregon and Texas, on a Mac. It hasn't been tried on Windows or Linux. A large state can take a couple of minutes and up to 4 GB of memory.

## What it checks

The run stops unless:

- the downloaded files are unchanged,
- the zones and their parameters match the NGS definitions,
- the projections land within 2 mm of the NGS example point in every zone,
- there is elevation for the whole state, within 150 m of the height NGS gives at each example point,
- the regional zones cover the whole state, with almost no overlap,
- every county arrived and has a 1983 zone,
- the zones, the counties and the settings are for the same state,
- the figures match the ones a person has reviewed, if there are any,
- the poster's figures are the ones the data gives at that moment,
- no digits in the poster text were typed by hand.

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
- The figures are the local scale at each point, for level distances. A steep road is longer than either.
- Percentages are of the whole area, lakes and rivers included. Without water, Utah's 1983 figure is 9.0 percent instead of 9.3.
- Many states also use other systems, which aren't compared here. Kentucky, for one, has a single 1983 zone for the whole state besides the two shown.
- This is for explaining maps, not for survey work.

## More

- [How to choose the story](docs/story.md)
- [The 3D version](docs/3d-scene.md)

The idea comes from [79 Ways to Flatten Utah](https://buschbrian.github.io/notes/79-ways-to-flatten-utah/), made for the 2026 30 Day Map Challenge. Thanks to NGS and the states for the zones, and to the Utah Geospatial Resource Center, whose copy of the Utah zones started it.
