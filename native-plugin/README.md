# Native renderer patches for 007: Quantum of Solace

`tools\build_native.bat` (copied from the Eat Lead project) builds 007's own SDK in `C:\rexglue-src-007` with these
applied to Skullburglar's renderer:

- 0001-0015: the Eat Lead set (Bourne's 0001-0011, tiled resolves, menu hint, pad prompts, slope depth bias).
- 0016 point lists (from `native-patches\0006`): point sprites expanded in the vertex shader. QoS draws single points
  from nested command lists (the log's "unsupported draw (primitive): prim 1").
- 0017 shader microcode copied when it's loaded (from `native-patches\0017`): QoS's menus rewrite their vertex shaders
  between batches, so reading them at the draw got a later batch's version. `BOTS_GFX_SHADER_AT_DRAW=1` reverts.
- 0126 the FPS overlay and the achievement pop-up with a real font: `overlay_panels.h` here draws them on the CPU
  (font: `overlay_font.h`, Inter, SIL Open Font License, made by `tools/make_overlay_font.py`) and the present pass lays
  them over the frame. `--overlay_opacity`, `--popup_position`.
- 0127 "Preparing shaders": on a PC whose driver hasn't compiled the pipelines yet, the game waits behind a progress
  screen (`shader_screen.h`) at its first frame, with Skip; after Skip the rest is compiled at full speed in menus and
  loading screens and one at a time during play, with a note in the corner. `<title id>.prepared` beside the pipeline
  cache has a line for each GPU, driver, render scale and renderer build that's done. `--shader_screen=off` turns it off;
  `BOTS_GFX_WARMUP_SLOW_MS=200` makes the compiling slow, for tests.
- 0128 `BOTS_GFX_MSAA_OFF=1`: the 3D view without the game's 2x MSAA (drawn supersampled otherwise), half the pixels.

Until 22 Nov the SDK folder (`C:\rexglue-src`) was shared with Bourne and Eat Lead, and the project whose
`build_native.bat` ran last decided the renderer; 007 now builds in its own folder. 0016 and 0017 should be harmless for the other two but haven't been tested there.

`native-patches\` keeps the original debugging patches (0007-0015: traces and switches).
