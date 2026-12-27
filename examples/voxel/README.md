# voxel

Play it in a browser: https://samer2373.github.io/fang/#world (made by `python3 examples/voxel/site.py`; run it again after changes here).

A small 3D engine and a game on top of it: a world of 512 x 64 x 512 blocks to walk through, swim in, dig in and build on.
860 lines of Fang, no graphics library and no graphics card: every point of the picture is found by following light with the processor.

![Morning and evening](../../docs/images/voxel.jpg)

```
fang build --release main.fang -o voxel && ./voxel      # play; the world is kept in world.db
./voxel --shot out.png 17.5                             # a picture at half past five, without a window
./voxel --bench                                         # how fast pictures are made
fang build --target windows-x64 main.fang -o voxel.exe  # or macos-arm64, web, ... from any system
```

W A S D walk, Space jumps, Shift runs, F flies. Left click digs, right click builds, 1 to 9 or the wheel choose a block. T moves the
clock, L is a lamp, I shows numbers, Escape frees the mouse.

## How it works

- `world.fang` makes land, caves, lakes and trees from noise, on all cores. For each cell it keeps how far away the nearest block is, so
  that a ray jumps over empty room at once: about 15 steps for a ray that crosses 170 blocks.
- `trace.fang` follows one ray for each point, one more to the sun for shadows, and one up from water for what it mirrors. Corners get
  less light. The sky has clouds, stars, a sun and a moon. `par for` shares the rows of the picture between the cores; the compiler proves
  that they cannot get in each other's way.
- `main.fang` is the game. The picture is made smaller than the window and stretched; how much smaller follows the speed of the machine,
  so that the game stays at 60 pictures a second. Changes to the world go into a store at once and survive a crash.

## Numbers

Release build, time for one picture:

| size | laptop, i7-11800H (8 cores) | Mac, M5 (18 cores) |
|---|---|---|
| 480 x 270 | 7 to 8 ms | 3.3 ms |
| 960 x 540 | 26 to 32 ms | 13 ms |
| 1920 x 1080 | 124 to 133 ms | 47 ms |

In a browser on the laptop, while other programs kept it busy (27 December 2026, Chrome 159 and Firefox 161, five pictures each, the best):

| size | one thread | 16 threads | installed program |
|---|---|---|---|
| 480 x 270 | 71 to 74 ms | 10.5 to 11.8 ms | 7.1 ms |
| 960 x 540 | 283 to 287 ms | 39 to 40 ms | 27 ms |

The pictures are the same to the last bit. In the game that made 462 x 237 points at 60 pictures a second in Chrome out of 206 x 105 at 38, and in Firefox
489 x 243 at 58 out of 277 x 138 at 38. Threads need a page that may share memory; `sw.js` sees to that on the site. Without it, one thread does the work.
Safari and real phones have not been tried.

The world is made in under 0.1 s. The program is one file of 256 KB on Linux, 310 KB on Windows.

This is slow next to a graphics card, which does the same thing hundreds of times faster: at 60 pictures a second this laptop manages
about 640 x 360 points and the Mac about 780 x 440, so pictures look soft in a large window. There is no
sound, no multiplayer and no other creature.

`fang test main.fang` compares the fast ray with one that walks slowly, the empty room with a full search, and checks that the player does not
go through walls.
