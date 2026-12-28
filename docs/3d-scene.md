# The 3D version

[The Utah scene](https://buschbrian.github.io/projects/flatten-utah-3d/) draws each projection as a sheet of paper over the ground. It isn't part of this cookbook. This page is for someone who wants to build their own.

The idea fits in one line. A mapped mile equals a ground mile where the scale factor `k` and the height above the ellipsoid cancel, at `h = R (k - 1)`. So each projection is a surface with a height, and the error is the gap between that surface and the ground: about one foot per mile for every 3,960 feet.

What you can take from here: `systems` gives the zones, `Grid` gives the ground, and `per_mile` gives the error. The height of the paper is `R (k - 1)` minus the geoid height.

What you have to work out for each state:

- how much to exaggerate the height. Utah uses 12 times. Ohio would need far more, and then the paper may hide the land.
- which places to fly to, and what to say there.
- how to simplify the zone outlines so that the page loads quickly.

Compare the scene's own figures with `figures.json` before you publish it.
