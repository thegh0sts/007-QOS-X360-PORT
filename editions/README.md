# Editions of the game

Discs from different regions hold slightly different builds of the game: the same code, with functions and data a
few bytes apart. Our hooks and fixes name game code and data by address (`sub_823D5480`, `0x82809ADC`), so each
edition needs its own addresses. The sources are written for one edition, **us** (the region-free English disc the
port was made with); for any other the build compiles copies of them with that edition's addresses.

| Folder | Edition | Media ID | Region | Languages | Notes |
| --- | --- | --- | --- | --- | --- |
| `us` | Region-free English disc | 06DD88A0 | FFFFFFFF (all) | English, French | The addresses in the sources |
| `it` | Italian PAL disc | 44C47D22 | 00FF0000 (PAL) | Italian | |
| `de` | German PAL disc | 21551C6C | 00FF0000 (PAL) | German | The same code as `us` (`code.txt`) |
| `es` | Spanish PAL disc | 76ECEE40 | 00FF0000 (PAL) | Spanish | The same code as `it` (`code.txt`) |

Keep this table and the one in the main README ("Supported discs") in step when adding an edition.

Each folder holds:

- `xex.sha256`: the SHA-256 of the edition's `default.xex` and `default_mp.xex`. The build picks the edition from
  these.
- `disc.json`: the disc's name, media ID, region and languages (the installer shows these and accepts only listed discs).
- `code.txt` (optional): another edition whose executables hold the same code (only the disc header differs), named
  on its last line. The edition is then built with that one's maps and function lists, and needs none of its own.
  Check by decrypting both executables and comparing the images (the German disc's are the region-free disc's, the
  Spanish disc's the Italian disc's).
- `415607FF.refs` (optional): the edition's own shader refs, where its fastfiles hold shaders at other places than
  the original's; the build copies it over `pipelines/415607FF.refs`. Each disc has its own language folder
  (`german/common.ff` and such), whose files hold the same shaders elsewhere: `tools/ff_shader_refs.py relocate
  pipelines/415607FF.refs editions/<name>/415607FF.refs --from game --to <disc folder> --lang <folder>` makes them
  (from `it`'s refs for `es`). The level fastfiles have been the same on every disc so far.
- `sp.map`, `mp.map` (not in `us`): every address the code uses (single player, multiplayer), old and new, one pair a
  line, made by `tools/edition_map.py`.
- `sp_functions.toml`, `mp_functions.toml` (optional): codegen settings only that edition needs, added to codegen's
  includes as they are, after ours: function starts with no counterpart in `us` (extra this-adjust thunks, code the
  class tables point to), and `[[switch_tables]]` the analyzer misses there or that differ (an entry for the same
  bctr replaces the translated one). Needed when codegen stops with "target not in any function", or the game with
  "Call to invalid or unregistered function". The linker lays out small shared code (thunks, "return N" functions)
  differently per build, so check after a new edition's first codegen: the number of `switch (` in the generated
  code should equal `us`'s, and no pointer in the game's data should point at code codegen didn't register that
  `us` has registered (the Italian edition: 3 + 7 such starts, 1 + 2 tables).
- `addresses.tsv` (not in `us`): the mapping's report, one line per place an address is written, with how it was
  found and anything to check by hand.

Nothing from the game is kept here: addresses and hashes only.

## How the build uses them

`cmake/edition.cmake`, called from both CMakeLists:

- **Which edition:** `-DQOS_EDITION=auto` (the default) looks up the SHA-256 of the executable the manifest names
  (`game/default.xex`, or `default_mp.xex` for multiplayer) in every `xex.sha256`. An executable listed nowhere
  gives a warning and builds as `us`. `-DQOS_EDITION=it` picks one by hand. `-DQOS_GAME_DIR=<folder>` builds
  from another game folder (for a test build of a second edition without moving the game).
- **Sources:** for an edition other than `us`, every source file of ours and the headers beside them are copied into
  the build folder (`out/build/<preset>/edition/`) with the addresses changed, and those copies are compiled. Edit
  the files in `src/` and `mp/src/` as always: a build after an edit makes the copies again. An address used in code
  that isn't in the edition's map stops the configure with its name: rerun `tools/edition_map.py`.
- **Codegen:** codegen runs on a copy of the manifest in `generated/edition/` (`mp/generated/edition/`) whose
  function lists (setjmp/longjmp, function starts, jump tables) have the edition's addresses.
- The game's log says which edition a build is for: "Quantum of Solace PC ... game edition it".

One source tree builds one edition at a time: `generated/default/` (the recompiled code) belongs to the edition
last built. Switching editions reruns codegen.

## Adding an edition, or after changing the sources

After adding a hook or any new address, the maps of every edition other than `us` need it too:

1. Decrypt each executable to its PE image (based at 0x82000000): `default.xex` and `default_mp.xex` of `us` and
   of the edition. Any XEX tool will do; keep the images and the tool's keys out of the repository. If both images
   equal another edition's, the new one only needs `code.txt` naming it (skip to 5; editions with `code.txt` need no
   maps after a source change either).
2. `python3 tools/edition_map.py --sp us/default.img it/default.img --mp us/default_mp.img it/default_mp.img
   --out-dir editions/it`
3. Read what it prints: every address should be mapped, and the ones it lists "to check by hand" (addresses.tsv,
   column `check`) looked at: usually functions whose code differs in that edition.
4. Run codegen for the edition (a configure with `-DQOS_EDITION=<name>`, then the `qos_codegen` and `qosmp_codegen`
   targets). This-adjust thunks are matched by their adjustment, their target's code and the class tables that
   point to them, since the linker reorders them; a thunk that only the edition has goes in `sp_functions.toml` /
   `mp_functions.toml`.
5. A new edition also needs its `xex.sha256` (`sha256sum default.xex default_mp.xex`), `disc.json`, its shader refs
   (`ff_shader_refs.py relocate`, above), its title-screen prompts (`tools/make_quit_hint.py` LANGUAGES and
   `src/menu_quit.cpp`) and a line in the table above.
