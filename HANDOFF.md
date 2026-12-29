# 007: Quantum of Solace (Xbox 360) - handoff

ReXGlue recompilation of *007: Quantum of Solace* (Treyarch, 2008, Call of Duty 4 engine). Project name `qos`.
Folder: the user's clone (was `%USERPROFILE%\source\repos\007qol`; moved to another drive 13 Dec), repository thegh0sts/007-QOS-X360-PORT (first push 2026-11-20). Started 2026-11-11, paused 13-14 Nov,
resumed 2026-11-19. **This file is how work resumes after a context reset:** update it (here and the project
copy `007/HANDOFF.md`) whenever something is found, decided or changed, not only at the end of a session, and
keep "Resume here" current.

## State (2026-11-20)

- Builds and runs with **Xenos** (`--gpu_plugin xenos`, the project's default): fine.
- **Native renderer** (`--gpu_plugin native`, run with `BOTS_GFX_NESTED_DRAWS=1`): the menus now render, text
  included (confirmed 20 Nov). Not yet played through further.
- **Leaving a level for the main menu crashed** (Xenos and native alike: sub_82299400 reading 0x70172634). Fix
  added 20 Nov, **not yet tested**: `setjmp_address`/`longjmp_address` in `default_functions.toml` (see below).
- Run from the build folder with `--game_data_root=%USERPROFILE%\source\repos\007qol\game`.
- Fixes found while porting QoS went into the shared SDK patches (Bourne's `tools\sdk-patches`): jump tables (0001,
  0002), XMA decoder input checks (0003), input system thread safety (0005, a 0xC0000374 heap crash).
- `src\fps_unlock.cpp`: `--frame_rate` sets com_maxfps's default (Dvar_RegisterInt, sub_822E4188). Untested above 30.
- **Holding B (1 s) quits from the Press Start screen** (`src/menu_quit.cpp`, written 2026-11-20, hold added the same
  day at the user's request, **not yet tested**): a "B QUIT (HOLD)"
  hint (our own art, `hints/`, made by `tools/make_quit_hint.py` to match the game's "A SELECT" prompt; PS circle
  version with a PlayStation pad) at 1080p (354,922), where the main menu has "A SELECT". Drawn by the native
  renderer only (patch 0013); B quits on Xenos too. `--menu_b_quit=false` turns it off.
- Code: `default_functions.toml` (asset-type switch cases called through vtables; setjmp/longjmp),
  `default_functions_scan.toml`.

## Findings

- **setjmp/longjmp:** MSVC CRT setjmp 0x825ABAE0, longjmp 0x825AB7C0. Without them in the codegen config, the
  game's error recovery (longjmp back to the frame loop) restored the guest registers but returned into the caller,
  which then used the frame loop's r31 as its own pointer.
- **Native, missing menu text and images - the SDK's SPIR-V translator** took a texture fetch's exponent bias
  (exp_adjust) from bits 13:18 of fetch constant word 4 (inside the LOD bias) instead of word 3, where the DXBC
  translator reads it. QoS's menu textures have LOD bias -0.5, which read as exp_adjust -8: every sample 1/256 as
  bright. Fixed by SDK patch `tools\sdk-patches\0013-texture-exp-adjust-word.patch` (OWN_PATCHES own13). Pushed
  to Bourne (as its 0012, tag tbc12, `2d5e104`) and Eat Lead (0013, own13, `02bc95d`) on 2026-11-20.
- QoS's vertex shaders have their vertex fetch constants patched by D3D between batches: native patch 0017 (copy
  shader at load) is needed, otherwise the text reads vertices through slot 0 (a texture constant).
- Point lists (24 single-point draws a frame, vertex shader 1F794AB4, no pixel shader): native patch 0016.
- **Xenia Canary game patch "Unlock FPS"** (xenia-canary/game-patches, `415607FF - 007 Quantum of Solace.patch.toml`,
  by Sowa_95; the instructions at its addresses match our executable): nops two branches in the frame limiter
  sub_8229B7C0 (0x8229B808 `bne`, 0x8229B86C `bge`: the com_maxfps clamp) and changes the immediate of a
  `li r11,N` at 0x820F2280 in sub_820F2188 (the D3D presentation interval: 1 = 60 FPS, 0 = unlimited). Byte
  patches can't apply to recompiled code; the same effect needs hooks (as Eat Lead's `frame_pacing.cpp`), with
  `src\fps_unlock.cpp`. Its warning: above 30 FPS some missions can softlock.
- **Title screen detection:** dvar `ui_reachedIIS` ("Has the player reached the PRESS START IIS? 0 not yet, 1-2 there
  now (normal=1/brightness=2), 3 past it"; on the PC the Press Start screen showed with 2, so 1 and 2 both count), registered by Dvar_RegisterInt (pointer also stored at 0x83725B30),
  value = big-endian int at dvar+12. Attract-mode demo (com_attractmode on, 90 s idle): byte 0x827CDD8C is 1 while
  it plays (set in sub_821AF8C8, cleared in sub_821AF7B8). ui_reachedIIS is already 2 during the intro logo videos,
  so videos are ruled out too: cinematicGlob at 0x841E56A0, +256 current video name (cleared by StopPlayback
  sub_825667C8), +777 finished (sub_82566BA8). Name set and not finished = playing, except the menus' looping
  background videos (bink_bkg_loop_0/1, bink_ig_bkg_loop_1): the title screen plays bink_bkg_loop_1 behind it
  (log, 20 Nov), so those don't count. Intro logo video: atvi_treyarch. XInputGetState is sub_82425198 (r3 user, r4 state); the
  engine polls all four pads every frame (sub_82304048), so polling patterns can't tell screens apart. Decrypt the
  XEX with Eat Lead's `tools/xexdump.py` to search its strings.
- **PlayStation prompts (20 Nov):** every button picture is a texture. Menus: Scaleform's platform
  library `scaleform/CmSharedPlatform.gfx` (and `cm_ig_textures.gfx` in game) uses external images btn_accept (A),
  btn_back (B), btn_y, btn_refresh, btn_left/right, bumper_left/right, trigger_left/right, stick_left/right,
  button_back, btn_nav_up/down/navigate_*, and `controller` (the controls screen's picture), loaded from ui.ff.
  In game: trigger_use hint icons HINT_BUTTON_A/B/X/Y/GREY (materials). Text: @PLATFORM_PRESS_START, the controls
  screen's "A BUTTON"... labels (localized strings in the fastfiles). The .gfx files are zlib SWF ("CFX": 8-byte
  header, then zlib). The engine also has PS3 code (ui_circleBtnIsEnter).
  - **Found by texture dump** (patch 0020, `BOTS_GFX_DUMP_TEXTURES=<dir>`; decoder `texdec.py` in the cloud
    workspace, not kept): menu A = `FFC0169EA80A8F57`, menu B = `09784A4CD20751E1`, both 64x64 DXT5 (format 20),
    a 40 px disc centred in the texture (texels 12..52). The dump runs so far only reached the title and main menu:
    no X/Y/bumper/trigger/stick textures seen yet. To find more: run with the dump on, visit the controls screen,
    pause menu and an in-game hint, then send the new files.
  - **Implemented (20 Nov), not built or tested yet:** native patch `0021-replace-textures.patch` adds
    `replace <name> <w> <h> <hash> <image> [bgr]` to prompts/playstation.txt: a texture of any format whose base
    level hashes to that (same hash as the dump names) is shown as prompts/<image>.png while pad_prompts_active
    is 1, reloaded when it changes. playstation.txt is also looked for in prompts/ beside the exe. `src/
    pad_prompts.cpp` (as Eat Lead's, no text swaps yet) sets pad_prompts_active from ConnectedPadStyle
    (--pad_prompts auto/xbox/playstation); called from menu_quit.cpp's XInputGetState hook. Art: `tools/
    make_ps_buttons.py` -> `prompts/ps_cross|circle|square|triangle.png` (cross = A's look turned blue, circle =
    B's maroon). CMake copies `prompts/` beside the exe. If the colours come out with red/blue swapped, add `bgr`
    to the line in playstation.txt.
- Debugging leftovers you can delete: the `spirv` folder and *-trace.txt / *-dump.txt / texture-*.bin files in the
  build folder.

## Native renderer work

- `native-plugin\patches`: the Eat Lead set (0013 changed: hint images up to 7680 pixels and 256 wide, not 160x48, for
  the 172x31 "QUIT (HOLD)" hint), plus 0016 point lists, 0017 copy shaders at load, and two debug
  patches: 0018 (`BOTS_GFX_VFETCH_TRACE=1`, `BOTS_GFX_VFETCH_ANY_TYPE=1`, not needed) and 0019
  (`BOTS_GFX_NO_BLEND=1`, `BOTS_GFX_BASE_LEVEL_ONLY=1`).
- Build with `tools\build_native.bat` from this folder, then rebuild qos (its build copies the plugin). After an SDK
  translator change, delete `%USERPROFILE%\Documents\qos\cache\native` (cached pipelines keep old shaders).
- **007 has its own SDK folder `C:\rexglue-src-007` (since 22 Nov 16:30)**: build_sdk/build_native and
  build_installer default to it; Bourne and Eat Lead keep `C:\rexglue-src`. Before that the folder was shared and
  whichever project's build ran last decided the renderer (the 14 MB DLL mix-ups of 22 Nov).
- Existing renderer switches worth knowing: `BOTS_DRAW_TRACE=1`, `BOTS_DUMP_SPIRV=<dir>`, `BOTS_NULL_TEXTURE_WHITE=1`,
  `BOTS_GFX_DECODE_BC=1`.

## Multiplayer recompilation (24 Nov): mp/, written, not built yet

The user asked whether default_mp.xex can run; step 1 is recompiling it. `mp/` is a second ReXGlue project
(qosmp_manifest.toml, game_root `../game`, entrypoint `../game/default_mp.xex`, output `mp/generated/default`),
with its own codegen target `qosmp_codegen` and exe `qosmp` (the SDK drops underscores from project names, so not qos_mp). It shares single player's crash handler
(src/crash_win.cpp), prompts/ and pipelines/, and the SDK. MP's CRT: setjmp 0x8250B6C0, longjmp 0x8250B3A0
(mp/mp_functions.toml; matched against SP's 0x825ABAE0/0x825AB7C0). No game hooks: SP's hooks use default.xex
addresses. Next: run codegen, add the "Unresolved" function starts it reports to mp/mp_functions.toml, build, run to
the MP menu; then a way to start it (the SP menu's MULTIPLAYER item runs default_mp.xex), System Link networking
(Skullburglar 0018-netplay-system-link) and MP versions of the hooks.

Commands (Windows, from the repo):
    cd mp
    cmake --preset win-amd64-relwithdebinfo -DCMAKE_PREFIX_PATH=C:/rexglue-src-007/rexglue-sdk/out/install/win-amd64
    cmake --build out\build\win-amd64-relwithdebinfo --target qosmp_codegen
    cmake --preset win-amd64-relwithdebinfo
    cmake --build out\build\win-amd64-relwithdebinfo

**First boot to the MP menu (24 Nov, 22:24):** after four fixes qosmp.exe reaches the multiplayer main menu (Xbox
LIVE / SYSTEM LINK / OPTIONS / CUSTOMIZE EQUIPMENT), native renderer, pad. Fixes: (1) the runtime loads
game:\\default.xex unless OnLoadXexImage says otherwise (qosmp_app.h); (2) 0x82100460 function start (this-adjust
thunk); (3) the asset-type size switch sub_821E1168 (bctr 0x821E117C, table 0x82547D80, 39 entries; entry 16 points at
a far shared "return 4" 0x822F49D0, so the analyzer stopped at 16): full table as [[switch_tables]] in
mp_functions.toml; (4) 78 pointer-reached function starts (mp/mp_functions_scan.toml, made by
tools/mp_function_scan.py IMAGE GENERATED_DIR OUT, as single player's scan; first crash was the audio callback
0x8211E898). Import stubs start at 0x8252516C. Note: git pull once silently didn't happen on the PC: check the
files arrived before rebuilding. Next: walk the menus (options, customize equipment, System Link create game), try
a System Link match alone (party/host on one PC; addtestclient bots if reachable), then networking (Skullburglar
0018-netplay-system-link), SP<->MP switching, and MP versions of the hooks (KBM, FPS, prompts).

**System Link needs networking (24 Nov, 22:27):** every MP mode (Xbox LIVE, System Link, Customize Equipment) said
"No network connection detected": the stock SDK's XNetGetEthernetLinkStatus returns 0 and XNet is stubbed. Added SDK
patch `tools/sdk-patches/0020-netplay-system-link.patch` (needs Skullburglar's 0020-xam-local-users, added as own 0019: user_profile(index), ResolveGameUserContentPath(profile); the first build without it failed) (Skullburglar's 0018 rebased onto 007's stack, only the
XSocket::Initialize hunk redone; checked: applies on v0.10.1 + Skullburglar subset + own 0001-0018; not compiled in
the cloud, simde headers missing), OWN_PATCHES own20. Cvars: netplay_slot (-1 auto; guest port P = host P + 10000 +
16*slot, so several instances per PC), netplay_address, netplay_peers (hosts for VPNs that drop broadcast),
netplay_trace, user_signin_live (Live menus), user_xuid / user_gamertag (a second instance needs its own XUID).
Needs tools\build_native.bat (rebuilds the SDK and renderer), then both games rebuilt.

**First System Link match (24 Nov, 22:40, qosmp_010):** netplay up ("netplay: slot 0 at 192.168.1.74"), a System Link
game loaded and played (one player), ended -> score screen -> process ended ("Execution complete", no crash): XGI
0x000B0013 (XSessionLeave, 20-byte buffer) was unimplemented -> X_E_FAIL. SDK patch 0021-xgi-session-leave answers it
(own21). Also: `--user_signin_live=true` makes the game quit 2 s after start on XLIVEBASE 0x00058035 (unimplemented);
not needed for System Link, left off. Frame times in the match ~31-33 ms wall with CP idle ~29 ms: the game runs at its
30 FPS cap (no fps_unlock for MP yet).

**Sys_Error relaunch (24 Nov, 22:51, qosmp_012/013):** multiplayer's Sys_Error (sub_822E14E0) puts the message in a
984-byte block at 0x84E8D7D0 (+4 text), sets it as launch data (stub 0x8252516C) and relaunches default_mp.xex
(sub_82372B60(name, flags); sub_821C5598 uses it with "default.xex" to go back to single player). No relaunch in
ReXGlue: the process ends. mp/src/relaunch_log.cpp logs "game relaunch: ...; Sys_Error message: ...". Both runs
(leaving a match; opening System Link's join menu): "Failed to recvfrom() socket, error WSAECONNRESET" = Windows
reporting ICMP port-unreachable on UDP. SDK patch 0022-udp-no-connreset (own22): SIO_UDP_CONNRESET/NETRESET off on
every datagram socket. **Works (user, 22:59):** a match ends back at the menu; join menu opens. Later: make the relaunch real (restart the process, or reset and pass the launch data) so
Sys_Error shows its message as on the console, and single player <-> multiplayer switching.

**Launcher Multiplayer tab (24 Nov, 23:05), not run yet:** "Gamertag" entry (clean_gamertag: letters/digits/spaces,
15 max, default "Player") and "Play multiplayer" (starts qosmp.exe beside qos.exe with mp_args = game_args minus
SP_ONLY_ARGS + --user_gamertag + --user_xuid; log game_mp.log). XUID: "E000" + 12 random hex made once in
load_settings (two PCs must differ). Not yet: the installer building/copying mp/ (qosmp.exe), so the button says
multiplayer isn't installed.

**MP frame rate and FOV (24 Nov, 23:15), not built:** `mp/src/frame_rate_fov.cpp` = single player's fps_unlock.cpp +
fov.cpp at MP addresses: Com_Frame sub_8225E8B8 (com_maxfps dvar ptr 0x83A678D0, registered 30 at 0x8225E0E0),
Dvar_RegisterInt sub_822BBEB8, Dvar_RegisterFloat sub_822BBF00 (cg_fov at 0x82184F20), D3D swap sub_820F2188 (same
as SP). Launcher: mp_args now passes --frame_rate/--fov too (SP_ONLY_ARGS: achievement_popups, pad_prompts,
mouse_sensitivity, mouse_invert); renderer env (render scale, AA, filtering, render threads) was already shared;
Clear and rebuild clears Documents\\qosmp\\cache\\native too.

**System Link join list empty (24 Nov, 23:10-23:15, qosmp_018-021, two instances on one PC):** the exchange works
(Guest broadcasts a 15-byte "getinfo" to port 1001, Host answers 322 bytes, Guest receives it), but the list fills only
after XNetQosLookup completes for the server (result handler sub_822E0180 -> sub_821D1FE8 checks rtt against
minping/maxping and bandwidth > 0; "Throwing out server ... ping" otherwise). The SDK had XNetQosLookup as a stub.
SDK patch 0023-xnet-qos-lookup (own23): answers at once, 1 ms / 100 Mbit/s, no data. Also new:
mp/src/console_log.cpp logs the game's console (Com_PrintMessage sub_8225CE50) as "game[channel]: ..."
(--game_console_log, default on).

**Join list still empty after 0023 (23:21, qosmp_022/023):** XNetQosLookup is never called, so Guest drops the reply
before that. infoResponse handler = sub_821CB0E0 (from CL_ConnectionlessPacket sub_821C8690): silent exits on
"protocol" (info key) != debug_protocol dvar or 48, on a flag at 0x82C34CC8+3720, or a duplicate xnaddr in the
16-entry list (208 bytes each at +392). Suspect: Host replies from its VDP socket (proto 254, port 1000) and the
322 bytes may start with VDP's 2-byte game-data length, so Guest's UDP socket (1001) sees no FF FF FF FF
connectionless prefix. SDK patch 0024-netplay-trace-bytes (own24) logs the first 24 bytes of each traced packet to
check.

**VDP header confirmed (23:29, qosmp_024/025):** getinfo = "FF FF FF FF getinfo xxx" (UDP 1001 broadcast); the answer
from Host's VDP socket is "01 40 FF FF FF FF infoResponse\\n..." (VDP game-data length 0x140 first), received as-is
by Guest's UDP socket. SDK patch 0025-netplay-vdp-to-udp (own25): VDP sends set kViaVdp (0x40) in the prefix's
version byte; a non-VDP socket receiving one strips the 2-byte length and cuts to the game data. **Works (user,
23:39):** two instances on one PC, System Link: Host listed in Guest's join list and the join worked.

**Installer builds multiplayer (25 Nov, 09:05), not run yet:** build_installer.bat copies mp\ (manifest, function
tomls, CMake files, src, generated\rexglue.cmake) into payload\project\mp; the installer points qosmp_manifest.toml at
../../game, runs codegen + configure + build in project\mp after single player (progress 0.80-0.98; failure logged,
install continues), copies the renderer DLLs if missing, and writes "mp_exe" into launcher.json; the launcher's Play
multiplayer uses it. Existing installs: Game files -> Reinstall.

**Keyboard and mouse = no controller (25 Nov, 16:50):** the pad still worked with "Keyboard and mouse" picked: the SDK
always loads SDL (or XInput). SDK patch 0026-input-backend-none (own26): input_backend "none" loads no controller
driver; the launcher passes --input_backend=none for Keyboard and mouse, sdl otherwise. SDK bundle qos7.
Also: the launcher's XUID is now plain text (the read-only Entry drew nothing).

**Single player <-> multiplayer switching (25 Nov, 17:10), written, not built:** `src/title_switch.h` (header-only,
both programs): Start() finds the other exe (beside this one, else project\out\build\<preset>\qos.exe /
project\mp\out\build\<preset>\qosmp.exe) and CreateProcessW's it with this process's command line (unknown
--name=value are ignored by SDK cvar parsing, so both take the same settings): to MP adds --mp_extra_args's text
(the launcher puts the gamertag and XUID there) and game.log -> game_mp.log; to SP drops --user_gamertag/--user_xuid
(the SDK names the profile folder after the gamertag) and game_mp.log -> game.log. SP: `src/multiplayer_launch.cpp`
hooks sub_82423D78 (title launch; "default_mp.xex" from startMultiplayer), cvar mp_extra_args. MP:
relaunch_log.cpp's sub_82372B60 hook: "default.xex" -> qos.exe, "default_mp.xex" (Sys_Error) -> restart qosmp.exe
once (env QOS_RELAUNCHED stops loops; the error message in the launch data isn't passed on yet). Launcher: SP gets
game_args + --mp_extra_args; MP gets game_args + --user_gamertag/--user_xuid + --mp_extra_args (SP_ONLY_ARGS filter
removed). Mockup of the launcher's Play SP / Play MP buttons: design canvas "QoS launcher: Play SP / Play MP".

**Launcher Play SP / Play MP (25 Nov, 17:15) - reverted 18:17 (user): one Play again; multiplayer only from the game's
MULTIPLAYER item, since leaving MP starts SP anyway. Was:** the bottom bar's Play is now "Play SP" and "Play MP"
side by side (as the mockup); the Multiplayer tab's Play multiplayer link removed. For the next update (user, 17:07),
together with the SP<->MP switching.

**MP keyboard and mouse, part 1 (25 Nov, 17:35), written, not built:** `mp/src/mouse_look.cpp` = single player's at MP
addresses: CL_MouseMove sub_821BF478(localClientNum, cmd), CL_GetMouseMovement sub_821BF340; cl[n] = 0x82C3A1D8 +
n * 0x1FAE8C, mouseDx +0x252EC, mouseDy +0x252F4, mouseIndex +0x252FC (dvar ptrs: sensitivity 0x82C34C90, m_yaw
0x82C34C9C, m_pitch 0x82C34CB4, cl_mouseAccel 0x82C3A164, cl_freelook 0x82C3A1C8, m_filter 0x82C3A1B4; found by which
function reads them). `src/kbm_binds.cpp` built into MP too (no game addresses; pch include guarded), called from
qosmp_app.h's OnPreSetup. MP's pad file buttons_default_mp.cfg isn't in english/code_post_gfx_mp.ff or common_mp.ff
(default_mp.cfg execs it, then BACK togglescores, START togglemenu); keys follow pad positions, so SP's layout
carries over (Tab = scoreboard, Esc = menu). **Esc back in MP menus (works, user 17:31):** mp/src/menu_keys.cpp, called from
the Com_Frame hook: key catchers of local client 0 at 0x82C3A1DC (cl block +4; from Key_IsCatcherActive sub_821C2FC8);
KEYCATCH_UI 0x10 -> SetStartKeysAsBack. User had hit it: Esc in a match's settings closed the menu (START = togglemenu).
**MP prompts (17:40, not built):** src/pad_prompts.cpp built into MP too (pch include guarded), Update() from the MP
Com_Frame hook, PhoneUp() stub false in mp/src/menu_keys.cpp. Same prompts/*.txt lists (copied by qosmp_assets).
**MP dump (mpdump, 17:45, two instances):** 52 64x64 textures, no new button pictures (MP uses SP's menu A/B FFC0.../0978...
and the X disc 82C5..., already listed); MP's HUD font atlas is 2714820410303606 (512x1024 DXT5), glyph cells as SP's
C1DB...: keyboard.txt and playstation.txt each get a second `texture hud_font_mp` block with the same draws. Decoder
for dumps: cloud /home/claude/mpscan/texdec.py (tiled DXT1/3/5, contact sheet), not kept in the repo.
**PS prompts in MP work (user, 18:04).** Keyboard prompts in MP work and the installer builds multiplayer (user, 25 Nov 19:28).

**Prompts follow the pad in use (25 Nov, 18:35), not built:** with a PS and an Xbox pad both connected, Auto stayed on
the first pad's pictures: the SDK published the pad style only when a pad connected (the first one). SDK patch
0027-pad-style-last-used (own27): a button press, or a stick/trigger past 20000, publishes that pad's style. Bundle qos8.
**0027 works for prompts (user, 25 Nov 18:42), but Xbox -> PS -> Xbox left the Xbox pad dead:** the SDK's
SlotAssignment made each pad its own guest user (pad 2 = user 1) and the game followed one. SDK patch
0028-shared-pads (own28, bundle qos9): `--shared_pads` (default on) uses SharedAssignment, every pad merged into
user 0 (as the keyboard/mouse device already was); off = pad N is player N. Not built.

## Multiplayer to-do (user, 24 Nov 23:46), in the order the parts depend on each other

1. (needed by everything that starts qosmp.exe) Installer builds/copies qosmp.exe (needed by the launcher's Play multiplayer).
2. (needs qosmp.exe installed beside qos.exe) **Single player <-> multiplayer switching:** SP's MULTIPLAYER item (startMultiplayer, sub_821BCD08 -> title
   launch sub_82423D78("default_mp.xex")) starts qosmp.exe; MP's way back (sub_821C5598 -> sub_82372B60("default.xex"))
   starts qos.exe; a launch of its own name (Sys_Error, relaunch_log.cpp) restarts qosmp.exe so the error shows.
   Pass the launch data (MP's 984-byte block at 0x84E8D7D0) along.
3. (needed before players get instructions; independent of the rest) **Keyboard/mouse and button prompts in multiplayer:** single player's kbm_binds, mouse_look, pad_prompts,
   menu_keys, takedown/tutorial hooks at MP addresses (mouse look: CL_MouseMove etc. are CoD4 code, likely in MP
   too); MP's own binds file is buttons_default_mp.cfg; prompts/ textures may differ in ui_mp.ff.
4. (the instructions depend on it) **DLC support:** the Camille Map Pack (Canals, Bags, Dam, Cisterns; Xbox Live 30 Jun 2009). Every player needs the
   maps (each game loads them from its own files; the lobby tracks owned packs with party_mappacks). Find how the
   SDK installs content packages (STFS) for the title and whether qosmp's content enumeration finds them; test a
   System Link match on a DLC map with both instances. Launcher (user, 25 Nov 00:27): in the Multiplayer tab,
   a "Map packs" section with a file browser ("Add map pack...") to pick the pack's content file (an Xbox 360 STFS
   package, e.g. from a console's Content\\0000000000000000\\415607FF\\00000002\\ folder); the launcher checks it is a
   QoS package (title ID 415607FF in its header), copies it where the SDK looks for DLC, and lists installed packs
   (name from the package header) with Remove.
   **Done (25 Nov, untested; user asked for a user-selectable folder instead):** launcher Multiplayer tab
   "Downloadable content": Choose folder... / Clear, saved as `dlc_folder`, passed as `--dlc_folder=` on both
   programs' command lines (single player ignores it; title_switch passes it on). `mp/src/dlc_folder.cpp`
   (OnPostSetup, after the XEX load): walks the folder 5 deep for STFS files ("LIVE"/"PIRS"/"CON "), skips any whose
   header isn't title 415607FF + type 00000002, and installs each one without an installed header with the SDK's
   `ContentManager::InstallContent` (extracts to Documents\qosmp\content\0000000000000000\415607FF\00000002\<file>\
   and writes Headers\00000002\<file>.header, which XamContentCreateEnumerator lists). Log lines start "dlc:".
   **Remove / Add back (29 Nov 00:05, written to the PC, not built or run):** launcher Multiplayer tab lists each pack
   found in the DLC folder on its own row with a Remove / Add back button; the removed packs' file names are saved
   as dlc_removed and passed as --dlc_removed=a,b (both programs, like the DLC folder). mp/src/dlc_folder.cpp at
   start-up deletes an installed copy of each (ReadContentHeaderFile, then the SDK's DeleteContent: extracted folder
   + .header) and never installs them from the folder; log "dlc: <file> removed (the launcher's Remove)" / "removed
   by the player, not installed". The player's file in the DLC folder is kept. Add back = off the list, reinstalled
   at the next start. Test: Remove the Camille pack, start multiplayer (log line, its maps gone from the list), Add
   back, start again (installed again, maps back). Packs installed but no longer in the folder still need deleting
   by hand.
   Was not done: removing a pack (delete its folder + header by hand); checking the maps appear (party_mappacks,
   map list) and a System Link match on one.
   **Test (25 Nov 18:56):** installed and mounted ("Mounting Camille Map Pack as drive 'mappack1'"), maps listed, but
   names showed as CONTENT_MP_BAGS and no picture ("Could not load material mapimg_mp_bags"). The pack holds mp_*.ff,
   mp_*_load.ff, jbmaps.arena (longname "@CONTENT_MP_*"), mappack1.id ("mp_bags,18,4" ...) and <language>\content.ff
   (CONTENT_MP_* strings incl. unused MANOR/VENICE, mapimg_mp_* materials). Nothing in default_mp.xex asks for a zone
   "content" (no such string; probably the title update did). Zone path builder sub_821F0EA8(name, ext, size, buf,
   lang): non-localized "%s\\%s%s" with base from sub_822D83F0(name) (mappack drive for a pack's map), localized
   "D:\\<lang>..." only. DB_LoadXAssets = sub_821F2A98(XZoneInfo{name, alloc, free}[], count, r5, r6); startup: common_mp
   {17, 0}, ui_mp {34, 0}; ui reload {ui_mp, 2, 2}. Pack mount = sub_822D7D58(n) (returns 1 when mounted).
   **mp/src/dlc_content.cpp (19:25, not built):** after a mount, the next Com_Frame loads zone "content" {alloc 1, free
   0}; the sub_821F0EA8 hook gives it "mappack1:\\<language>\\content.ff" (sub_82296340 = language folder; languages
   the pack lacks read english). --dlc_content=false off. Log "dlc: loading ...", "dlc: zone content read from ...".
   A second pack (mappack2) isn't handled (only one pack exists).
   **Works (user, 25 Nov 19:19).** Launcher now lists the packs found in the DLC folder under its path ("Found: Camille
   Map Pack", from each package header: type 0x344, title 0x360, display name 0x411), dlc_packages() in qos_launcher.py.
- **Auto input = controllers + keyboard/mouse (user, 25 Nov 19:19), launcher only, not run:** Auto now passes
  --mnk_mode/--mnk_mouse=true with --input_backend=sdl (plus mouse sensitivity/invert); pad_prompts auto already
  shows keys while keyboard/mouse was used last (SDK 0016), Xbox/PS by the pad (0027), all pads player 1 (0028).
  Controls shows both the controller and the keyboard settings for Auto.
  **Reverted (user, 25 Nov 19:25):** switching input while a tutorial hint was up left wrong glyphs in it, so Auto
  is controllers only again (Xbox/PS switching kept). To revisit: the tutorial hints pick their picture once when
  shown (tutorial_keys.cpp swaps names only in keyboard mode), so a hint up during a switch keeps the old device's
  pictures; would need re-rendering the hint on a device change.
- **Sys_Error message after a restart (25 Nov 19:40; works, user 19:37):** the game reads its launch data at start-up
  (sub_822E1738: XamLoaderGetLaunchData into 0x84E8D7D0; version 5 at +0, message at +4; Com_Init sub_8225F210 checks
  +4 / +904). relaunch_log.cpp now writes the SDK's launch data (xam loader_data) to %TEMP%\qosmp_launch_data.bin
  before a restart, path in env QOS_LAUNCH_DATA (inherited); the new copy's OnPostSetup restores it as its launch
  data and deletes the file. Test: --test_sys_error=TEXT raises Sys_Error(TEXT) after 600 frames (not in a restarted
  copy). Logs "launch data ... passed on", "launch data from the last run restored (... message ...)". Unknown yet:
  whether the game then shows the message on screen. SP <-> MP switching still passes no launch data.
  **Works (user, 25 Nov 19:37):** the restarted copy shows the error message.
- **Release 0.2.0 prepared (25 Nov 19:45; first as 0.1.3, renamed 0.2.0 at the user's request, 19:43):** QOS_RELEASE,
  launcher VERSION and GAME_VERSION 0.2.0 (installs rebuild), SDK bundle qos11 (SDK patches to 0028, native to 0100; qos10 had 0101 and installs that got it kept it on reinstall, the bundle name being the same: 1440p pixelated, user 21:20), notes
  docs/releases/0.2.0.md. The user
  builds the installer (after build_native) and publishes with gh.
- **See-through letterbox bars (25 Nov 19:52, native only; Xenos solid black):** Bolivia intro ("Oruro Province",
  a Bink video with an alpha plane: ps 7CD27CF8D7613081, t3 = alpha 1C3B9000/1C16F000). The bars are overlay rects
  drawn after the video; with BOTS_GFX_NO_BLEND=1 they come out solid black (user screenshot 19:59), so they're drawn
  with alpha ~0. Suspects in bars-trace.txt: draws with ps 2DA1A34264D18532 (alpha = (r0.w*c2.w+c3.w) * r1.w: a
  second interpolant r1 from vs D437CDDFB1D56DD6, count 30) or ps 3A92D78FE55C7B82 (vertex colour, vs
  103B6AAEE41C86E1). Next: print those vertex shaders and their vertex fetch formats (extend the 0097 trace to dump
  vs microcode + vfetch), check what feeds r1.w.
  **Solved (25 Nov 20:25):** not the shaders. The bars are the video's alpha 0 over a black made by an XDK depth-only
  clear (z 0x3F7F0001 -> D24S8 0xFF000100 = colour 00 01 00 FF) moved into colour by Own()'s transfer; fine at render
  scale 1 (manual runs), missing at 2 (launcher 1440p), whatever the render threads. BOTS_GFX_PLAIN_UPSCALE=0 at scale
  2: black bars. Native patch 0101 made plain upscale (0023) opt-in (reverted, see below). SDK bundle qos10. Also new: native 0100 (trace prints vertex shaders). Side notes: the
  1-thread launcher run crashed once (game: read of 0x30, as crash-15880 on 24 Nov); a manual 1440p run without
  BOTS_GFX_RECORD_THREAD=1 crackled (CPU-bound, launcher runs set it).
  **0101 reverted (25 Nov 20:50):** with plain upscale off the 3D is pixelated again at 1440p (user screenshot
  20:48, render scale 2, FXAA): SDK 0014 + native 0024 don't keep the game's stretches sharp after all, 0023 is still
  needed. Bars back to a known issue (0.2.0 notes). Next: find which plain-upscale candidate covers the bars (a
  1440p trace with plain upscale on, at "Oruro Province", + the "plain upscale done/skipped" lines, which only log
  the first 12: log every one during a trace-now window) and limit the blit to the draw's own rectangle (vertex
  bounds) instead of the whole scissor/viewport. Audio crackle the same evening went away after a PC restart (0
  underruns in the logs; leftover builds/test runs).
- **0.2.1 (25 Nov 22:50):** desktop shortcut fix (APP_NAME's colon made "007" + an NTFS stream; now
  "007 - Quantum of Solace.lnk" on SHGetFolderPath's desktop, leftover removed; works, user 22:49). Launcher VERSION
  0.2.1, GAME_VERSION and QOS_RELEASE stay 0.2.0 (game unchanged, no rebuild prompt), SDK bundle qos11. Notes
  docs/releases/0.2.1.md. Idea for later: the launcher could repair a missing/broken shortcut at start, so players
  needn't reinstall for it.
- **To do, 26 Nov (user, 25 Nov 21:44), in this order:**
  1. ~~Launcher: fixed window size, scroll bar~~ done 26 Nov (works, user 18:17): window not resizable, settings tabs
     in a canvas whose scroll bar shows only when needed, the wheel scrolls the shown tab, the wheel over a closed
     drop-down scrolls instead of changing it. Every on/off setting is now a switch (_switch/_toggle) with
     Enabled/Disabled beside it (user: tick boxes weren't clear); "Hide achievement pop-ups" became "Achievement
     pop-ups" (inverted switch, same saved key).
  2. ~~Depth of field off~~ done 26 Nov (SP works, user 18:03): src/dof.cpp, shared by both programs, holds r_dof_enable
     at 0 (SP dvar ptr 0x84055E40, MP 0x8518C0E0); the renderer's R_SetDof (SP 0x82561A58) zeroes the view's DoF when
     it's 0, cutscenes and aiming alike. On: set back to 1 once (it's a saved dvar). --depth_of_field, Graphics tab.
  3. ~~Hit markers off~~ done 26 Nov (SP works, user 18:03): SP's is a HUD owner-draw (sub_82183188, fade
     hud_fade_enemyhit), skipped; MP's is _damagefeedback.gsc's hud element: the script source is patched as it's read
     (sub_82274EE0) so updateDamageFeedback sets alpha 0 (the sound stays). --hit_markers, Graphics tab. MP untested:
     the first MP test died earlier, see the DLC memory fix below.
  - **DLC zone out of memory (26 Nov 18:01, fixed, not yet tested):** with a DLC folder, starting a match failed
    ("Need 47906831 more bytes of ram", Sys_Error Out of memory, mp_barge): dlc_content.cpp's "content" zone was
    loaded with allocFlags 1 after ui_mp and never freed, and zone memory is a stack, so unloading ui_mp for the map
    freed nothing usable. Now it takes ui_mp's flags (34 at start, 2 from the front end) and every later ui_mp load
    gets "content" appended (DB_LoadXAssets hook). 0.2.1 has the bug: release 0.2.2 once it's confirmed.
  - **Testing note:** the launcher's Play runs the installed build (launcher.json), not the repo's; test new game code
    with the repo's qos.exe directly.
  4. ~~LOD distance option~~ written 26 Nov 18:30, not tested: src/lod.cpp (both programs) writes r_lodScale every
     frame (SP dvar ptr 0x84055C78, MP 0x8518BF18; registered 1, range 1-4, so written raw). The renderer
     (SP sub_82563E30) picks LODs by distance * r_lodScale + r_lodBias, scaled by FOV: smaller = detailed further,
     0 = always LOD 0 (the devs' minimap script uses r_lodscale 0). --lod_scale 0-1; launcher Graphics "Detail
     distance" Original 1 / Far (2x) 0.5 / Very far (4x) 0.25 / Maximum 0. r_lodBias untouched (takedown camera
     uses it). To check: frame times and draw counts at a big outdoor spot per setting.
  5. ~~Shadow quality option~~ written 26 Nov 18:40, not tested: src/shadows.cpp (both programs). sm_sunSampleSizeNear
     (float, registered 0.381875, range 0.0625-32; SP ptr 0x84055E5C, MP 0x8518C0FC) = world units per sun shadow
     texel: bigger reaches further, coarser. Levels set it themselves (whites_estate 0.25/0.569/1.208, eco_hotel
     0.25/0.7, shantytown 0.38; sub_8223F750 resets it at level start), so --sun_shadow_range (1-4) multiplies the
     game's last value each frame (a value not written by us = the game's). Launcher Graphics "Sun shadow range"
     Original / Longer (2x) / Longest (4x). Test switch --sun_shadow_fast=false holds sm_fastSunShadow (SP 0x84055D98,
     MP 0x8518C038) at 0, effect unknown. sm_maxLights is already 4 = its max. The native renderer draws shadow maps
     at the render scale already; shadow maps above the render scale would need a renderer patch. Dvar registration
     reader for these: cloud /home/claude/xex/dvars.py NAME... (MP=1 for multiplayer).
  6. **Weapon keeps its own FOV: parked 26 Nov 19:15 (user), two tries failed, code removed.** Findings:
     (a) the view angle comes from sub_82198A30 (cg_fov blended to the weapon's zoom while aiming; returns f1; may
     update a smoothed float at 0x827A4A24); calling it a second time with cg_fov 65 gives the original angle fine.
     (b) The render backend's projection for the CoD4 "depth hack" pass (source state + 4784 == 2, set by
     sub_825993D0 from the sort key's 0x2 bit; matrices from sub_82599668 by index, 4 projection, 16 view-proj via
     sub_82599490, 20 world-view-proj, 24 world; view copy at state + 3920, projection + 64): scaling it changed
     nothing, and a run with the weapon on screen had no mode-2 requests at all (gun_fov_debug=3 squashing that pass
     to a point left the gun visible). So 007 draws the gun in the normal pass with the world's matrices.
     (c) cg_gun_x/y/z (SP ptrs 0x8266EF38/0x8266C6F4/0x8266EEE4, MP 0x82603810/0x825F04AC/0x82603754; read in
     sub_821A87F8, CoD4's CG_AddViewWeapon) set to -6 and -20: no visible change, so 007 places its weapon elsewhere.
     Next try, if ever: find 007's own weapon placement (which DObj is the view model; where its pose/bone matrices
     are built) and squash it along the view direction by tan(W/2)/tan(G/2); or identify the gun's draws in a
     renderer trace and work back from their constants.
  7. ~~Video cutscenes' see-through bars above 720p~~ fixed 28 Nov (native 0119: plain upscale compared in pixels,
     not MSAA samples; see the 28 Nov entry).
  8. Launcher: an optional "Host addresses" field in the Multiplayer tab -> --netplay_peers (comma-separated), passed to
     both programs like the DLC folder. Only for System Link where broadcasts don't arrive: VPNs that drop them
     (Tailscale), or home networks that block them (guest Wi-Fi, client isolation, separate segments). Not needed on
     one PC, a normal home LAN or ZeroTier-style virtual LANs: the field's note says so. Then update docs/multiplayer.md
     (it says the launcher doesn't offer it yet).
  - **Launcher layout (27 Nov, user, committed):** every settings tab is a grid of two columns 2:1 (two_columns):
    left the setting's name with its note under it in one cell (setting_name + note, which joins the cell of row - 1),
    wrapping at the column width (wrapping()); right the control, filling the column and centred vertically.
    Controls: toggle button groups (_buttons: on/off settings, Game language, resolutions, AA, upscaling, frame
    rate, FPS counter, texture filtering, render threads, detail distance, sun shadow range; short labels, saved
    values unchanged), drop-downs drawn in the same style (qos_installer.dropdown, with its own full-width list window;
    Input device, both launcher-language pickers), sliders and the Gamertag field full width, buttons in the same style
    (_button/_button_stack) on Game files (Install location, Help, SP/MP shader cache) and Multiplayer (DLC folder).
    "Close launcher" keeps the slide switch (_slide_switch). New Credits tab (CREDITS list, Website buttons, trademark
    note; the Skullburglar line left the Display tab). Tab list level with the page. New strings in launcher_text.py.
  9. ~~Launcher: repair a missing or broken desktop shortcut at start~~ done (user, 25 Nov 23:34: fixed by 0.2.1).
  10. **Upload hoisting done 26 Nov 19:35 (native patch 0102-upload-hoisting, works, no glitches):** an upload no
      GPU work recorded so far in the submission reads (per-4 KB-page stamps set in MemorySync::Request) goes into a
      second command buffer (own pool per submission: the recorder thread records the main one) submitted before the
      main one; barrier at its start and end. BOTS_GFX_HOIST_UPLOADS=0 off. A/B at the same busy spot, render scale
      2, recorder on: ~5,000 draws 296-365 passes / 600-740 barriers (on) vs 702 / 1,440 (off); heaviest ~7,300 draws
      1,140 vs 1,253 passes, 17.7 vs 18.2 ms. GPU wait 0.00 ms in both: the GPU isn't the limit on the user's 4080, the
      renderer thread is (13-14.5 ms in draws at 7,300+). 40-65% of uploads move ahead (80-95% in light scenes); the
      rest are pages already read earlier in the submission. Next (user, 19:52): upload copies on a worker thread (CPU
      half of the uploads, ~1-1.5 ms), then PM4 parsing on its own thread (~2.4 ms), then per-draw trims (setup from
      changed registers, constants by changed ranges, descriptor reuse, tracker skip).
      **Upload worker done 26 Nov 20:45 (native 0103-upload-worker + SDK 0029-cp-before-guest-write, OWN_PATCHES
      own29; works, no glitches):** BOTS_GFX_UPLOAD_WORKER=1 starts a lock-free SPSC thread (upload_worker.h) that does
      the memcpy of uploads >= BOTS_GFX_UPLOAD_WORKER_MIN_KB (default 4) into the staging ring; drained in Flush and
      in NativeCommandProcessor::OnBeforeGuestWrite (SDK 0029: a virtual called before every CP guest-memory write -
      read pointer / scratch / event write-backs, MEM_WRITE, REG_TO_MEM, COND_WRITE, ZPD - and before interrupts), so
      the game never sees a fence with a copy pending. A/B same session: 3-4% less renderer time per draw at 16 KB;
      4 KB and 1 KB no further gain (noise): the copies were cheap, the rest of "tracker" is bookkeeping. Not yet in
      the launcher (env var only). Heavy-stretch finding: ~7,400 draws at 1.85-1.96 us/draw with ~1,150 render passes
      vs 8,500 draws at 1.29-1.31 us with ~470 elsewhere: the extra pass splits (uploads in place) cost ~2-3 ms there.
      **Tried and parked (21:10, user): native 0104-hoist-past-reads** (an upload may go ahead past reads of its pages
      in this submission if no OnBeforeGuestWrite since the first of them; per-page first-read epoch). Safe (no
      glitches) but useless: 70-230 guest writes a frame (one every ~35 draws) keep the window shut, only 2-22 extra
      uploads a frame moved (1.7 in the heaviest stretch). Not kept (patch deleted; in this session's chat). Might pay
      off if most guest writes are the ring read-pointer write-back (which frees command-ring space, not vertex data):
      would need SDK 0029 to pass the write's kind, a count by kind, then an epoch that ignores the read pointer.
      **Tracker cost (native 0104-tracker-read-bits, 26 Nov 22:00, works, no glitches):** the 21:28 profile had
      tracker at 0.40 us/draw (0.23 on 24 Nov) - 0102's NoteSharedRead wrote one stamp per 4 KB page (256 for a 1 MB
      vertex buffer) per draw. Now a bitmap (64 pages a word, per-word generation) plus a 256-entry memo in
      MemorySync::Request keyed on (start, length) and the invalidation count (counted after the valid bits are
      cleared, release/acquire); same read stamp skips the marking too. BOTS_GFX_TRACKER_MEMO=0 turns the memo off;
      hitch lines and the 10M-request line count memo hits (54% of requests). Profiled: tracker 0.26-0.33 us/draw
      (7,500 draws: 2.2 ms vs 3.1), heavy stretch 0.38-0.52 vs 0.45-0.65. Unprofiled: 1.22-1.43 us/draw in draws vs
      1.32-1.51 (same route, 21:00 run), heavy stretch 1.58-1.80 vs 1.70-1.90; ~0.5-1 ms a busy frame.
      **PM4 packet profile (26 Nov 22:20, SDK 0030-packet-profile + native 0105-cp-packet-profile, own30; built,
      qos_194):** per-packet-type CP time (exclusive), ~7,600 draws: 3.7 ms total incl. ~0.5 ms of its own clock
      reads: INDIRECT_BUFFER 0.9 (= header reads/dispatch of ~60k packets a frame, attributed to the parent IB),
      type-0 registers 0.8 (32k packets, 203k dwords), WAIT_REG_MEM 0.7 (140 a frame: waiting on the game, a
      thread can't help), IM_LOAD 0.37 (0.21 shader loads), type-2 padding 0.26 (29k packets: ~all profiler cost),
      DRAW_INDX 0.12, SET_CONSTANT 0.1, LOAD_ALU_CONSTANT 0.09. So ~2.2 ms is movable parsing, half of it per-packet
      overhead; a parsing thread would also stall at ~200 guest writes a frame. Decision (user, 22:28): fast path
      first, thread maybe later (~1 ms more at best).
      **Native 0106-pm4-fast-path (works, 27 Nov 07:08-07:25, qos_195 on / qos_196 off, same route):** NativeCommandProcessor runs
      indirect buffers with its own loop (headers read straight, type-2 skipped, type-0/1 writes to registers with no
      side effects stored directly: all but scratch 0-7, COHER_STATUS_HOST, DC_LUT_RW_INDEX/SEQ_COLOR/PWL_DATA/
      30_COLOR and the hybrid marker 0x30; type-3 via ExecutePacketType3 on a RingBuffer positioned at the packet).
      BOTS_GFX_FAST_PM4=0 off; packet profile now needs BOTS_CP_PACKETS=1 too (and runs the SDK loop). Test: A/B
      BOTS_DRAW_PROFILE=1 with BOTS_GFX_FAST_PM4 unset vs =0 at the heavy spot; compare "command buffers" minus
      IssueDraw and shader loads in the CP thread line. Result: CP time outside draws 2.69 -> 2.15-2.22 ms at ~7,200
      draws, 2.0 -> 1.66 at ~4,100 (0.35-0.5 ms a frame, ~18%; less than the ~1 ms hoped). No glitches.
      **Explosions (user, 27 Nov 07:18):** FPS drops at an explosion: 5,400 draws, ~560-580 render passes (210-350
      around it), 1,275 barriers, ~600 uploads in place, tracker 3.1 ms, 2.2 us/draw, 221 of 600 frames > 20 ms;
      same in both runs. Particle vertices written into pages earlier draws of the submission already read, so
      hoisting can't move them. Next: a diagnostic logging in-place uploads (address, size, which part of the page
      was read) to choose between finer read tracking and checking the read bytes are unchanged. Note: manual runs
      had BOTS_GFX_RECORD_THREAD unset ("recorder 0 packets"); the launcher sets 1: set it in test runs.
      **0107 diagnostic result (27 Nov 11:10, qos_197, BOTS_GFX_HOIST_DIAG=1):** of ~4 million in-place uploads in
      the run, >99.9% were over pages read this submission whose read bytes were unchanged (~800 changed, ~2,000 with
      a read over 256 KB). Reads are small (84 B - 5 KB, e.g. 1F7xxxxx+84, 09CFxxxx+576) in pages the game appends to.
      **Native 0108-hoist-past-unchanged-reads (11:18, written, on the PC, NOT built or tested; 0107 also on the PC,
      uncommitted):** hot pages (once uploaded in place; persistent bitmap) get their reads kept with an XXH3
      (reads <= 64 KB); an upload over read pages moves ahead (CopyAhead into pre_cmd) when every kept read of its
      pages hashes the same, no read of them went unkept this submission (unchecked_reads_) and none of them was
      uploaded in place this submission (in_place_pages_). BOTS_GFX_HOIST_UNCHANGED=0 off. Stats line: "uploads moved
      ahead (N past unchanged reads)". Test: build_native + game build; at the explosion, RECORD_THREAD=1,
      UPLOAD_WORKER=1, no diag/profile: run 1 default, run 2 BOTS_GFX_HOIST_UNCHANGED=0; compare render passes,
      barriers, frames > 20 ms; watch particles/smoke for flicker.
      **0108 result: dropped** (three versions; as many pass splits gone, no frame time saved; kept on the renderer
      tree's branch try-0108). Pass splits cost ~0.3 ms CPU on the test PC: not the explosion's cost.
      **Native 0109-memory-sync-profile (committed 27 Nov):** BOTS_DRAW_PROFILE=1 logs "memory sync per frame" (SDK
      lock + page scan, valid bits + write protection, upload copies, page runs/pages, CPU write faults and pages).
      Result at explosions: ~700-1,350 single-page uploads a frame, write protection ~75% of the slow path (up to
      3.15 ms at the peak, ~2.3 us per protect), ~100-230 write faults a frame on the game thread; draws request whole
      vertex buffers (6-7 MB fetch-constant ranges). Tried and dropped (branch try-0110-0111): 0110 streaming pages
      (stop protecting pages rewritten every frame: no net gain) and 0111 narrowing vertex requests (memo misses,
      tracker 0.26-0.33 -> 0.47-0.81 us/draw). Real fix, deferred: streamed vertex data in its own GPU buffer.
      **Native 0110-texture-index (27 Nov, committed):** "setup" (1.4-3 ms/frame at explosions,
      2.99 ms at 8,495 draws in qos_208) is mostly ProcessInvalidations, not register work: every non-empty batch of
      CPU writes walked all kept guest textures (thousands). Textures are now listed by 64 KB block
      (texture_blocks_, IndexTexture/UnindexTexture: indexed at the end of TextureView, unlisted in DropGuestTexture)
      and MemorySync::TakeInvalidated skips its lock when nothing is queued (pending_). BOTS_GFX_TEXTURE_INDEX=0: the
      old walk (A/B). Profile line "CPU-write checks per frame". Test: build_native + game build, explosion spot,
      BOTS_DRAW_PROFILE=1 + all three render threads; run 1 default, run 2 BOTS_GFX_TEXTURE_INDEX=0; compare setup ms.
      **0110 works (27 Nov 19:19-19:43, qos_209 index on / qos_210 off, same route incl. the explosion):** CPU-write
      checks 0.02-0.08 ms a frame (1 texture checked) vs 0.2-1.94 ms (24k-254k textures checked; ~1,000-1,650 kept);
      setup 0.54 ms at 7,239 draws vs 2.39 at 7,436 (~0.07 vs ~0.32 us/draw). Peak windows: 12.3 ms in draws, 22 of
      600 frames > 20 ms (max 22) vs 13.9 ms, 145-224 > 20 ms. Whole runs: 589 vs 1,027 frames > 20 ms. Left at the
      peak: tracker 3.6-4.1 ms (memory sync: write protection), the next target. User (19:46): run 1 felt like it recovered
      faster and had smaller dips.
      **SDK 0031-invalidation-pages (27 Nov, own31, default unchanged = 64 pages):** BOTS_GFX_INVALIDATION_PAGES
      narrows how far a CPU write invalidates. qos_211 (=1): ~800-1,075 faults a frame, re-protects 10+ us each (lock
      contention with the faults), tracker 8-13 ms, 8,745 frames > 20 ms: unusable. qos_212 (=16): faults ~280 vs
      ~200, pages invalidated ~4,500 vs ~12,500, pages uploaded ~1,400 vs ~2,000, but requests that re-protect the same
      (~740 at 7,500 draws) and tracker the same (2.5 ms; 4.64 at 8,065 draws); frames > 20 ms 391 vs 404 (qos_209).
      So the re-protect count follows the game's write -> draw cycles, not the widening. Left as a switch, default 64.
      Options next: re-protect on a worker (copy now, protect then compare the page with the copy; a page waiting for
      its protect is copied again rather than trusted), or the streamed-vertex buffer.
      **Native 0111-async-protect + SDK 0032-async-protect (own32), 27 Nov 20:30, DROPPED (branches try-0111-async-protect / try-0032 in the cloud trees):**
      BOTS_GFX_ASYNC_PROTECT=1: UploadRanges hashes each page (XXH3, before the copy), copies, queues; a worker thread
      protects (WatchRangeForWrites) and, under the global critical region, marks valid the pages still hashing the
      same with their copy still newest (MakeRangeValidIf; pending_serial_ per page, cleared by OnInvalidated). A
      pending page is re-hashed by the next request and copied only if changed; changes found that way or by the
      worker go to invalidated_ (QueueChanged) for the texture/index caches. Profile line "write protection worker
      per frame". Test: run 1 =1, run 2 unset, explosion route; watch particles/smoke, textures.
      **Result (20:22-20:33, qos_213 on / qos_214 off):** worse. No glitches; the worker kept up (0 queued, 1.6-3.2 ms
      of its own, ~1% of pages changed before their protection), but the CP thread's requests rose (1,365 vs 877 at
      ~7,200 draws: pending pages take the slow path) and each still cost ~2.3 us, now waiting for the global critical
      region, which EnableAccessCallbacks holds across the OS protection call. Tracker 4.3 vs 2.8 ms; frames > 20 ms
      806 vs 229; user: run 2 (off) felt better. Lesson: the protection cost is the global lock, not the thread it runs
      on. Left: the streamed-vertex buffer (no protection for pages rewritten every frame), deferred.
      **Streamed-vertex plan (user asked, 20:38):** (1) diagnostic; (2) hot pages (re-uploaded 3+ frames running)
      stop being protected; (3) each draw on them copies its vertex span (index min/max x stride) into a scratch area
      of the shared-memory buffer the game never uses, hoisted ahead of the pass, and its fetch constant (renderer's
      copy) points there; (4) index buffers / textures on hot pages re-checked; (5) fallbacks + switch; (6) A/B.
      **Native 0111-stream-diagnostic (20:50, written, not built):** BOTS_GFX_STREAM_DIAG=1, lines "hot pages per
      frame" and "streamed-vertex diagnostic per frame" (requested vs spanned MB, KB a draw, index scan ms).
      **Result (20:49-20:54, qos_215):** hot pages (uploaded 3+ frames running) are ~400-800 at once and cause
      57-76% of page uploads and 88-98% of upload runs (= re-protects). 3,250-5,000 draws a frame read them (nearly all
      indexed), but their requests are already tight: 1.6-2.1 KB a draw, requested = spanned (5-9 MB a frame in
      total, no draw over 256 KB), so no index scan is needed (the scan would cost ~1-1.4 ms). Per-draw copies would be
      ~4,000-7,000 small copies a frame vs ~550-940 protected runs now: not clearly cheaper. Better variant: hot pages
      stay unprotected and are checked by hash (per page, what the GPU copy holds) at each request; changed -> copied
      in place, no protect, no global lock; changes reported to the caches (QueueChanged); a hot page unchanged for N
      frames goes back to protection. No fetch-constant redirect or scratch area. Est. ~1-1.5 ms off the peak.
      **Native 0112-hot-pages (21:05; works, 21:18):** BOTS_GFX_HOT_PAGES=1. RequestVertex (draw.cpp's vertex
      fetch requests) marks vertex_request_; UploadRanges counts per-page upload streaks (HotNoteUpload), 3 -> hot.
      Request's slow path sends hot ranges to HotRequest (non-hot sub-ranges via SlowRequest = the old slow path; hot
      runs via HotCheck: XXH3 per page vs hot_hash_, changed -> QueueChanged + UploadGuestMemory in place). Plain
      Request over hot pages demotes them; 120 frames unchanged demotes. FindIndexUpload skips Unwatched ranges.
      Profile line "hot vertex pages per frame". Test: run 1 =1, run 2 unset (both BOTS_DRAW_PROFILE=1).
      **Result (21:06-21:17, qos_216 on / qos_217 off; user: run 1 better, no glitches mentioned):** write faults
      ~10 a frame vs ~120-220; protected-path requests 300-730 vs 500-960 a frame, ~0.15-0.4 ms vs 1.2-2.8 ms in
      them; tracker 1.1-2.0 ms vs 1.4-3.2; draws 1.32 vs 1.48-1.52 us each at >= 5,000 draws (~12% less render-thread
      time). Hash checks 600-4,500 pages a frame (0.15-0.8 ms) of which only ~7-15% had changed: most re-uploads were
      the 256 KB invalidation widening, not real writes. ~300-1,000 pages hot. Frames > 20 ms per busy window about
      the same (13-19 vs 13 per 600; different walks). Next: default on (BOTS_GFX_HOT_PAGES=0 off) once confirmed
      glitch-free; maybe a per-page "checked this draw batch" skip to trim repeated hashes.
      **Default on (21:22, user: no new glitches):** 0112 now on unless BOTS_GFX_HOT_PAGES=0; log "hot vertex pages
      kept current by hash". **Known, older issue (user, 21:20): some z-fighting**, seen since well before this work;
      not caused by 0112. To look at later (where it shows: level/surfaces; compare Xenos; depth format/bias).
      **Launcher render threads (21:35, written, not run):** "Render threads" is now Auto / 1 / 2 / 3 / 4 (4 = plus the
      upload worker, BOTS_GFX_UPLOAD_WORKER). Auto (default): 4 with >= 12 logical processors, 3 with >= 8, 2 with
      >= 4, else 1 (auto_render_threads); the note says what Auto picks on this PC. Saved "2" (the old default) moves
      to Auto once (render_threads_auto marker). Hot pages (0112) need no launcher setting: on by default.
      **Z-fighting parked (user, 21:33).** **Next: per-draw trims.** qos_216 peak (7,629 draws, 9.75 ms in draws):
      tracker 1.75, textures 1.22, descriptors 1.20, constants 1.14, indices 0.69, record 0.68, pipeline 0.59, setup
      0.52, shaders 0.44, targets 0.42, pass 0.38, ring 0.16. Frames 20-25 ms in busy windows aren't hitch-logged
      (need > 1.5x the average): they're total per-frame cost, so trims matter there.
      **Native 0113-draw-subprofile (21:40, built, works):** with BOTS_DRAW_PROFILE=1, "draw sub-phases per
      frame": constants (viewport / system / floats / bool+fetch ms, uploads vs reuses per buffer) and descriptors
      (layout / texture sets / updates ms; sets none / as last draw / found / new). One run at the busy route.
      **Result (21:42-21:47, qos_218; the extra clocks add ~0.4 ms to constants):** at ~7,000 draws: viewport 0.23 ms,
      system constants 0.61 (built and compared every draw, uploaded for only ~7%), floats 0.28 (vertex floats
      uploaded for ~84% of draws, pixel ~17%), bool/loop + fetch 0.22 (fetch uploaded ~59%); pipeline layout lookup
      0.37 (a std::map per draw), texture sets 0.76 (per frame ~11,000 stages without textures, ~1,900 as the last
      draw, ~300 found, ~620 new: sets don't outlive a submission), descriptor updates 0.20. Spread thin: no single
      big piece left.
      **Native 0114-draw-trims (21:55; built, works):** last pipeline layout reused when the counts match;
      hot pages already checked for the same draw (draw_serial) not hashed again. Expect ~0.3-0.5 ms at the peak.
      **Result (qos_219 vs qos_218, >= 5,000-draw windows, profiler on):** 1.393 vs 1.407 us/draw (~1%, ~0.1 ms at
      7,000 draws): layout 0.038 vs 0.054 us/draw (most of what's left is the sub-profile's own clock reads), hot-page
      hashing 0.127 vs 0.140 us/draw (~990 second hashes a frame skipped). Kept (harmless, small). Per-draw trims are
      now at diminishing returns.
      **Detail distance / Sun shadow range (user, 22:04):** left to player feedback rather than our own testing
      (hard to judge where to look): ask for it in the next release's notes (what changed visibly, any FPS cost, where).
      **Uncapped frame rate (22:03, src/fps_unlock.cpp, written in the cloud repo; the write to the PC was stopped
      mid-call, so the PC copy may be old or new):** --frame_rate 20-1000, 0 = com_maxfps 1000; above 60 r_vsync held
      at 0 and swaps passed as D3DPRESENT_INTERVAL_IMMEDIATE (0x80000000 -> swap interval 0). Not built or tested.
      **Test (22:09, user):** smoother at 120 / uncapped, but the balance beam breaks with a controller (wobble runs
      away at high FPS). **Fix (22:15, not built):** while balancing the cap drops to 60. Found from SetBalanceForce
      sub_82262C60 (string 0x82037078): g_entities 0x82B5CC58 (stride 0x298), gentity +316 = gclient; client pm_flags
      (+12) & 0x8 = in a traversal, traversal type (+2260) 1 = balance; balance force stored at client +2324. Balance
      dvars bal_* (bal_wobble_accel/decel/sensitivity/levels, bal_move_level/speed, bal_force_*). Log "frame rate: on a
      balance beam, capped at 60" / "off the balance beam". Multiplayer (mp/src/frame_rate_fov.cpp) still 20-60.
      **Replaced (22:25) by a real fix, src/balance_fix.cpp (--balance_fix, on; works, user 22:23: "fixed it nicely, very doable with controller" at uncapped FPS):** the balance update is
      sub_8215F070 (r3 pmove, r4 pml; pml msec at +40; balance float at traversal state = ps +2260 +60). Per update:
      drift (stick + forces) x msec x 0.001 x bal_wobble_sensitivity is added (frame-rate independent), but the balance
      is first multiplied by bal_wobble_decel 0.93 (zones 3-5, middle) or bal_wobble_accel 1.02 (zones <= 2 or >= 6,
      outer; zones from sub_82159330 and bal_wobble_levels 0.06/0.27/0.8) once per update regardless of its length:
      tuned at 30 FPS (x1.8/s and x0.11/s), at 60 x3.3 and x0.013, at 120 x10.8 and x0.0002. The hook raises both to
      the power msec/33.3 for each update (dvar values at +12; dvar table 0x826596A0: decel +24, accel +72; registered
      in sub_82158AE0), restored after: every rate behaves like the original 30. Note: this also changes 60 FPS (now
      as the original 30, easier than before at 60). The 60 cap in fps_unlock.cpp was removed. Log "balance: ...".
      Next for uncapped: other frame-rate-sensitive things (play more levels at 120+), then launcher choices above 60
      (e.g. 90 / 120 / 144 / Unlimited, marked experimental) and multiplayer's frame_rate_fov.cpp.
      **Launcher 120 (22:40, user asked; not run):** Frame rate gets "120" (FPS/FPS_RATE), note says experimental, busy
      scenes can drop below, multiplayer stays at 60. mp/src/frame_rate_fov.cpp: cvar range now 0-1000 (so SP's
      values passed on by the launcher / title switching parse), anything above 60 or 0 counts as 60.
      **User (22:34): dips into the 50s on level 2's rooftop** (qos_222 22:25:53-22:26:31: ~3,200 draws, 4.7 ms in
      draws but 10-12 ms frames, worst 23-24 ms: not drawing; suspect the game thread). Profiled run asked
      (BOTS_DRAW_PROFILE=1, BOTS_HITCH_MS=16). Busy scenes at 10-11k draws: ~85-95 FPS, renderer-bound (9.4-10 ms).
      **Rooftop result (22:38-22:42, qos_223, profiled):** game-bound. ~3,000 draws, 5.2-6.0 ms drawing, CP idle 5.7
      ms a frame on average; the slow frames (16-21 ms) are ~6 ms drawing + 9-14 ms CP idle (waiting for the game):
      the game thread needs 12-20 ms there. GPU 3.7 ms, no GPU wait. Later (user: "another time"): a Tracy capture
      (TRACY_ON_DEMAND is built in) at the rooftop to see which game functions cost it.
      **Z-fighting examples (user videos 27 Nov 21:45 and 21:52, 4K, 60 FPS):** both are decals flickering on and
      off frame to frame while the camera moves: the cracked-glass decal on a glass panel (museum level, upper floor
      by the ROTARY FLIGHT banners) and the warning/instruction stickers on the grey electrical panels (boiler room
      with pipes and a red valve): in consecutive frames a sticker is whole, missing, or partly drawn. So the decals
      and their surfaces get nearly the same depth and the depth bias doesn't separate them on the host (D32_SFLOAT;
      guest D24S8 or D24FS8). Existing knob (Eat Lead): BOTS_GFX_DEPTH_BIAS_SCALE=f multiplies the constant bias; test
      16 (if it stops: bias too small for the host format) and 0 (if nothing changes: the bias isn't used, the decals
      rely on equal depth and the host computes it differently).
      **Result (22:58, user): both 16 and 0 still flicker:** not the bias. Suspects: float24 depth rounding (wall's
      depth rounded via a depth transfer/reload, decal's not), or wall and decal vertex shaders computing depth
      differently on the host. **Next (parked for tonight):** a trace at the boiler-room panels: run with
      "2> zfight-trace.txt", stand still facing the stickers, "type nul > trace-now" in the build folder (0097 traces
      2 frames), quit; compare the sticker draws with the panel's (shaders, depth func/format, transfers between).
      Bigger ideas left: system constants memo by inputs (hard), texture sets kept across submissions (views are
      retired per submission: needs lifetime work), PM4 parsing thread.
      **Launcher after 922fbcf (committed 27 Nov):** SlimScrollbar (qos_installer.py) replaces ttk scroll bars;
      Multiplayer "Host addresses (optional)" (`--netplay_peers`, cleaned by clean_host_addresses); Input device is
      a button group (Auto/KBM/XBOX/PS); Saves tab in two columns, buttons on the right.
      Proposed, not answered: render threads on by default (3 on CPUs with >= 6 cores, else 2) and the upload worker
      under "Render threads".
      Committed 27 Nov.
      Earlier next (user, 21:10): PM4 parsing on its own thread (sized at 22:20, see above).
      Earlier order (user, 25 Nov 23:29): upload hoisting first (1-2 sessions: copy each upload before
      its render pass, so uploads stop splitting passes; ~300 passes a frame now), then copying uploads on a worker
      thread (needs exact copy timing, or the 24 Nov zero-copy glitch comes back), then the command stream (PM4)
      parsed on its own thread (up to ~2.4 ms), then faster level loads (native zlib stall) and cheaper texture
      checks. Comparison sheet: https://claude.ai/artifact/HCX3LGF4VVAyR2L5HYT6uW
  - **Release 0.2.2 prepared (27 Nov 23:10, user):** QOS_RELEASE, launcher VERSION and GAME_VERSION 0.2.2 (installs
    rebuild), SDK bundle qos12 (native renderer to 0114, SDK own31), notes docs/releases/0.2.2.md. The user builds
    (build_native, game, installer) and publishes with gh.
    **Released on GitHub (user, 27 Nov 23:29) as v0.2.2.**
  - **Sprint/walk keys swapped (28 Nov 00:10, user: the real PC version runs on Shift and walks on Ctrl; the manual
    page said the opposite):** kbm_binds.cpp lstick_press Shift, keybind_walk Control; prompts/keyboard.txt HUD LS
    glyphs k_shift, tutorial btn_left km_shift_sq; launcher keyboard map. Not built (game build; prompts copied by it).
    Goes out in 0.2.3 with the other fixes (user, 28 Nov 00:48).
  - **Xenia Canary balance patch (28 Nov 08:05, not tested):** canary/415607FF - 007 Quantum of Solace.patch.toml =
    Canary's game-patches file (hash A29428CB1432DD9E) plus "Balance beams at 60 FPS" / "at 120 FPS": f32 values
    1.02^(30/fps), 0.93^(30/fps) at 0x82000500.. (PE header padding), lis r4 at 0x82158EE0 -> 0x8200, lfs at
    0x82158F00 (accel, r4) and 0x82158F34 (decel, r10) pointed there. Our default.xex's Canary hash computed offline =
    A29428CB1432DD9E (code pages 0x820E0000-0x825E0000 from the page descriptors, 189 import thunks rewritten to
    sc 2 / blr / nop / nop as Canary's loader does): same build as Canary's file. Note: Canary's own "Unlock FPS"
    nops 0x8229B808 / 0x8229B86C, which in this build are loads (com_maxfps dvar pointer, a float), not the clamp
    branches (0x8229B820 / 0x8229B8A4).
    **Separate release plan (user, 28 Nov 08:11):** canary/ (patch file, comments trimmed, + README.md). Publish
    as its own GitHub release with --latest=false: the launcher's update check reads /releases/latest (tag compared
    with VERSION, QuantumOfSolace.exe asset), so a Canary-only release must not become "latest". Tag not v*, e.g.
    canary-balance-1. Test in Canary first; later a PR to xenia-canary/game-patches.
    **Released (user, 28 Nov 20:51)** on the user's own repo; not offered to xenia-canary/game-patches (a PR there
    is the only part left, optional).
  - **0.2.3 additions (28 Nov 08:30-09:05, written to the PC, not built):** src/motion_blur.cpp `--motion_blur`
    original/off/on (r_motionblur_enable: SP ptr 0x84055FC0, stored at 0x8255EFD4; MP 0x8518C260; bool default 0,
    flags 0x4000, not saved; takedown start sets 1 at 0x82386764, end restores at 0x82387838). Off keeps the byte at
    0 each Com_Frame, on keeps it at 1; logs the game's own changes (first 20). Launcher Graphics "Motion blur"
    Original/Off/On. Launcher frame rate adds 90 (note: "90 and 120 are experimental"). Launcher always opens on
    Game files (was the last tab).
  - **Damage blur and bloom switches (28 Nov 09:40, written to the PC, not built):** src/effects.cpp (both
    programs): `--damage_blur` holds cg_showHurtBlur / cg_showVeryHurtBlur (SP ptrs 0x8266F534 / 0x827700EC, bools
    default 1, read by the HUD sub_8217E110; MP has neither) at 0 each Com_Frame; `--bloom` sets the bloom intensity
    to 0 after the renderer fills the glow settings (src/glow_hook.cpp hooks sub_82561DC0, MP mp/src/glow_hook.cpp
    sub_824C6D98: 56 bytes at r3 + 22916 copied to 0x841EF1B4 / MP 0x8518FE64; +0 enabled, +4 cutoff, +8 desat, +12
    intensity, +16 radius, +20 ray expansion, +24 ray intensity; from the vision set or r_glowTweak* when
    r_glowUseTweaks; r_glow is registered but never read). Light rays left on. Launcher Graphics "Damage blur" and
    "Bloom" switches. **Lens flares switch dropped (user, 28 Nov 21:48: no flare seen that needs it).** Was: r_sunflare_* (SP ptrs 0x843E3858.., registered in sub_82589D20) have
    no readers by pointer or name, so the flares come from elsewhere (level effects?); needs a trace with a flare on
    screen.
  - **DXVK-style work (28 Nov 10:30-11:50):** SDK own patch 0032-native-device-extensions (OWN_PATCHES own33):
    VK_KHR_push_descriptor, VK_EXT_extended_dynamic_state 1/2/3, VK_KHR_pipeline_library and
    VK_EXT_graphics_pipeline_library enabled when offered (all their features on); nothing else changes. Native
    0115-push-descriptors: the pixel textures (set 3) pushed per draw (vkCmdPushDescriptorSetKHR) when they fit
    maxPushDescriptors (32); vertex textures keep sets; a push is skipped while the last one had the same layout and
    handles and nothing bound since; recorded at the binds. BOTS_GFX_PUSH_DESCRIPTORS=0 off. Switching it on/off
    changes pipeline layouts, so the driver rebuilds every pipeline once (warm-up ~6 s instead of ~1 s). Tested
    (qos_227-231): no visual problems; per-frame gain not measured A/B yet. Pipeline libraries: deprioritised
    (qos_223: 2 pipelines built during play, 16 draws skipped in 142,000 frames; the RTX 4080 SUPER supports fast
    linking). **Pipeline libraries skipped (user, 28 Nov 12:08):** almost nothing to fix (warm-up covers it) and
    costs (unoptimised fast-linked pipelines until the optimised one replaces them, every pipeline built twice,
    more memory, uneven AMD/Intel driver support, invasive change). Revisit only if players report first-visit
    pop-in or hitches, or a cold-cache run (cache\native deleted, a level not played since) shows many "pipeline
    took N ms" lines or skipped draws. SDK 0032 still enables the extensions (harmless).
    **Extended dynamic state (native 0117-extended-dynamic-state, 28 Nov 12:00, on the PC, not built or tested):**
    cull mode, front face, depth test/write/compare, stencil test/ops (VK_EXT_extended_dynamic_state) and primitive
    restart (VK_EXT_extended_dynamic_state2) set per draw; GetPipeline drops them from the key (StripDynamic), so
    draws differing only in them share a pipeline; changed states only (DrawPacket::dyn_mask bits 10-18), all after
    a rebind. BOTS_GFX_DYNAMIC_STATE=0 off; log "extended dynamic state on (with primitive restart)". Switching it
    rebuilds pipelines once; the manifest then records stripped keys (with it off later, those warm up unused
    pipelines: harmless). Test: build_native + game build, mission 10 busy spots, A/B with =0; watch for missing or
    inside-out faces, see-through objects, broken stencil effects.
  - **Mission 10 (train) 10 FPS stretches fixed (28 Nov 11:20, native 0116-hot-page-draw-limit):** qos_226 had ~70,000
    hot-page hashes and ~16 ms of tracker a frame, 121 of 600 frames over 50 ms (the game held at ~10 FPS for seconds):
    many draws read the same big block of hot pages. A hot page read by more than BOTS_GFX_HOT_MAX_DRAWS draws in a
    frame (default 16, 0 = no limit) goes back to protection and isn't made hot again for 600 frames. qos_228 (train +
    casino, 70 windows): at most 892 hashes and 1.9 ms a frame, 12 frames over 50 ms in the session. 0.2.2 shipped
    hot pages on, so 0.2.2 players hit this on the train: 0116 goes into 0.2.3.
  - **Train cutscene lamp flicker: intended (28 Nov 11:50).** The light pool and bottle shadow on Vesper's table
    flash on and off: lightning from the storm outside. Same on Xenos, at 30 FPS, in 6-year-old console footage and on
    the PC version. Not a bug. (Ruled out on the way: push descriptors, hot pages, occlusion queries - 0 in that run.)
  - **Closed (user, 28 Nov 22:00): the 0.2.3 release holds a solid 60 FPS on the train.** (A dev run that evening,
    qos_286, was slow only because a Command Prompt still had test switches set: BOTS_GFX_HOIST_UPLOADS=0,
    BOTS_GFX_HOT_PAGES=0, BOTS_GFX_TEXTURE_INDEX=0, plus the profiler. Test runs: use a fresh window.) Was:
  - **To do: mission 10 (train) performance (user, 28 Nov 11:52):** still feels slow in places after 0116. From qos_228: busy
    train/casino stretches at ~15,000-17,000 draws are renderer-bound at 18-20 ms frames (low 50s FPS at a 60 cap);
    one ~200 ms frame each time the phone opens (log: "phone true", video blood_barrel; likely the game's own phone
    video start). Next: a profiled run at the slow spots (BOTS_DRAW_PROFILE=1, note where), then the per-draw costs
    there (constants ~2.5-3.3 ms, descriptors ~1.6-1.9, record ~1.2-1.4 at 16k draws) or extended dynamic state.
  - **Train car gaps at 60 FPS fixed (28 Nov 14:04, src/traversal_fix.cpp, works, user):** mission 10's jumps
    between cars (wall move along the car's side, traversal type 5, then a mantle, type 3) dropped Bond onto the
    tracks above 30 FPS: the mantle ended at the same point every time just before the gap (qos_237, 60 FPS) where at
    30 it carried on across (qos_238). sub_82157A28 is Pmove (r3 pmove: +0 ps, +4 cmd serverTime; steps of up to 66
    ms through PmoveSingle sub_82156E88; also run by client prediction). --traversal_fix (on): during wall/mantle
    moves (ps pm_flags +12 & 8, type +2260 3 or 5) a call with under 33 ms to run moves nothing (serverTime set to
    commandTime for the call), so those moves run in 33 ms steps as at 30 FPS. --traversal_log (off) logs pm_flags /
    traversal / falling changes with origin (+32) and velocity (+44). Type names at 0x825E65D0 (none, balance,
    climb, mantle, transition, wall); sub-types (beam, ladder, ledge, pipe...) at 0x825E65EC. Not committed yet;
    the old src/traversal_log.cpp on the PC is unused (delete). Real cause inside the mantle code not found.
    **Holds at 90 FPS (user, 28 Nov 22:29):** the mission 10 mantle across the gap works at 90; 120 not reported.
  - **0117 A/B done (28 Nov 17:05, qos_247 on / qos_248 off, mission 10, profiler on): no gain, stays off.**
    Busy windows (>= 7,000 draws): 0.953 vs 0.930 us/draw in draws, pipeline 0.063 vs 0.058, record 0.098 vs
    0.095; pipelines warmed 4,401 vs 4,459 (58 fewer: the game rarely pairs the same shaders with different
    cull/depth/stencil). Code kept, off by default (BOTS_GFX_DYNAMIC_STATE=1). Closed.
  - **Phone hitch skipped (user, 17:11):** not noticed in play; left on the list, low priority.
  - **Mission 2 rooftop: can't reproduce (28 Nov 18:23).** Tracy (--tracy, src/qos_app.h: the SDK never started
    the profiler; viewer 0.13.1, run as admin for sampling): main thread mostly game frame code; hottest guest
    functions are CPU vertex skinning (sub_825A68F8 -> sub_825A65A0 -> sub_825A59A0/5B98/5DF8/60B0, bone blend +
    2-10-10-10 normal unpack/repack). src/skin_profile.cpp (--skin_profile): 1.2-4.6 ms a frame total, split evenly
    over three JQ Worker threads, so not the rooftop limit; native skinning dropped. qos_252 rooftop at 60: game
    ~6-7 ms a frame (renderer waits 9-10 ms), vs 12-20 ms on 27 Nov (qos_223); not shader builds. Original report was
    uncapped: a --frame_rate=0 check would settle it.
  - **Ultrawide plan (user, 28 Nov 22:43; parked 23:49, 21:9 only, 32:9 not wanted):** Skullburglar's widescreen.h
    (Bourne) has the renderer side: --aspect_ratio, the back buffer keeps 1280 wide and gets shorter (1280x548 for
    21:9), Hor+ (vertical FOV kept), UI stretched, native renderer only. For 007: (1) find how the engine builds the
    projection from cg_fov and the screen size (CoD4 engine: Hor+ like CoD4 PC, or Vert- from width/height; the zoom
    blend sub_82198A30 isn't it) and hook it to keep the vertical FOV if needed; (2) back buffer height and HUD
    placement hooks; (3) in-engine cutscenes render Hor+ at 21:9 (2.37:1, already wider than the bars' 80% crop of
    16:9 = 2.2:1); **decision: with an ultrawide aspect selected, the cutscene black bars are switched off
    automatically** (launcher forces --cutscene_letterbox=false and greys the option; the game ignores it at 21:9
    too), since bars at 21:9 would leave a ~3:1 strip; (4) pre-rendered Bink videos stay 16:9, pillarboxed (a
    zoom-to-fill option possible later); (5) watch every cutscene at 21:9 for off-camera actors or unfinished set
    edges; per-scene 16:9 fallback (narrow the camera, side bars) if any look wrong.
    **Launcher design (user, 28 Nov 22:47):** Display tab "Screen ratio": a toggle button group 16:9 (default) /
    21:9. It switches both resolution lists: 16:9 shows the 16:9 output resolutions (720p, 1080p, 1440p, 4K) and
    render resolutions (1280x720, 2560x1440, 3840x2160) and the "Black bars in in-game cutscenes" option; 21:9 shows
    only ultrawide sizes: output 2560x1080 (2.37:1), 3440x1440 (2.39:1), 3840x1600 (2.4:1) (user, 22:50); the game's
    back buffer stays 1280 wide and its height follows the chosen output's shape (about 540, 536, 533 rows; the exact
    height may need rounding for EDRAM tiles), render resolutions = 1x/2x/3x that; and it hides the bars option, with
    the bars off (--cutscene_letterbox=false forced).
    **Sizes worked out (28 Nov 22:55):** 2560x1080 -> game frame 1280x540 (2x = 2560x1080, one rendered pixel per
    screen pixel; 3x = 3840x1620). Resolves align to 8 rows (native Resolve: x0 &= ~7 ...) and EDRAM tiles are 16
    rows, so 540 may have to become 544 (2x = 2560x1088: crop 4 rows top and bottom rather than scale). 3440x1440 ->
    1280x536 (a multiple of 8); 3840x1600 -> 1280x533, rounded to 536.
    **First build (28 Nov 23:00, src/widescreen.cpp, on the PC, not committed; --screen_ratio=2560x1080,
    --screen_ratio_height=N test override):** hooks sub_8256F478 (display setup struct: +8/+12 scene 1024x608, +16/+20
    back buffer 1280x720, +0 widescreen byte) -> back buffer 1280x540, scene 1024x456; sub_8256F110 (copies it to
    vidConfig 0x841ED128: +0/+4 scene, +8/+12 display, +32 aspectRatioWindow = 16/9 constant 0x820AA68C or 4/3,
    +36 scene pixel aspect, +40 display pixel aspect) -> +32 = 1280/540, +36/+40 recomputed. letterbox.cpp: bars
    forced off while wide (BarsOn()). **Works (user screenshots 23:05):** gameplay fills 2.37:1, Hor+ (more at the
    sides, proportions right); Scaleform menus (pause) stay 16:9 centred; native renderer presents the wide frame at
    its own shape. **Left: HUD stretched** (stance figure, ammo, "Cover" prompt; sometimes too wide at the far left,
    sometimes tall and thin further in). HUD layout = CoD4 ScreenPlacement, set up by sub_821C1318 (r3 scrPlace,
    f1-f4 x y w h; +0 scaleVirtualToReal[0] = (h*4/3 / cls.vidConfig.aspectRatioDisplayPixel)/640, +4 = h/480,
    +8 scaleVirtualToFull[0] = w/640, +12 = h/480, +16/+20 real-to-virtual, +44/+48 w/h, +68 (w - 4:3 width)/2);
    wrappers sub_821C1418 / sub_821C1488 (safe area), called from sub_821BCB18 for the three placements at
    0x828A1708, 0x828A1758, 0x828A17A8; cls at 0x82819878 (+324 vidConfig copy via sub_8256FF70). Next: 16:9
    reference screenshots of the same HUD states, then find the rectangle placement (ScrPlace_ApplyRect: maybe
    inlined) and map everything but full-width overlays into a centred 16:9 area with 16:9's scales.
    **User (23:08):** HUD in a centred 16:9 area (confirmed); **opening splash videos are stretched** at 21:9 (Bink
    logos: drawn full width): pre-rendered videos must be pillarboxed (16:9 in the middle, black sides). So in the HUD
    rule, video quads are the exception to "full-width overlays stretch": find the cinematic draw (CoD4-style
    R_Cinematic / the video's full-screen quad) and give it the centred 16:9 rectangle.
    Switching back to 16:9 shows the bars option again with the player's saved choice.
    **Parked (user, 28 Nov 23:49), state on the PC (src/widescreen.cpp, letterbox.cpp, CMakeLists; not committed):**
    - **Splash/pre-rendered videos pillarboxed: works (user 23:33).** sub_82566A48 draws the full-screen video
      (CoD4-style: top/bottom bars when vidConfig +32 < 16/9 with the white material rg+6544 = 0x841ECF78 and black
      0x82049A90, then one stretch pic of the movie, material rg+6680); hooked: while it runs, sub_82570C08
      (R_AddCmdDrawStretchPic: f1-f8 x y w h s0 t0 s1 t1, color pointer at caller r1+84, material r1+92) draws the
      movie h*16/9 wide in the middle plus two black side bars.
    - **CoD ScreenPlacement boxed (no visible change on the Scaleform HUD):** sub_821C1318 hooked for the three
      placements: set up with x = 160, w = 960, then +68 += 160 and +44 = 1280; sub_821C1710 (ApplyRect: r4-r7 ->
      x y w h, r8 horz, r9 vert; aligns 0 4:3-centred +68, 1 left +52, 2 centre +44/2, 3 right +60, 4 full w/640,
      5 none, 6 to640, 7 safe centre) and sub_821C1570 (ApplyX, r5 align) move align 4 into the box unless the rect
      spans the whole 640. Only engine-drawn bits use it (compass, crosshair, prompts).
    - **Most UI is Scaleform (GFx 2.x):** HUD 'cm_ig_hud', objective banner 'sp_ig_obtext_ws', pause/phone
      probably 'cm_ig', front end 'cmfrontend'. Movies table *0x83A28550 (count at +0, entries 0x284 from +4: +0
      short name, +520/+524 stage size, +552 GFxMovieView, +556 def). Each movie is drawn by sub_82589B08 (render
      command via 0x82589CA0 / table 0x820DAEB8; r3 entry, r4-r7 left top width height; builds a GViewport at
      r1+80 with buffer size from 0x841ED170 +4/+8, Scale/AspectRatio 1.0; vtable +80 SetViewport, +124
      SetBackgroundAlpha, +116 Display). Hooked to narrow full-width viewports to 160,0 960x540 and log each movie
      name once: **the hook runs (log) but nothing on screen moved** (ammo block, hint box, banner identical; ammo
      stays at the box's left edge with no margin vs 16:9 x 100/1280; loading bar at x 0). The loading screen
      isn't drawn through sub_82589B08 (no movie logged; picture already 16:9-centred, "LOADING..." bar at the far
      left, SKIP/RESUME inside). **Next:** a native trace of a HUD frame (trace-now, stderr to a file) to see the
      Scaleform draws' viewport and transforms: whether GFx/renderer ignores Viewport.Left/Width or the movies
      place things from somewhere else; then black sides for full-screen menus (pause, lockpick show the 3D world
      at the sides; at 16:9 they cover the screen), maybe via SetBackgroundAlpha with a full viewport.
  - **HUD and compass switches: PARKED (user, 29 Nov 00:37).** Taken out of CMakeLists and the launcher; src/hud.cpp
    (second version, never run) left on the PC untracked: don't commit it (delete, or keep for later). Was
    (29 Nov 00:35, src/hud.cpp + launcher):
    user: keep button prompts and tutorial hints; compass its own switch (on by default); objective banner kept.
    First version skipped displaying the Scaleform movie 'cm_ig_hud': the HUD still showed (that movie is a 631-byte
    shell) and the render thread crashed right after (qos_294, crash-23900: sub_8257D100 reading guest 0x6 under
    sub_82589110/sub_8257AFF8): don't skip Scaleform displays. Second version: everything is the engine's owner-draws.
    CG_OwnerDraw sub_821887F8, jump table 0x8218889C (case = ID - 5), CoD4 IDs: 5 ammo count sub_821876C0, 6 ammo
    backdrop sub_82187558, 20 stance sub_82187EC8, 71 hold-breath hint sub_821867B0, 72 cursor hint sub_82184F78, 77
    cover hints sub_82186210, 81/82 weapon name sub_82187908/sub_82187A88, 97 dead quote sub_82186B90, 115 no-ammo
    messages sub_82186EC8, 116/117 sub_82183AA8/sub_821839C8 (weapon icon / clip bar?), 149-177 compass, 178/179
    phone, 193 balance. --hud=false: 5, 6, 20, 81, 82, 116, 117 return early. --compass=false: the ten compass
    functions that call sub_8216BE00 (C120, C5F0, C8C0, CB70, CDF0, D060, D368, D568, D7A8, E318). In the first
    run the log showed "compass hidden" (whether it disappeared: ask). cg_drawHUD (0x82769FEC) not used: CG_OwnerDraw
    returns at once when it's 0 (prompts too). Launcher Display: "HUD" and "Compass" switches (translated).
  - **Aim assist in the launcher (29 Nov 00:25, src/aim_assist.cpp + launcher, written to the PC, not built or
    run):** the game's Options menu has Target Follow (aim_lockon_enabled, ptr 0x8263FB74, default 0), Target Stick
    (aim_slowdown_enabled, 0x8263FB38, default 1), Target Snap (aim_autoaim_enabled, 0x8263FB6C, default 1), plus
    Crosshair (cg_drawcrosshair); saved with the profile (onCloseSetDvar in the front end movies). User: keyboard and
    mouse get only Target Snap, controllers all three, set in the launcher. Launcher Controls: controller section
    "Aim assist" (Target Follow off, Target Stick on, Target Snap on: aim_follow/aim_stick/aim_snap) and keyboard
    section "Aim assist" (Target Snap on: kbm_aim_snap); passed as --aim_target_follow/stick/snap (1/0; -1 = the
    game's, the default without the launcher). The Com_Frame hook holds each dvar at its value, so the in-game
    switches follow the launcher; with --mnk_mode Follow and Stick held at 0 (--kbm_aim_assist_snap_only, on). Log
    "aim assist: ... set to N".
  - **Skip intro (29 Nov 00:15, src/skip_intro.cpp; works, user 00:13; for 0.2.4; user: keep the legal
    screen, skip only the logos):** intro = legal screen "splegal" (shown while com_introPlayed, ptr 0x83375324, is
    0; first screen picked in sub_823D2098), then menus.legalScreenNextScreenOverride (front end ActionScript; dvar
    ui_screenAfterLegalOverride 0/1/2) goes to cmpressstart running `cinematic atvi_treyarch; setdvar nextmap
    "cinematic mgm"`. At a video's end sub_821AF7B8 stops it; atvi_treyarch played past frame 249 (sub_82566710)
    queues `cinematic treyarch_logo; set nextmap cinematic mgm`, else it runs/clears nextmap (dvar 0x83374184). So
    Activision -> Treyarch -> MGM -> Press Start. Video start = sub_82566580 (r3 name; state 0x841E56A0: +256 name,
    +772 flags, +776 request, +777 ended, read by sub_82566BA8). --skip_intro (default off): for atvi_treyarch,
    treyarch_logo and mgm the hook doesn't start the video, writes the name and sets +772 0, +776 0, +777 1, so the
    next frame stops it as ended and the chain moves on. Log "skip intro: <name> skipped" (expect atvi_treyarch and
    mgm). Launcher Game files "Skip intro" switch (+ note, translated). First version (com_introPlayed set, which
    skipped the legal screen too) replaced.
  - **Decal z-fighting (28 Nov 21:24, native 0120-decal-depth-slack; for 0.2.4, not committed):** both renderers
    flicker (Xenos too). Boiler-room stickers (zfight-trace.txt): quads on the wall's plane, depth GEQUAL, no depth
    write, no polygon offset (scm 00018006: offset bits 0x1800 off), so BOTS_GFX_DEPTH_BIAS_SCALE had nothing to
    scale. The guest depth is D24FS8 (20-bit mantissa): wall and sticker round to the same value and GEQUAL passes;
    host D32_SFLOAT keeps their tiny difference. 0120: D24FS8 draws with depth test on, write off, GEQUAL/GREATER
    (or LEQUAL/LESS) and no guest bias get a constant bias of 8 float32 steps (one float24 step) towards passing.
    BOTS_GFX_DECAL_DEPTH_SLACK=n (0 off). **Works on the boiler-room level (user).**
    **Not fixed, parked (user 21:41: "unless someone complains"):** coplanar level geometry that writes depth itself,
    e.g. the security room's sticky notes on shelves/desk (zfight-trace2.txt: dc E6, mode 4, no bias). Nearly all
    of 007's colour draws write depth with GEQUAL (no depth prepass); on the Xbox both round to the same float24
    value and the later draw wins; a bias can't help (both draws would shift). Real fix: round written depth to
    float24 in the pixel shader (SDK's kFloat24Rounding, which assumes Xenia's host [0, 0.5] depth range: needs an
    SDK patch for the native renderer's [0, 1]; depth-only draws need a pass-through pixel shader; costs early-Z, so a
    launcher option). Xenia/Xenos show the same flicker by default.
  - **See-through letterbox bars above 720p fixed (28 Nov 20:44, native 0119-plain-upscale-pixels, works, user;
    for 0.2.4, not committed):** with --cutscene_letterbox (launcher "Black bars in in-game cutscenes") at render
    scale 2 the Bolivia intro ("Oruro Province", an in-engine 3D intro, not a Bink video) and other letterboxed
    cutscenes showed only the two thin blue border lines, the scene running on behind them (Xbox and the Xenos
    renderer: solid black bars, checked against a YouTube capture). The game composes the letterbox in its 2x MSAA
    3D view surface (base 0x48, 1024x608 pixels): a black fill (1x1 texture 05E23000, opaque), the scene copied into
    rows 60.8-547.2 with texcoords 0.1-0.9 (vs B4A1C67978D074E5, ps 6E57A6E305D5D69A), then four 2-pixel border
    quads (1x1 texture 05E22000 times vertex colour). Plain upscale (0023) compared the copy's source (2048x1216 host)
    with the draw's area in samples (2048x2432: MSAA targets are drawn supersampled), took it for a stretch and
    blitted the whole view over the whole surface, wiping out the black fill. 0119 divides the area by the sample
    grid first; the 608 -> 720 and 1024 -> 1280 stretches (1x targets) are unchanged. The default (bars off) was
    never affected: letterbox.cpp keeps the view full height. Earlier notes blaming a depth-clear transfer and
    "fine at scale 1" were wrong. Native 0118-plain-upscale-trace (diagnostic, kept): trace-now extras: every plain
    upscale candidate, vertices/indices of screen quads and 2D batches, 1x1 texels, BOTS_TRACE_PROBE=x,y (a pixel
    read back after every draw and at present) and trace-present.ppm (the shown image). **Trace trap:** switching to
    the Command Prompt to type trace-now pauses videos and cutscenes (SKIP/RESUME screen over a dark world map), so
    every such trace catches the pause screen; trigger it with a delay instead (timeout /t 8 /nobreak >nul & type nul
    > "%USERPROFILE%\source\repos\007qol\out\build\win-amd64-relwithdebinfo\trace-now") and click back into
    the game.
  - **Shader refs from the full playthrough (28 Nov 18:00; committed 166a80e, 20:48, 937 KB; `check` not run):** ff_shader_refs.py index on the PC's
    manifest (~4,400 pipelines) with --keep and --cover -> pipelines/415607FF.refs for 0.2.4 (installer ships the
    folder; existing installs rebuild only new shaders). Needs numpy on the PC.
  - **SMAA works (user A/B screenshots 29 Nov 14:50, Siena market, 4K):** handrail edges smooth like FXAA, textures
    as sharp as no AA, HUD text crisp (FXAA ragged). Launcher Display "Anti-aliasing": Off / SMAA / FXAA
    (BOTS_GFX_SMAA=1 for SMAA, 0 otherwise; launcher, not committed). "FXAA (strong)" dropped (user, 14:59): a saved
    choice becomes FXAA; the renderer still takes BOTS_GFX_FXAA=2. Note: the present pass's FXAA only runs when the
    render size equals the output size; SMAA runs at any ratio. Left: cost A/B (BOTS_DRAW_PROFILE=1), a
    cutscene and a dark scene.
  - **SMAA session 1 (29 Nov 13:10, native 0121-smaa, on the PC; for 0.2.5):** BOTS_GFX_SMAA=1 (high) / low /
    medium / ultra. present.cpp: InitSmaa (3 pipelines from the reference SMAA.hlsl via SMAA_CUSTOM_SL: every texture
    a sampler2DArray at layer 0, offsets added to coordinates since the renderer's glslang limits allow no texel
    offsets; RT metrics push constant; VS parts run in the FS from gl_FragCoord; area/search textures uploaded once)
    and Smaa(source): edges R8G8 (cleared, luma edge detection discards), weights R8G8B8A8 (cleared; search texture
    point sampled), blend into A2B10G10R10 that the present pass reads instead of the front buffer; FXAA skipped while
    on. smaa_data.h: SMAA.hlsl in raw-string pieces < 15 KB (MSVC literal limit) + AreaTex/SearchTex RLE (0 byte +
    run length) as hex; decoding checked byte-exact in the cloud. All three passes x four presets compiled with
    glslangValidator using the renderer's resource limits (cloud /tmp/glslang build, renderer.conf). Fails safe:
    "gfx native: SMAA off: ..." and the plain present. Log "gfx native: SMAA 1x (HIGH preset)". Next: build_native +
    game build, A/B screenshots vs FXAA and off (same spot: geometry edges, foliage, HUD text), cost with
    BOTS_DRAW_PROFILE.
  - **To do: SMAA (user, 29 Nov 00:40; start when fresh), est. 1-2 sessions + 1 optional:** SMAA 1x only (T2x needs
    motion vectors, S2x real MSAA). FXAA today is one step inside the present shader (present.cpp kPresentShader,
    BOTS_GFX_FXAA, GLSL compiled at run time with glslang). SMAA = 3 passes (edges RG8, blend weights RGBA8,
    neighbourhood blend) + AreaTex/SearchTex (iryoku/smaa, MIT, data headers; SMAA.hlsl has a GLSL mode). Session 1:
    SMAA before present, BOTS_GFX_SMAA=1 + presets, A/B vs FXAA. Session 2: fixes (gamma, render scale), launcher
    "Anti-aliasing" choice, cost (expect < 1 ms at 4K on a 4080), SDK bundle. Optional 3: run it on the 3D view before
    the HUD (at the game's stretch draw, as plain upscale finds it) so HUD text stays sharp (FXAA softens it today).
  - **0.2.3 released (user, 28 Nov ~15:10).** Queue for 0.2.4 below.
    **0.2.4 list (29 Nov 00:15, user):** native 0119 (see-through bars above 720p), 0120 (decal z-fighting), 0118
    trace extras, mission 11 cutscene camera (letterbox.cpp), shader refs, README "Playing at 60 FPS", **Skip intro**
    (src/skip_intro.cpp + launcher switch; works, user 00:13) and **DLC Remove / Add back** (dlc_folder.cpp +
    launcher; not tested yet). Not in 0.2.4: ultrawide (parked; widescreen.cpp is inert without --screen_ratio).
    **Aim assist (launcher Controls) ships in 0.2.4 untested (user, 29 Nov 12:31): players test it.** Release notes
    should ask for feedback: do the game's Options switches match the launcher; does Target Snap work with the mouse
    (if not, drop the keyboard switch); and say the launcher's values now replace changes made in the game's Options.
    Single player only (multiplayer has no aim assist hook yet).
  - **Release 0.2.5 prepared (30 Nov 19:35, user: "ready to compile and release for linux and windows"):**
    QOS_RELEASE, launcher VERSION and GAME_VERSION 0.2.5 (installs rebuild), SDK bundle qos15 (SDK own36, native to
    0122), notes docs/releases/0.2.5.md (first Linux release). Windows built and published by the user (build_native,
    game, build_installer, gh release create v0.2.5 with QuantumOfSolace.exe); the tag starts .github/workflows/linux.yml,
    which builds Linux on GitHub and adds QuantumOfSolace-linux-x86_64(.tar.gz) to the same release. The Linux workflow's
    first run: if it fails, the Windows release stands and Linux follows from a rerun.
    **First Linux run failed (30 Nov 19:45, run 46383406322, workflow_dispatch):** SDK build stopped at FidelityFX's
    shader step: _deps/fidelityfx-src/sdk/tools/binary_store/FidelityFX_SC.exe "Permission denied" (a Windows-only
    shader compiler). Bourne's Linux build has FidelityFX off too. tools/build_sdk.sh now passes
    REXGLUE_ENABLE_FIDELITYFX=${FIDELITYFX:-OFF}; the launcher hides Upscaling on Linux and writes present_effect
    bilinear there. Rerun the workflow by hand before publishing; later failures may follow (first Linux build of
    our 35 SDK + 122 renderer patches).
    **Second run passed (run 46385034808, 11 min, on 5386956). 0.2.5 released (user, 30 Nov 20:07):** GitHub v0.2.5,
    latest, with QuantumOfSolace.exe and QuantumOfSolace-linux-x86_64; the tag's own Linux run (46387557048) adds
    QuantumOfSolace-linux-x86_64.tar.gz (it was missing right after publishing). Linux is untested on a real Linux PC.
  - **0.2.6 prepared (1 Dec, user: "carry over the sdk fixes to 007 first so it can be pushed out tonight"):** the
    SDK fixes from Bourne 0.3.9 (its GitHub issue 24). SDK 0036-config-save-escape (the debug menu's Save to config
    wrote strings unescaped: Windows paths such as log_file made qos.toml unparseable, so every setting in it was
    ignored; values from the command line / environment are no longer saved), 0037-fidelityfx-delay-load (rexruntime
    delay-loads amd_fidelityfx_dx12*.dll: only fsr2/fsr3 use it, falling back to fsr without it;
    rexglue_setup_target copies it unless REXGLUE_COPY_FIDELITYFX OFF), Skullburglar 0031 ("Too few processor
    cores" logged once) in PATCHES (bat and sh). OWN_PATCHES own37, bundle qos16 (win and linux). CMakeLists (SP and
    MP) set REXGLUE_COPY_FIDELITYFX OFF when the SDK has it, and remove the FidelityFX and Xenos DLLs left in the
    game folders. Launcher: repair_toml_line fixes qos.toml / qosmp.toml lines already broken that way before each
    sync. QOS_RELEASE, VERSION, GAME_VERSION 0.2.6; notes docs/releases/0.2.6.md. Checked in the cloud: SDK patches
    apply on v0.10.1 + Skullburglar's set (with 0031) + 0001-0037; the repair round-trips a broken file. Tested in
    Bourne (same patches): debug-menu save sticks, FSR / CAS / fsr3 fallback, dumpbin shows the delay load.
    **Also in 0.2.6 (user, 18:14): Bourne's Audio tab** (after Graphics): Game language moved there from Game files
    (its trace_add for _game_language_changed moved with it, from the Display page), and Audio buffer Normal / Large /
    Largest (AUDIO_BUFFER, audio_maxqframes 8 / 16 / 32 in game_cvars, so qos.toml and qosmp.toml). Translations
    copied from Bourne's launcher_text.py.
    **0.2.6 released (GitHub v0.2.6, 1 Dec 18:36).**
  - **0.2.7 (2 Dec, released GitHub v0.2.7 18:42; recorded here 2 Dec 20:40 from the commits):** fixes from Bourne
    0.3.10 (8d6be25): launcher: a setting set back to its default in the debug menu stays; settings one launcher
    option sets are written together; a launcher setting clicked since the last Play is written even if set back to
    the same value; a note under each setting qos.toml overrides, and "Use the launcher's settings" (Game files) for
    qos.toml and qosmp.toml; a warning when qos.exe isn't the build this install made (qos.exe carries its release:
    src/version_log.cpp). Installer: updates skip the second code generation and configure from scratch only when the
    compiler changed (SP and MP); asks before installing inside another install or into a long path; logs CPU and RAM.
    Game: logs CPU, cores, threads and RAM at start. Version and notes docs/releases/0.2.7.md (48ca6be). No SDK change:
    bundle stays qos16 (own37).
    **Release workflow (e3fc4f5, after 0.2.7, as Bourne's):** .github/workflows/launcher.yml: a v* tag builds
    QuantumOfSolace.exe on GitHub's Windows machines from the tagged commit, with the SDK bundle taken from the "sdk"
    release (each bundle uploaded there once when the SDK changes), and makes a DRAFT release with
    docs/releases/<version>.md; linux.yml adds its files to that draft with gh release upload (own job). Publish:
    gh release edit <tag> --draft=false --latest. build_installer.bat takes a ready-made bundle in SDK_ZIP. Steps in
    installer/README.md. **Next release: push the version commit and the tag, wait for both workflows, check the
    draft, publish** (no local installer build needed).
    **Above-30 FPS progression (user, 2 Dec 20:37): treated as fixed** (balance beams, train jumps; playthrough at 60,
    train at 90; quick kills use ms windows). Not checked: button mashing, stick moves, lock picking at 90/120. Next
    release notes: drop the "scripted moments may get stuck above 30 FPS" known issue; ask instead for reports of
    anything that sticks only above 60 (90 and 120 stay experimental).
  - **0.2.4 released (GitHub v0.2.4, 29 Nov 12:38).** **0.2.5 queue (user, 14:43):** SMAA (native 0121, once tested),
    1080p render resolution and black text on selected launcher buttons (both launcher, written after 0.2.4 was
    published; uncommitted).
    **Cheats go into 0.2.5 too (user, 30 Nov 07:46):** the Cheats tab (no death, god mode, infinite ammo, enemies
    ignore you; works) and the no-clip / slow motion hotkeys (SDK 0033, not yet tested). The 0.2.5 SDK bundle is
    qos15 (SDK own34, native to 0121).
  - **Last save's mission in the launcher (29 Nov 15:15, launcher, on the PC, not committed; for 0.2.5):** the save
    file (<user data>\<profile>\415607FF\00000001\savegame.svg\savegame.svg) starts with the CoD4 SaveHeader,
    big-endian: map name at 0x20 (256), build string 0x120, campaign 0x1A0 ("american"), description 0x2E0 ("Start
    Level Save"), file name 0x3E0, health 0x420, skill 0x424 (g_gameskill 0-3: New Recruit, Field Operative, Agent,
    007; 0 read from the user's New Recruit? save, to confirm), qtime 0x42C, body size 0x450. The XCONTENT name is
    always "James Bond Save Game". Map names and titles: the XEX's Live presence table at image 0x4BD80 (0x24
    stride, context id at +0x20) with the presence strings in each language (siena_rooftops id 0x11 has none: "Siena
    Rooftops" is its own string). Launcher: read_save_header + MISSIONS / DIFFICULTIES; Saves tab columns Mission,
    Difficulty, Last saved, Size (Save name and Folder dropped); a bold "Last save: <mission> · <difficulty> ·
    <date>" line above the status line, refreshed when the launcher regains focus. Strings in launcher_text.py.
  - **Launcher language buttons (29 Nov 15:25, launcher, on the PC, not committed; for 0.2.5; user: "very nice"):**
    the header's drop-down is a toggle button group Game | EN | DE | FR | ES | IT (_buttons got a width argument,
    5 here); "Game" = the old "same". The "Translated by AI" note moved to the right end of the "Last save" line.
    The installer's first screen still has the drop-down.
  - **Multiplayer on its own (29 Nov 15:35-15:50, written to the PC, not built or run; for 0.2.5):** launcher footer
    "Play SP" | "Play MP" (user; was one Play; the Multiplayer tab's note says what Play MP does). Play MP starts
    qosmp.exe with mp_args + --mp_only=true. mp/src/relaunch_log.cpp: cvar mp_only; leaving multiplayer
    (sub_82372B60 "default.xex") then skips title_switch::Start, so the launch just ends the process (log "leaving
    multiplayer started on its own"). A Sys_Error restart keeps the flag (title_switch copies the command line); MP
    from SP's MULTIPLAYER item never has it. The MP menu's way-back item keeps its text.
  - **Back from multiplayer skips the whole intro (29 Nov 15:50; works, user 16:19, "works better" than going to the
    main menu; Play MP / --mp_only works too, logs 15:42/15:49):** src/title_switch.h, MP -> SP
    adds --no_intro=true (any --no_intro dropped first). src/skip_intro.cpp: --no_intro skips the logo videos (as
    --skip_intro) and, hooking sub_823D2098 (front end start, picks the first screen), sets com_introPlayed's value
    (dvar ptr 0x83375324, +12) to 1 first, so the front end opens on Press Start (log "legal screen skipped").
    Check: after coming back, loading a save and the profile settings still work (the legal screen's exit runs
    xsigninandselsavelegal / updatedvarsfromprofile in the movies; Press Start should sign in as after a level).
    MP's own addresses for later: video start sub_824D4820, cinematic state 0x854FFF78, com_introPlayed ptr
    0x83A678E4 (MP's Com_Init sets it to 1 unless launch data has a message).
  - **Launcher translations filled in (29 Nov 16:25; user: the shader cache buttons weren't translated):** a scan of
    every tr()/note/setting_name/_toggle/_choice/_button_stack string in qos_launcher.py and qos_installer.py against
    launcher_text.TEXT found 23 without a translation (Clear and rebuild, Save settings, V-sync, Upscaling, Controller
    vibration, Invert mouse, several notes and messages): all added. The footer status line now says "Play SP or Play
    MP" (its existing translated key). Rerun that scan after adding strings.
  - **Cheats (30 Nov 07:00, src/cheats.cpp + launcher, works, user 30 Nov 06:58):** the engine's own, set
    directly (sv_cheats untouched). No death: g_player_nodeath (int dvar kept for the final build, "no death (like
    demigod)"; pointer 0x82D09BCC, registered in sub_8223B9F0; G_Damage sub_82232EF8 reads it by name at 0x8223366C
    and keeps health (gentity +380) >= 1). God mode / notarget: player gentity (g_entities 0x82B5CC58, entity 0,
    gclient +316 non-zero in a level) flags +360 |= 1 / |= 4 (Cmd_God_f sub_822311A0 xori 1, GAME_GODMODE_ON;
    notarget sub_822312B0 xori 4; CheatsOk sub_82230788 reads sv_cheats ptr 0x82CC8A8C). Infinite ammo:
    player_sustainAmmo (bool, ptr 0x8264C07C). Held every frame from the Com_Frame hook; switching one off clears only
    what cheats.cpp set. Achievements: the game's award function sub_82305E30 (r3 id; it already returns early while
    mis_cheat is set; XUserWriteAchievements = sub_82423E08, XGI 0x000B0008) is hooked to return while any cheat is
    on (log "achievement N not awarded"). Cvars --cheat_no_death / --cheat_god_mode / --cheat_infinite_ammo /
    --cheat_notarget; launcher Game files "Cheats" (rows 13-18, translated). Also found: other engine cheats (noclip,
    ufo, give, take, timescale, g_speed, jump_height) need sv_cheats + Cbuf_AddText (sub_82298750) and keys; the
    game's own mission unlock (mis_cheat dvar ptr via sub_822C7C78, "Set when level unlock cheat is performed"; the
    front end's new game runs "mis_cheat 0") and the extras' script dvars cheat_points / cheat_items_set1/2: not
    started. Test: each switch in a level (take damage, ammo count, enemies' reaction), after a checkpoint reload,
    switch off mid-session via a new launch, and that an achievement is logged as not awarded.
    **Own tab (30 Nov 07:05, user):** launcher "Cheats" tab between Controls and Multiplayer (was the bottom of
    Game files), a note per switch plus one at the top (single player only, no achievements). Launcher only.
    **No-clip and slow motion hotkeys (30 Nov 07:45, user: launcher switch + in-game hotkey; written, not built):**
    src/cheats.cpp. --cheat_noclip: F5 or both sticks clicked together toggle the gclient int at +0x8B4C (what the
    "noclip" client command sub_82231338 flips; "ufo" is +0x8B50, sub_822313D0), held while on, with the game's own
    message (va sub_822EBA78 'print "%s"' 0x820264E8 + GAME_NOCLIPON 0x82013464 / OFF 0x82013474, sent with
    SV_GameSendServerCommand sub_822C1F50 to client 0, as the command does; called from the Com_Frame hook with ctx
    saved/restored; unknown whether it shows on screen). --cheat_slow_motion: F6 or D-pad right (spare: left and right
    both change grenade type) hold timescale (float dvar ptr 0x83374180, range 0.001-1000) at
    --cheat_slow_motion_speed (launcher 50% / 25%), 1 once when off. Hotkeys only in a level with no UI key catcher
    (0x82809ADC & 16: menus and the phone). Pad: cheats::OnPad from menu_quit.cpp's XInputGetState hook (user 0)
    toggles on the press and takes the buttons away from the game while used. Keys: new SDK patch 0033-mnk-key-down
    (rex::input::mnk::KeyDown(vk), atomic copy of the driver's key state; keyboard and mouse mode only), OWN_PATCHES
    own34: needs build_native. Both count as cheats (achievements blocked while the switch is on). Launcher Cheats tab
    "Hotkeys" section. Unlock missions / extras: dropped (user, 30 Nov: not worth it; mission_unlock_cheat command
    sub_822C7D38 raises mis_01 (dvar ptr 0x83725114, int 0-20) to 9; mis_cheat ptr 0x8372510C blocks achievements and
    stats; cheat_points / cheat_items_set1/2 registered in sub_821BDFB0). Next SDK bundle: qos15.
    **Slow motion is one choice (30 Nov 19:30, user):** Cheats tab "Slow motion" Off (default) / 25% / 50% (settings
    key slow_motion: Off / Quarter speed / Half speed) replaces the switch + "Slow motion speed"; anything but Off
    passes --cheat_slow_motion=true and the speed. Old settings (cheat_slow_motion + slow_motion_speed) migrate in
    load_settings. Launcher only.
  - **Linux build (29 Nov 20:10-20:40, user: "github will do the compiling"; written, not committed or run):**
    GitHub Actions builds the SDK + native renderer and the Linux launcher/installer; the installer recompiles the
    game on the player's PC (as on Windows). Files: `tools/build_sdk.sh` (build_sdk.bat + build_native.bat for Linux:
    SDK v0.10.1, Skullburglar 67aacb2 patches, tools/sdk-patches, native-plugin/patches; preset linux-amd64, Vulkan +
    native plugin by default (TBC_NATIVE=0 off), FidelityFX on (turns itself off without glslang), configs
    RelWithDebInfo + Release (rexglue tool is Release-only)); `installer/build_installer.sh` (payload as the .bat, SDK
    packed as rexglue-sdk-0.10.1-qos14-linux-amd64.tar.gz (zip loses exec bits), PyInstaller onefile
    dist/QuantumOfSolace, icon.png made from icon.ico); `.github/workflows/linux.yml` (ubuntu:22.04 container for
    glibc 2.35, clang 20 via apt.llvm.org, LunarG vulkan-sdk, g++-13 PPA, Kitware cmake, the SDK CI's library list,
    sccache; workflow_dispatch + v* tags; artifact + release assets QuantumOfSolace-linux-x86_64 (launcher's update
    file, UPDATE_ASSET) and .tar.gz with docs/linux.md); `docs/linux.md` (players).
    Game code: src/title_switch.h POSIX Start (args from /proc/self/cmdline, /proc/self/exe, qos/qosmp, fork + setsid
    + chdir + execv; --mp_extra_args split on spaces keeping "quoted parts"; tested in the cloud with a fake qosmp);
    mp/src/relaunch_log.cpp launch data in $TMPDIR or /tmp; CMakeLists (SP + MP): Linux plugin
    lib/librexgpu-native[rd].so, and librexruntime / libTracyClient / libamd_fidelityfx_vk copied beside the program
    (the SDK stages them on Windows/macOS only; rpath is $ORIGIN).
    Installer/launcher (qos_installer.py, qos_launcher.py): IS_WINDOWS, PRESET linux-amd64-relwithdebinfo,
    exe_name(), plugin_glob(), open_path() (xdg-open), desktop_dir() (xdg-user-dir), data_home() (XDG_DATA_HOME or
    ~/.local/share: launcher home + default install dir + the SDK's user data root, so saves in ~/.local/share/qos),
    clean_env() (drops PyInstaller's LD_LIBRARY_PATH for the game and xdg-open). ensure_linux_tools: newest clang
    >= 18 (clang++-24..18, clang++), a C++23 <format> compile test (libstdc++ 13), cmake >= 3.25, ninja, pkg-config
    x11-xcb + wayland-client; missing -> InstallError with the apt/dnf/pacman/zypper command (no root installs).
    build_linux (codegen, configure with the found compilers, build; MP the same), make_launchers_linux (Play.sh,
    launcher copied beside the game, quantum-of-solace-pc.desktop in ~/.local/share/applications and the desktop,
    gio trusted). Window icon via iconphoto(icon.png). New strings translated.
    Unknowns until the first workflow run: whether Skullburglar's renderer + our 121 native patches and 32 SDK
    patches compile on Linux (patches were only ever built on Windows; 0021's prompts lookup beside the exe is
    Windows-only, the working folder covers it), the SDK's installed layout on Linux (bin/rexglue, lib/*.so names),
    Tk fonts (Segoe UI / Bahnschrift fall back to the system font: layout may need a look). Steam Deck not supported
    (read-only system, no build tools).
  - **Launcher wording and layout for the translations (29 Nov 16:25-16:43, launcher_text.py / qos_launcher.py, on
    the PC, not committed; user: "good"):** "Original" replaced in DE/FR/ES/IT (Standard / Estándar; longer texts
    reworded: "ursprünglich", "tel quel", "tal cual", "così com'è"); DE Defaults = "Standardwerte" (was
    "Standard"); Auto in every language (render threads were cut off in ES/IT). Footer buttons sized to their text
    (padx, no fixed width); "Close launcher when the game starts" moved to the right end of the status line (the
    translated buttons pushed it off the footer). Watch: the footer's width in Italian.
  - **Main menu straight after MP: CLOSED (user, 2 Dec 20:45): Press Start after leaving multiplayer (--no_intro, works)
    is the chosen alternative; not to be retried.** History: tried, crashed, reverted (29 Nov 16:00, user). Was: --no_intro_main_menu wrote
    "cmmainmenu" over the "cmpressstart" string (0x82047DA8, the 2nd argument of the front end start's vtable +72
    call in sub_823D2098) for that call, then Cbuf_AddText "xsigninandselsave; updatedvarsfromprofile; set
    ui_reachedIIS 3". Crash (crash-25676, 15:57): exactly the .rdata write: "guest access violation: write of guest
    0x82047DA8", page 82040000 protect 1 (read-only). Same run confirms --no_intro ("legal screen skipped"), MP -> SP
    passing --no_intro=true, and --mp_only ("leaving multiplayer started on its own ... closing", 15:42 and 15:49). A
    retry could unprotect that page for the call (the SDK heap's Protect) rather than drop the idea. Other
    first-screen cases in sub_823D2098: bool dvar ptr 0x83A1666C (set by sub_8223F178 when nextmap is "credits")
    and flag 0x83725B80 (sub_822CF3E8, back from an unlock_ map). skip_intro.cpp back to --no_intro only (Press
    Start). If retried: read the crash first; better to let Press Start open and send it the Accept itself.
  - **1080p render resolution (29 Nov 13:00, launcher, on the PC, not committed):** BOTS_GFX_RENDER_SCALE=1.5 checked
    by the user after the 0023/0014/0024/0025/0026 fixes: no problems (the old "whole steps only" note came from Eat
    Lead's launcher). Launcher render resolutions now 1280x720 / 1920x1080 / 2560x1440 / 3840x2160 (factor 1.5).
  - **Release 0.2.4 prepared (29 Nov 12:35, user: "compile and release as 0.2.4"):** QOS_RELEASE, launcher VERSION
    and GAME_VERSION 0.2.4 (installs rebuild), SDK bundle qos14 (native renderer to 0120, SDK own33), notes
    docs/releases/0.2.4.md (asks for aim assist and DLC removal feedback). The user builds (build_native, game,
    installer) and publishes with gh.
  - **Mission 11 cutscene camera with the bars off (28 Nov 15:56, fixed, works, user; for 0.2.4, not committed):**
    after the reception keypad the cutscene showed the wrong camera and Bond out of place: letterbox.cpp held
    r_pipMainMode at 0, but that cutscene frames its shot through the main PIP window. Now the window stays and only
    its crop goes: the script function animatePip (sub_82230440) sends "animatePip <time> <screen> <x> <y> <scalex>
    <scaley> <cropx> <cropy>" through SV_GameSendServerCommand (sub_822C1F50, r3 client, r4 text); while
    letterboxActive, a screen-1 command's scaley is rewritten to 1.000000 in place, and cg_pipmain_border (float,
    ptr 0x8276A078) is held at 0. Log "letterbox: cutscene view kept full height". Workaround in 0.2.3: launcher
    "Black bars in in-game cutscenes" on.
  - **Pistol LOD switching at wide FOV (28 Nov 15:05, fixed, works at 90, user):** the P99 view model switched
    between its detailed and simpler model frame to frame at --fov 90 (not at 65): the game scales LOD distances by
    the field of view and the gun sits at its first threshold. src/lod.cpp now multiplies r_lodScale by
    tan(32.5 deg) / tan(fov/2) (0.637 at 90), so every model keeps its FOV-65 detail. First blamed on 0117 (a dev
    run without --fov looked fine with BOTS_GFX_DYNAMIC_STATE=0): **0117 is innocent but went into 0.2.3 off by
    default (BOTS_GFX_DYNAMIC_STATE=1 on)**; to re-enable after an A/B at 60 FPS.
  - **Release 0.2.3 prepared (28 Nov 14:10, user):** QOS_RELEASE, launcher VERSION and GAME_VERSION 0.2.3 (installs
    rebuild), SDK bundle qos13 (native renderer to 0117, SDK own33), notes docs/releases/0.2.3.md. The user builds
    (build_native, game, installer) and publishes with gh.
  - **Playthrough complete (user, 28 Nov 16:47):** all 15 missions finished (11-15 on 0.2.3 at 60 FPS, FOV 90, with
    cutscene bars on after the mission 11 camera bug). Issues found on the way: train gaps (fixed 0.2.3), pistol LOD
    at wide FOV (fixed 0.2.3), mission 11 cutscene camera with bars off (fixed, for 0.2.4). qos_246 (missions 12-15):
    60 FPS held, ~200 ms hitch every time the phone opens with the blood_barrel video (9 in 40 min; phone opens
    without that video don't hitch): now the top performance item.
  - **Quick kills at high FPS (28 Nov 09:10):** the press windows are in ms (qk_diff_tweak_easy +500, norm +300,
    hard -100, xprt -150; picked by difficulty in sub_823866D0 around 0x82387030), so frame rate shouldn't matter.
    Not traced: ButtonMash, StickSwirl/StickSlap/StickToggle, lock picking (MechLock pins). Watch for these.
  - **Correction (28 Nov 09:23, user):** mission titles (location text) are not part of the load videos; the mission
    2 title is drawn by the game. The 25 Nov trace only showed a Bink video with alpha drawing at that moment.
    **Dropped (user, 28 Nov 22:16).** Was: curiosity, low priority: how the titles are drawn (script hud text or Scaleform) and whether their position can
    be moved; one trace while a title is on screen would tell.
  - **Playthrough (user, 28 Nov 09:25):** 7 of 15 levels played; the other 8 still to check (above-60 FPS breakage,
    keyboard prompts, z-fighting, see-through bars, slowdowns).
  12. **Rooftop slowdown, level 2 (user, 27 Nov 23:01):** dips into the 50s uncapped (and a few frames just under 60
      at 60) on the rooftop chase. Game-bound, not the renderer (qos_223: ~6 ms drawing, then 9-14 ms waiting for the
      game; the game thread needs 12-20 ms a frame there). Next: a Tracy capture there (TRACY_ON_DEMAND is built in;
      Tracy viewer on the PC) to see which game functions cost it (game logic, a hook of ours, or an emulated kernel
      call it waits on).
  11. (later) Xbox LIVE via Xenia Web Services (multiplayer to-do item 6 above: the SDK's Live calls - XSession create/
     search/join/leave, the XLIVEBASE messages such as 0x00058035 - talking to Xenia Web Services instead of the LAN
     broadcast; real QoS probes for Live; launcher server address setting; the one-active-XUID rule). Several
     sessions. **Later, not tomorrow (user, 25 Nov 22:28: "down the line")**; the groundwork below is done.
  Options go on the Graphics tab (Display for FOV), translated in launcher_text.py.
- **Xbox LIVE via Xenia Web Services, step 1 groundwork (25 Nov 22:05):**
  - QoS is among the titles the netplay fork's release notes name as working (AdrianCassar/xenia-canary releases:
    "Armoured Core 4, Blur, Call of Duty 4 ..., Quantum of Solace, Super Meat Boy"). The wiki compatibility page
    couldn't be fetched (GitHub client_error); check its QoS row (modes, notes) by hand.
  - Client code, branch netplay_canary_experimental (BSD, like Xenia): src/xenia/kernel/XLiveAPI.cpp/.h (2,685 lines:
    REST client over libcurl, async via overlapped tasks), xsession.cc/.h (1,588: XSession create/search/join/leave/
    migrate/arbitration/details/modify), xam/apps/xlivebase_app.cc (3,259: XLIVEBASE messages), xgi_app.cc (761),
    xam/xam_net.cc (2,673: XNet incl. QoS), upnp.cc (611), json/*_object_json (session, leaderboard, stats, http
    response), util/net_utils + network_adapter_manager_win/linux. About 12k lines to bring into SDK patches.
  - Server endpoints used (api_address + ...): whoami; players, players/find, findusers, presence, setpresence,
    getsettings/setsettings, deletemyprofiles; title/{id}/ports, servers, services; title/{id}/sessions (create),
    sessions/search, sessions/{sid}[/details|join|leave|migrate|modify|arbitration|prejoin|qos|properties|
    leaderboards]; leaderboards/enumerate|find|estimate-rank; DeleteSessions.
  - Why --user_signin_live=true quit at start (24 Nov): XLIVEBASE 0x00058035 is XStorageBuildServerPath (the fork
    answers it: X_ONLINE_E_LOGON_NOT_LOGGED_ON when not signed in to Live, else builds the server path from the
    XUID). Our SDK leaves it unimplemented. First thing to port.
  - Our SDK has no HTTP client (thirdparty: no libcurl). Either add libcurl (as the fork) or a small WinHTTP wrapper
    on Windows (no new dependency; Linux later via libcurl).
  - Local server for development: Xenia-WebServices (Node/NestJS + MongoDB; npm run start; Swagger UI) on the PC.
    The public server (xenia-netplay-2a0298c0e3f4.herokuapp.com) is third-party: ask its maintainer before pointing
    the port's players at it.
  - Compatibility (user's links, 25 Nov 22:03; Xenia-WebServices src/public/data/compatibility.json): "007: Quantum of
    Solace", public "working" (Xbox LIVE through the public server works in the netplay fork), systemlink "partial":
    "Patch required for systemlink. Systemlink requires a server." Patch patches/415607FF - Quantum of Solace.patch.toml
    (default_mp.xex hash BC3F3CCCF880F4EC), "Enable QoS Systemlink, host must enable this": nops the two bne at
    0x8228FA5C / 0x8228FA68 in sub_8228F950 (the server's connectionless packet handler, "getinfo" branch): with them,
    a getinfo whose from-address bytes +4/+5 (frame 1156/1157, i.e. the first IP bytes) are non-zero keeps its address
    type; nopped, the type is always set to 3 before the host answers. Our System Link works without it (two copies on
    one PC; our peers have synthetic 169.254.250.x addresses), so not needed so far; if a two-PC join fails at
    "getinfo" (host never answers), try the same in a hook (force frame+1152 = 3 in that branch).
  - Test server: the user's NAS, TrueNAS 25.10 (Docker apps), Ryzen 5 3500 (Zen 2: AVX, so current mongo images
    run). No prebuilt server image: build it on the PC from Xenia-WebServices (dockerfile), push to a registry, then
    Apps -> Install via YAML with backend (image, API_PORT 36000, MONGO_URI mongodb://database:27017/) + database
    (mongo, /data/db on a dataset). Draft YAML in the chat of 25 Nov 22:15; untested. Docker Desktop on the PC is the
    quick alternative (docker compose up -d in the repo).
  - Server security (checked 25 Nov 22:21): none built in beyond helmet on the web page, a profanity filter and input
    validation: no auth (players identified by IP + XUID, clients trusted), no rate limiting, no HTTPS of its own,
    CORS open. Fine on the home network; before opening it to the internet: reverse proxy or tunnel (HTTPS, rate
    limits), only the game's API paths public (not /api Swagger, not MongoDB), isolated app/dataset, backups,
    updates. A shared key between port and server only if abuse happens (needs a server change).
  - Plan from here: (a) port XLiveAPI with a WinHTTP backend + whoami/players (sign-in, online XUID); (b)
    xlivebase messages incl. 0x00058035; (c) xsession (create/search/join/leave) over the existing netplay socket
    layer; (d) real QoS; (e) UPnP; (f) launcher server address + hosting toggle. Server: set up privately on the NAS
    at the start of (a); opening it to the internet (proxy/tunnel, the list above) after (f), before releasing online
    play.
  Also: player instructions written (docs/multiplayer.md, 25 Nov 21:55, linked from the README; multiplayer to-do
  item 5). 0.2.0 and 0.2.1 released (user publishes).
- **Graphics options asked for (user, 25 Nov 21:43), dvars found in default.xex (strings, not yet traced):**
  shadows: sm_enable, sm_sunShadowEnable, sm_spotShadowEnable, sm_maxLights, sm_sunSampleSizeNear ("Shadow sample
  size": smaller = sharper sun shadows near the camera), sm_fastSunShadow, r_spotLightShadows, r_playerShadowEnable
  ("Hirez Player Shadows"); shadow map sizes are the engine's render targets (sun/spot/player-sun, already scaled by
  render scale in the native renderer). LOD: r_lodScale, r_lodBias, r_forceLod, r_highLodDist / r_mediumLodDist /
  r_lowLodDist / r_lowestLodDist; streaming/sc_offscreenCasterLodScale. DoF: r_dof_enable (+ near/far start/end/blur,
  r_dof_viewModelStart/End, r_dof_bias), dvar weaponDof ("Far Weapon DoF"); scripts set DoF per scene
  (setdepthoffield, customcamera_setdof), so an off switch must hold it every frame (as fov.cpp). Hit markers: the
  "enemy hit indicator" (hud_fade_enemyhit fade time), drawing code to find. Weapon FOV: no gun-FOV dvar (only
  cg_gun_x/y/z offsets, cg_fov); keeping the weapon model's own FOV needs a hook in the view model's projection.
- **Next update, launcher (user, 25 Nov 21:37):** fixed window size with a vertical scroll bar on each tab's page;
  the Display tab now overflows (the Skullburglar credit line is cut off at the bottom in the user's screenshot).
  tkinter: each page a Canvas + inner Frame + ttk.Scrollbar, mouse wheel bound while the pointer is over it.
- **In-game cutscene letterbox off (25 Nov 21:15; works, user 21:13: "looks much better"):** the bars the user meant (Nov 21 recording, start of
  whites_estate) are in-game, not a video. common.ff's letterbox_on(): setsaveddvar letterboxActive 1, r_pipMainMode 1,
  r_pip1Anchor 4, cg_pipmain_border 2 / color "0 0 0.2 1" (the thin dark blue lines), r_pip1Scale "1 1 1 0", then
  level.player animatepip(1000, 1, -1, -1, 1, 0.8, 1, 0): the main view cropped to 80% height. letterbox_off():
  animatepip back to 1, r_pipMainMode 0, letterboxActive 0. src/letterbox.cpp (from the Com_Frame hook): while
  letterboxActive (dvar ptr 0x8264C054, byte +12) keeps r_pipMainMode (ptr 0x84055EFC, int +12) at 0.
  --cutscene_letterbox (default false); launcher Display "Black bars in in-game cutscenes" (default off). The 1440p
  level-1 trace (level1-trace2.txt) showed the bars as four 1x1-texture quads (vs 73FF89529D64FE5C) drawn into the
  1024x608 view before the 608 -> 720 stretch. Videos (Bolivia intro, level intro) keep their own bars; their
  see-through bars at 1440p (plain upscale) were fixed on 28 Nov by native 0119.
5. (last: describes everything above) **User instructions:** how to play multiplayer (launcher gamertag, firewall prompt, System Link on a LAN, two PCs,
   VPN with netplay_peers / port forwarding UDP 11000+ (16 per slot)), installing DLC.
6. (after everything above; adds to it, replaces nothing) **Xbox LIVE via Xenia Web Services:** make the SDK's
   Live calls (XSessionCreate/Search/join/leave, the XLIVEBASE messages such as 0x00058035) talk to Xenia Web
   Services (AdrianCassar's REST API for Xenia Canary Netplay; public server or self-hosted) instead of the LAN
   broadcast: a real server list in the Xbox LIVE menu. Real QoS probes for Live (System Link keeps the 1 ms
   answer); router ports via UPnP / forwarding / VPN; launcher: server address setting. XUID rule (user, 25 Nov
   08:39): one active XUID per player: the launcher's E000 offline one until the player first connects, then the
   server's online (0009...) one for both Live and System Link, kept from then on (never switch per mode: MP
   unlocks may be stored per XUID); the launcher keeps one read-only XUID box, maybe "(online)/(offline)".
- **Dropped (user, 25 Nov 00:26): headless server.** QoS hosts as a listen server: the host's own client 0 takes a
  slot and counts toward the minimum players while not playing, so a headless host costs a player slot. Notes kept
  in git history (commit 7186ac0's HANDOFF.md). Players host from the game as on the console.
- No two-PC test: the user has no second PC. Two instances on one PC (24 Nov 23:39) stand in for it; LAN and VPN
  paths (broadcast to other machines, netplay_peers) stay untested until a user reports.

## Ported from Bourne 0.3.8 (noted 30 Nov, user: "the same fixes/optimisations to the launcher that we did with bourne")

**Written 30 Nov 19:30, not built or tested (for 0.2.5).** What was done, by item below:
1. Launcher: `game_args` now passes only --gpu_plugin native, the cheats (per launcher start) and the DLC folder /
   removed list (passed between the programs); everything else is `game_cvars` -> `sync_game_toml` into qos.toml and,
   when multiplayer is installed, qosmp.toml (`game_tomls(info)`), before each Play SP / Play MP. State per toml file
   name in settings.json `toml_written`. Status line "Kept from the game's settings file: <names>". SDK patch
   **0034-config-before-paths** (Bourne's 0017).
2. Installer: `FolderSource`, `game_folder`, `open_source`, `source_is_install`, a **Folder...** button; a folder's
   default.xex title ID is checked before copying; no default_mp.xex = logged, multiplayer skipped as before.
3. `rotate_game_log` (game.log -> game.previous.log, game_mp.log -> game_mp.previous.log, per Play); crash report also
   takes the previous logs, install.log and both tomls. Game files tab **Detailed logs** switch (`detailed_logs`) ->
   BOTS_GFX_STATS_FRAMES 600 / 3600. Native **0122-stats-interval** (one stats block in native.cpp; every line in it,
   incl. hitch counts, follows the interval).
4. SDK patch **0035-xenos-plugin-optional**; build_sdk.bat / .sh: REXGLUE_BUILD_XENOS=OFF with native, fresh install
   folder, RelWithDebInfo only; OWN_PATCHES **own36**. Both CMakeLists: `rexglue_setup_target(qos)` / `(qosmp)`
   without xenos; both apps default --gpu_plugin to native (was xenos). Packers skip share/vulkan; SDK bundle
   **qos15**. Installer `sdk_codegen` (rexglue or rexgluerd) in both builds; re-unpacks a bundle without one. Linux
   workflow's check accepts bin/rexgluerd. Xenos comparisons now need an SDK built with the option on.
READMEs (main, installer, docs/linux.md) mention the folder install and the tomls.
**Test:** tools\build_native.bat (SDK own36: a full rebuild, then check out\install has no rexgpu-xenos and has
bin\rexgluerd.exe), reconfigure + game build (and mp), run from the repo once; then build_installer.bat, install
from the ISO and from an extracted folder, Play SP / Play MP (qos.toml and qosmp.toml written; change a value by hand,
Play again: kept and named in the status line; change it in the launcher: written), Detailed logs on/off (stats
lines every 10 s / 60 s), game.previous.log after a second Play, crash report contents.

Was the plan (kept for reference):

Launcher, installer and SDK changes made and tested in Bourne (thegh0sts/bourne-conspiracy-x360-recomp, repo
another folder) for 0.3.8. Bring each one over; Bourne's files are the reference. Details of
the Bourne side: project doc `claude/player-feedback-fixes.md` (items 40, 42, 44). Order below = suggested order.

1. **The launcher writes its settings into `qos.toml` (Bourne 8bcfc5b; works, user tested a hand edit surviving).**
   Before: every setting was a command-line flag, and flags (Source kCommandLine) beat the toml (kConfig), so a hand
   edit or the in-game F3 SaveConfig was always overridden. Now Bourne's `game_args` returns only
   `["--gpu_plugin", ...]`; a new `game_cvars(s, screen) -> dict` gives every launcher-owned cvar with an explicit
   value (also the ones at their default), and `sync_game_toml(path, wanted, state)` writes them into `<exe>.toml`
   before each Play. Rule: the most recent change wins. State kept in settings.json as
   `toml_written = {"launcher": {...}, "file": {...}}` (what the launcher last wanted, what it last wrote): a toml
   value changed by hand since then is kept unless the launcher's own value for it changed; missing keys are written;
   the status line says "from tbc.toml: <names>" for kept values. Helpers: `toml_literal`, `_TOML_LINE`,
   `_toml_value` (only `key = value` lines are touched; other lines and comments stay). Keybinds only while keyboard
   and mouse is on.
   - Needs **SDK patch 0017-config-before-paths** from Bourne's tools\sdk-patches (LoadConfig early in
     SetupEnvironment, so toml values such as user_data_root and the cvars are in place before paths and the window
     are set up). In 007 it becomes **0034** (007's own patches end at 0033, OWN_PATCHES own34 -> own35).
   - 007 specifics: **two programs, two tomls.** qos.toml beside qos.exe and qosmp.toml beside qosmp.exe
     (project\mp\out\build\<preset>\). Write both (same cvars; MP ignores SP-only ones). title_switch.h copies the
     command line to the other program, so with settings in the tomls only the per-launch flags travel:
     --gpu_plugin, --log_file, --game_data_root, --mp_extra_args, --mp_only, --user_gamertag/--user_xuid,
     --dlc_folder/--dlc_removed, --no_intro. Keep those (and anything per-session, e.g. cheats if they should not
     stick) on the command line. `user_data_root` in qos.toml is already read by the launcher (saves folder,
     line ~413): keep that working. Renderer env vars (game_env: BOTS_GFX_*) stay env vars.
2. **Install from an extracted game folder as well as from the ISO (Bourne 3ec89d8; works).** Additional to the ISO,
   not instead. `FolderSource` mirrors `XisoReader`'s walk/extract interface (same calls, reads plain files);
   `game_folder(path)` accepts the game's root or a parent with it inside; `open_source(path)` returns either reader;
   `Installer.source_is_install()` refuses the install folder itself as a source; `extract_game` uses `open_source`.
   UI: a **Folder...** button beside the ISO's Browse (`_row` takes btn2/cmd2), `pick_folder`, `start()` accepts a
   folder. The title ID is checked before anything is copied (007: 415607FF, default.xex at the root; MP needs
   default_mp.xex too, so check both); the source folder is never changed or deleted. New strings translated.
3. **A fresh game.log each session (Bourne 3ec89d8; works).** The runtime appends to `--log_file` (spdlog
   basic_file_sink, truncate false), so game.log grew forever. Launcher `rotate_game_log(log)`: `os.replace(log,
   game.previous.log)` before Play. 007: do the same for game_mp.log (-> game_mp.previous.log); a title switch
   SP<->MP inside one session appends to the other log, which is fine. The crash report zip also takes
   game.previous.log and the toml(s).
   - **Quieter stats lines:** Bourne native patch **0038-stats-interval**: `BOTS_GFX_STATS_FRAMES` (default 600)
     sets how many frames the renderer's periodic stats lines cover. Launcher: 3600 normally, 600 with the new
     **Detailed logs** switch (Game files tab, default off, `detailed_logs`). 007's renderer patches end at 0121, so
     this is **0122** (rebase onto 007's stats code: 007 has more stats lines, e.g. hot pages, memory sync, draw
     profile; all should follow the interval).
4. **SDK bundle without Xenos, RelWithDebInfo only (Bourne cb8e626; works, reinstall + play tested): 57 MB -> 35 MB.**
   - SDK patch **0018-xenos-plugin-optional** (007: **0035**): option `REXGLUE_BUILD_XENOS` (OFF = rexgpu-xenos not
     built, installed or exported); rexglue codegen installed with `CONFIGURATIONS Release RelWithDebInfo` (it was
     Release-only); `rexglueConfig.cmake.in` maps `MAP_IMPORTED_CONFIG_RELWITHDEBINFO "RelWithDebInfo;Release"` and
     the other configs to `"Release;RelWithDebInfo"` (without it: "IMPORTED_LOCATION not set for rex::rexglue").
   - `tools\build_sdk.bat`: `-DREXGLUE_BUILD_XENOS=OFF` for the native build, `rmdir /s /q out\install\win-amd64`
     before installing (old Release/Xenos files otherwise stay and get zipped), build RelWithDebInfo only (007
     builds RelWithDebInfo and Release today, lines 114-115). Same in `tools/build_sdk.sh` (Linux).
   - Packers (`installer\build_installer.bat`, `build_installer.sh`): skip `share/vulkan` in the SDK zip/tar.
   - Game `CMakeLists.txt` (and mp\CMakeLists.txt): `rexglue_setup_target(qos)` without `GPU_PLUGINS xenos`
     (line 59). Xenos (`--gpu_plugin xenos`) then no longer exists in installs; the dev build can keep it by
     building the SDK with the option ON.
   - Installer: with only RelWithDebInfo the codegen is **`bin\rexgluerd.exe`** (debug-postfix name), not
     rexglue.exe. Bourne's `sdk_codegen(sdk)` returns whichever of rexglue/rexgluerd(.exe) exists; use it in
     qos_installer.py's three places (Windows build ~784, Linux build ~836, build_multiplayer). `ensure_sdk`
     re-unpacks the bundle when `sdk_codegen(root)` is None, even if the `.qos-sdk` marker matches.
5. **Lessons from Bourne's 0.3.8 (apply to every 007 release):**
   - **Bump the SDK bundle name for any SDK or renderer change** (007's next after qos15): the installer skips
     unpacking when `.qos-sdk` equals the bundle's name, so players keep the old SDK (and the game's rex_app.cpp
     is compiled from the SDK's share/rexglue, so SDK-side fixes only reach players through a new bundle name +
     reinstall).
   - Bump OWN_PATCHES whenever a patch's content changes, not only when one is added (build_sdk reuses the tree
     otherwise).
   - Batch files: no parentheses inside `rem` lines within `if (...)` blocks (cmd ends the block there).
   - Test the installer as a player would: rebuild the installer (an old launcher exe carries the old bundle),
     reinstall, play; the launcher's Play runs the install, not the repo build.
   - Release Linux files: download the new run's artifact into a clean `installer\dist` before `gh release upload`
     (Bourne's 0.3.8 draft first got the previous version's Linux file from a stale dist folder).
6. Already in 007, nothing to port: slim scroll bars (Bourne took 007's SlimScrollbar), shipped shader refs
   (pipelines\415607FF.refs).

## Italian edition (3 Dec, user: "how can i support another version of the game?")

The user's Italian disc (extracted outside the repo, not in git): same title ID 415607FF, media
44C47D22, region 00FF0000 (PAL; US: media 06DD88A0, region FFFFFFFF), only an `italian` language folder. A different
build of the same code (PE timestamps 0x48dd6be6 vs 0x48d0c2ca, both "Sep 16 2008"): SP 15,730 functions in .pdata vs
15,727, 15,556 identical; functions moved by small shifts. Some .ff files differ by a few bytes (own shader refs needed).
Plan (5 steps, ~3-4 sessions): (1) map every address our code uses; (2) per-edition address headers, the edition
picked at build time (the installer compiles on the player's PC); (3) installer/launcher detect the edition (accept
only known XEX builds), languages; (4) IT shader refs; (5) testing.
**Step 1 done (3 Dec):** `tools/edition_map.py --sp US.img IT.img --mp US_MP.img IT_MP.img --out FILE` (decrypted
images, not .xex: decrypt with the cloud xexdec.py; the retail key stays out of the repo). Code: .pdata functions lined
up by masked code (difflib), else masked-pattern search (windows before/after/straddling the address); data: addresses
the code builds (lis + addi/load/store, followed through addi'd registers) at the same place in matched functions,
others by the neighbours' shift. Output `editions/it/addresses.tsv` (one row per place in src/, mp/src/ and the
function tomls, code and comments; src/hud.cpp skipped). Result: 441 addresses (289 SP, 152 MP), all found; 2 to check
by hand, both checked: sub_823D3A08 (Scaleform translator) and sub_823D5480 (hint text), whose code changed (IT
converts text with a library call; adds a language check), still call SEH_LocalizeTextMessage (US 822C7298 -> IT
822C7400), and our hooks only set flags around them: fine. Note for step 3: tutorial_keys.cpp's rewording matches
English text ("D-Pad", hint strings), so it won't fire in Italian. Data shifts: SP .data mostly +0x100 (e.g. key
catchers 0x82809ADC -> 0x82809BDC, glow copy 0x841EF1B4 -> 0x841EF2B4), MP +0x10 (0x8518FE64 -> 0x8518FE74).
Rows in mp files naming SP addresses in comments (mp_functions.toml, mp glow_hook.cpp) are comments only.
**Step 2 done (3 Dec, written to the PC, not built):** the sources keep the us addresses; the build compiles
copies with the edition's. `cmake/edition.cmake` (both CMakeLists): QOS_EDITION auto (SHA-256 of the manifest's
default.xex / default_mp.xex against editions/*/xex.sha256; unknown -> warning, built as us) or a folder name;
QOS_GAME_DIR = another game folder for codegen (dev test of a second edition). For an edition other than us: sources
and the headers beside them copied to out/build/<preset>/edition/<path> with addresses replaced in one pass (code
and comments; an in-range address in code missing from the map stops the configure), those dirs first on the include
path; codegen runs on generated/edition/<manifest> (paths ../../, function lists translated; rewritten only when
our wanted text changes, kept as .in, since rexglue stamps the manifest after codegen). generated/rexglue.cmake (SP
and MP) run codegen on QOS_CODEGEN_MANIFEST. Game log: "... game edition it" (version_log.cpp, QOS_EDITION define).
edition_map.py now reads each program's file list from its CMakeLists + manifest and writes editions/<ed>/sp.map,
mp.map (code addresses only: SP 222, MP 123, all mapped) + addresses.tsv. Installer: payload gets cmake/ and
editions/; a first build now configures first and runs codegen as the <name>_codegen target (was rexglue on
qos_manifest.toml directly, which would have used the us function lists). editions/README.md: how it works, adding
an edition, rerunning the map after adding a hook (needed for every new address). Tested in the cloud with CMake
3.28 (configure only, no SDK): us untouched; it picked by hash and by QOS_GAME_DIR; 59 copies equal an independent
Python translation; CRLF maps/hashes; the stop on an unknown address. Not compiled yet.
**Test on the PC:** not in the us tree's build folder: generated/default (the recompiled code) is shared by every
build folder of a tree, and after an it codegen a us build would see its codegen as up to date and compile the it
code with us hooks (if that happens: delete generated\default\codegen.build.stamp, build again). So after a commit:
`git worktree add ..\007qol-it`, then in it `cmake --preset win-amd64-relwithdebinfo -DQOS_GAME_DIR=<repo>\qos-it-game
-DCMAKE_PREFIX_PATH=C:/rexglue-src-007/rexglue-sdk/out/install/win-amd64`, `cmake --build out\build\win-amd64-relwithdebinfo
--target qos_codegen`, configure again, build; run with --game_data_root=<repo>\qos-it-game; log "game edition it".
Or test through the installer once step 3 accepts the Italian disc. 
**Step 3 decisions (user, 3 Dec 23:14):** no "Game language" option for single-language discs (Italian; Spanish too,
if it's added later). Plan: the launcher lists the language folders the installed game has (english, french,
italian, spanish... -> XLanguage ids: English 1, German 3, French 4, Spanish 5, Italian 6) instead of the fixed
LANGUAGES; one folder -> the row hidden and that language always passed as --user_language (an Italian disc must not
get English's 1); the launcher's "Game" language (launcher_text "same") and the achievements list follow it, so an
Italian disc gets an Italian launcher by default. Saved "English" on such an install is ignored. Spanish disc: after
Italian is through steps 3-5 (needs its default.xex, default_mp.xex, .ff files and language folder names); README
"Supported discs" gets a row then. Known for every non-English disc: tutorial_keys.cpp's keyboard rewording matches
English text, so those hints keep their wording (pictures still swap).
**Launcher languages (user, 4 Dec 07:00-07:33):** the launcher-language buttons follow the installed disc too: its
language folders' languages plus English always (secondary language for DE, ES, IT, JP discs): English/French disc
-> EN, FR; Italian -> IT, EN; German -> DE, EN; Spanish -> ES, EN; Japanese -> JP (needs a translation), EN. The
other translations stay in launcher_text.py, hidden. The "Game" button (launcher_text "same") is removed, in the
launcher and the installer's first screen: first run starts in the disc's language (several: the game language
setting); a saved "same" becomes the language it resolves to now; a saved language the disc doesn't offer goes
to the disc's language. Installer's first screen (no disc read yet): full list, starts in English. Known other
editions (user): German (Ein Quantum Trost, USK 18; dub not confirmed) and Japanese; both need the disc files.
**Tonight (user, 4 Dec 07:59): the launcher/installer language work above is the FIRST thing to do.** Installer
keeps every language (only place with all of them); launcher = disc's languages + English; "Game" button removed.
**Translations ready, not applied (user: apply tonight):** project doc `007/translations_pending.py` (also the cloud
repo's installer/translations_pending.py, uncommitted): `JA` = Japanese for all 389 launcher/installer strings in use
(the TEXT keys found as literals in qos_launcher.py / qos_installer.py; the other 128 TEXT entries are Bourne
leftovers), `JA_CONTEXT`, `JA_NATIVE_NAME`; `NEW` = 14 step-3 strings in de/fr/es/it/ja (language names incl.
Japanese, "Disc: {edition} (media ID {id})", edition names, unknown-disc warning, the no-english-folder version of
the folder message, single-language note). Placeholders and line breaks checked against the English. Applying:
launcher_text gets a fifth column "ja" (LANGUAGE_CODES, NATIVE_NAMES, _COLUMN, system_language 0x11 -> ja,
GAME_LANGUAGE_CODE "Japanese"), TEXT rows get the ja value (rows without one fall back to English), NEW rows added.
Check the Tk fonts draw Japanese (Segoe UI falls back on Windows; Linux needs a CJK font) and that buttons sized to
their text still fit. Installer's existing de/fr/es/it strings were already complete.
Japanese's button in the language groups (installer and launcher) reads "日本語" (user, 4 Dec 08:34), not JA/JP;
the others stay EN DE FR ES IT. Installer layout (user, 4 Dec 08:09-08:30): same style as the launcher, one screen
divided into numbered steps (no Next buttons): (1) Language, (2) Game disc (shows which disc: "Disc: Italian disc
(media ID 44C47D22)" or the unknown-disc warning), (3) Install location (space needed / free), (4) Install (status,
progress bar, details). Launcher two-column grid, dividers, launcher buttons; a step gets a tick when valid, problems
in the step's own note; Install lit only when 1-3 are valid; steps 1-3 locked while installing.
Installer step 1 (user, 4 Dec 08:39): a full-width toggle button group with the languages' own names (English |
Deutsch | Français | Español | Italiano | 日本語: launcher_text.NATIVE_NAMES). The launcher's header keeps the short
group (EN, FR... and 日本語).
Installer languages (user, 4 Dec 08:43): only the supported discs' languages: English | Français | Italiano to
start; Deutsch, Español, 日本語 added when a German / Spanish / Japanese disc is supported (one list of the shown
languages, e.g. from editions/: each edition's languages). Their translations stay in launcher_text.py /
translations_pending.py, unused until then. Existing players with DE or ES picked: the launcher falls back to the
disc's language (EN/FR disc: English, or French if the game language is French).
**Language rules, final (user, 4 Dec 08:49-08:58; supersede the lines above where they differ):**
- Installer step 1 = the installer's own language only (remembered for reinstalls). Before a disc is chosen it
  offers English | Français | Italiano; once step 2 recognises the disc, only that disc's languages: EN/FR disc ->
  English, Français (Italiano greyed); Italian disc -> Italiano only (English and Français greyed; a current choice
  not offered switches to the disc's language, with a note). English is offered in the installer only for the
  EN/FR disc.
- The launcher's starting language comes from the disc (media ID): Italian -> Italian; EN/FR -> English, or French
  if the installer was in French. Launcher buttons: the disc's languages + English as a backup for IT/ES/DE/JP discs
  (EN/FR disc: EN, FR).
- Installer step 2 asks first: "Disc image (.iso)" | "Extracted folder" (one Choose button that follows it).
- Mockup: design canvas "QoS installer: one screen in steps" (https://claude.ai/artifact/5msdvgf83EJDGA85aoknmT).
- Title per language (user, 4 Dec 09:04): the game's own title table (default.xex's XDBF, string 0x8000, the same
  in the us and it executables): en/fr/es/it "Quantum of Solace", de "Ein Quantum Trost"; no ja table (a Japanese
  build would carry its own; its release title is 007/慰めの報酬, Square Enix, 26 Mar 2009). Installer header in
  capitals as now: QUANTUM OF SOLACE / EIN QUANTUM TROST / 007 慰めの報酬 (no slash, user 12:49). Mockups for all six languages on the
  canvas (de/es/ja frames show the later state, media IDs unknown); frames 760x720 (window grows from 640).
- Remembered language (user, 4 Dec 09:28-09:32): one saved language, updated when picked in the installer or the
  launcher. A reinstall opens the installer in it, except that German, Spanish, Italian and Japanese discs always
  open the installer in the disc's language (even if the launcher was switched to English). The launcher starts in
  the disc's first language on a first install (or a different disc); French carries over from the installer on the
  EN/FR disc. A reinstall of the same disc keeps the launcher's language as the player last set it.
- General rule (user, 09:33): no French special case: installer/launcher offer the disc's languages (launcher +
  English backup when the disc lacks it); one-language disc -> always that language; multi-language disc (today only
  EN/FR) -> the player's last pick among its languages is remembered and carried over.
- Install walkthrough (4 Dec 09:43-10:18), to build in:
  - The installer recognises the disc by the executable's SHA-256 against editions/*/xex.sha256 (as the build), the
    media ID only for display (read from default.xex's header in the ISO/folder, no extraction).
  - **Unknown disc: BLOCKED (user, 10:18)**, not warned: a message with its media ID asking players to send it (and
    the language folders). The "install anyway?" NEW string becomes a refusal text (retranslate).
  - Keep the player's own language pick apart from a language forced by the disc, so switching discs back restores it.
  - "Already extracted" and the folder hint: any language folder, not `english`.
  - Reinstall with a different disc into the same folder: compare the xex hash (not only the title ID) and
    re-extract; launcher language and game language reset to the new disc's. Suggest a save backup (saves and the
    shader cache are shared by title ID; saves across editions untested).
  - default_mp.xex from another edition than default.xex: warn, skip multiplayer.
  - Step 3's checks (characters, inside another install, long path, space) live in the step's note; Install lit only
    when steps 1-3 are fine.
  - DECIDED (user, 4 Dec 12:09): on the EN/FR disc, an install done in French starts the launcher AND the game in
    French (launcher settings "language" = French on that first install); English otherwise. A reinstall of the
    same disc keeps what the player has set since.
- Disc first (user, 4 Dec 10:23-10:26): steps swap: (1) Game disc, (2) Language, (3) Install location, (4) Install.
  The installer opens in Windows' display language if it is one of the supported installer languages (today en, fr,
  it), else English (launcher_text.system_language() maps de/es too: limit it to the supported list). Until a disc is
  chosen, step 1's prompt is shown stacked in every supported language; once the disc is read the window switches to
  its language (one-language disc: that one; EN/FR disc: Windows' language if en/fr, else English) and step 2 shows the
  language ticked and locked on a one-language disc. Reinstall opens straight in the remembered/disc language.
  One-language disc (user, 10:44): step 2 shows the language as plain text with the tick and the "only in" note, no
  Replaced (user, 10:51): a one-language disc has NO language step: (1) Game disc (its note adds "Your disc has the
  game in italiano only."), (2) Install location, (3) Install. Multi-language disc: (1) Game disc, (2) Language (the
  disc's languages), (3) Install location, (4) Install. Mockup has a "First start" frame (stacked prompt).
  First start (user, 10:53): only step 1 (Game disc: the stacked prompt, Disc image | Extracted folder, Choose); the
  other steps appear once a disc is read (language step only for a multi-language disc). Install greyed until then.
  Chosen layout (user, 11:17): option A (one screen in steps), not launcher-style tabs (option B, also on the canvas).
  While installing, steps 1-3 fold into a short locked summary (disc, language, location + space) and step 4's log
  ("- Installation details") fills the rest of the panel; back to the full steps when the install ends or stops.
  **No language step at all (user, 11:32):** every disc has the same three steps: (1) Game disc, (2) Install
  location, (3) Install. The disc's note names its languages ("Your disc has the game in English and French." /
  "...in italiano only."). Installer language: first start Windows' language if supported (en/fr/it), else English;
  once the disc is read: the disc's language for a one-language disc; on the EN/FR disc Windows' language if en/fr,
  else English. Reinstall: the launcher's current language if the disc has it, else the disc's. The player switches
  EN/FR in the launcher. (Supersedes the language-step and "remembered pick" lines above.)
  **Accordion (user, 11:45):** the three sections are an accordion, one open at a time; a closed section is one row
  (chevron, number, name, tick, its summary on the right: the disc's name and media ID / the install path). First
  start: Game disc open, the others closed and greyed. Once a disc is read: Install opens (ready); clicking a closed
  section opens it and closes the other. Installing: Install open with progress and the log filling the panel, the
  others closed and locked. Option B (tabs) deleted from the canvas. The launcher keeps its top-right language
  buttons (EN | FR, or the disc's language | EN).
  Accordion panel takes its contents' height plus padding (not the window's); log box fixed ~270 px while installing.
- **Supported discs = a whitelist of media IDs (user, 4 Dec 11:59):** editions/<name>/ gets the disc's media ID
  (e.g. editions/<name>/disc.toml: media_id, region, languages, name) next to xex.sha256. The installer accepts only a
  listed media ID AND a matching default.xex hash (a listed ID with an unknown hash = a modified or patched
  executable: blocked too, same message). No Windows-language lock: any supported disc on any Windows (user agreed).
  README "Supported discs" and editions/README.md list the same IDs.
- **Order (user, 4 Dec 12:38): Italian first, polish after.** (1) disc whitelist + recognition and the `english`
  folder fixes in the CURRENT installer; (2) language rules (logic, launcher side); (3) Italian shader refs; (4) user's
  Italian test install; (5) Italian play test/fixes; then (6) the accordion layout and (7) the full translations.
  Shader refs note: pipelines/415607FF.refs names sources like english/common and english/code_post_gfx; the Italian
  disc has italian\ instead, so the Italian edition needs its own refs (e.g. editions/it/415607FF.refs, picked by
  the build's edition and copied by qos_assets) made from the Italian fastfiles; ff_shader_refs.py index with the
  current manifest (dumps\415607FF.manifest.bin) + --cover on qos-it-game's .ff; shaders only in the Italian files
  appear after an Italian run's manifest. Not started 12:38: the PC was unreachable.
- First start (user, 12:42): one language only, no stacked translations of the disc prompt: everything in the
  installer's starting language (Windows' if en/fr/it, else English). Mockup updated.
- **EN/FR disc = two single-language editions in one (user, 4 Dec 13:12-13:18):** the game language setting (English |
  French) is the one choice; the launcher's language follows it. Game French -> launcher French with an EN backup
  button in the header (as the Italian disc's IT | EN); game English -> launcher English, no other button. The EN
  backup changes the launcher's text only, never the game language (remembered as the launcher's view, like on
  the Italian disc). Supersedes "launcher buttons EN | FR" above. First install in French: game and launcher French.
  Game in English (user, 13:21): no language buttons in the header at all (a lone EN would have nothing to switch to).
- **Game language row removed (user, 13:24-13:30): option 2.** No game language setting in the launcher on any disc.
  On the EN/FR disc only, the installer's Game disc section shows "English | Français" under the disc line
  (preselected from the installer's language); clicking switches the installer to it at once, and it sets the game
  and launcher language. Changing it later = reinstall from the launcher (same disc, the choice shows the current
  one). Header: game French -> FR | EN (EN = launcher text only); game English -> no buttons.
- Fan translations (user, 13:36; how Bourne's was made is unknown): don't design for them yet. As planned they keep
  working if they only change .ff files in a language folder (only default.xex is hashed); a new language folder
  would be ignored (languages come from the whitelist); a patched default.xex is blocked (and couldn't run with our
  maps anyway). If a translator turns up: look at their files, then maybe read the disc's actual language folders.
- Strict check confirmed (user, 13:45): QoS requires a whitelisted media ID AND a matching default.xex hash (and
  default_mp.xex for multiplayer). Bourne (no media ID check today) is a separate discussion.
- Saves across editions (4 Dec 13:50): the version strings the save header could be checked against are identical in
  the us and it executables: "gamedate" Sep 16 2008, "Build %s %s" with JB / 1.0 / xenon. Same title ID, so the
  same save folder. Likely compatible; to test in step 5 (back up, load a us save on it and the reverse).
- **Step 3 logic + step 4 refs written (4 Dec 17:00, on the PC, not built; old installer layout):**
  - installer/editions.py: LANGUAGES (name -> folder, launcher code, XLanguage id), Edition (editions/<id>/disc.json +
    xex.sha256), media_id(xex), identify(editions, sp, mp) -> Disc(edition, media_id, mp), installer_codes().
  - editions/us|it/disc.json (name, media_id, region, languages).
  - qos_installer.py: read_file() on both readers; read_disc(path) (title ID, then edition by media ID + default.xex
    hash, mp by its hash); unsupported_message (blocked); Installer(…, game_language): check_disc() first, extract
    again when the install's default.xex isn't this disc's (hash), multiplayer skipped when default_mp.xex isn't the
    disc's; "done" carries edition id + game language. InstallView: disc line under row 1 (Disc: … / only in …,
    WARN colour for a blocked disc, Install disabled), on the EN/FR disc English | Français buttons (switch the
    installer and set the game language), a one-language disc switches the installer to its language; no language
    picker in the installer header. Folder message without "english".
  - qos_launcher.py: no Game language row (Audio tab); game_language(s, info) = settings language if the disc has it,
    else its first; header buttons only when the game isn't English: [game code, EN] (EN = launcher text only);
    installer_start_language (one-language install: its language; reinstall: launcher's if offered; first: Windows'
    if en/fr/it, else en); installed() saves edition + game language, resets launcher_language on a new disc or game
    language; last_source remembered for reinstalls; user_language from game_language(). system_language knows ja.
  - launcher_text.py: de/fr/es/it for the new strings (disc line, disc names, only-in, unsupported, the EN/FR note,
    folder message).
  - Shader refs (step 4): editions/it/415607FF.refs = pipelines' refs with 227 common/code_post_gfx shaders moved to
    italian/ positions (all found, all rebuilt equal); the six level files that differ hold the 331 shaders at the
    same offsets (rebuilt equal); 13 same-size files assumed unchanged. cmake/edition.cmake qos_edition_refs_command
    copies it over pipelines/415607FF.refs (qos_assets, qosmp_assets) for a non-us edition.
  - Tested in the cloud without Tk (stubbed): both discs identified (mp True), a mixed us sp + it mp -> mp False, a
    changed xex blocked, the language functions for us/it installs, the CMake refs command. The Tk UI itself only on
    the PC.
- **Accordion installer written (4 Dec 17:13, user changed the order: style + logic before the Italian test; on the
  PC, not built):** InstallView rewritten (qos_installer.py): toggle_group / flat_button (the launcher's look),
  Section (header: chevron, number + name, tick, summary on the right while closed; body while open). Sections:
  1 Game disc (prompt; Disc image (.iso) | Extracted folder; path + Choose ISO... / Choose folder...; disc line or
  the block message in WARN; English | Français on the EN/FR disc), 2 Install location (path + Change...; live
  checks: characters and free space block, inside an install / long path warn and are asked again at Install),
  3 Install (build-tools note, status, bar, "+ Installation details" log, 16 lines, opened while installing). First
  start: only 1 open, 2 and 3 greyed; a supported disc opens 3; a location problem opens 2; installing locks 1-2.
  Title by language (GAME_TITLE: de EIN QUANTUM TROST, ja 007 慰めの報酬). Window 760x720 standalone. Install
  button sized to its text, gold, greyed until ready. New strings translated de/fr/es/it (launcher_text.py).
  Checked in the cloud with a stub Tk only (no real Tk there): first start, IT disc relabels to it, EN/FR disc in fr,
  mode switch clears the path, location check (the cloud's 23 GB free -> section 2 opened).
  After a disc is read, section 2 (Install location) opens next even when the location is fine (user, 4 Dec 17:2x:
  "i should still go to step 2 and not skip over it").
**Italian codegen fixed (4 Dec 17:30-18:20).** First install from the Italian ISO stopped in codegen: "UnresolvedCall
0x8211FF40 from 0x82120C7C - target not in any function" (English still installs). Two causes, both in the
this-adjust thunk tables (addi r3,r3,n; b target: class tables point at them, the linker reorders them per build):
(1) the IT build has a thunk US lacks (0x8211FF40: addi +4; b 0x82108B88), which no map can produce: new
editions/it/sp_functions.toml lists it, and cmake/edition.cmake adds editions/<ed>/<program>_functions.toml to the
codegen includes as is; (2) tools/edition_map.py matched thunks by place/mapped target and got 3 MP ones wrong:
thunk() now matches by adjustment + the target's code (up to its blr/b), ties broken by the class tables that point
at it (mapped vtable slots), then mapped target, then nearest. Only MP changed: 8211DCC0->82120D20,
82120CB8->82103798, 82120CC8->821037A8 (confirmed by the IT vtables). Checked with the real recompiler built in the
cloud (SDK clone + submodules, clang with -D__cpp_concepts=202002L, stub x11-xcb/wayland pkg-config): IT sp and mp
codegen both pass; every scan-list thunk's target code matches; data-ref entries agree with the IT vtables.
**Italian first start crashed (4 Dec 18:04)**: "Call to invalid or unregistered function at guest address
0x821C1CC8" (entry 1 of the asset-type size switch sub_821C1CB0: in IT the linker points entry 0 and others at
far-away shared "return N" functions, so the analyzer dropped the table and the bctr became an indirect call). Then
checked everything of that kind against us, with codegen of both run in the cloud (us outputs /tmp-only):
- switches: sp 267 = 267 after a manual [[switch_tables]] for 0x821C1CC4 (editions/it/sp_functions.toml); mp 226 =
  226 after two in editions/it/mp_functions.toml: the size switch 0x821E117C (the translated table was WRONG in IT:
  entries 24-28 point at the other two of 0x821E11F8/0x821E1200) and sub_8226FFC0's table at exactly 0x82270000
  (lis/addi 0: the analyzer missed it).
- code pointers in data not registered: IT had 3 (sp) + 7 (mp) vtable targets with no us counterpart (thunks, one
  getter): added as function starts. Left: data constants that look like code addresses (us has the same kind).
The installer builds from installer\payload\project: rerun build_installer.bat after any change to editions/,
cmake/ or the sources, or the install uses the old copy (it did once: same codegen error again).
The IT build uses the same user data folder (Documents\qos: saves, shader cache) as the English install: back up
saves before the play test.
Then 0x821C1D30 (return 16 in that switch; class tables call it too: a label once the switch was recognised): added
as a function start. **Italian runs (4 Dec 18:42): the user's existing (English) saves load and play.**
**Italian title-screen prompts (4 Dec 18:42-19:00)**: hints/start_prompts_it.png, _ps_it, _kbm_it: "SELEZIONA" over
"ESCI (TIENI)" (the disc's UI_SELECT, PLATFORM_QUIT "Esci", PLATFORM_HOLD "Tieni premuto" shortened: the user's
choice), tools/make_quit_hint.py LANGUAGES (redraws the English ones identically). src/menu_quit.cpp: menu_hint_images
has three per language, English then Italian; the Italian set when QOS_EDITION is it or user_language is 6.
The full wording didn't fit the renderer's hint limit (13600 texels; French doesn't fit even SELECTIONNER): new
native-plugin patch 0123 moves the hint image to a storage buffer of its own, up to 512x96 (shader checked with
glslangValidator; not built or run yet). SDK_BUNDLE bumped to qos17: rebuild the SDK (tools\build_native.bat) before
the next build_installer.bat, and upload the qos17 bundle to the "sdk" release before pushing (launcher.yml needs it).
The Italian pictures (167-171 wide) fit the old limit too, so they work without the new SDK.
Italian play test (user, 4 Dec 19:20): existing saves load and play as in English.
**French title-screen prompts (4 Dec 19:30)**: hints/start_prompts_fr, _ps_fr, _kbm_fr: "SÉLECTION" over "QUITTER
(MAINTENEZ)" (the EN/FR disc's french\ UI_SELECT, PLATFORM_QUIT "Quitter", PLATFORM_HOLD "Maintenez &&1": short, as
the Italian, user's choice). 272-276 px wide: needs native patch 0123 (qos17 SDK); an older SDK refuses it ("too
big") and shows no hint. menu_quit.cpp: set 2, with user_language 4.
Next: Japanese installer text (translations_pending.py), then more editions as discs turn up.
**0.2.8 released (4 Dec 19:5x)**: Italian, the installer, French as its own install, Italian/French prompts. Japanese
shelved (no disc; translations_pending.py stays). For 0.2.9: the install location is a text box (typed paths checked
after a 0.3 s pause; not a full path -> "Type a full path ..."; locked while installing).
**German and Spanish discs (4 Dec 20:0x, for 0.2.9)**: qos-de-game / qos-es-game in the repo folder (ignored).
German media 21551C6C, Spanish 76ECEE40, both PAL 00FF0000, one language each. Decrypted: the German executables
(sp and mp) are byte for byte the region-free disc's, the Spanish ones the Italian disc's; only the header differs.
So editions/de and es carry code.txt (us / it): cmake/edition.cmake builds an edition with the maps and function
lists of the edition its code.txt names (QOS_EDITION_CODE), keeping its own name (QOS_EDITION, the log, the
prompts) and shader refs. Codegen in the cloud: de = us exactly, es = it (same function bodies). Shader refs:
ff_shader_refs.py relocate (new): the 227 language-folder shaders found in german/ and spanish/ (9 in place, 218
moved), all rebuilt equal to us's; level files the same as the reference disc's (sizes; MontenegroTrain.ff de = us,
siena.ff es = it byte for byte). Prompts: "WÄHLEN" / "ENDE (HALTEN)", "SELECCIONAR" / "SALIR (MANTÉN)" (the discs'
UI_SELECT, PLATFORM_QUIT, PLATFORM_HOLD shortened); menu_quit.cpp: edition it/de/es decides, else user_language.
Launcher: German/Spanish installs get de/es with English as the launcher's second language (no code change).
Tested by the user (4 Dec 20:25 German, 20:37 Spanish): both install, play and show their prompts.
README lists both as "Coming soon" (pushed, 709b941). Next: commit the German/Spanish work and the typed install
path for 0.2.9.
**Language rules changed (user, 5 Dec 21:2x, for 0.2.9)**: the installer is in Windows' language (a supported
disc's language, else English) for first installs and reinstalls alike, and never switches. The disc decides the
game's language: a one-language disc its own; the English/French disc (the one exception) French when the installer
is French, else English: the English | Français choice is gone. After an install the launcher starts in the game's
language (always, also on a reinstall). Launcher header: English as a second launcher language for non-English
installs, none for English (unchanged). Back from the installer puts the launcher's language back.
Parked or dropped (user, 5 Dec): balance beam hint button (needs 5 languages' hint text and new glyph slots), auto
30 FPS for scripted moments (the whole game plays at 60 now), an installs list, English/French switching without a
reinstall.
**Automatic save backup (user, 6 Dec, for 0.2.9)**: on the first Play after a new build (qos.exe's size and time,
launcher.json "backup_build"), the saves are zipped first (saves-..._new-build.zip in <user data>\\backups, the last
3 kept; ones made with the button never removed). No saves yet: nothing made, the build recorded. A failed backup
asks before playing. Chosen over backing up at install/update start, since those never write to the saves: the
new build's first run is the risk.

**Audio options (user, 6 Dec, for 0.3.0; not built or run yet)**: src/audio_options.cpp (SP and MP), all in the
SDK's output stage (rex/audio/downmix.h, in v0.10.1), so no edition addresses. --speakers auto|stereo|headphones:
stereo/headphones set the SDK's audio_stereo_output (new tools/sdk-patches/0038, OWN_PATCHES own38: the fold even on
a surround device; set by name, so an SDK without it only logs a warning) and headphones folds rears at -6 dB, centre
0.85. --dialogue_boost: fold centre 1.41 / rears 0.5 (scale 1/(1+centre)); on 5.1 centre 1.41, rears and LFE 0.71,
output gain 0.71 (centre unchanged, fronts -3 dB, rears -6). --background_mute (default on): OnWindowFocusChanged
sets the SDK's audio_mute (an --audio_mute given at start stays). Launcher Audio tab: Speaker setup (Auto / Stereo /
Headphones), Dialogue boost, Mute in the background, translated. "5.1" left out as a choice: Auto already plays 5.1 on
a surround device and a stereo device can't. Needs an SDK rebuild (build_sdk.bat) and a new bundle at release.

**Multiplayer above 60 (user, 6 Dec, for 0.3.0; not built or run yet)**: mp/src/frame_rate_fov.cpp as single
player's fps_unlock.cpp: --frame_rate 20-1000, 0 = 1000; above 60 r_vsync held at 0 (MP pointer 0x8518BECC, from the
image: Dvar_RegisterBool sub_822BBE70; IT 0x8518BEDC, editions/it maps regenerated) and swaps immediate. Its own
setting since (user, 11:49): --mp_frame_rate (MP no longer reads frame_rate), launcher "mp_fps" on the Multiplayer tab
(default 60), the Display tab's note points there. To test: jump height and run speed at 60 vs 120 (CoD4-engine
movement can depend on the frame rate), and two PCs at different rates.

**Xbox LIVE via Xenia Web Services, step (a) (user, 6 Dec, 0.3.0; Windows first, server on the NAS; not built or
run yet)**: SDK patch 0039 (own39): rex/net_http.h (WinHTTP; stub elsewhere), rex/system/xam/xlive_api.h: --live_server
set -> at the first signin_state() check a thread does GET whoami and POST players {xuid, gamertag, machineId
FA00+mac, hostAddress, macAddress (02 + FNV of the XUID, stable)}; signin_state waits up to 5 s and returns 2 when
registered, else as before. XLIVEBASE 0x00058035 builds the console-format storage path (no backend storage).
Launcher: Multiplayer tab "Xbox LIVE server (optional)" -> live_server, written to qosmp.toml only (MP_ONLY_CVARS,
toml_cvars). Client reference: AdrianCassar/xenia-canary netplay_canary_experimental b16200a (23 Nov). Server:
Xenia-WebServices ead6f2a (28 Nov), image built on the PC, loaded on the NAS, compose YAML in the chat of 6 Dec
~12:10 (backend + mongo, port 36000). Docker Desktop on Windows hides client addresses (whoami gives its gateway),
so the NAS (Linux) is the right host. Next: (b) the online XUID rule, (c) XSession create/search/join/leave
against title/{id}/sessions, XNADDR from the server's address, (d) QoS, (e) UPnP, (f) public server question.

**Poster layout for the launcher and installer (user, 6 Dec, for 0.3.0; not built or run yet)**: from the design
canvas rows "Launcher redesign: the poster" / "Installer redesign: the poster". tools/make_launcher_art.py (Pillow, the
Marcellus font from google/fonts ofl/marcellus, OFL; only the pictures ship) makes installer/art/: paper.png (header,
fades into BG), ground.png (footer rubble), title_{en,de}_{L,S}.png (fr/it/es use en; ja falls back to text). In
qos_installer.py: new BG/PANEL/UNLIT/EDGE/TAB_OFF/GROUND_* colours, art(), PosterHeader (Canvas: paper, "0 0 7",
title picture, RECOMP; put()/text_right() for the right-hand space), GroundBar (Canvas: ground, add() widgets left /
right per row, add_text(); widgets take bg_at(row), Tk has no see-through widgets). Launcher: version + language
buttons + the update banner (UPDATE AVAILABLE / version / You have / Download and update + What's new) in the header's
right; Play SP/MP, Save settings, Quit, Defaults on the ground, status line and Close launcher under them; tabs all
drawn as shapes (closed TAB_OFF, 6 px short of the card), the open one bold. Installer: same header (S) with the
slogan at the right; Back / Open log / INSTALL on the ground (go_btn GROUND_OFF while it can't be pressed). PyInstaller
adds art/. Tabs moved to a row above the page (user, 18:30): RoundedTab rounded at the top, as wide as its name;
font/padding shrink (10pt pad 11 -> pad 7 -> 9pt pad 6) until all ten fit 900 px (French and Spanish are the longest).

**Two-column tabs (user, 6 Dec, for 0.3.0; not built or run yet)**: from the canvas row "Launcher tabs: two columns,
grouped". _page() returns a compact box (make_compact) for the left column, box.right for the right, and a hint bar at
the page's bottom; in compact boxes setting_name() is a right-aligned capitals label (LABEL_WIDTH 150), _subheading() a
copper group heading (also names rows of buttons under it), note() becomes the description of the row above
(bind_hint on that row's widgets: Enter/FocusIn), or a deep-copper remark when no row is above. _toggle() is the slide
switch now (was an Enabled | Disabled group). Controls: each device's settings in two columns of their own, the map
across both. Credits: two columns of copper names, no hint bar (hints=False). Game files: "Install again..." /
"Locate install...", Check for updates in its own Updates section. Multiplayer's own field of view: --mp_fov
(mp/src/frame_rate_fov.cpp; MP no longer reads fov), launcher "mp_fov" (load_settings starts it from "fov" once).
New strings translated (de/fr/es/it), plus the missing "Extra stick dead zone (%)".

**Saves tab (user, 20:13)**: copper heading, the summary with the four buttons beside it, a borderless striped
Treeview with copper headings. **For the 0.3.0 notes**: a079145's Release-note mentions an Overview tab that was
dropped again; leave that part out.

**Overview tab (dropped again, user 20:05: update details went to Game files' Updates section, self.update_row; the
Last save line is back above the ground) and Play in the header (user, 6 Dec, for 0.3.0)**: canvas rows "Overview" and
"Where Play SP / Play MP could go" (option 1). TABS starts with Overview, the launcher opens on it
(_build_overview, after the other tabs: Your game = disc + Change disc, last save, newest backup (_backup_summary),
version / update; Progress = achievements count, bar, latest; Multiplayer = gamertag, System Link or Xbox LIVE
server, DLC packs; a rust strip while a cheat or slow motion is on; "Your setup" links under it). Play SP / Play MP in
the header's right under the language buttons, with a small UPDATE AVAILABLE notice above that opens Overview, whose
Version row then has Download and update + What's new (_show_update). The ground is one row (62 px): Save settings,
Quit, status, Close launcher switch, Defaults. The "Last save" line above the ground is gone (AI note keeps a line).

**No English backup language (user, 6 Dec 20:58)**: launcher_choices() gives the game's language alone (English only for
a language without launcher text), so the header has no language buttons; a stored launcher_language "en" falls back.
Installer language logic checked (user, 21:35): installer = Windows' language if a supported disc has it, else English;
game = the disc's (EN/FR: French on French Windows, else English); launcher = the game's, after install and reinstall alike.
Then (user, 21:41/21:49): the game's language is picked in step 1, under the disc (lang_box, _draw_languages): the
disc's languages as a button group, lit at first by the rule above; the one picked is the game's and the launcher's.
A two-language disc keeps step 1 open until a language is clicked (then the install location opens); a one-language
disc moves straight on. Step 1's summary shows the disc and the language. Fixed: Locate install now sets the game language from the located disc (the same rule when the stored one isn't the
disc's) and switches the launcher to it; before, the launcher kept the previous install's language.

**SDK rebuilds: tools\build_native.bat, never build_sdk.bat alone** (user hit it 6 Dec 21:48): build_sdk.bat clears the
SDK's install folder and builds it without the native renderer, so the installer packs no rexgpu-nativerd.dll and Play
says the native renderer isn't beside qos.exe. build_native.bat runs build_sdk.bat with TBC_NATIVE=1.

**Build fixes (user, 6 Dec 22:07, Spanish reinstall over an English one)**: (1) multiplayer didn't link since mp_fov
(a079145): src/lod.cpp declared --fov, which MP no longer defines; lod::OnFrame now takes the field of view (SP
passes fov, MP mp_fov). (2) A reinstall from another edition into the same folder failed with "qos_pch.h has been
modified since the precompiled header": the build's own codegen rewrote it mid-build. The installer now keeps
project/out/edition.txt (and mp/out) and, when the disc changes, deletes generated/default so codegen_first generates
it before the build. No marker (older installs) counts as the same disc, so the first such reinstall still hit it
(22:14, MP only): build_and_retry now also catches it, as drop_stale_pch: a cmake_pch*.pch older than the generated
*_pch.h is deleted and the build runs again. MP build failures are still only logged ("single player is fine"), and a
failed link leaves the previous qosmp.exe in place, which is why German looked fine.

**Sliders (user, 6 Dec 22:38)**: tk.Scale (raised box, number above the knob) replaced by _slide_bar, a Canvas drawn
like the mockup: 4 px TROUGH, copper up to a round copper knob with a KNOB rim, the value (with ° or %) on the right.
Click/drag, Left/Right and the wheel move it; all five sliders (fov, brightness, deadzone, mouse_sensitivity, mp_fov)
go through _slider. Mockup canvas: every button group is now a horizontal option selector (arrows, value, pips);
the launcher's too (22:41): _buttons now draws one (every _choice row, and the header's launcher language).
Arrows stop at the ends; a click on the label, Space or the wheel steps on; Left/Right with the keyboard. Rows are a
few px taller than with the button groups. The installer's two toggle_groups (disc image / folder, game language)
are unchanged.

**Release 0.3.0 prepared (user, 6 Dec 22:56):** QOS_RELEASE, VERSION and GAME_VERSION 0.3.0 (installs rebuild), SDK
bundle qos18 (SDK patches 0038 audio stereo output, 0039 Xbox LIVE sign-in), notes docs/releases/0.3.0.md (no Overview
tab: dropped before release). Steps: build_native.bat, build_installer.bat, upload payload\sdk\...qos18-win-amd64.zip
to the "sdk" release, push the tag v0.3.0, wait for launcher.yml and linux.yml, check the draft, publish.

**Dark mode (user, 6 Dec 23:46; mockup: canvas row "Dark mode"; not run yet)**: qos_installer.py LIGHT / DARK
palettes (THEME_KEYS, plus ODD_ROW and RECOMP), use_theme(dark) rebinds the module's colours; the launcher's copies
(imported by name) follow through use_launcher_theme. Light by default; settings.json "dark_mode", set by the switch at
the right end of the Last save line (sun, switch, crescent moon; the mode's picture copper). Turning it saves at once
(as the launcher language did), re-styles the window (setup_style, style_title_bar, which also sets Windows' dark title
bar, DWMWA_USE_IMMERSIVE_DARK_MODE 20) and draws the launcher again through on_language. art() takes <name>_dark.png
in dark mode: paper_dark.png and title_*_dark.png from make_launcher_art.py (--dark-only made them; the light files
unchanged). The ground and install log stay as they are. The standalone installer stays light.

**Graphics card and last save (user, 7 Dec 18:38; not run yet)**: Graphics > Performance "Graphics card" from Wanted:
Weapons of Fate's launcher: vulkan_gpus() (ctypes: vkCreateInstance / vkEnumeratePhysicalDevices /
vkGetPhysicalDeviceProperties, deviceName at byte 20), saved by name in settings "gpu" (default Auto), written as the
SDK's vulkan_device (gpu_index: -1 = the SDK's pick, dedicated first, also when the saved card is gone); shown when
Vulkan lists a card or one was picked before. That the native renderer honours vulkan_device is assumed, as in WWOF:
check with two cards. The last save moved into the header under the launcher version (two canvas text items,
last_save_item and last_save_date_item; the date on its own line); the line above the ground keeps the AI note and the
dark mode switch.

**Controls tab layout (user, 7 Dec 20:57; not run yet)**: the chosen device's settings and its aim assist in the left
column under Input (one compact box per device, row 3 of the left box: in the page grid it started under the map), its whole map in the right column from the top (a box
in box.right), its pairs in two columns (user 21:01; one at first). pad_settings / kbm_settings are now
(settings, map box) pairs that _input_device_changed shows and hides together.

**Xbox LIVE step (a) works; storage downloads (user, 10 Dec 19:18-19:40)**: server on the NAS (TrueNAS app "xenia-ws":
node:24 cloning Xenia-WebServices f256139 and building it at start, mongo:8; datasets <pool>/xenia-ws/{app,mongo};
YAML in the chat of 10 Dec). game_mp.log: "xlive: online as <gamertag> (<xuid>) from <LAN address>",
Live_UserSignedInToLive. Then a crash after ~20 s (crash-10752, crash-23308: write to guest 0 in sub_8237CBE0 after
"BaseHeap::Alloc failed to find contiguous range"): signed in, the game asks for its playlists and stats with
XLIVEBASE 0x00050009 (XStorageDownloadToMemory), unimplemented, and asked again every frame (2,514 times: "Error
getting playlists" / "Error getting stats"), leaking ~0xD000 of guest memory per try. SDK patch 0040 (own40, bundle
qos19): 0x00050009 GETs <server>xstorage/title/<ID>/<file> (the server's TitleManagedStorageArchiveXbox360 copy:
415607FF has playlists.info, clantags.csv, ffotd_mp-<language>.ff); per-user / clip files and missing ones answer
X_ONLINE_E_STORAGE_FILE_NOT_FOUND as the overlapped's extended error (xlive::SetExtendedError, taken by
XMsgStartIORequestEx). Log "xlive: storage <path>: ..." once per path. The server needs the archive in
src/xstorage/title and xstorage "true" (YAML updated 10 Dec). If "stats" is a per-user file and the game still
retries on not-found, look at what it does with the extended error (sub_8237CBE0's caller chain) next. Syntax-checked
with clang in the cloud; not built.
Server setup and the ways to let others use it (Tailscale; Cloudflare Tunnel / Funnel with nginx "true"; port
forward + reverse proxy; the before-going-public list) are written up for players in docs/xbox-live-server.md (user,
10 Dec 19:55), linked from docs/multiplayer.md.

**Xbox LIVE step (c): sessions (user, 10 Dec 20:00; written, syntax-checked, not built)**: 0040 works (user 19:57:
playlists.info 14662 bytes from the server, no retry loop, no crash; motd-mp-english.txt 204, mpdata per-user not
found). Hosting a Live match worked locally but nothing was published, so a second copy saw no session. SDK patch 0041
(own41, bundle qos20), xgi_app.cpp namespace live: Live = flags & (presence|stats|matchmaking|arbitration) and
xlive::Online(). Host XSessionCreate: XNKID first byte 0x8_ (online peer), POST title/<id>/sessions {xuid, title,
sessionId, flags, slots, hostAddress = whoami address, macAddress, port = 11000 + 16 * netplay slot}, then POST
.../properties (base64 20-byte records as the server's Property.ts: ID LE at 0, type at 4, value BE at 12, strings with
length at 12 and bytes from 20): recorded contexts (0xB0006) and properties (0xB0007), GAMER_HOSTNAME = gamertag,
X_CONTEXT_GAME_TYPE 1 if no context (the server's search skips sessions without a context and a property). Modify ->
.../modify, join/leave (local: our XUID) -> .../join, .../leave, delete (host) -> DELETE. Search (0xB0016, 0xB001C,
0xB0065) -> POST .../search without filters (all open MATCHMAKING sessions but our own); SearchByID(s) (0xB001B,
0xB0060) -> GET .../<id>. Results: header + 0x5C records, XNADDR = netplay::BuildXnAddr(host IP, slot from port),
contexts / XUSER_PROPERTY (24 bytes) / strings placed in the rest of the results buffer. xlive_api: Online(), Xuid(),
Mac(), Gamertag(). Test: two copies on one PC, both with the server set: host an Xbox LIVE match on one, search on the
other; log lines "xlive: hosting session", "xlive: session search (query N): M found". If the game doesn't list or
join: check which session messages it sends (REXKRNL_DEBUG lines need --log_level=debug) and whether the session has
MATCHMAKING (server's search filter).

**0041 test (user, 10 Dec 20:11-20:16)**: Host via the map-pick route created gameSession with flags 33 (decimal,
0x21: host + peer network, System Link style, XNKID 0x02...): not Live, not published (on real Live too that kind is
invite-only). Choosing Xbox LIVE: a session did appear on the server, then the game said it couldn't get the Xbox
LIVE address information: XNetGetTitleXnAddr returned only STATIC | ETHERNET. SDK patch 0042 (own42, bundle qos21):
signed in, it adds GATEWAY | DNS | ONLINE (0x20 | 0x40 | 0x80, as the fork) and writes the whoami address into
inaOnline (bytes 4-7; ParseXnAddr still uses ina); XNetXnAddrToMachineId returns 0xFA00 + abEnet when signed in.
Also in 0042 (user 20:19: a killed game's session stayed on the server): after registering, DELETE
DeleteSessions/<player MAC> clears this player's leftover sessions (the server otherwise expires a session 1 h after
its last update: SessionSchema updatedAt expires '1h').

**Server setup files and their release (user, 10 Dec 20:22)**: server/ (compose.yaml for Docker/NAS/TrueNAS,
windows/setup.bat + start.bat for Windows without Docker, README.md) downloads Xenia-WebServices f256139 and
TitleManagedStorageArchiveXbox360 at first run; neither is in the repo (MIT code we'd have to maintain; the archive is
game data). docs/xbox-live-server.md points at it. Plan: once Live sessions work, release them together with the
SDK patches 0040-0042 and these files under a separate tag that doesn't start with v (e.g. live-server-1: the v*
workflows don't run), its release holding a zip of server/.

**0042 test (user, 10 Dec 20:25)**: the Xbox LIVE menu works (party sessions hosted on the server: flags 0x29 party,
0x223 party presence). Private match: gameSession flags 0x27 hosted and published, then "ERROR: Microsoft error 1627
when trying to listen for QoS queries for gameSession" and the match ended: XNetQosListen was a stub returning
ERROR_FUNCTION_FAILED. SDK patch 0043 (own43, bundle qos22): XNetQosListen keeps listen data per XNKID (enable / set
data / disable / release) and, for an online-peer key while signed in, POSTs it raw to .../sessions/<id>/qos
(content type application/x-www-form-urlencoded so the server's rawBody has it; net::HttpRequest got a content_type
argument). XNetQosLookup attaches each target's listen data (local map, else GET .../qos) with DATA_RECEIVED (0x08).
The user pointed at the server's own patch for 007 (patches/415607FF - Quantum of Solace.patch.toml, "Enable QoS
Systemlink", host only): nops the bne at 0x8228FA5C / 0x8228FA68 in sub_8228F950 (see 25 Nov notes above). Not
applied: our System Link works on one PC without it; apply as a hook if a two-PC System Link host never answers
"getinfo".

**0043 test (user, 10 Dec 20:34-20:37)**: private match created and played; after it the sessions stayed listed on
the server. Cause: XamSessionCreateHandle gave every session handle 0xCAFEDEAD and XamSessionRefObjByHandle object
0xDEADF00D, so 0041's map (by object) held one entry: party (0x29), party presence (0x223) and game (0x27) sessions
overwrote each other; the party presence session's leave/delete at 20:34:50 "closed" the game session's ID, the
party sessions were never deleted. SDK patch 0044 (own44, bundle qos23): a handle per session (0xCAFE0001 up) and an
object per handle (0x40 zeroed bytes from SystemHeapAlloc). Next: check each session is deleted when its delete comes
(the log's "xlive: session ... closed" per session), and what the game deletes when a match ends vs when leaving the
lobby.
Killing the game left its session on the server (sessions expire 1 h after their last update, SessionSchema): 0042
also sends DELETE DeleteSessions/<MAC> at sign-in (xnet.controller: the sessions of that IP + MAC). Tag own43, bundle
qos22 (0042 changed after own42 was handed out).

**Find Game test (user, 10 Dec 20:58-21:00, two players on one PC, 0044 in)**: both in Find Game, no lobby for either;
Player2's log: XSessionSearchEx (query 7, playlist 6) -> 0 found, again every frame (7,000+ times). The game's logic
(default_mp.xex): search results 0x822e6da8 -> after its two search passes (0x822e45c0) it hosts its own lobby only if
0x821d23c8 says so, which needs 0x822df2b8: NAT type (0x8254c204) not strict, a service QoS lookup started (byte
0x84e8bcd5) and its measured upload rate (0x84e8c2e8 = XNQOSINFO.dwUpBitsPerSec of XNetQosServiceLookup's answer,
logged "Our upload bandwidth is approximately %i bytes per second") >= 128000/192000/256000/384000 bit/s for 1-4/5-6/
7-8/more players (0x8225fe48). Otherwise it starts the search over (0x822e6308). Our XNetQosServiceLookup answered
count 0, the game kept waiting for it, and nobody ever hosted. SDK patch 0045 (own45, bundle qos24): one complete entry,
20 ms, 10 Mbit/s up, 50 down. Expect "Our upload bandwidth is approximately 1250000 bytes per second" in the log, then
the first player in Find Game hosting a lobby (0 found, then XSessionCreate gameSession with public slots) and the
second finding it.
**0045 test (21:10-21:13)**: 0045 was in the build (its constants are in rexruntimerd.dll) but no "upload bandwidth"
line: the game only starts that QoS lookup (0x822df410) from its notification loop (0x822e0628, XNotifyGetNext) on
XN_LIVE_CONNECTIONCHANGED (0x02000001) with XONLINE_S_LOGON_CONNECTION_ESTABLISHED (0x001510F0), where it also reads
the NAT type (strict = 3 ends with an error). The SDK never sent that notification. SDK patch 0046 (own46, bundle
qos25): KernelState::NotifyLiveConnected, called by xlive::Connect once online; broadcast once and given to each
listener made later.
**0046 test (user, 10 Dec 21:20-21:33): Find Game works over Xenia Web Services.** Player 1 hosted a lobby, Player 2
(second instance, same PC) matched into it, and a full game was played. The archive's playlists.info needs 4+ players
(Teamwork 6); for the two-player test party_minplayers / scr_vs_minplayers were set to 2 in the server's copy
(src/src/xstorage/title/415607FF/playlists.info on the NAS, backup .orig) - test only, not for the guide. A second
instance on one PC needs --background_mute=false to keep its sound while the other window has the focus.
Later the same evening: leftover sessions gone after the match (0044 checked); committed 46c8bb7.

**Joining a private match (SDK patch 0047, own47, bundle qos26): works (user, 10 Dec 21:56).** The game's Party Invite runs
"xshowfriendslist" -> XamShowFriendsUI (0x822df1d0). Accepting an invite: notification loop case
XN_LIVE_INVITE_ACCEPTED (0x02000002, param = user index) -> 0x822dffd8: XInviteGetAcceptedInfo (0x8237ace0: XLIVEBASE
0x58023 through XMsgInProcessCall, arg2 = parameter table of 16-byte entries, value at +8: &user index, XINVITE_INFO*)
-> title must be 415607FF -> Live_MPAcceptInvite (0x822dfb20, its third argument = fFromGameInvite). XINVITE_INFO here:
invitee XUID +0, inviter +8, title +16, XSESSION_INFO +20 (60 bytes), fFromGameInvite +80. Xenia Web Services has no
friends or invites; GET title/<id>/sessions/search lists the advertised sessions with the host's XUID. 0047: the
friends list (an ImGui dialog) lists other players' sessions with PRESENCE and without JOIN_VIA_PRESENCE_DISABLED
(the private game session 0x27; the party ones 0x29/0x223 are left out) and open slots, gamertags from
players/presence; choosing one stores it and broadcasts XN_LIVE_INVITE_ACCEPTED; 0x58023 answers it with
fFromGameInvite = 1 (a private match has only private slots). Test: host creates a private match; the other player in
the Xbox LIVE menu picks Party Invite, then the host's game.

**Windows server tested (user, 10 Dec 22:06-22:22)**: server\windows\setup.bat ran through (winget Node.js, MongoDB,
Git; clone, archive, npm ci, build, firewall rule). start.bat failed first ("'node' is not recognized"): a Command
Prompt opened before the Node.js install lacks it on PATH; start.bat now adds %ProgramFiles%\nodejs and checks for
node (setup.bat already did). Then both Find Game (playlist minimums lowered to 2 in the local test copy,
server\windows\xenia-ws\src\xstorage\title\415607FF\playlists.info, original beside it as .orig; not in git) and
Party Invite (0047) worked against it. Docs: TrueNAS and Windows tested, Docker on Linux not yet. .gitignore:
server/windows/xenia-ws/ and server/data/.

**HTTPS (asked 22:13)**: nothing to do on the server (it speaks HTTP only). On a LAN or Tailscale plain http is fine;
open to the internet, a tunnel (Cloudflare Tunnel, Tailscale Funnel) or a reverse proxy (Caddy, Nginx Proxy Manager,
Let's Encrypt) adds it, with nginx "true" so the server reads X-Forwarded-For. The client's net::HttpRequest is WinHTTP
(https:// works, WINHTTP_FLAG_SECURE; certificates must be trusted by Windows: no self-signed). On Linux
net_http.cpp is a stub ("Xbox LIVE (Xenia Web Services) is Windows-only for now"): Linux builds can't sign in.
To do: a Linux HttpRequest (libcurl or sockets), and a line about it in docs/xbox-live-server.md.

**The server's "Enable QoS Systemlink" patch (asked 22:22), not added**: Xenia-WebServices
patches/415607FF - Quantum of Solace.patch.toml NOPs 0x8228FA5C and 0x8228FA68 (default_mp, hash BC3F3CCCF880F4EC).
That is SV_ConnectionlessPacket (0x8228F950): on "getinfo" it sets the reply address's type to 3 only when the
sender's address starts 0.0 (an XNet-style address); Xenia's peers have real IPs, so without the patch the host
doesn't answer getinfo there. Our System Link (own UDP transport) already works between copies of the port, so it's
not needed for that. Options put to the user: cross-play with Xenia Canary (much more: our transport isn't Xenia's),
System Link over the internet through the server (Xbox LIVE already covers it), or the patch behind an off-by-default
setting for a two-PC getinfo failure. User's answer: players run their own private servers (Xbox LIVE); no choice
made on the patch.

**Xbox LIVE state (10 Dec 22:24)**: own servers on TrueNAS / Windows / Docker; sign-in, title storage, Find Game,
private matches joined from Party Invite (games on the server listed; no friends list, host can't send invites),
sessions cleaned up. Next: the separate server release (non-"v" tag, server/ files zipped, SDK patches; no server
code), Linux HttpRequest, a two-PC test, UPnP, host-sent invites, controller navigation of the join list (untested).

**Server release 0.1.0-server (10 Dec 22:33-22:38)**: server/ split into windows/, truenas/ (xenia-ws.yaml with <pool>
paths, the NAS's setup) and linux/ (compose.yaml), each with a README (fb4158f). Three zips (each folder + the guide;
.bat with CRLF) and notes in installer\dist\server-release on the PC; the user publishes with gh release create
0.1.0-server --target fb4158f... --latest=false (this session can't create releases or push tags). Notes say it needs
game 0.4.0 or later (the next update was renamed from 0.3.1 to 0.4.0, user 22:38). e113c4d ("updated handoff.", from
the PC) had dropped the *.bat eol=crlf rule and these HANDOFF notes; restored with the 0.4.0 release commit.

**Release 0.4.0 prepared (10 Dec 22:40, user: "release the launcher as 0.4.0 for windows and linux")**: QOS_RELEASE,
launcher VERSION and GAME_VERSION 0.4.0 (installs rebuild), SDK bundle qos26 (SDK own47: Xbox LIVE patches
0040-0047), notes docs/releases/0.4.0.md. The Windows build on GitHub takes the bundle from the "sdk" release, which
had qos18 at most: qos26 must be uploaded there first (gh release upload sdk payload\sdk\rexglue-sdk-0.10.1-qos26-
win-amd64.zip). Then the user pushes tag v0.4.0, waits for launcher.yml and linux.yml, checks the draft, publishes.
Linux: Xbox LIVE can't sign in there (net_http.cpp stub), said in the notes.
**0.4.0 and 0.1.0-server released (user, by 13 Dec):** v0.4.0 with QuantumOfSolace.exe and both Linux files; the
server release with its three zips; qos26 on the "sdk" release.

**Repo and SDK moved (user, 13 Dec):** the clone and 007's SDK work folder moved to another drive (paths not kept
here). tools\build_sdk.bat / build_native.bat and installer\build_installer.bat take the SDK work folder from the
QOS_SDK_WORK environment variable (setx once), else C:\rexglue-src-007 as before; build_sdk.bat restarts the SDK's
build folder when its CMakeCache names another source folder (a moved work folder). After a move: delete the game's
out\build\win-amd64-relwithdebinfo\CMakeCache.txt and mp's, reconfigure with -DCMAKE_PREFIX_PATH=<work
folder>/rexglue-sdk/out/install/win-amd64. Done on the PC: both games build against the moved SDK (its files, a
copy of the own47 build, weren't rebuilt).

## Resume here

- **Release 0.6.3 prepared (28 Dec, user):** QOS_RELEASE, launcher VERSION and GAME_VERSION 0.6.3 (installs rebuild), SDK bundle
  **qos36** (native 0128 and 0129; the SDK's own patches unchanged): upload it to the "sdk" release before the tag. Notes
  docs/releases/0.6.3.md: draw state reuse, V-sync, quality presets, 480p, Original edge smoothing. A full release, not a
  second test one (user asked; the player it was for has left, and the renderer's own check covered five levels). Tag v0.6.3
  on the release commit by its ID.
- **Draw state reused between draws (28 Dec, native 0129, works, user: looks right; not released yet, needs a new SDK bundle):**
  92% of draws in the opera house change no state register, shader or primitive type, yet everything was worked out again
  for each. Now kept from the last draw: shader variants, targets, viewport, system constants, pipeline, pass, scissor,
  dynamic state, and the textures (~60% of draws) while no fetch constant was written. The renderer's log line "draw state
  reused for N of M draws a frame, textures for T". Opera house opening, 4K output, profiler on: ~11,000 draws 13.5 -> 10.9 ms
  in draws (1.23 -> 0.98 us each), frames 15.8 -> 13.1 ms. BOTS_GFX_STATE_MEMO=0 off; =check compares instead of
  reusing: 3.16 billion parts over 18 minutes of White's Estate, Siena, the opera house, the sinkhole and the train, 0
  different. The train with it on: 59-60 FPS at 15,000-16,000 draws (was 48-53 with =check), 0.73 us/draw (was 1.06),
  no errors. In-game cutscenes with Original edge smoothing off look right (user, same run). Left per draw at 11,000 draws:
  constants 1.6 ms, textures 1.6, tracker 1.5, descriptors 1.2, setup 0.9, indices 0.9, record 0.8.
- **V-sync fixed (28 Dec, works, user; not released yet):** the launcher's V-sync set the runtime's --vsync, which is a 60 Hz
  timer of its own that the game's swap waits for, not the screen's refresh: a frame that took 17 ms waited until 33,
  and the swapchain stayed on IMMEDIATE (mode 0), so it never stopped tearing. Now --vsync is always false and V-sync on leaves out
  the tearing present modes (vulkan_allow_present_mode_immediate and _fifo_relaxed false: MAILBOX, mode 1, else FIFO).
  The game logs "the runtime's vblank timer ...". Same spot, renderer slowed on purpose, ~10,500 draws, 60 cap: 33 FPS
  (500 of 600 frames over 25 ms, 13.6 ms idle) -> 57 FPS (none over 25 ms).
- **Issue 13 again (28 Dec, log of 0.6.2-test1, plugged in, 1080p, 120 cap, opera house):** no more 17 -> 33 ms jumps (above 60
  the timer isn't used). 10,690 draws: 25 ms a frame, GPU 23.4 ms, renderer ~23.5 ms with 2 render threads (Auto would be
  4). In his earlier logs 7-12 ms of every frame was that timer's wait, not work. Told: 720p, Render threads Auto, 30 or 40 cap.
  He has since gone back to the PC version.
- **Quality presets (28 Dec, user's design, after another launcher's; not released yet):** tiles over the Display tab:
  Built-in graphics / Original / Balanced / Quality / Custom (PRESETS in qos_launcher.py; ui.PresetTile). They set render
  resolution, upscaling, edge smoothing, anti-aliasing, texture filtering and detail distance; only Built-in graphics sets
  the frame rate (40), and the next preset gives the player's own back (fps_before_preset). Quality's render resolution
  follows the output resolution. Original is the defaults. Pointing at a tile lists its values at the right; "Was 1080p"
  stays under each setting it changed until that is changed by hand (before_preset); Custom brings the player's own mix
  back (custom_mix). "For this PC" on the first tile when the game's card is the processor's own (built_in_graphics).
  Balanced's and Quality's values are guesses: only checked on an RTX 4080 SUPER.
- Dev runs one after another from a prompt: `start "" /wait qos.exe ...` (a windowed program isn't waited for).
- **0.6.2-test1 on the Intel laptop of issue 13 (27 Dec, two logs, Siena rooftops):** the player reports drops from 60 to 30 at
  every render resolution. Not the GPU: at 480p with the smoothing off, 5,634 draws a frame, GPU 11.2 ms, renderer CPU 14.4 ms,
  wall 29.3 ms. Slow frames go from 17 straight to 33 ms (of 600, 455 over 20 ms and 451 over 25), so V-sync is most likely on
  (the log doesn't record it; the same in his 0.6.0 log); battery saver was on in both. Calmer parts with ~2,600 draws: GPU
  13.2-13.7 ms at 720p, 9.1-10.2 at 480p, both with the smoothing off. Preparing the shaders for 480p took 736 s there.
  Asked him for a run with V-sync and battery saver off. If it still dips, the next step is the renderer's CPU cost per draw.
  Not checked: cutscenes with the smoothing off. README "What to expect" and the notes' wait times written for 0.6.3.
- **Test release 0.6.3-test1 prepared (29 Dec, user):** a GitHub pre-release, never `--latest`. Linux only: a Steam Deck player's
  0.6.3 install stopped with "Some build tools are missing: CMake 3.25 or newer" with CMake 4.4 installed; their strace shows
  `cmake --version` started and gone with exit code 1. PyInstaller's LD_LIBRARY_PATH: the launcher carries OpenSSL 3.0.2 (built
  on Ubuntu 22.04), the system's CMake loaded it through libcurl and the loader stopped it ("version ... not found"). Clang
  doesn't use it, so only CMake was missing. `_tool_version`, `linux_cxx23_ok`, the pkg-config check and `run_logged` now use
  clean_env() on Linux (Windows as before). Reproduced and fixed in the cloud with a stand-in old libcrypto; not run on a Deck.
  GAME_VERSION stays 0.6.3 and the SDK bundle qos36 (nothing in the game changed). Next: 0.6.4, not 0.6.3-anything. Wanted's
  installer has the same check; Bourne and Eat Lead build in a container.
- **Test release 0.6.2-test1 prepared (27 Dec, user):** a GitHub pre-release, never `--latest`, so the launcher doesn't offer it.
  Named after the release before it: version_key counts "-test1" as newer than the plain number, so 0.6.3-test1 would never
  be offered 0.6.3. SDK bundle **qos35** (native 0128). The 480p and edge smoothing options below. 0.6.3 next, with a new
  number in the same places; its bundle can stay qos35 if the renderer doesn't change.
- **"Original edge smoothing" switch (27 Dec, user, not released yet; needs a new SDK bundle, qos35):** native 0128,
  BOTS_GFX_MSAA_OFF=1; launcher Display > Picture, on by default. The game draws its 3D view (1024x608) with 2x MSAA, which 0002
  draws supersampled (1024x1216); off, one pixel each. Only 2x surfaces: 4x ones are how the XDK clears, always from the
  corner in the traces (Blood Stone's 0203 turned those off too and broke its picture). Checked by the user in White's Estate,
  phone and pause menu: looks the same. GPU ms on an RTX 4080 SUPER, same spot (logs 383-386): 720p 3.0 -> 2.9, 4K 10.6 ->
  7.3. Not measured on built-in graphics; a cutscene hasn't been looked at.
- **480p render resolution (27 Dec, user, not released yet):** launcher Display > Render resolution has 480p (360p at 21:9) in
  front of 720p: BOTS_GFX_RENDER_SCALE 0.666667, which the renderer had already (no new SDK). The whole frame is drawn smaller,
  HUD and text too; the present pass scales it to 720p, the upscaler or the window from there (no FSR on Linux). For the
  Intel laptop of issue 13 and the Steam Deck, limited by its GPU at 720p. Looks OK (user, log 382: Siena, 853x480 with
  FSR 1, no errors); what it gains on a slow GPU isn't measured yet. The first start at a new render scale compiles every
  pipeline again: 88 s on a fast PC (RTX 4080 SUPER, 10 threads), so a new install takes that long too.
- **Release 0.6.2 prepared (27 Dec, user):** QOS_RELEASE, launcher VERSION and GAME_VERSION 0.6.2 (installs rebuild), SDK bundle
  **qos34** (native 0127; the SDK's own patches unchanged, own51e): upload it to the "sdk" release before the tag. Notes
  docs/releases/0.6.2.md. Tag v0.6.2 on the release commit by its ID.
- **"Preparing shaders" screen (27 Dec, user; mocked up first, layout A):** native 0127, native-plugin/shader_screen.h (texts in
  five languages, drawn with overlay_panels.h), src/shader_language.h (`--shader_screen`: auto = the game's language, or
  off; set at every start by both programs). At the first frame, if `<title id>.prepared` (beside the pipeline cache) has no
  line for this GPU, driver, render scale, refs file and renderer build, and more than ~2 s of work is left after one second,
  the game is held behind it (IssueSwap doesn't return); Skip is Enter or A. After Skip, or when it's still going 20 s after
  a start without the screen: full speed while a frame has under 300 draws (menus, videos and loading have under 50, play
  over 1,000), else one job at a time on a low-priority worker, with a note bottom right. The pipeline cache is saved once a
  minute while held. Doesn't notice compiled shaders deleted behind its back (they're compiled in the background again;
  user: leave it). Test: BOTS_GFX_WARMUP_SLOW_MS=100 slows the compiling; logs "shader screen", "game held", "shaders ready".
  Tested (user, logs 378-381): full wait 75 s, Skip, no screen on the next start, and White's Estate played for 5.5 minutes
  at a steady 30 FPS with 2,250 pipelines compiled meanwhile, no draws waiting. Not tried: multiplayer, Linux, a slow PC.
  Why: the two screenshots of issue 13 below (720p while compiling: 15 FPS, GPU 63.9 ms, CPU 31%; 1080p with nothing
  compiling: 24 FPS, 30.3 ms, 10%). It should take out that slowdown; 24 FPS at 1080p has other causes (GPU only 71% busy).
  **Proven on that laptop (27 Dec, his next 0.6.0 log):** he waited at the menu until everything was compiled (266 s, with menu
  frames of up to 1.4 s), then White's Estate at 720p with ~5,000 draws: ~21 ms a frame (45-50 FPS), GPU ~18-19 ms, renderer
  CPU ~11.5 ms, on battery saver at the start. While compiling, same level and draws: 41-50 ms, 38-46 ms, 22-27 ms. For the other ports: Bourne has a shader list (5,418) and needs
  the patch refitted; Wanted takes it almost as is but has no shader list yet.
- **Release 0.6.1 prepared (27 Dec, user: "release the new cheats as 0.6.1"):** QOS_RELEASE, launcher VERSION and GAME_VERSION
  0.6.1 (installs rebuild), the same SDK bundle qos33, notes docs/releases/0.6.1.md: the three cheats below. A 480p render
  resolution for built-in graphics is kept for a later update (user). Tag v0.6.1 on the release commit by its ID.
- **Cheats "Auto lockpick" and "Auto balance" (26-27 Dec, user):** `--cheat_auto_lockpick`, `--cheat_auto_balance`, launcher
  Cheats tab (five languages), single player. The lockpick menu isn't opened: PickLock (src/cheats.cpp, called from
  touchpad.cpp's sub_822D0868) sets ui_lockpick_result to "success", so the game's script goes on as after a picked lock.
  The game's own bypass_lockhacks isn't used: it skips the notify ACH_LOCK_PASS that Science Center Interior waits for, and
  the safe in White's Estate doesn't ask it. Balance: put back to 0 before each update (balance_fix.cpp).
  Works (user, log 377: Science Center Interior, a lock and the beam after it). Not tried: the safe, the Italian disc.
- **Slow on Intel built-in graphics (GitHub issue 13, 27 Dec, open):** Core Ultra 9 185H, 0.6.0. His overlay: 1080p with raised
  settings 24 FPS, GPU 30.3 ms, CPU 10%; 720p 15 FPS, GPU 63.9 ms, CPU 31% (backwards). Asked for a game.log with Detailed
  logs and the Detailed counter on: its "GPU ms per frame" line splits draw / resolve / upload / transfer. Ideas: the renderer
  draws at 2/3 of 720p on Intel when BOTS_GFX_RENDER_SCALE isn't set, but the launcher always sets it (a 480p choice?); the
  per-frame uploads and the passes they split; or the laptop's shared power. BOTS_GFX_ZERO_COPY=1 glitched in this game.
- **Cheat "Auto takedowns" (26 Dec, user):** `--cheat_auto_takedowns`, launcher Cheats tab (five languages), single player. The
  player starts a takedown, its button is pressed for him 120 ms after it's asked for. src/cheats.cpp (top) has how takedowns
  run: steps (sub_823866D0 begins, sub_82387398 runs; +0x4C the input, +0x44 what it came to) and the prompt
  (sub_8217D5F0). Works (user, log 375: six takedowns, all passed). In four of them the prompt itself was left as missed
  (state 3), since the step ended before the client pressed it: now set too (log 376:
  five takedowns, all passed, no prompt left as missed). Boss fights use the same prompts
  and should pass as well (not tried; the user only asked for takedowns). The Italian disc: addresses mapped, not run.
- **Release 0.6.0 prepared (25 Dec, user: "release as 0.6.0"):** QOS_RELEASE, launcher VERSION and GAME_VERSION 0.6.0 (installs
  rebuild), the same SDK bundle qos33, notes docs/releases/0.6.0.md: bots, multiplayer at 21:9, achievements in System Link,
  the pop-ups. Tag v0.6.0 on the release commit by its ID, wait for launcher.yml and linux.yml, check the draft, publish.
  The bots without the lobby names were run once more on the US disc (log 081: six joined, 2 with and 4 against).
  Players are asked to report on: other maps, a second person joining a match with bots. Not run: proximity mines, the German
  and Spanish discs, bots on Linux.
- **The Italian disc's multiplayer didn't install from a local launcher build (25 Dec): "0x821005C8 from 0x82120CFC - target not
  in any function".** Not the edition's map: codegen writes generated/rexglue.cmake (and mp/'s) anew when the game is built in
  this folder, with the original manifest in it, and the local launcher build packed that. Releases are built from the committed
  file, so they weren't affected. Now cmake/edition.cmake puts it right at each configure (qos_keep_manifest), and
  build_installer packs the committed file if it finds a rewritten one. Tried here on the rewritten file (configure only); the
  Italian install then built multiplayer twice (25 Dec, 21:12 and 21:17), and a Team Conflict match with six bots on Barge ran
  on it: cover, fights, guns fetched, the achievement totals kept, no errors.
- **Bots, third set (25 Dec, night): the game's cover, mines, sides in Bond Evasion.** All in bots.cpp's header.
  - Cover: against the wall that hides them, the game's own way (Shelter). Button 0x80000 enters; it does NOT leave, as the game
    sets cover_stick_exit 1: pulling away from the wall does, or button 0x400000 (log 077: they stayed in it until they died).
  - Nothing on the 12 maps blows up but proximity mines, which go off by anybody faster than 100 within 180. Bots notice them
    (or not: Skill::alert), shoot the other side's, go round the rest. Not seen in the game yet: no mines turned up.
  - Names in the lobby: added, then taken out again (25 Dec, 21:30). Hosting over System Link goes from the setup screen straight
    to the map (uiScript StartServer), so the lists it added to (feeders 18 and 25) are never asked for: in none of 39 logs.
    1271db6's message says otherwise. Lesson: look for the feature's own log line before calling it seen.
  - `--mp_bots_with` in Bond Evasion ("be"), in the first round only: the game has everybody change sides between rounds.
    pickBond() picks nobody if his side has less than half the players, so be.gsc's text is patched (dvar bots_least).
  - The ground is walked anew when the mode changes on the same map (ForgetGround): some walls are there in one mode only (log
    077: Bond walked against one on Barge).
  - A bot that swapped its gun for one on the ground swapped back, over and over: its old one lies in the same place.
  Seen by the user on Barge (logs 078 to 080): bots in cover and out again, 3 against 4, a Bond in
  each of 6 rounds, Bond Evasion right after Team Conflict, no more weapon swapping. On the Italian disc: see above.
- **Multiplayer achievements in System Link (25 Dec), user: "it's an old game so i don't see the point is keeping the old
  rules": mp/src/achievements.cpp (its header has the addresses).** The game gave them only in public Xbox LIVE matches.
  giveAchievement() now works in System Link, not for bots and only for names in the game's table (its scripts also give
  "7_QUICK_KILLS", which isn't in it: an error). The totals nine of them need (kills, matches, money, capture point wins,
  golden gun, cover and blind fire kills) are counted through _persistence_util.gsc and kept on the host's PC in
  <user data>/achievements/system-link-totals.txt (XUID, stat number, value), not in the Xbox LIVE statistics.
  Private Xbox LIVE matches still give none. The game counts each round as a match, and its first money achievement comes at
  1000, not 10,000: its own doing. The script's text stays in memory between maps, so it's patched once.
  Seen by the user on Barge: bomb defused, won as Bond, best player and the first money one, with pop-ups; the totals
  went on after a restart (logs 075, 076). **Not run yet:** another person earning theirs (the host keeps their totals), the
  Italian disc (addresses mapped).
- **Multiplayer's achievement pop-ups follow the launcher (25 Dec).** qosmp_app.h lacked --achievement_popups and
  --popup_position, so the native renderer drew none and the runtime's own showed. The launcher already wrote both settings.
  `--test_popup=true` shows one every 15 s and unlocks nothing. Seen by the user: top left in single player's style, and
  none with them off.
- **Multiplayer bots (25 Dec, asked for by a player for offline play): `--mp_bots=N`, mp/src/bots.cpp (its header has the
  addresses and how each part works).** Launcher: Multiplayer page, Bots: Off (default), Fixed number, or Fill the match
  (`--mp_bots=11 --mp_bots_fill=true`: 12 less the people there). Team modes get one more bot if the sides would be uneven,
  and a bot changes sides when it dies if they're two apart.
  Seen working by the user on the US disc: Classic (script "os") on Barge and Miami; team deathmatch on Barge, with 11 bots
  6 against 6 at 60 FPS; the capture point mode (koth) on Barge: the bots took the zone 5 times in 90 s (log 059). Names,
  kits, types to tell apart (soldier, rusher, flanker, sniper, camper), grenades, cover, helping, flanking, the user's flash
  blinding a bot. jump_height is 64 in Classic and 39 elsewhere: read from the game, less 5.
  **Bunching up in team deathmatch** (user, 25 Dec: "around 2 in such close proximity"): the game has a side respawn at one
  point (avoidSpawnReuse skips teammates). In tdm and koth the script now brings bots back 700 from living teammates
  (BotSpawn), and a third bot next to two goes elsewhere (Third; "went elsewhere" in the log). On Barge, 6 against 6, the
  log's "bunched up" went from 21% to 7%, nearly all of it in the first minute, when each side starts together; respawns
  beside a teammate from 25 of 54 to 2 of 49 (logs 061, 062).
  **Second set (25 Dec, evening), user: "start with the 1-6":** all in the header of bots.cpp.
  - Names start with "(AI) ", 15 characters in all.
  - Sides: `--mp_bots_with=3 --mp_bots_against=6` (launcher: Choose teams), tdm and koth. C++ decides who belongs where (Axis,
    dvar bots_axis), the script's Side() only sends them. Don't work it out in the script's main loop: its locals got mixed up
    after the restart that ends the warm-up (map_restart), and bots changed sides all the time (logs 063 to 065).
    Suspected: `x=undefined` on a local, or locals first made after a `continue`. tdm has no warm-up: moved within 4 s of joining.
  - Difficulty: `--mp_bots_skill=4` adapts (ReadScore, +0.1 a kill, -0.15 a death, 1 to 3); `--mp_bots_skill_with` for the
    host's side.
  - Guards at the ways into the zone once a side holds it; Bond's side shares out who goes ahead, beside him and to the way
    out; Bond goes round half the time and keeps off bombs he knows to be guarded.
  - Ladders: surface flag 8, on 7 of the 12 maps (Construction Site's upper level needs them). The game's pmove climbs by
    itself, but only starts while the player moves towards it, so a bot that touches one already steps back first. Down is
    the drop beside it (falls hurt from 256).
  Seen by the user on Barge: 4 against 6 from the start and to the end (tdm log 068, koth log 066), guards, the upper levels
  reached; in the logs climbs without anybody stuck (067), the difficulty following the score, Bond Versus going through its rounds.
  Then the launcher's bot settings and Bond Escape, both good, and Golden Gun, where the bots did neither of what they should:
  every shot nearby led them off. Now most go for the gun, and two in three of those for whoever has it (Seeker). On Rooftop
  it's on a platform 48 high: they jump up from beside it. Seen working on Barge and Rooftop (log 070).
  **Not run in the game yet:** a bot leaving as a person joins (and whether a full match shows in System Link's list), the
  Italian disc, nine of the maps. Those passed offline: the bot code was
  run on the collision read out of all 12 maps' files, without the maps' static models, doors and glass; it says nothing about
  balance. Bots are left out of Xbox LIVE matches. Test at --mp_frame_rate=60: the dev build starts at 30, where bots think
  only 10 times a second (their aim is the same at both).
- **Multiplayer at 21:9 (24 Dec), the main feature of 0.6.0: built, tested by the user on the US disc at 3440x1440.**
  mp/src/widescreen.cpp, single player's at default_mp.xex's addresses (its header lists the pairs; the functions are the
  same code). Italian addresses in editions/it/mp.map. The launcher only needed new texts: the ratio already went into
  qosmp.toml. `--menu_video_sides=false` turns the mirrored sides off.
  - A match's menus, the scoreboard and the loading screen are menudefs, not movies: WidenBar knows their panels, lines,
    banners and bands by position and size (common_mp.ff, code_post_gfx_mp.ff) and draws them over the display's width;
    text, buttons and columns stay put. The loading picture ($levelbriefing, its lines are part of it) is mirrored.
  - Good (user): view, main menu, options, scoreboard, ammo/minimap/timer, sniper scope, panels, banner, loading screen.
  - Main menu, lobby, map select and Customize Equipment: fine (user, 25 Dec).
  - Not looked at: names over players, killcam, spectating and the team scoreboard (a second player); the Italian disc; 3840x1600.
- **Release 0.5.0 prepared (24 Dec, user: "release as 0.5.0"):** QOS_RELEASE, launcher VERSION and GAME_VERSION 0.5.0
  (installs rebuild), SDK bundle qos33 (on the "sdk" release since 24 Dec 08:59), notes docs/releases/0.5.0.md: 21:9 in
  single player with the wide phone and menus, the overlay and pop-ups, the launcher redesign, Copy report. Tag v0.5.0 on
  the release commit by its ID, wait for launcher.yml and linux.yml, check the draft, publish.
  Tested by the user (24 Dec): the built .exe, a fresh install of the Italian disc, and there at 21:9 the menus, phone,
  lockpick, HUD, overlay and pop-ups; Copy report, Make shortcut and the PS3 import. Not looked at: every cutscene at
  21:9, 3840x1600, the German and Spanish discs, Linux.
- **FPS overlay and pop-ups:** native 0126, native-plugin/overlay_panels.h, overlay_font.h. Panels are drawn on the CPU
  and laid over the frame by the present pass. Cvars: overlay_opacity 50-100, popup_position 1-6. RAM is the game's /
  the PC's total, VRAM the game's / what it could have. The font has only the letters of the game's five languages.
- **Launcher redesign, the code (24 Dec):** installer/launcher_ui.py is new: colours (use_theme; everything reads them
  as `ui.BG`...), fonts in pixels, the controls (Selector, Slider, Field, Button, Card...) and Shell, the window both
  screens are built on. SettingsView and InstallView were rewritten on it; the logic methods came over as they were, and
  game_cvars / game_args / mp_args give the same as before (compared over four setups). SettingsView.lay_out() decides
  every row's visibility in one place (tab, search, Show changed, groups that depend on a setting). Rows wrap to
  Shell.list_width, taken from the window's size, never from their own <Configure> (that could loop).
  Sizes are written at 100% and scaled with ui.px(); Controls draw at 100% and redraw() scales them. The process is
  DPI aware (ui.follow_screen, before the first window): as an unaware one, Windows stretched the window, which gave a
  thin line round the inside of the frame at 150% (its hidden white edge blended in by a sixth) and soft text (user, 24
  Dec). SettingsView._screen() gives game_cvars the scaled screen size, as it always got.
  "connection" is a new setting (load_settings makes it from what was filled in). The PS3 key is
  LAUNCHER_HOME/ps3-save-key.txt. The poster's pictures (installer/art, tools/make_launcher_art.py) and the Marcellus
  credit are gone: nothing drew them any more.
  The theme switch (Launcher.redraw) makes the new screen behind the old one, so it and the title bar change together.
  Checked under Xvfb in the cloud with a Tk that has only bitmap fonts, so real font sizes are unseen: look at text
  that's cut or crowded first.
- **Small launcher additions for 0.5.0 (24 Dec), checked under Xvfb; the Windows shortcut code not run yet:**
  - Copy report (Game Setup, Report a problem): report_text() puts the versions, PC, changed settings, a crash of the last
    session and the log's end (repeats once) on the clipboard. problem_report.clean() takes out folders, names, network
    addresses and ids, last, from everything; when in doubt it takes too much out. The crash report .zip isn't cleaned.
  - Desktop shortcut: qos_installer's shortcut_state / make_shortcut (the installer uses them too). The packaged launcher
    calls check_shortcut at start: broken is repaired; missing is made once per install, then taken as deleted by the
    player (launcher.json "shortcut": ok / failed). Make shortcut does it by hand.
  - "Screen" is "Display" (the setting, its values, This PC); other languages keep their word for a screen (tr's context
    "monitor"). French, Spanish and Italian had one name for Controls and Control maps.
- **Launcher redesign (user, 24 Dec), after the NHL 19 launcher's tabs across the top.** Keep tkinter and all the
  launcher's logic; change only the interface, plus the points marked (new).
  - Window 1280 x 836 without the title bar, both the opening and the smallest size, times Windows' scaling (new: it
    can be resized). Bigger: same text size, more rows, content at most 1400 wide and centred. A screen too short for
    836: a shorter list; the bar at the bottom always stays.
  - Top: 007 / QUANTUM OF SOLACE / Recomp, pages Settings, Saves, Achievements, Multiplayer, Credits, sun/moon button.
    No Play page and no sidebar. Under it, on Settings: the tabs and Find a setting.
  - Rows: name, one short line, control on the right. Every choice and every switch is a selector with an arrow each
    side and small marks under the value (switches: Off, On). Ranges stay sliders. A dot marks a changed setting.
  - Right column, stays while the list scrolls: cards (This PC, Last save, the pointed setting's long description),
    Show changed (N), Reset <tab>, "Saved as you change them. Used the next time the game starts." Last save goes when
    an update card shows or the window is short.
  - Bottom: version / Check for updates, status and summary, Multiplayer and Single player.
  - Game Setup: "Locate" is "Locate install"; Launcher language is gone (the launcher follows the game's language,
    a stored pick is ignored). Display: Screen (Main, Screen 2...) after Display mode, only with more than one screen.
  - Achievements: icon, name, description, points, "Unlocked <date>" or Locked; newest first; locked icons grey (new).
  - Multiplayer: one Connection selector (new): Local network (default), Host addresses, Xbox LIVE server; only the
    picked one's box shows and only it is passed to the game; the other's text is kept. Both filled in before: Xbox
    LIVE server.
  - PS3 import: the save is checked first (ps3_save.needs_key, as now) and a key is only wanted for an encrypted one;
    an unencrypted save never brings up the key, stored or not. The key is asked for once and kept (new) after it has opened a save, in a file of its own, never in
    settings.json (crash reports include that), crash reports or save backups. A stored key that fails is asked for
    again. Forget key removes it. The repository and the launcher never include the key.
  - Install page in the same style: disc and folder on one page ("Source": disc image or
    extracted folder; under it "Disc image location" or "Extracted folder location"), Locate install and Install at the bottom; a disc with
    several languages gets a language selector.
- **Display mode selector (7 Dec, user, from Wanted's launcher):** Display > Window's Fullscreen switch is now one
  "Display mode" selector: **Fullscreen** (the SDK's `fullscreen_exclusive`: the screen switches to the output
  resolution), **Borderless** (the old fullscreen, default), **Windowed** (the old fullscreen off). game_cvars writes
  fullscreen + fullscreen_exclusive; LAUNCHER_CVARS display_mode -> _DISPLAY_CVARS (now with fullscreen_exclusive).
  Old settings: fullscreen false -> Windowed, else Borderless. New strings translated in launcher_text.py. Also fixed
  in passing: Upscaling and Anti-aliasing shared grid row 9 (Upscaling now 10). Not run yet (no Tk in the cloud).
- **Last thing done (20 Nov):** PlayStation menu buttons (A/B -> cross/circle) written: native patch 0021, src/
  pad_prompts.cpp, prompts/ (see Findings). Needs `tools\build_native.bat` then the game build; check the log for
  "pad prompts: ... 2 replaced textures" and "btn_accept replaced". Still untested: the setjmp/longjmp fix, B QUIT
  (HOLD) with the menu-background fix, render scales 1.5x/2x/3x.
- **PS prompts, test 1 (20 Nov, 19:14):** menu A/B swap works (user confirmed). In-game prompts still Xbox.
- **In-game prompts found (20 Nov, 19:35):** a dump with `BOTS_GFX_DUMP_MAX=2048` (texdump2; delete the video frames
  `*_f2_t0_*` first, they number thousands) showed the in-game button glyphs live in the HUD font atlas
  `C1DB20162D971011`, 512x1024 DXT5: 28 px A B X Y at (103,192) (137,192) (171,192) (205,192), LB RB LS RS LT at
  y 190-222, RT at (5,211); 14 px set around y 411-440 (exact cells in prompts/playstation.txt). New native patch
  **0022-dxt5-pad-sheets** (`texture ... dxt5` in playstation.txt: decodes the tiled DXT5 base level, verified
  against texdec.py, then paints like the ARGB sheets). Art `prompts/g_*.png` (make_ps_buttons.py): cross blue,
  circle red, square pink, triangle green, L1/R1/L2/R2/L3/R3 grey pills. START/BACK/D-pad left as they are.
  **Not built/tested yet.**
- **PS prompts, test 2 (20 Nov, 19:40):** 0022 works: HUD glyphs (Dash - Hold, Cover...) show the PS buttons.
  Still Xbox: the tutorial box ("Press [LB] to switch weapons", "Hold [LT] to aim", "Press [BACK] to access your
  phone": dark rounded glyphs, a different texture, probably Scaleform cm_ig_textures images bumper_left,
  trigger_left, button_back...) and the takedown QTE (a big X disc with grey dots in a diamond). Patch 0020 changed to
  dump tiled textures only (no video frames). Asked for a dump run (texdump3, BOTS_GFX_DUMP_MAX=2048) showing a
  tutorial hint and a takedown.
- **Tutorial/takedown pictures found (20 Nov, 19:50, texdump3):** 64x64 DXT5, swapped whole with `replace`:
  X disc 82C5D2A286CB4ABC (40 px) -> t_square, takedown X CE0004494F1602F5 (50 px) -> t_square_big, LB
  FFE4445869FD3106 -> t_l1, LT DC83034FD7B78B60 -> t_l2, LS 748B7606A1F93C3C -> t_l3, RS 9849DBEDAA951D82 -> t_r3
  (dark-grey pills, make_ps_buttons.py). The grey QTE dots (32F578B188679B72) stay. Not seen yet: these pictures'
  A/B/Y/RB/RT/START/BACK versions. Only playstation.txt and PNGs changed: a rebuild of the game copies them, no
  build_native needed. **Not tested yet.**
- **Test 3 (20 Nov, 19:54):** user wants LS/RS kept as the game's stick glyphs: the L3/R3 draws (HUD font) and
  replaces (tutorial) removed from playstation.txt (the g_l3/g_r3/t_l3/t_r3 PNGs are unused leftovers). Tutorial/
  takedown swaps hadn't shown because the build folder still had the old playstation.txt: the copy was a POST_BUILD
  step, which runs only when qos.exe relinks. CMakeLists now has a `qos_assets` target (ALL) copying hints/ and
  prompts/ on every build. **Check after a build:** `out\build\...\prompts\playstation.txt` matches the source.
- **Test 4 (20 Nov, 20:02):** takedown left (X -> square) works. The diamond's other three are the plain grey
  QTE dot (32F578B188679B72), not Xbox-specific: left as is (coloured A/B/Y takedown discs not captured yet). The
  phone hint's BACK is the HUD-font glyph: added START -> OPTIONS (three lines) and BACK -> touch pad (rounded bar)
  grey discs, g_options/g_touchpad, at font cells (308,190)-(334,214), (342,190)-(368,214) and small (432,424),
  (450,424). The START/BACK labels under the big glyphs are left. **Not tested yet.**
- **texdump4 (20 Nov, 20:24, user got all takedown/tutorial cases):** found A DD0679586F9D6F4A, B
  EB0894A556ADBDD3, Y 99FAE00AC5BB2840 (50 px discs, as the large X) -> t_cross_big/t_circle_big/t_triangle_big;
  RT 30044CB9F07E3F81 -> t_r2; the tutorial's dark BACK disc 92F008A6E5D310A6 -> t_touchpad (dark). D-pad picture
  23A5DEDB971F4898 left. RB and START pictures still not seen. **Not tested yet.** To find new pictures: list the
  dump, take the 64x64 f19/f20 files not seen before (cloud texdec.py, or ask Claude).
- **Grenade tutorial RB (20 Nov, 20:45, texdump5):** found RB FE735E11E62340EA (dark pill, as LB/LT/RT) ->
  `t_r1` (`replace tutorial_rb` in playstation.txt, written to the PC). texdump5 had no other new 64x64 picture:
  START tutorial picture still not seen. **Not tested yet** (game rebuild only; no build_native).
- **Render scale 1.5 (20 Nov, 20:53, qos_091.log):** applied (log "gfx native: render scale 1.5", frontbuffer
  1920x1080), but the user's display is 3840x2160, so the presenter stretches 1080p to 4K (bilinear): looks soft.
  The 3D view is also probably below 720p, as COD4 on the 360 (1024x600, 2xAA; same engine), so 1.5x would give
  about 1536x900 before the game's own upscale. Not confirmed from a trace yet. Next: try 3x (720p x3 = 3840x2160,
  the display's size).
- **Render scale 3 (20 Nov, 20:57, qos_092.log):** "render scale 3", frontbuffer 3840x2160, but the 3D still looks
  blocky. Measured on the user's 4K screenshots (1.5x and 3x): geometry edges step every ~3.75 screen px, i.e. the 3D
  scene is ~1024 px wide (guest size, unscaled), while the HUD text is sharp (scaled). So the scene is drawn or
  sampled at 1x somewhere: suspect the scene's resolve texture is read back from guest memory ("tex", ~1 texture
  reload after CPU writes per frame in the log) instead of the scaled host image ("rt"). Asked for a filtered
  BOTS_DRAW_TRACE at scale 2 (resolves, transfers, draws sampling "rt" or 720/600/576-high textures) ->
  scale-trace.txt.
- **Resolve dump at 1.5x (20 Nov, 21:00, resdump/, 17 resolves a frame):** the resolves ARE scaled: shadow maps
  768x768/768x3072/2304/1536, scene 1F148000 and 1EC58000 1536x912 (guest 1024x608), 1E978000 1536x1080 (guest
  1024x720: the 3D view after the game's own passes), 1F3A8000 and 1D4A8000 1920x1080 (frontbuffer, with HUD).
  But the 1920x1080 frontbuffer has a strong 15-pixel column period (1920/1024 x 8): the final pass reads the
  3D view as a 1024-wide image, not the 1536-wide host one. So the scaled host image is lost when the frontbuffer
  pass samples it (probably read from guest memory as "tex" instead of "rt"). Next: filtered draw trace to see the
  final pass's texture source.
- **Draw trace at 2x (20 Nov, 21:06, scale-trace.txt):** every scene pass is scaled and samples host images ("rt"):
  scene 2080x2432 (1024x608 2x MSAA), 1F148000 -> 1E978000 (draw: 608 -> 720 rows), then ONE final draw into the
  1280x720 front buffer (rt0 base 0x260) samples 1E978000 (rt 1024x720, host 2048x1440), opaque (blend
  00010001), no depth, 6 vertices; the HUD follows. Checked against the 1.5x dump: the front buffer matches
  "1E978000 shrunk to 1024 then stretched" (column periods 3/6/15), not "stretched directly" (period 5), and its
  colours equal the source's (no colour change). So the game's stretch shader reads whole guest texels (a custom
  filter), which caps the 3D at 1024 columns whatever the scale.
- **Fix written (20 Nov, 21:15), not built/tested:** native patch `0023-plain-upscale.patch`: at render scale != 1,
  a draw with one colour target, no depth, opaque full write, one pixel texture that is a resolve destination
  (>= 640 guest wide), <= 6 vertices, and a viewport wider than the source is followed by a linear vkCmdBlitImage of
  the source host image over the viewport (same format only). Log: "gfx native: plain upscale AxB -> CxD ..." (first
  4). `BOTS_GFX_PLAIN_UPSCALE=0` turns it off. Needs `tools\build_native.bat` + game build.
- **0023 test 1 (20 Nov, 21:20, qos_095.log):** built (renderer DLL 6,496,256 bytes, 21:17) but no "plain upscale"
  line: the check never matched (likely the viewport: a screen-space draw has none, or the texture-binding count).
  **0023 v2 written (21:25):** area = scissor (bounded by the viewport if any), the widest resolve read taken, and
  every candidate logged (first 8) with count, reads, textures, rt1, depth, mask, blend, formats and "done|skipped".
  Needs build_native + game build again.
- **0023 v2 test (20 Nov, 21:29, qos_096.log):** the check found the final stretch at 3x: "skipped: 3072x2160 ->
  0,0-3840,2160 of 3840x4320 (count 6, reads 2, textures 0+2, rt1 0, depth 0, mask F, blend 00010001, formats 37 ->
  37)". Only "reads 2" stopped it: the pixel shader binds the source twice (two texture bindings, probably the
  signed/unsigned pair of one fetch). **0023 v3 (21:33):** accepts several reads when all are the same image
  (log says "of one image" / "of different images"). Needs build_native + game build again.
- **0023 v3 works (20 Nov, 22:25, user's 4K screenshot at 3x):** "better but still looks pixelated". The 15-px
  column period is gone (3D now at full scaled resolution); geometry edges step per screen pixel. What is left is
  aliasing (the game's 2x MSAA is drawn as 2 rows per pixel by native 0002, so near-vertical edges get no
  smoothing) and texture minification streaks. Suggested `BOTS_GFX_FXAA=1` (2 = strong) and
  `BOTS_GFX_FORCE_ANISO=16`; not tried yet. Possible later: real host MSAA / horizontal supersampling.
- **FXAA + aniso test (20 Nov, 23:16, qos_098.log):** all on ("FXAA", "anisotropic filtering at least 16x",
  "plain upscale done ... reads 2 of one image"), user saw no difference. Row analysis of the 22:24 screenshot: a
  strong 3.55-row period (2160/608) -> the 3D is still only 608 rows: the game's 608 -> 720 rows pass (draw sampling
  1F148000 into 1E978000, surface pitch 1040) also reads whole guest texels. **0023 v4 (23:25):** a candidate is
  any opaque single-image draw into an area >= the source both ways and larger one way (so the 608 -> 720 pass too);
  a side within 1/32 of the source's keeps the source's size (pitch padding); 12 log lines. Needs build_native +
  game build. Check: "done" lines for both 3072x1824 -> ...x2160 and 3072x2160 -> 3840x2160.
- **DX12 version of the native renderer? (20 Nov, 23:40, plan only, nothing written):** possible but a real
  port. The renderer is Skullburglar's `src\gfx\vk` (in `C:\rexglue-src\skullburglar`): ~5,800 Vulkan-touching
  lines (draw.cpp 2177, renderer.cpp/.h 2417, texture 784, present 754, transfer 364, occlusion 178; ~70 distinct
  vk calls). hybrid_fill.cpp (UE3 research spike) dropped; native.cpp, pm4, manifest are API-neutral. Shaders: use
  the SDK's DXBC translator (as the Xenos D3D12 backend; alternative SPIR-V -> DXIL at runtime). 4 GLSL built-in
  shaders need HLSL; vkCmdBlitImage (0023) becomes a draw; SDK 0014's render-scale texture weights need the same
  change in the DXBC translator. Plan agreed so far (step-by-step in chat, 20 Nov 23:40):
  - Phase 0: pick a frozen baseline (Vulkan renderer still changing daily); own folder/repo for the renderer, one
    DLL for all three games (007's patch set as the superset, each game-specific patch off unless triggered);
    offline test harness: Skullburglar's frame capture (`capture.cpp`, hooks at Skullburglar's D3D addresses in
    `d3d_entries.inc`, so per-game addresses or a PM4-level capture needed) + `bots-replay` (renders a capture,
    PSNR vs reference, `image_diff.h`) extended to DX12; golden frames and saves per game; Bourne's state needed.
  - Test order: Bourne (UE3, the renderer's home, fewest patches), Eat Lead (deferred, 4 MRT, tiled resolves,
    render-scale vPos; Xenos is blank there), 007 last (nested draws, points, shader rewrites, most patches).
  - Port steps: skeleton+present, resources, shaders/pipelines, draws, textures, resolves/transfers, occlusion,
    patches; debug layer/GBV/DRED switch from the start; PIX or RenderDoc for wrong frames.
- **0023 v4 works (20 Nov, 23:21, qos_099.log):** "much better". Both stretches replaced ("done 3072x1824 ->
  3072x2160" and "3072x2160 -> 3840x2160"). Left: aliasing on the jaw/nose and a hard, stair-stepped shadow line
  down the nose (screenshot 23:21). The log also lists skipped candidates: passes on the MSAA scene surface that read
  the scene depth 1EC58000 (formats 100 -> 37, blend 00010706 / 010B0706: lighting/shadow passes).
- **Root cause found (23:30):** the SDK's SPIR-V translator only puts texture weights (getWeights, used by shaders
  that filter by hand) and fetch offsets on the host texel grid for Xenia's integer draw_resolution_scale, and only
  for textures flagged in the textures_resolution_scaled system constant, which the native renderer never set. So
  every hand-filtered read of a resolve destination (007's 3D stretches, and probably its depth-reading shadow/light
  passes) worked on whole guest texels. **Written, not built:** SDK patch `0014-render-scale-texture-weights.patch`
  (scale = Features::render_scale when draw_resolution_scale is 1) + `OWN_PATCHES=own14` in build_sdk.bat, and
  native patch `0024-textures-resolution-scaled.patch` (sets sc.textures_resolution_scaled for fetch constants bound
  to resolve destinations at scale != 1). Needs build_native, the game build, and deleting
  `%USERPROFILE%\Documents\qos\cache\native` (translated shaders are cached). A/B: `BOTS_GFX_PLAIN_UPSCALE=0`
  turns 0023 off; if the picture stays sharp then, 0014/0024 fixed the stretches properly (0023 could go).
- **SDK 0014 + native 0024 test (20 Nov, 23:31-23:35, qos_100/101.log):** built (renderer DLL 6,497,280, 23:30),
  shader cache cleared. Run 100 with 0023 on, run 101 with `BOTS_GFX_PLAIN_UPSCALE=0` (no upscale lines): the user
  sees no difference between them, i.e. with 0014/0024 the game's own stretches now keep the scaled resolution, so
  0023 is no longer needed (could be dropped or defaulted off; screenshot of a =0 run would confirm). The face is
  unchanged: the hard line down the nose / jaw is not a resolution problem. Next: compare the same spot with Xenos
  (`--gpu_plugin xenos`, 1x) to see whether the original game draws that shadow line too.
- **Xenos comparison (20 Nov, 23:37, user screenshot, same checkpoint):** the native renderer lights the scene
  very differently. Xenos: darker, hazier (more fog), pillars and Bond's face mostly in shadow, soft shading, no
  line down the nose. Native (23:21 shot): pillars and face brightly lit from the side, hard self-shadow on the face.
  Looks like native misses shadowing from the world (pillar) and/or fog: suspect the shadow-map path (the game
  resolves its shadow-map depth into 8888 textures, fmt 6 "depth src 4 -> fmt 6", and decodes depth in the shader;
  the renderer's raw 8888 depth encoding or the scaled shadow maps may not match). Next: native at render scale 1
  at the same spot, to split "scale bug" from "native renderer bug".
- **Native at 1x (20 Nov, 23:39, user screenshot):** same over-bright lighting as at 3x -> not a scale bug; the
  native renderer lights 007 wrongly at any scale. The shadow maps themselves render (1.5x resdump: 1DCE0000
  512x512, 1D8E0000 512x2048, 1DAE0000 512x1024 hold perspective depth from spot lights, values 0..0.38;
  1D9E0000 empty). So suspect the lighting passes' shadow test (how the depth resolves are sampled: depth value
  image via depth_texture_at_ for k_24_8 fetches, or the raw 8888 materialized from it). Asked for a draw trace at
  1x filtered on "resolve ", "(depth " -> shadow-trace.txt.
- **Shadow trace (20 Nov, 23:47, shadow-trace.txt, 1x, 120 MB):** cause found. The lighting draws sample the
  shadow atlas `1D8E0000` as k_24_8 512x2048 (t0..t5, ~300k reads) and `1DCE0000` 512x512. Each frame the game
  resolves four 512x512 shadow maps into that atlas at 1D8E/1D9E/1DAE/1DBE0000 (1 MB apart = 512 rows), each copy's
  destination height set to the rest of the atlas (2048, 1536, 1024, 512). TiledResolveBase (native 0012) only
  matched same-size textures, so copies 2-4 went into separate textures and the atlas held only the first map: the
  other lights read empty shadow maps and lit everything (bright pillars and faces, only odd self-shadow edges).
  Matches the 1.5x dump (1D8E0000 content only in its top quarter). **Native patch
  `0025-shadow-atlas-resolve.patch` (23:55), not built:** a copy also lands inside a taller texture of the same width
  and format when it fits (lowest base wins), and the depth and colour resolve paths use the enclosing texture's
  size. Needs build_native + game build (no SDK or shader-cache change). Check: same checkpoint vs Xenos.
- **0025 works (20 Nov, 23:54, two 4K screenshots at 3x):** "a vast improvement": pillars, faces and walls now in
  shadow, close to Xenos. Left: shadow edges very blocky (stair steps on the walls and Bond's cheek). Likely cause:
  0024 also flags the shadow atlas (a depth value image) as resolution-scaled, so SDK 0014 shrinks the game's
  shadow-filter fetch offsets and weights to host texels: the soft edge (a kernel sized in guest texels) becomes 3x
  narrower at 3x. **Native patch `0026-shadow-guest-weights.patch` (23:58), not built:** depth value images
  (R32_SFLOAT) keep guest-texel weights and offsets; `BOTS_GFX_SCALED_DEPTH_WEIGHTS=1` brings back the old way (A/B).
  Needs build_native + game build (no translator change, so no need to clear the shader cache). If still
  blocky: compare with native at 1x and with Xenos at the same spot.
- **0026 works (21 Nov, 07:56):** user: shadows in the level are softer now. Both 0025 and 0026 are general
  renderer rules (any copy into a taller texture; any shadow/depth texture), not tied to a level. Still to check on
  other levels: outdoor/sun shadows (may use a different map layout) and the hard line down the nose.
- **Grenade tutorial RB works (21 Nov, 08:03):** confirmed with a PS pad (an earlier run had only the Xbox pad
  connected, so Xbox prompts were correct). All tutorial/takedown swaps found so far work; only START not seen.
- **Level pop-in on first visit (21 Nov, 08:04-08:13):** a level's first start skips draws whose shaders are still
  being built (qos_109: ~2,000 at the first level; qos_110: ~77,000 at the next new level). Gone on later starts: the
  cache (Documents\qos\cache\native: 415607FF.manifest.bin 0.9 MB = shaders + pipeline records, the shippable part;
  415607FF.pipelines.bin 53 MB = driver cache, this PC only) is built at startup. User chose to ship shader refs.
- **Shader refs for 007 (21 Nov, 08:30), not built/tested:**
  - 007's fastfile: 7 big-endian dwords (0x1D6, zone size, ...), then one zlib stream at byte 28 (verified on
    code_post_gfx/common/ui/whites_estate/siena/operahouse). Shaders are stored raw in the zone; vertex shaders
    differ in their vfetch dwords (the XDK patches them from the vertex declaration): 2-21 dwords, kept as patches.
  - `tools/ff_shader_refs.py index MANIFEST pipelines/415607FF.refs --game game` (needs numpy; ~70 s for six fastfiles)
    and `check IN.refs --game game --manifest MANIFEST`. On the 08:10 manifest (800 shaders, 804 pipelines): 787
    referenced (631 exact, 156 patched; 7.5 KB of patch dwords), all rebuilt equal; 13 not in those six fastfiles
    (incl. 1E6883FCCDE1F688, a startup clear shader: probably in the XEX image or other levels).
  - `pipelines/415607FF.refs` (184 KB) on the PC; CMake's qos_assets copies pipelines/ beside the exe.
  - Native patch `0027-fastfile-shader-refs.patch`: the refs reader reads `.ff` sources (whole zone inflated with
    stb_image's zlib, ~1 s for a 220 MB level zone in a test; other language folders tried), zone freed after
    loading; shaders rebuilt from refs are appended to `415607FF.master.bin` in the cache folder, so later starts read
    no fastfile.
  - **Test:** build_native + game build; rename `Documents\qos\cache\native` (a fresh machine); start: log
    "shader refs ...: N pipelines, M shaders rebuilt", "kept in ...master.bin"; first level without pop-in. Second
    start: no "shader refs: ... read" lines. Then put the old folder back (or keep the new one).
  - To keep it complete: after playing new levels, rerun the tool on the newest manifest (needs the levels' .ff).
- **Frame rate and FOV (21 Nov, 09:05), not built/tested:** from the generated code and the decrypted XEX (cloud
  `/tmp/xex/xexdec.py`: XEX2 retail AES key + basic compression, image at 0x82000000; not kept between sessions):
  - Com_Frame = sub_8229B7C0: waits until 1000/com_maxfps ms have passed (dvar ptr at 0x83375314; registered 30,
    range 0-1000); with r_vsync (dvar ptr 0x84055C2C) on and timescale 1 also at least one refresh (1000 / the float
    at 0x841ED138). D3D swap packet sub_820F2188 maps device+13596 (presentation interval) 0/1 -> 1, 2 -> 2, 4 -> 3,
    0x80000000 -> 0; the Canary be8 at 0x820F2283 is the "1" case's immediate. (Earlier note "0x8229B808 bne /
    0x8229B86C bge" was wrong for this XEX: the branches are at 0x8229B820 and 0x8229B8A4; the Canary SP file
    couldn't be fetched, the MP file has 0x8225E8E0/0x8225E924 + 0x820F2283.)
  - `src/fps_unlock.cpp` rewritten: `--frame_rate` 20-60 (default 30) sets com_maxfps's default and its current value
    at every Com_Frame (configs could reset it); interval 2 passed as 1 above 30; logs "frame rate: ..." and the
    device's interval once. Game speed: the engine times frames in real ms.
  - New `src/fov.cpp` (in CMakeLists): `--fov` 65-110 (default 65): cg_fov (Dvar_RegisterFloat sub_822E41D0, name
    0x82016FF8, default 65, range 1-160, dvar ptr 0x827700C0) default = --fov; each frame a current value of exactly 65
    is set back to --fov (other values the game sets are left). Logs "fov: ...".
  - **Test:** game build only (codegen not needed); `qos.exe ... --frame_rate=60 --fov=90`; check log lines, the FPS
    counter, ADS zoom, cover camera, cutscenes; Canary warns some missions can softlock above 30.
- **60 FPS works (21 Nov, 09:08, qos_114):** log "com_maxfps was 30, set to 60" when the level loaded (its config
  resets it), interval 1, "fov: cg_fov default 90" + "back at 65, set to 90". User: fps a bit inconsistent in spots.
  Heavy scenes (~5,500 draws, 420 render passes, 1,150 barriers a frame) take ~16 ms of renderer work (12 ms draws,
  2.8 textures), so frames miss the vblank and take 33 ms (frame times bimodal 17/33, up to 400 of 600 at 33). Asked
  to try `--vsync=false` (misses cost ~20 ms, not 33) and `BOTS_GFX_PASS_MERGE=1` (renderer's pass merging, off by
  default), one at a time. If not enough: renderer per-draw CPU cost is the real fix.
- **End-of-mission video black on native (21 Nov, 09:18, qos_115):** whites_estate ends with video `open_credits`:
  audio plays, screen black. Xenos shows it (user, 09:25) -> native bug. While it plays the game sends exactly 1
  draw a frame (600 draws / 600 frames, 2 resolves, 2 transfers) and the renderer loads/reloads 0 textures, i.e. the
  video texture (CPU-written Bink frames) is never picked up. whites_estate_load and the menu background videos do
  play. Asked for a BOTS_DRAW_TRACE run (stderr -> video-trace.txt) from a checkpoint near the end.
- **21 Nov, 13:15 (qos_117), after 007's build_native (renderer 6,545,920 bytes, 0001-0027):** shader refs work on a fresh cache: "804 pipelines, 787 shaders rebuilt from the disc in 2150 ms", kept in 415607FF.master.bin, warm-up 1.3 s (17 missing a shader). **open_credits now plays** on native (no change aimed at it; the earlier black run may have had another renderer). **Achievement popup showed twice** (the renderer's own over the runtime's ImGui one): qos_app.h now returns no runtime popup with --gpu_plugin native, as Bourne does. Game build only. Pop-in on the first level with the fresh cache: ask the user.
- **Launcher (21 Nov, 13:40), written, not built or run:** `installer/` (qos_launcher.py, qos_installer.py, build_installer.bat, README.md; from Eat Lead's, look from the design canvas "007 Quantum of Solace launcher mockup"). Tabs Game files (language English/French, shader cache Clear and rebuild), Display (render scale, FXAA, frame rate 30/40/50/60, V-sync, FOV 65-110, FPS counter), Graphics, Controls (prompts, dead zone, vibration on/off), Saves, Achievements. Game side: qos_app.h now has show_fps/show_fps_detail/brightness cvars, sets BOTS_GFX_NESTED_DRAWS=1 itself with native, logs the version (src/version_log.cpp, QOS_RELEASE 0.1.0 in CMakeLists) and exports the achievement list (src/achievement_list.cpp). SDK bundle name qos1. Defaults: render scale 1x, AA off, game's filtering (untested in 007). --user_language untested.
- **Renderer CPU per draw (21 Nov, 14:15):** launcher install (its folder on another drive), game.log there. Busy scenes: ~11,500 draws a frame, 23-29 ms frames, renderer thread busy all of it (GPU 6-10 ms). BOTS_DRAW_PROFILE=1 per frame: textures 5.2 (2.8 of it reloads), setup 3.9, indices 3.6, descriptors 2.8, tracker 2.6, pass 2.0, constants 1.7, rest 3.5. BOTS_GFX_PASS_MERGE is already on by default. **Native patch 0028-draw-cpu (written, not built):** ProcessInvalidations in one pass over textures for all ranges and index uploads found by 64 KB block (index_blocks_) instead of a scan of all uploads per range per draw; shaders kept by ShaderLoad::serial (LoadShader keeps the serial for identical microcode) instead of XXH3 of both shaders every draw; each stage's last texture set reused without the hash lookup. Checked: applies in order (0001-0027, 0028, 0090), compiles apart from the cloud SDK's known mismatches. Next if needed: per-slot texture view/sampler memo, two-thread recording.
- **0028 measured (21 Nov 15:11, CPU not shared):** 11,800 draws in 17.4-17.9 ms = 1.47-1.51 us/draw (was 1.65-1.71); setup 3.9 -> 1.9. An earlier run looked worse because another compile shared the CPU (every phase and menus 2-3x). Left: textures 4.8, indices 3.6-4.0 (~4,200 index buffers converted per frame, ~7,600 reused), tracker 2.5, descriptors 2.4, pass 2.0. Frames still 26-27 ms (~37 FPS) at 4K, vsync off.
- **Native patch 0029-texture-memo-index-heap (written 21 Nov 15:21, not built):** (1) per-binding texture memo (texture_memo_[stage][binding]): same six fetch words + signedness + dimension and an unchanged texture_memo_epoch_ reuse the last view/swizzle/signs without texture_at_/guest_textures_/swizzled_views lookups; guest textures only (not resolve destinations, crops, raw depth, prompt atlases or pad sheets). Epoch bumped by DropGuestTexture (eviction, reload), a texture marked dirty or a texture_at_ entry erased in ProcessInvalidations, a resolve destination registered, DestroyFrameState. (2) Index heap (64 MB host-visible, BOTS_GFX_INDEX_HEAP=0 turns it off): direct DMA index buffers are requested from the tracker in the tracker phase (pages watched) and converted once into the heap, kept across submissions (index_static_, by 64 KB block); a CPU write erases the entry and marks the base dynamic (index_dynamic_, ring from then on). Heap full -> next Flush waits for all submissions and empties it (index_heap_generation_ guards a lookup across that flush). Profile line now adds "kept from earlier frames", heap resets, "texture bindings remembered". Checked: applies 0001-0028, 0029, 0090 identically to the cloud tree; syntax-checks against the linuxbuild SDK. Watch for: wrong/missing geometry (index heap: test with BOTS_GFX_INDEX_HEAP=0), wrong textures after loads (memo).
- **0029 first run (21 Nov 20:06):** indices 4.0 -> 0.5 ms (7,600-8,300 of ~11,000 index buffers kept from earlier frames), textures 4.9 -> 3.9 (~43k bindings remembered), but tracker 2.5 -> 9.4-11.2 ms: the game streams dynamic indices at a new address each frame, so each new base was requested from the tracker (lock + page protect + upload, ~16 us each, ~550 a frame). Fixed (patch rewritten 20:09): index_dynamic_ now holds 64 KB blocks, not bases, so a block with rewritten indices stops being requested. Not built yet.
- **0029 A/B (21 Nov 20:22-20:35):** with at most 32 heap tracker requests per submission (IsCurrent first) the run showed 0 heap requests but tracker still 6.8-7.0 ms (indices 0.5). With BOTS_GFX_INDEX_HEAP=0: tracker 2.63, indices 3.68, textures 3.43 (memo: ~43.5k bindings remembered), 11,497 draws in 15.56 ms = **1.35 us/draw** (0028: 1.47-1.51), 24.5 ms frames (~41 FPS). So the heap's per-draw lookups (index_static_ find, index_dynamic_, IsCurrent) cost ~4.4 ms vs 3.2 saved. Patch now has the heap **off by default** (BOTS_GFX_INDEX_HEAP=1 turns it on); texture memo stays. Next: two-thread recording, or a cheaper index cache (per-draw-slot memo instead of the big map).
- **CP thread split (patch 0091-cp-profile, 21 Nov 21:10, 4K render, 11,200 draws):** wall 24.9-25.1 ms = command buffers 24.9 (swap 0.6 is inside them): IssueDraw 21.7, shader loads 0.2 (4,748 loads, 1,232 copied), PM4 parsing/register writes ~2.4 (71k register writes, 265k constant registers). **"ms in draws" (draw_us) undercounts**: ScopedMicros truncates each draw to whole microseconds; the phase sum (20.6 ms) matches IssueDraw. So draws are ~87% of the thread, ~1.9 us each with profiling on (13 clock reads a draw add ~2-3 ms). A PM4-parse thread would save <=2.4 ms; splitting Vulkan recording (descriptors, pipeline, pass, record ~5.8 ms profiled) <=~5 ms, big refactor. Real frame time without BOTS_DRAW_PROFILE not measured yet.
- **Without profiler (21 Nov 21:15):** 21.7-21.8 ms frames (~46 FPS), 11,311 draws, max 25 ms; profiler costs ~3.3 ms.
- **Native patches 0092-draw-memo and 0093-record-thread (written 21 Nov 21:42, not built):** 0092 (on by default, BOTS_GFX_DRAW_MEMO=0 off): per-slot sampler memo (fetch words + binding filters -> VkSampler), texture-set reuse by raw handle compare (no set_key_ string), sets 2-3 not rebound while layout/sets unchanged and dynamic_valid_; draw_us now summed in ns (ScopedNanos). 0093 (off by default, BOTS_GFX_RECORD_THREAD=1 on): DXVK-style worker (vk/recorder.h, SPSC byte ring, 4 KB batches, std::atomic wait): cmd_ renamed cmd_raw_, every direct use is Cmd() (drains the worker first); draws hand one DrawPacket (binds, changed dynamic state, index buffer, draw) via Rec(), plus Rec for queries, timestamps, barriers, Begin/EndRendering, guest-memory uploads, crop copies and descriptor updates. Profile CP line adds "recorder N packets, M waits". Recorder unit-tested (4M packets in order, TSan clean); ~30 ns a push on the 2-core cloud VM. Test: 4 runs without profiler (memo off/on x thread off/on).
- **0092/0093 results (21 Nov 21:45-21:53, 4K render, ~11,250 draws, no profiler):** A only 21.7-22.1 ms (~46 FPS), B only 20.0-20.1 ms (~50), A+B 19.7-19.8 ms (~51, 62% of frames under 20 ms). No errors, user saw no visual problems. Baseline (both off) not run yet. Launcher: Graphics tab "Second render thread" (render_thread, default on) sets BOTS_GFX_RECORD_THREAD=1/0 in game_env (overrides the cmd environment). Needs the launcher rebuilt; a release needs the SDK bundle repacked with the new renderer DLL.
- **To test later: are late frames rounded to 60 Hz? (22 Nov, 10:05, from the DX12 chat; not tested)** In
  qos_117 (21 Nov 13:18, busy stretch, before 0028) frame times were "over 20 ms 412, over 25 ms 412, over 33 ms
  173": not one frame between 20 and 25 ms, so late frames look pushed to the next 16.7 ms tick, not just slow.
  The run's --vsync value isn't logged. Two game-side waits could do it even with the SDK's vsync off: the game's own
  r_vsync wait in Com_Frame (dvar ptr 0x84055C2C, see Frame rate and FOV above) and D3D presentation interval 1
  ("every vblank", set by fps_unlock.cpp), which waits on the emulated vblank. **Test:** busy spot, current renderer
  (0092 + 0093 on), `--vsync=false --frame_rate=60`, no BOTS_DRAW_PROFILE; read the "frame times over 600 frames"
  lines (game.log in the launcher install, or logs\qos_NNN.log): frames now between 20 and 25 ms -> no rounding,
  what's left is renderer cost; still a gap at 20-25 ms -> fix in `src/fps_unlock.cpp`: game r_vsync 0 and
  presentation interval 0 (the Canary "Unlock FPS" patch's "0 = unlimited"), com_maxfps 60 stays the cap. Also
  Task Manager -> Performance -> CPU -> graph "Logical processors" (or Process Explorer, qos.exe threads): expect
  one or two busy cores (the render thread, and the recorder with 0093), which is why total CPU use looks low.
- **Result (22 Nov, 10:21-10:23, qos_118, build folder, --vsync=false --frame_rate=60, BOTS_GFX_RECORD_THREAD=1):
  no rounding.** Busy windows: 7,408 draws -> >20 ms 352, >25 ms 132 (220 frames at 20-25 ms); 7,833 -> 318/144;
  9,559 -> 492/71; 12,048 draws -> 600/397 (203 at 20-25), 21-26 ms wall, 16.6 ms in draws (~1.38 us/draw), max
  31 ms, none over 33. So no fps_unlock.cpp change needed: what's left is renderer CPU cost (~40-50 FPS in busy
  scenes). qos_117's gap was probably vsync on and/or the pre-0028 renderer. Many "ResolvePath(scaleform\) failed"
  errors in the log (game probing a folder; no visible effect noted).
- **Build folder's renderer is old (22 Nov, 10:35):** `out\build\...\rexgpu-nativerd.dll` is 6,545,920 bytes from 21
  Nov 13:12 (patches 0001-0027): qos_118 and qos_119 ran without 0028/0029/0092/0093 (their log lines "recorder",
  "kept from earlier frames", "texture bindings remembered" are missing). Last night's 0028-0093 runs were from the
  launcher install. The shared SDK source was reset at 10:06 today by another project's build_native. So the
  rounding result above holds, but its frame times are the old renderer's. qos_119 (profiler on, old renderer,
  ~11,000 draws): 26.9 ms wall, 18.0 in draws: setup 3.28, shaders 0.65, tracker 2.36, textures 5.55, ring 0.20,
  targets 0.65, indices 3.21, constants 1.57, descriptors 2.59, pipeline 0.81, pass 1.58, record 1.00; 6,994 index
  buffers reused, 3,952 converted, 107 invalidations a frame.
- **Native patch 0094-index-table (written 22 Nov 10:40, not built):** index_uploads_ + index_blocks_ (an
  unordered_map node and a block-vector entry per converted index buffer, ~4,000 a frame, all freed every
  submission) replaced by a flat open-addressed table (16,384 slots, emptied by a generation bump, at most 3/4
  used); CPU writes (ProcessInvalidations) stamp their 4 KB pages, an entry counts only while none of its pages has
  a newer stamp (no erasing). `BOTS_GFX_INDEX_FLAT=0` brings back the maps (A/B). Also: the 16-bit-list-with-reset
  path reuses a scratch vector; the profile line adds "converted (N KB), M rebuilt on the CPU" (index bytes
  converted; quad/fan/other draws whose indices are rebuilt in std::vectors). Checked in the cloud: 0001-0094 apply
  to Skullburglar 67aacb28 (base rebuilt from the PC's .git pack); the table's logic tested standalone against the
  map semantics (10M random lookups with writes and resets: no wrong hits); map bookkeeping cost there ~0.35-0.5 ms
  a frame vs ~0.1 flat, so expect ~0.3-0.5 ms (more if the Windows heap is slower); the rest of "indices" is the
  conversion itself, which the new KB counter will size. Not compiled against the SDK (headers not in the cloud).
  **Test:** `tools\build_native.bat` (resets the shared SDK to 007's set) + game build; check the DLL's date in the
  build folder; profiled run (BOTS_DRAW_PROFILE=1, BOTS_GFX_RECORD_THREAD=1, --vsync=false --frame_rate=60) at a
  busy spot, then the same with BOTS_GFX_INDEX_FLAT=0.
- **0094 works (22 Nov, 10:44, qos_120, renderer DLL 6,588,416 bytes 10:42, 0001-0094, profiler on, recorder on):**
  ~11,400 draws: 20.3 ms wall, 16.7 in draws (1.46 us/draw profiled); **indices 0.99 ms** (3.2-3.7 before): the
  maps were nearly all of it (only ~2.2 MB of indices converted a frame, ~4,100 buffers; 25 rebuilt on the CPU).
  Frames >20 ms 327/600, >25 ms 2. Phases now: textures 3.94, tracker 2.08, descriptors 1.88, setup 1.75,
  constants 1.63, record 0.99, indices 0.99, pipeline 0.83, shaders 0.65, targets 0.61, pass 0.41, ring 0.22.
  No errors.
- **0094 A/B and real FPS (22 Nov, 10:55-11:00):** qos_121 (BOTS_GFX_INDEX_FLAT=0, profiler on): indices 3.1-3.35
  ms, wall 21.9-23.7 ms at 10,500-11,900 draws -> the table saves ~2.2-2.4 ms a frame. qos_122 (table, no
  profiler, recorder on): wall a flat **16.6-16.7 ms = held at the 60 FPS cap** in the busy spot (11,100-11,200
  draws in 12.5-12.9 ms, ~1.13 us/draw); 9-22 of 600 frames over 20 ms, max 23-27 ms. User: run 2 felt better.
  Headroom left ~4 ms a frame at that spot; the late frames are the next thing (hitches, not average cost).
- **Hitch log (22 Nov, 11:07-11:12, qos_123, BOTS_HITCH_MS=20; logs frames > 20 ms and > 1.5x the recent
  average):** gameplay windows: >20 ms 1-11 of 600, mostly 0 over 25, max 20-23 ms. Logged slow frames: menus/
  videos (CP idle 20-64 ms: the game itself; a 1280x720 untiled fmt 2 video frame rewritten every other frame),
  level load (89 ms, 349 new textures, 67 MB), one 112 ms frame with 1 new pipeline started (draws 104.8 ms), a few
  30-37 ms with CP idle 17-24 ms (game side). In gameplay: **exactly 600 texture reloads per 600 frames**; the
  hitch lines name a 256x256x4 format 6 (8888) tiled texture, 1.4-2.8 ms per reload (far too slow for 1 MB: likely
  3D, which the loader copied block by block).
- **Native patch 0095-texture-reload-hash (written 22 Nov 11:25, not built):** (1) every loaded texture keeps an
  XXH3 of its guest ranges (not prompt atlases/pad sheets); a dirty texture whose bytes hash the same is kept (write
  watch re-armed, no reload), counted in the textures log line "(N more kept: written but unchanged)";
  `BOTS_GFX_RELOAD_HASH=0` off. (2) 3D tiled textures copied in 16-byte runs like 2D, only for shapes where a one-time
  check of every run found it contiguous (log "3D tiled ... contiguous, copied in runs" / "not contiguous");
  `BOTS_GFX_3D_RUNS=0` off. Logs the first 8 real reloads ("reloaded after a CPU write (contents changed)", with
  address, size, dim, format) and the first 8 kept ones. Applies after 0001-0094 (checked); not compiled here.
- **0095 works (22 Nov, 11:23-11:28, qos_124, renderer 6,598,144 bytes 11:20):** "3D tiled 256x256x4 blocks of 4
  bytes: runs of 4 contiguous, copied in runs": that per-frame texture's reload now 0.4-0.8 ms (was 1.4-2.8). It
  really changes every frame (~540-600 reloads per 600 frames remain); the hash keeps 0-133 per 600 (mostly menu
  video frames 1C3B9000/1C16F000, 921,600 bytes, written unchanged). Gameplay windows: >20 ms 0-8 of 600, >25 ms
  0-1, max 20-22 ms. Left: one 48.5 ms frame with 12 new pipelines (19,122 draws: a new area; cached for next time),
  one window with 30 frames >25 ms around it, and game-side frames (CP idle 18-41 ms: videos, menus, loads). No
  visual problems reported.
- **Shader refs refreshed (22 Nov, 11:55):** `tools/ff_shader_refs.py` has `--keep OLD.refs` (an earlier refs
  file's shaders and pipelines missing from the manifest stay in). Run in the cloud on the manifest copied to
  `dumps\415607FF.manifest.bin` (11:20, 1.8 MB) + the English common and all single-player .ff (no mp_, ~8.5 min):
  `pipelines\415607FF.refs` now 365,894 bytes: **1,437 shaders (1,224 exact, 209 patched, 4 kept from the old
  file), 1,655 pipelines** (was 787 / 804); `check` against the manifest: 1437/1437 rebuilt and equal. 14 shaders
  not in any SP fastfile (1E6883FCCDE1F688 and 13 more; the old file had 13 missing too: XEX image or mp). Takes
  effect after a game build (qos_assets copies pipelines/). A player's first start rebuilds them into
  415607FF.master.bin (expect a few seconds; was 2.2 s for 787).
- **Wrong renderer again (22 Nov, 11:58, qos_125 + crash-6600):** low FPS then a crash (strlen null in
  ParsedTextureFetchInstruction::Disassemble <- Shader::AnalyzeUcode <- ShaderCache::Get <- IssueDraw). Cause: another
  project's build_native rebuilt the shared SDK at 11:55 (skullburglar sources rewritten, no recorder.h; renderer DLL
  14,602,752 bytes, 11:56), and 007's game build at 11:57 copied it: log shows "unsupported prims" (no 0016) and no
  recorder lines. Not caused by 0094/0095 or the refs. The refs themselves loaded ("1437 known", 1655 pipelines
  warmed). The cache folder wasn't renamed in that run (manifest 1646 pipelines read). Fix: 007's
  `tools\build_native.bat` again, then the game build. While two sessions build the shared SDK, check the DLL size
  before testing (007's with 0001-0095: 6,598,144 bytes).
- **Fresh-cache test of the new refs (22 Nov, 12:17, qos_127, right renderer; the old cache renamed to
  `Documents\qos\cache\native-keep`; `native-old` from 21 Nov also still there):** "1655 pipelines, 1437 shaders
  rebuilt from the disc in 7681 ms", kept in 415607FF.master.bin; warm-up 1.7 s: 1636 built, **19 missing a shader**
  (the 14 shaders not in any SP fastfile). During play 27 built (20 of them those 19-ish, 7 other state), 74 draws
  skipped for pipelines in total: no visible pop-in reported. Gameplay windows >20 ms 1-10 of 600, max 20-22 ms.
  **Cost: 7.7 s at the first start** (13 fastfiles fully inflated, ~600 ms per 200 MB level zone). Possible later:
  pick refs by set cover (each shader from whichever fastfile covers the most others) to read ~5 files instead of
  13, and find the 14 missing shaders (XEX image / mp fastfiles) or ship them another way.
- **Refs by set cover (22 Nov, 12:35):** `ff_shader_refs.py index ... --cover` searches every fastfile for every
  shader (~10 min in the cloud), then picks sources greedily by shaders newly covered per MB of zone. Result:
  **6 sources, 801 MB of zones** (was 13, ~2.4 GB): siena 729 shaders, operahouse 343, english/common 146,
  whites_estate 125, english/code_post_gfx 63, siena_rooftops 31. Same 1,437 shaders (1,210 exact, 227 patched),
  1,655 pipelines; `check`: 1437/1437 rebuilt and equal. Written to `pipelines\415607FF.refs` (365,892 bytes;
  the first write silently kept the old file, rewritten from a new staging folder, size checked). Expected first
  start ~2.5 s instead of 7.7 s. **Tested 13:15 (qos_131, renderer 6,598,144 bytes, fresh cache):** 6 fastfiles
  read, "1655 pipelines, 1437 shaders rebuilt from the disc in **2736 ms**" (was 7681), warm-up 1.7 s (19 missing a
  shader, as before), 37 draws skipped for pipelines up to the main menu. Done.
  Command used: `ff_shader_refs.py index dumps/415607FF.manifest.bin OUT --game game --keep
  pipelines/415607FF.refs --cover`.
- **Shared SDK, 13:11:** the renderer DLL was 14 MB again: Bourne is getting renderer changes and its builds replace
  the shared SDK. Before every 007 test: `tools\build_native.bat`, game build, then check `rexgpu-nativerd.dll` is
  6,598,144 bytes.
- **Bourne port of the speed-ups (parked until 007 is done, user 13:14):** 0094/0095 are game-agnostic but sit on
  0028/0029/0091-0093, which Bourne lacks. Cloud test on Skullburglar 67aacb2 + 0001-0012 (Bourne's renderer set):
  0028 applies after 007's 0017 (copy shader at load, harmless elsewhere); 0029 conflicts in draw.cpp (hand
  merge); 0091-0095 not tried. Check first whether Bourne is draw-CPU bound (a BOTS_DRAW_PROFILE run). The refs
  set-cover idea fits Bourne's own refs tool; ff_shader_refs.py itself is 007-only (fastfile format).
- **Own SDK folder (22 Nov, 16:30):** to stop Bourne's renderer builds replacing 007's, `tools\build_sdk.bat` (and so
  `build_native.bat`) now default to `C:\rexglue-src-007`, and `installer\build_installer.bat` packs the SDK from
  there. Needed once: `tools\build_native.bat` (fresh clone and full SDK build into the new folder), then reconfigure
  the game against it: `cmake --preset win-amd64-relwithdebinfo
  -DCMAKE_PREFIX_PATH=C:/rexglue-src-007/rexglue-sdk/out/install/win-amd64` (if CMake keeps the old rexglue_DIR,
  add `-Drexglue_DIR=C:/rexglue-src-007/rexglue-sdk/out/install/win-amd64/lib/cmake/rexglue` or delete
  out\build\win-amd64-relwithdebinfo\CMakeCache.txt first), then `cmake --build`. Check: the build folder's
  rexgpu-nativerd.dll is 6,598,144 bytes. Launcher builds bundle the SDK as qos2 (renderer 0001-0095).
- **FSR 1 (22 Nov, 16:45, launcher only, not tested in game yet):** the runtime's presenter (Vulkan too) has
  `--present_effect` bilinear / cas / fsr / fsr2 / fsr3 (FidelityFX EASU + RCAS, CAS; fsr2/3 are temporal and need
  motion vectors the native renderer doesn't make). Launcher Display tab: "Upscaling" (Bilinear, AMD FSR 1, AMD CAS)
  -> `--present_effect=fsr|cas`. Only upscales when the render resolution is below the window (e.g. render 2x =
  2560x1440 on a 4K screen); at equal sizes FSR may do nothing or sharpen only. Test: qos.exe ... --present_effect=fsr
  with BOTS_GFX_RENDER_SCALE=2 on the 4K screen, compare with bilinear.
- **Title screen prompts (23 Nov, 18:15; works, user 18:09):** user asked for the main menu's two prompts on the Press
  Start screen, B relabelled: "A SELECT" over "B QUIT (HOLD)" (was "B QUIT (HOLD)" alone in A's place). Measured from
  the user's 4K screenshots (main menu): discs 60 px (30 at 1080p), lines 90 px apart (45), A disc at 707-766 x,
  1844-1903 y. `tools/make_quit_hint.py` now draws `hints/start_prompts.png` (A green disc, our own art) and
  `start_prompts_ps.png` (blue cross, circle), 172x77; b_quit*.png removed. menu_quit.cpp: menu_hint_images
  start_prompts,start_prompts_ps, menu_hint_pos 353,921. The image is over 0013's hint limit, so **native patch
  0096-hint-two-lines**: hints up to 256x96 / 13600 texels (present UBO 64,384 bytes; static_assert <= 65536, NVIDIA's
  maxUniformBufferRange). Needs build_native + game build; an old renderer logs "too big" and shows no hint.
- **Red rock face / missing haze (23 Nov, 18:10-18:40):** user saw a red-brown rock face with a hard vertical edge
  (4th level, a desert rock passage, checkpoint). Xenos (build_Screenshot 18:32) shows the same red face: the game's
  own material, not a bug. But Xenos draws a bright dusty haze over the scene there (light through dust, softening the
  far rocks) that the native renderer doesn't: matches 21 Nov's "Xenos darker, hazier (more fog)". Suspects: dust /
  light-shaft particles (soft sprites reading scene depth) dropped or invisible, or fog not applied.
  **Native patch 0097-trace-now (written, not built):** the draw trace on demand: a file `trace-now` in the working
  folder (polled every 30 frames, deleted) traces the next BOTS_DRAW_TRACE_FRAMES (default 2) frames like
  BOTS_DRAW_TRACE=1, the trace lines now carry vs/ps ucode hashes, and each pixel shader met in the window is printed
  once (microcode + non-zero pixel constants). Markers "=== draw trace start/end ===" in stderr. Next: a trace at that
  checkpoint (2> haze-trace.txt), look for additive/alpha-blended sprite draws, depth-reading shaders, skipped draws.
  **Update 18:48:** user played on with native: the dust effects do show. The two screenshots weren't a fair pair
  (native 17:44, ammo 81, later in the fight; Xenos 18:32 just after loading the checkpoint, ammo 76): the dust is
  probably a timed effect that had settled in the native shot. Likely no bug. To be sure: both renderers right after
  loading the same checkpoint. 0097 stays (off unless trace-now is created).
- **Next on PS prompts:** START tutorial picture if it exists; menus' other icons (btn_y, bumpers...) when seen in a dump; START/
  BACK glyphs (OPTIONS/touchpad); then the text (Press Start, controls labels).
- **Shared SDK folder (history; 007 moved to `C:\rexglue-src-007` on 22 Nov):** last built by 007 (SDK own14 + native 0001-0024 since 23:30; native 0025 + 0026 work; 0027 written 21 Nov, not built). Eat Lead has the same SDK set (own13,
  native 0001-0015); Bourne's is tbc12. Each project's `build_native` resets it to its own set.
- **Check the renderer before testing:** 007's build copies whatever renderer the shared SDK folder last built. On
  20 Nov another project's build_native (16:53) replaced it: text gone and "unsupported draw (primitive): prim 1"
  in the log. Fix: run 007's `tools\build_native.bat` first. 007's renderer DLL was 6,473,728 bytes (19 Nov).
- **Patch overview for all games:** project doc `claude/patches.md`.
- **Patch sources:** the PC copies in `tools\sdk-patches` and `native-plugin\patches` are the masters. Claude's
  scratch copies in the cloud workspace don't survive between sessions: to change a patch, read it from the PC,
  apply it to a clean SDK/renderer checkout, edit there, and write the regenerated patch back.
- **Writing files to the PC:** after writing, check the file's size on the PC. On 19 Nov a rewrite of the same
  path silently kept the old version; writing it from a new staging folder fixed it.
- **Full rebuild and run** (Developer Command Prompt):

```bat
cd %USERPROFILE%\source\repos\007qol
tools\build_native.bat
cmake --build out\build\win-amd64-relwithdebinfo
cd out\build\win-amd64-relwithdebinfo
set BOTS_GFX_NESTED_DRAWS=1
qos.exe --game_data_root=%USERPROFILE%\source\repos\007qol\game --gpu_plugin native
```

- **Logs and crashes:** `out\build\win-amd64-relwithdebinfo\logs\qos_NNN.log`, `crash-PID.txt/.dmp`. Generated
  code: `generated\default\qos_recomp.N.cpp` (`codegen.partition.json` maps a function's address to its file N).

## Mouse look (23 Nov): the game's own PC mouse code, fed real mouse counts

`src/mouse_look.cpp`, **built but not yet tested in game**. The 360 executable still has CoD4's PC mouse code,
whole: `CL_MouseMove` = sub_821B8908 (called every frame from CL_CreateCmd sub_821B94F8 unless `cl_ignoreinput`),
reading the dvars `sensitivity` (default 5), `cl_mouseAccel`, `m_yaw`/`m_pitch` (0.022), `m_side`/`m_forward`
(0.25), `m_filter`, `cl_freelook`; `CL_GetMouseMovement` = sub_821B87E0. `cl` is at 0x82809AD8: `mouseDx[2]`
+0x9B40, `mouseDy[2]` +0x9B48, `mouseIndex` +0x9B50 (ints); `viewangles` pitch/yaw at +0x9B98/+0x9B9C; frame_msec
0x827E3310. Dvar pointers: sensitivity 0x82809818, m_yaw 0x82809820, m_pitch 0x82809824, cl_mouseAccel 0x82809A98,
cl_freelook 0x82809ACC, m_filter 0x82809AC4. Nothing on the console fills mouseDx/Dy.
The hook puts the SDK's keyboard/mouse driver in direct mode (SDK 0009 `SetMouseDirect`) and, before CL_MouseMove,
adds `ConsumeMouseDelta` counts to mouseDx/Dy[mouseIndex]. So the game's sensitivity, zoom scaling and pitch limits
apply: 0.11 degrees a count at `--mouse_sensitivity=1`. Movement with a gap over 250 ms between calls (menus,
loading) is dropped. Cvars: `--mouse_look` (on), `--mouse_sensitivity` (0.05-10), `--mouse_invert`. Needs the SDK's
keyboard/mouse input on (`--mnk_mouse=true` and the driver enabled). Log: "mouse look: ..." and counts per second
for the first 3 s of movement. Found with `xexdec.py` (cloud) + a small PPC decoder over the decrypted image.
**Works (user, 23 Nov 21:45): "basic controls work".**
**Default binds + launcher (23 Nov, 22:00), not built/tested:** the game's pad layout is `buttons_default.cfg` in
english/code_post_gfx.ff (RT +attack, LT +speed (ADS), RB +frag, LB weapnext, RS +melee_qk, LS +dash, A +cover2,
B +stance, X +usereload, Y +gostand2, D-pad up nextfiretype / down togglesilencer / left-right grenadenext;
alternatives buttons_alternative*.cfg). `src/kbm_binds.cpp` (called first in OnPreSetup) sets the SDK's keybind_*
cvars still at their compiled-in default: WASD, Shift sprint (LS), Q takedown (RS), LMB fire, RMB aim, G grenade,
F/1/2/MMB swap weapon, E/Return A (cover, menu select), C/Control/Backspace B, R X, Space Y, X/Up fire type, 4/Down
silencer, 3/Left grenade type, Right, Tab back (phone), Escape start; right-stick keys cleared. Bind tokens from
the SDK's src/ui/keybinds.cpp (LMB/RMB/MMB, Shift, Control, Escape, Return...; no mouse wheel). Launcher Controls:
"Keyboard and mouse" (default on: --mnk_mode=true --mnk_mouse=true), "Mouse sensitivity (%)" 10-300 ->
--mouse_sensitivity, "Invert mouse up/down". Check: Q does the takedown (if not, B might: its comment says "Melee /
QK / Exit cover"). Still to do: keyboard prompts.
**WASD takedowns (23 Nov, 22:10, user: "i want the takedowns to also be WASD"), not built/tested:** SDK patch
`0015-mnk-stick-keys-face-buttons` (`SetStickKeysAsFaceButtons(bool)`: the left-stick keys press Y/X/A/B by their
place on the pad, up/left/down/right, and move nothing; keyboard pad only; build_sdk tag own15, launcher SDK bundle
qos4). `src/takedown_keys.cpp` turns it on in the quick-kill begin method sub_823866D0 and off in its end
sub_823877C8 (virtual methods: vtables at 0x82059068/0x82059070...; begin saves and sets kill-camera dvars:
cg_showBarrelModel, r_motionblur_enable, r_lodBias, cg_showHurtBlur, cg_hudDamageIconTime, health_regen_enable,
ik_enable; end restores them), with a 20 s safety off from the Com_Frame hook. `--takedown_wasd` (on). Log
"takedown: begins/ends". The quick-kill dvars (bg_quick_kill_*, qk_*) are registered around 0x8214B000; their
readers 0x82384180, 0x82384580, 0x82385850, 0x82385C28, 0x8238A920. The on-screen diamond still shows pad buttons
(keyboard prompts to do). Also noticed: Skullburglar has SDK patch 0018-netplay-system-link (for multiplayer later).

## Keyboard prompts (23 Nov, 22:40), written, not built or tested

User: "create the keyboard glyphs. the takedowns should keep their colour and shape"; ignore the 3D tilt keys.
- **SDK patch 0016-keyboard-mouse-active** (`rex::input::KeyboardMouseActive()` in pad_style.h): true while the MnK
  device is the input system's active device for user 0 (ActiveDeviceTracker: real input takes over, a neutral pad
  never does; mouse movement alone doesn't count, a key or click does). build_sdk tag own16.
- **Native patch 0098-keyboard-prompts:** a second list `prompts/keyboard.txt` (same syntax as playstation.txt) for
  pad_prompts_active 2. prompt_atlas Find*/Build*/ReplacementPixels take the mode; mode 0 asks every list, so a
  texture any list changes is marked pad_sheet and reloaded when the mode changes. Syntax-checked prompt_atlas.cpp
  only (texture.cpp not compiled here).
- `src/pad_prompts.cpp`: active 2 while KeyboardMouseActive() (--pad_prompts auto; also `keyboard` forces it, xbox /
  playstation force those). Launcher "Button prompts" gains "Keyboard only".
- `prompts/keyboard.txt`: menus btn_accept -> km_enter, btn_back -> km_backspace; tutorial pictures -> kt_r (X disc
  82C5...), kt_f, kt_mouse_right/left, kt_g, kt_tab, kt_shift (LS 748B...), kt_q (RS 9849...); takedown 50 px discs ->
  tk_w (Y), tk_a (X), tk_s (A), tk_d (B); HUD font 28/14 px cells -> k_e, k_c, k_r, k_space_sq, k_f, k_g, k_esc, k_tab,
  k_shift (LS 372-405 x 190-222; 14 px 466-483 x 422-439), k_q (RS 406-439; 14 px 0-17 x 426-443),
  k_mouse_right/left. D-pad glyph left. Image names are relative to prompts/ (kbm/...).
- Art: `tools/make_kbm_prompts.py` (new): tk_w/a/s/d = make_ps_buttons.py's disc with a Montserrat Black letter, in
  the game's colours (decoded from texdump4 this evening: yellow disc (125,87,29) letter (205,143,51); blue
  (57,66,100)/(122,138,180); green (74,97,57)/(133,168,112); red as the HUD glyph); km_backspace (arrow); k_space_sq.
  Title screen: `hints/start_prompts_kbm.png` (ENTER SELECT / Backspace QUIT (HOLD), 176x77 = 13,552 texels, under
  0096's 13,600), menu_hint_images gets it as image 3. A cloud DXT5 decoder for the dumps: rewritten this evening
  (tiled, 8-in-16), not kept in the repo.
- Test: build_native (SDK own16 + native 0098) + game build. Log "pad prompts: prompts/keyboard.txt: 1 textures, N
  images, 16 replaced textures", "pad_prompts: keyboard keys" after a key press, "Xbox buttons" after a pad press.

**Keyboard prompts test 1 (23 Nov, 22:35-22:52, qos_142):** works: keyboard.txt loaded (14 replaced textures), menu,
HUD font, tutorial and takedown swaps seen in the log; takedown begin/end pairs come back to back within one takedown
(no gap where WASD moves). User's fixes (screenshots): the Scaleform A/B pictures also show in tutorial text
("Press A to take cover"), so btn_accept -> E and btn_back -> C (both bound in menus too); the tutorial LS picture is
the stick ("pull away from cover with LS") -> S; and all prompts light grey: tutorial pictures now `km_*` (menu style,
light grey with shadow; make_kbm_prompts.py draws km_e c r f g s q tab mouse_left/right). Prompts-only change: a game
build copies them. "Hold B and pull away from cover with LS to stay low": user wants Shift and S there, pictures
only, binds unchanged (22:54): btn_back -> km_shift_sq; then (23:04, main menu "SHIFT BACK") a BACK key, km_back_sq.

**Open (23 Nov, 23:07, user: "we'll try again later"):** one game picture serves several hints, so one key can't fit
all of them. Tutorial LS picture (748B...): "pull away from cover with LS" (user wanted S) and "Click LS while
pushing forward to sprint" (user wanted Shift; sprint is Ctrl since 24 Nov). Scaleform B (btn_back): main menu BACK (now a BACK key), phone EXIT
(user asked for Tab), "Hold B ... to stay low" (user asked for Shift). Options put to the user: Shift everywhere / S
everywhere / one picture with both keys / find which hint is up (hook the tutorial hint code) and pick per hint.
Undecided; keyboard.txt currently has LS -> km_s, btn_back -> km_back_sq.

**Next tests (23 Nov, 23:11):** (1) busy-spot profile (not the airport: that was another game): `BOTS_DRAW_PROFILE=1 BOTS_GFX_RECORD_THREAD=1`,
`--vsync=false --frame_rate=60` (last split, 22 Nov qos_120, with 0028/0029/0092/0093/0094: textures 3.94, tracker
2.08, descriptors 1.88, setup 1.75, constants 1.63, rest ~4.5 ms). Ideas: tracker memo by page stamps (like 0094),
descriptor reuse / push descriptors, setup from register dirty bits, constants by changed ranges, page-level hash for
the unchanged-texture check, PM4 parse thread (<= 2.4 ms). (2) level-start stall: `BOTS_HITCH_MS=20` from a checkpoint
load: CP idle (game) vs textures (renderer) in the slow frames.

## Keyboard binds as the PC game's manual (24 Nov, 06:50), written, not built or tested

User shared the PC manual's "Movement Controls" page. `src/kbm_binds.cpp` now matches it: WASD, mouse, Mouse 1 fire
(RT), Mouse 2 ADS (LT), G grenade (RB), 3 switch grenade (D-pad left), Q take down (RS), **Ctrl sprint** (LS, was
Shift), **1 & 2 cycle weapon** (LB, was F/1/2/MMB), C stance (B; Ctrl removed; Backspace unbound later the same morning, so B is C only, menus too), **Shift walk** (new
SDK patch `0017-mnk-walk-key`: keybind_walk, mnk_walk_scale 0.4, build_sdk own17), R reload and **F use** (both X,
+usereload), Space jump (Y), E cover (A), 4 silencer (D-pad down), X rate of fire (D-pad up), Tab phone (BACK), Esc
pause (START). The manual's phone submenus on the arrow keys are not mapped (on the pad they are the triggers; the
mouse buttons do it). Prompts: X glyph and tutorial X disc -> F, LB -> 1 (HUD k_1, tutorial km_1), HUD LS -> CTRL
(k_ctrl); the tutorial LS picture stays S (shared with the cover hints; the sprint hint would want Ctrl now). Launcher
note updated. Test: build_native (SDK own17) + game build; log "keyboard binds: 25 of 25".

**Esc goes back in menus (24 Nov, 07:00), written, not built or tested:** SDK patch `0018-mnk-start-keys-back`
(`SetStartKeysAsBack`: keys bound to Start press B while on; a press keeps the meaning it started with, so the Esc that
opens the pause menu doesn't close it; build_sdk own18). `src/menu_keys.cpp` (from the Com_Frame hook) turns it on
while KEYCATCH_UI (0x10) is set in clientUIActive.keyCatchers at 0x82809ADC (CL_SetKeyCatchers = sub_821BBED8,
called with 16 by the pause menu's open sub_822CE670, which also sets cl_paused 1; cl_paused dvar ptr 0x82770100 /
0x8337417C). Logs the first 24 key-catcher values ("menu keys: key catchers 0x..."): check main menu, Press Start,
pause menu and the phone (the phone may not use the UI catcher). `--menu_esc_back` (on). Backspace unbound (B = C).
**Back on Esc (24 Nov, 16:36, user):** the B prompt picture (btn_back: menus' back, phone exit, the "Hold B ... stay
low" tutorial) shows ESC (km_esc_sq); the Press Start screen counts as a menu too (menu_quit.cpp OnTitleScreen), so
Esc is B there and holding it quits; title hint "ENTER SELECT / ESC QUIT (HOLD)". In game B stays on C.

**Tutorial pictures per command (24 Nov, 17:10), written, not built:** the hints are localized strings with command
tokens ([[{move}]], [[{+dash}]], [[{+stance}]], [[{+cover}]], [[{+usereload}]], [[{weapnext}]], [[{+speed}]],
[[{fullmap}]], [[{+melee_qk}]]: whites_estate in common.ff, PLATFORM_TUTORIAL_* in code_post_gfx.ff). sub_823D5480
turns each into `<img src="NAME" width="42" height="42" vspace="-20">`; NAME from sub_823D4580(movie, command): "move"/
"look" -> stick_left/right, else the bound pad button via the table at 0x8261CCF0 (wide names: 1 btn_accept, 2
btn_back, 3 btn_refresh, 4 btn_y, 5 bumper_left, 6 bumper_right, 15 button_back, 16 stick_left, 17 stick_right, 18
trigger_left, 19 trigger_right, 20 btn_nav_up, 21 btn_nav_down). Library: scaleform/CmSharedPlatform.gfx (also
btn_left, btn_right, btn_navigate_h/v/all). Texture hash = FNV-1a 64 of the 16 KiB tiled guest texture (64x64 DXT5,
pitch 4); ui.ff's copy isn't byte-identical (couldn't hash offline). `src/tutorial_keys.cpp` hooks sub_823D4580: in
keyboard mode +dash -> btn_left, +stance -> btn_right, +cover -> btn_navigate_h (menus A then Enter) (wide names in SystemHeapAlloc memory); logs each command once.
Next: a texture dump (BOTS_GFX_DUMP_TEXTURES) of the sprint and stay-low hints to get btn_left/btn_right's hashes,
then `replace` lines (placeholders in keyboard.txt) -> km_ctrl_sq / km_c.
**User's fixes (24 Nov, 16:57, screenshots from the build before the hook):** stay-low hint C + S (hook: C once
btn_right's hash is known), reload hint R (tutorial X picture btn_refresh 82C5 -> km_r; HUD X glyphs stay F), phone
EXIT Tab (not Esc), sprint hint Ctrl (hook). Phone: qos_144 shows the phone sets the UI key catcher (0x10) like menus,
so `menu_keys.cpp` tells it apart by hud_phoneObjectives (ptr 0x827CBC08), hud_phoneMap (0x827CBC10),
r_phoneRenderMode (0x84055D08), logged on change ("menu keys: phone ..."; check the cameras and data screens). Phone up
+ keyboard -> pad_prompts_active 3; native 0098 (revised: build_native) reads `prompts/keyboard_phone.txt` first, then
keyboard.txt: btn_back -> km_tab on the phone.
**Phone detection, second try (18:50):** qos_149 (cameras screen up) had hud_phoneObjectives, hud_phoneMap and
r_phoneRenderMode all 0, so EXIT still showed ESC. togglephone (sub_821AB7B0) refuses while cl_paused is set (the
pause menu sets it; the phone doesn't pause), so `menu_keys.cpp` now says phone = UI catcher and (in a level, i.e.
clientUIActive.cgameInitialized byte 0x82809ADA, and not paused, or any of the old dvars). Log line "menu keys:
phone true|false (... paused N clientUIActive a b c d)": check main menu (should be false), pause menu (false), phone
(true). sub_823011A8 (the client's "phonemode N") is an empty stub.

**Hint rewording + more library pictures (24 Nov, 18:20, user's list 05-10), written, not built:** `tutorial_keys.cpp`
also hooks sub_823D5480 (hint text -> Scaleform HTML) and, only inside it, sub_822C7298 (SEH_LocalizeTextMessage,
returns the localized text): in keyboard mode it rewrites sprint ("Holding [[{+dash}]] while pressing [[{kbm_w}]]
to sprint"), weapons ("Press [[{weapnext}]] / [[{kbm_2}]] ..."), fire mode (plain text "Press up on the D-Pad..." ->
[[{nextfiretype}]]) and silencer (Opera: "Press Down on the D-Pad to attach/remove" -> [[{togglesilencer}]]); copies
in SystemHeapAlloc memory, logged. Pictures: +dash btn_left (Ctrl), +stance btn_right (C), +cover btn_navigate_h (E),
kbm_w btn_navigate_all (W), kbm_2 btn_y (2), nextfiretype btn_nav_up (X), togglesilencer btn_nav_down (4).
btn_navigate_v not used (the phone's cameras screen shows it). In the user's 17:31-18:09 screenshots btn_left and
btn_right both drew the same arrows icon (maybe one texture) and btn_navigate_h a D-pad left/right icon. Next: the
dump run (BOTS_GFX_DUMP_TEXTURES=texdump6), find the seven 64x64 hashes, fill keyboard.txt's placeholder lines.

**18:35 update:** built and seen (user's screenshots): all rewording works. The arrow pictures differ by which arrow
is lit (btn_left: left; btn_navigate_all: all; btn_nav_up: up), so they're separate pictures. btn_y is not spare (the
Y button's own picture, Space on keyboard): kbm_2 (weapons "2") now uses btn_navigate_v, and keyboard_phone.txt gives
btn_navigate_v a W/S picture (km_ws; user: W and S scroll the cameras) on the phone's cameras screen. `--tutorial_keys_test=true` makes
every hint show the seven pictures 1-7 (btn_left, btn_right, btn_navigate_h, btn_navigate_v, btn_navigate_all,
btn_nav_up, btn_nav_down)
for the dump run. **Hashes found (texdump6, 19:05):** btn_left 02836603EC40E4E1 (Ctrl), btn_right 63408C2EDB77A49B (C),
btn_navigate_h C9B83BD6DF60188B (E), btn_navigate_v 23A5DEDB971F4898 (2; phone W/S, user: W and S scroll the
cameras), btn_navigate_all FAEF750EA28E92AC (W), btn_nav_up 210B1F6745121A4F (X), btn_nav_down BA4F5117256B7585 (4).
All in keyboard.txt; not built/tested. 23A5 also showed in texdump4 during tutorials: watch for a hint showing 2.
**Works (user, 19:27; qos_151):** all hints show their keys. Phone detection works: "phone true" only with the
phone up (pause menu: paused 1 -> false; main menu: cgameInitialized 0 -> false), keyboard_phone.txt used there.
**Silencer hint (19:28, user screenshot, Opera):** not reworded: that long box ("An Elite squad will deploy ... Press
Down on the D-Pad to attach/remove your weapon's silencer.") never reaches sub_823D5480. Its text field holds "@KEY"
and the Scaleform translator sub_823D3A08 (r4 result string, r5 wide key; calls sub_822C7298, UTF-8 -> wide
sub_822C7AE8, sets the result with sub_8245AAD0) localizes it. tutorial_keys.cpp now hooks sub_823D3A08 too and, in
keyboard mode, swaps "Press Down/Up on the D-Pad" for "Press <img src=btn_nav_down|up ...>" (tutorial_keys_html,
default on) or "Press 4 / X" (off). Unknown whether that text field takes HTML: if the raw tag shows, default the cvar
off. Log "tutorial keys (box): ...". **Works (qos_152, 19:32):** reworded to the img tag and btn_nav_down drawn as 4.
**Balance beam hint (19:40-19:44):** has no button picture at all (plain text, no log line). Options put to the user:
keyboard-only rewording (pads keep the original text) or pictures for every pad style (stick picture; keyboard A/D
needs a spare picture, all seven used). **User: leave it, keyboard hints done for now; may revisit later.** **Dropped (user, 28 Nov 22:16).**

## To do, 24 Nov (user, 23:20)

Test like the launcher: `--vsync=false` (the 23 Nov dev run had vsync on: 18 ms frames became 33 ms, so the intro
dipped to 50 FPS; the 0.1.1 launcher run, vsync off, had 1 frame > 25 ms at the same level start).
1. **Draw CPU profile — done (24 Nov 20:05, qos_157, 4K render 2x, recorder on, profiler on):** busiest windows
   5,200-6,066 draws, 8.2-9.0 ms in draws, frames held at the 60 cap (16.7 ms wall, CP idle 5.2-6.2 ms), >20 ms 7-31
   of 600. Phases at 6,066 draws: tracker 1.39, textures 1.22, descriptors 1.20, setup 1.19, constants 0.89, record
   0.64, indices 0.51, pipeline 0.47, shaders 0.34, targets 0.34, pass 0.24, ring 0.12 (~1.48 us/draw profiled);
   587 texture reloads per 600 frames; memory sync 50M requests, 2.5M took the lock. Spot was lighter than 22 Nov's
   11k. Biggest: tracker, then textures/descriptors/setup (all close). Was:  `BOTS_DRAW_PROFILE=1 BOTS_GFX_RECORD_THREAD=1 --vsync=false --frame_rate=60` at a busy spot
   (the 22 Nov one, ~11,000 draws a frame). Pick the biggest phase from it. (The "airport level" FPS dip mentioned on
   23 Nov was another game, not 007: user, 23:20.)
2. **Level-start stall:** `BOTS_HITCH_MS=20` from a checkpoint load; CP idle (game) vs textures (renderer). Worst frame
   500 ms in the dev build vs ~130 ms in 0.1.1: A/B the dev build without `--mnk_mode=true --mnk_mouse=true` (0098's
   prompt lookups) to see whether tonight's code adds to it.
3. **Faster loads — written 24 Nov 20:15, not built:** `src/native_inflate.cpp` + `thirdparty/miniz` (miniz 2c50092,
   MIT, inflate only, its .c built as C++ without the PCH). The game's zlib 1.1.4 copy: inflateInit_ sub_8230BA70
   (-> inflateInit2_ sub_8230B930, wbits 15), inflate sub_8230BA80, inflateReset sub_8230B818, inflateEnd sub_8230B898;
   users: fastfile reader sub_821C1E10 (Z_SYNC_FLUSH; init 0x821C217C, end 0x821C1FF8) and Scaleform (0x82470130,
   0x824A99E4 ...). Hooks keep the guest init/end, add a host mz_stream per guest z_stream, and run mz_inflate on guest
   memory, writing next_in/avail_in/total_in/next_out/avail_out/total_out/adler back (BE). Cloud test: ui.ff streamed
   in 256 KB/1 MB chunks through the same wrapper = byte-identical to Python zlib, 71 MB in 321 ms. Log "inflate: ...
   native" per stream >= 1 MB; `--native_inflate=false` logs the recompiled time ("recompiled") for A/B. The
   multiplayer inflate-patch try was removed from no_multiplayer.cpp (same hook).
   **Test (20:12-20:17):** recompiled times (qos_158, native off): 5.0 MB 47 ms, 54.9 MB 656 ms, 68.1 MB 655 ms
   (84-107 MB/s), so ~1.3 s of a level load. That run then crashed in the menus (crash-15880: sub_823DFC58 reading
   0x30, chain 823E4DF8 <- 823E5578 <- 823E55E0 <- 822D8D90 <- 822D90C8 <- 822CF050 <- 821C0060; Scaleform/UI;
   probably unrelated, first seen). Native on: stalls before the first frame, twice: "Win32FileHandle::Read(...,
   0x1282af8c2, 0x20000) returned ERROR_NOACCESS. Read-only memory?" on the first fastfile read, no frames, display
   standby. **native_inflate now defaults off.** To find: what 0x282AF8C2 is (read destination, unaligned) and why
   its page is read-only only in native mode (guest zlib state never advanced? DB reader at 0x828A1870 uses next_in
   == ring end (r31+96) -> ring start (r31+92) wrap; reads issued by sub_821C1C40 / sub_821BF390).
   Was:  hook the game's fastfile inflate (recompiled PPC zlib) and use host zlib (a whites_estate load
   ~5 s, 23:13:19.7-23:13:25.0 in 0.1.1's game.log). Find the inflate routine first (zlib strings / the fastfile
   loader).
4. **Unchanged-texture check by written pages:** hash only the 4 KB pages the tracker saw written (now XXH3 of the
   whole texture, 0095). Helps the level-start burst (~2,100 checks in 10 s) and steady play (~600 reloads a minute).
5. **Memory tracking / uploads (24 Nov 21:30-21:36):** the "tracker" phase (1.4-1.8 ms) is not the lock-free page
   check (that's cheap) but ~235 real re-uploads a frame of vertex data the game rewrites each frame (memory sync:
   ~5% of requests take the SDK lock, nearly all of those upload). Each upload (Renderer::UploadGuestMemory) takes the
   global lock, copies, re-protects the pages and calls EndRendering("upload"): it splits the render pass. A/B with
   BOTS_DRAW_PROFILE=1 + 3 threads: qos_166 copies (passes ~300-340/frame at 5-6k draws, tracker 1.6-1.8 ms) vs
   qos_167 BOTS_GFX_ZERO_COPY=1 ("the GPU reads guest memory in place"): **25 render passes/frame at 8,900 draws**,
   tracker still ~1.3 ms (lock/protect remain), but **the whole screen glitched** (user): the game rewrites dynamic
   vertex memory while the GPU, running further behind than on the 360, still reads it; copies are needed. Next idea
   (not started, 1-2 sessions): hoist each upload to before the current render pass when no earlier draw of that pass
   read those pages (copy the data now, record the copy ahead of the pass), so uploads stop splitting passes.
   Earlier ideas:
   **Draw CPU ideas** (from the profile): tracker memo by page stamps / lock-free "pages unwritten" fast path
   (60M memory sync requests, 3.7M took the lock, 23 Nov), descriptor reuse or push descriptors, setup from register
   dirty bits, constants by changed ranges.
6. **Third render thread — written 24 Nov 20:55, not built:** native patch `0099-texture-worker.patch`
   (`src/gfx/vk/texture_worker.h`): BOTS_GFX_WORKER=1 starts one worker thread; in LoadTexture each level of >= 64 KB
   guest data has its block rows (all layers/slices back to back) split in two: the render thread copies/untiles/
   byte-swaps and BC-decodes/shuffles rows [0, mid), the worker [mid, rows), at once; the render thread waits, then
   records the upload as before. Textures log line adds "N levels copied with the texture worker". Checked: applies
   after 0001-0098 (cloud Skullburglar tree /home/claude/sk/base, commits per patch), texture.cpp/draw.cpp syntax-check
   against the cloud SDK apart from its known ext_EXT_external_memory_host mismatch. Launcher: Graphics "Render
   threads" dropdown 1 (original) / 2 / 3 (user: 2 = 1+2, 3 = all three): BOTS_GFX_RECORD_THREAD 0/1/1,
   BOTS_GFX_WORKER 0/0/1; default 2; old render_thread checkbox migrates. SDK bundle name qos5. Not yet moved: the
   unchanged-texture hash checks (they run at the draw that finds the texture dirty; an early hash could miss later
   writes). Test: build_native + game build; A/B a level start and a streaming walk with BOTS_GFX_WORKER=1 vs 0,
   BOTS_HITCH_MS=20. **First test (21:13, qos_165, worker on; compared with qos_164, 21:03, same settings but the
   renderer from before 0099, 2 threads):** worker log line present; it copied ~600-690 levels per 10 s (mostly the
   one per-frame rewritten texture) and 435-685 in the level-load windows. Texture time per frame 0.46 -> 0.30 ms;
   gameplay windows' frames > 20 ms per 10 s: 7-26 (avg ~16) -> 1-23 (avg ~9) (different walks, so rough). Level-
   start stalls unchanged (game side: CP idle 50-98 ms; a 127-129 ms frame in both). Startup frame 1 has one 75-90 ms
   texture (1x1 format 6 tiled) in both. No 2-thread run on the new DLL yet. User: no visual issues (21:23). Launcher
   default stays 2 for now.
   Earlier plan:  (user, 23:47: worth trying despite the risk). Off by default, one switch per duty, e.g.
   `BOTS_GFX_WORKER=textures,hash` (duties: `hash` unchanged-texture checks, `textures` loads/untiling/decompression
   and per-frame reloads, `uploads` vertex/constant copies, `parse` PM4 + register writes, maybe its own thread, i.e.
   a 4th). **Agreed start (user, 23:48): `hash` + `textures`** (the dips are texture-write/streaming bursts; the worker
   runs beside the render thread, which waits for a texture that isn't ready, so the worst case is no gain, not wrong
   pictures; also takes the menu video's per-frame upload). `parse` later (more risk, mainly for slower CPUs). Measure a
   level start and a streaming walk with the worker on/off, vsync off.
   Duties, chosen by the profile: (a) texture loading/untiling/hashing on a worker that stays ahead
   of the draws (most help in bursts); (b) PM4 parsing/register writes on their own thread (<= 2.4 ms a frame, a clean
   split like 0093's recorder). Draw setup itself doesn't split well (each draw depends on the last).
7. **Menu video frames:** 0.1.1 menu had 109 frames > 20 ms in 10 s at 19 draws a frame: the game's Bink decode
   (game side) plus a 900 KB texture upload each frame; the upload side could be cheaper. Low priority.
9. **Disable MULTIPLAYER on the main menu** (user, 23:23): choosing it closes the game (multiplayer is parked).
   Grey it out or hide it, or make selecting it do nothing. Ways in: the main menu is Scaleform (ui.ff .gfx files,
   zlib SWF "CFX"), so either hook the menu action that starts multiplayer (find what selecting it calls: likely a
   command string such as the MP fastfile / "xstartprivateparty"-style entry; search the decrypted XEX and ui.ff
   for "multiplayer") and swallow it, or patch the menu data. Check what the crash/close is first (log, crash-*.txt).
   **Found (24 Nov):** multiplayer is a separate executable, `game/default_mp.xex` (6.3 MB; mp_*.ff and level_mp/ beside
   it). sub_821BCD08 shuts systems down (sub_8229BE60, sub_8256F7B8, sub_825CE62C, sub_822A1290) and then calls
   sub_82423D78("default_mp.xex", string at 0x8201D510): the title relaunch (XamLoaderLaunchTitle path). ReXGlue runs
   only the recompiled default.xex, so the relaunch ends the process: that's the "close". Fix: hook sub_821BCD08 and
   return before it shuts anything down (the menu should stay as it is; check it doesn't sit in a loading state), or
   hide the menu entry. Playing MP would need default_mp.xex as its own recompilation project (parked).
   **Done (24 Nov 19:50), not built/tested:** sub_821BCD08 is the console command "startMultiplayer" (Cmd_AddCommand
   sub_82299178 at 0x821BE8D4, name 0x8201D714). `src/no_multiplayer.cpp` hooks it and returns before the shutdown;
   log "multiplayer: startMultiplayer ignored"; `--allow_multiplayer=true` calls the original. Check: MULTIPLAYER on
   the main menu does nothing and the menu still works (no stuck fade/loading).
   **Test 1 (19:47):** stuck on LOADING...: the MULTIPLAYER item (CmMainMenu.gfx, game/scaleform) opens screen
   "splaunchmp", a loading screen that runs exec "startMultiplayer". Now the hook queues `--multiplayer_fallback`
   (default "disconnect", the pause menu's quit command) with Cbuf_AddText sub_82298750(0, text) to leave it. Not
   built. If disconnect does nothing on the front end, other ideas: hide the item (its visibleWhen dvar test) or patch
   the SWF's "splaunchmp" target when the movie loads.
   **Test 2 (19:51, qos_155):** hook ran, "disconnect" did nothing (still LOADING...). **Now (not built):** the item is
   greyed out instead: the menu movies (game/scaleform/*.gfx, CFX = zlib SWF; CmMainMenu, CmFrontEnd, SPMainMenu,
   Sp_ig_PmMain share the menu definitions) build it as `menus.splaunchmp = new frontend.datatypes.LoadingScreen(
   "@UI_MULTIPLAYER", r1.NORMAL, 'exec "startMultiplayer";')`; no_multiplayer.cpp hooks the two zlib inflate copies
   (sub_8230BA80 Scaleform's, sub_82408B78) and in their output changes that push's constant 20 "NORMAL" to 23
   "FLAG_INACTIVE" (pattern 96 0a 00 09 n 01 09 n+1 01 04 01 08 14 4e 96 0a 00 09 n+2 01 07 03 00 00 00, n 0x35/0x36/
   0x39). Log "multiplayer: menu item greyed out ...". `--multiplayer_menu_inactive=false` off; multiplayer_fallback
   now empty by default. Tools: cloud /home/claude/tools2/swfas.py (AS1 action/constant-pool reader).
   **Test 3 (19:55, qos_156):** patch applied (5 movies) but FLAG_INACTIVE is a *screen* flag (credits, popups use
   it), not "item disabled": MULTIPLAYER still opened splaunchmp, now black. multiplayer_menu_inactive now defaults
   off. **User wants MULTIPLAYER visible but Accept doing nothing (19:57).** Findings so far: LoadingScreen
   (DoInitAction tag 0xf828 in CmMainMenu) = MenuItem subclass, ctor (title, flags, command) adds LOADING_SCREEN to
   _screenFlags, movie "cmloading"; its onEnterScreen calls as.frontend.<root>.shutdown() and then
   getURL("FSCommand:run_game_script", command), so the whole front end is gone before the game sees the command:
   the "does nothing" has to happen in the menu's ActionScript (stop the click on that item / never enter the screen).
   Main menu array: menus.cmmainmenu built with [menus.spmainmenu, menus.spmainmenu_savenotreadable,
   menus.splaunchmp] (bytes at CmMainMenu 0xd996). Game side: sub_823D2098 picks the start screen (cmmainmenu /
   cmpressstart ...) when the front end starts (called from sub_823D2740); "as.frontend.GlobalFunctions.JumpToScreen"
   is invoked by the game at 0x823D2490. Key input reaches AS as Key codes (KeyHandler class, tag 0x11f07; list
   controllers handle 38/40/37/39/8; Enter 13 in other classes). Disassembly dumps: cloud /tmp/all.txt (not kept).
   Next: find which controller handles Enter on the main menu list and how it opens the item's screen; then patch that
   item (e.g. make its click a no-op).
   **Parked (user, 20:01: "move on").** **Reverted (user, 20:22):** src/no_multiplayer.cpp removed, so MULTIPLAYER
   closes the game again, as before (code in git history, last at commit c0b0a76).

**Launcher: input device (24 Nov 20:25, not tested):** Controls tab "Input device" dropdown: Auto, Keyboard and mouse,
Xbox controller, PlayStation controller (user). Auto = controllers only (prompts follow the connected pad; keyboard
and mouse off, user 20:26); Keyboard and mouse = --pad_prompts=keyboard, mnk on;
Xbox / PlayStation = --pad_prompts=xbox|playstation and --mnk_mode=false --mnk_mouse=false. Controller settings (dead
zone, vibration) shown for Auto/Xbox/PlayStation, keyboard settings (binds note, sensitivity, invert) only for Keyboard
and mouse (two frames, grid_remove). Replaces "Button prompts" and the "Keyboard and mouse" checkbox; old settings'
pad_prompts migrate. New strings translated in launcher_text.py.
**Works (user, 20:42)** after a reinstall: the first launcher test ran the old 0.1.1 install (built 23 Nov 23:12,
no keyboard binds yet), and the reinstall first failed because build_installer.bat didn't copy thirdparty\ (miniz):
fixed (d12282d; miniz licence in licenses\). The launcher only offers "Reinstall now" when GAME_VERSION changes
(still 0.1.1): use Game files -> Reinstall to test new builds, or raise the version for a release.
**Control maps (21:20, user):** Controls shows a "Controller map" (PAD_MAP: buttons_default.cfg layout, Xbox names,
PlayStation names when PlayStation controller is picked) under the controller settings and a "Keyboard and mouse map"
(KBM_MAP: kbm_binds.cpp) under the keyboard settings, each two columns of control / action; the mouse sensitivity
slider (10-300 %) is in the keyboard section. The keyboard map reads "W A S D: Move / Takedowns / Lockpicking" (user,
21:24) and "A / D: Balancing" (21:17). Display only, no remapping. Strings translated in launcher_text.py.

**Parked: multiplayer (user, 24 Nov 06:57), after single player is done.**
1. Read Skullburglar's SDK patch `0018-netplay-system-link` (patches/rexglue-sdk in the Skullburglar repo, base
   67aacb28): what it implements (XNet addressing, System Link broadcast between PCs, XSession) and how complete it is.
2. Check 007's System Link needs against it (QoS 360 MP: up to 12 players, online or System Link; no split-screen or
   bots as far as known). Reference: Xenia Canary Netplay (AdrianCassar), Xenia-WebServices.
3. If it fits: port `game/default_mp.xex` as a second recompilation project (same engine: reuse the codegen setup,
   jump-table/setjmp fixes, renderer, input, frame-rate hooks), make the two executables switch (SP's
   sub_821BCD08 -> launch MP; MP's way back), then test LAN / VPN (e.g. Tailscale) play between two PCs.
- **What default_mp.xex holds (24 Nov, decrypted in the cloud with xexdec.py, strings only):** CoD4's MP stack.
  Listen server (one player hosts; "Listen server cannot sound restart"), plus a `dedicated` dvar ("True if this is a
  dedicated server", probably unused on 360). sv_* (maxclients, fps, maxRate, maxPing, mapRotation, hostname,
  privateClients), ~40 party_* lobby dvars (host, min/max players, gametype, map, timers, team balance, map veto), host
  migration (PartyMigrate_*, XSessionMigrateHost). Modes: systemlink, onlinegame, xblive_privatematch,
  xblive_rankedmatch. Uses XNetStartup, XNetXnAddrToInAddr, XNetServerToInAddr, XSession*, XOnlineGetServiceInfo.
  Test bots: `addtestclient`, sv_botsPressAttackBtn (a way to test a match on one PC). **No split-screen**: the MP
  menus (scaleform MpMainMenu: Xbox Live and System Link; MpSys* System Link create/join/map/mode/options; MpXb*
  Live lobbies, private match, playlists) have none, and menus run `nosplitscreen`; the split-screen code is CoD4
  leftover. **Target: System Link** (no servers; LAN or a VPN); Live would need a matchmaking stand-in.
10. **Gameplay dips in easy areas** (user, 23:45): in qos_142 the renderer was mostly idle during them (22:38:08-18:
    5 ms in draws, CP idle 11.5 ms, 79 textures streamed in, a takedown), so the game thread was late; vsync on turned
    each ~18 ms frame into 33 ms. Capture a dip with Tracy (built in: TRACY_ON_DEMAND, connect the Tracy app) to see
    the game thread's work (streaming, sound, AI, scripts); if it's decompression it shares item 3's native zlib.
    Launcher V-sync default now off (user, 24 Nov 21:27).
8. **Shared prompt pictures** (keyboard prompts, open question above): LS picture (S vs Shift), B picture (BACK / Tab
   / Shift); options: one key, a two-key picture, or pick per hint by hooking the tutorial hint code.

## Planned: keyboard and mouse (user's binds, 21 Nov 09:30; not started)

Wanted later, from the PC version's layout. Takedowns to work like the Bourne port's (its keyboard takedown/QTE
handling: see the Bourne project's handoff before starting).

- Movement & cover: move/strafe `WASD`; jump/mantle `Space`; take cover / dash to cover `E`.
- Weapons & combat: aim/look mouse; fire `Mouse 1`; reload `R`; throw grenade `G` (hold to cook); change grenade
  type `3`; toggle silencer / fire mode `4` / `X`; take down (melee) `Q` near an enemy, then the prompt's keys.
- Menus & extras: phone / objectives `Tab`.
- **Key pictures made (21 Nov, 09:45), not wired up:** `tools/make_kbm_keys.py` (own art, not Bourne's) ->
  `prompts/kbm/` (54 PNGs): `k_*` HUD-font style (light grey cap, edge 150, label 131,129,131 like the LB glyph),
  `kt_*` tutorial/takedown style (dark cap 88, black edge, light label, shadow like t_l1), `km_enter`/`km_esc` menu
  keys in light grey with a shadow (user didn't want green/maroon, 09:44; dark ones are kt_enter/kt_esc). Keys: W A S D E R G Q X F C V 1-4, WASD cluster, Space, Tab, Enter, Shift, Esc;
  mouse left/right/middle/move. Wide keys are wider PNGs ("fit" keeps the shape). Previews sent in chat (09:45).
  **Isometric alternative (09:50):** `*_iso_*` (k_iso_, kt_iso_, km_iso_; 52 more PNGs, same sizes): top face
  sheared and squashed (SHEAR 0.32, SQUASH 0.78) with the label on it, sides extruded down-right (DEPTH 7). User
  liked the grey menu keys; flat vs isometric still to choose.
  **Tilted-back version (09:55, user: "take the top view and tilt back"):** `*_tilt_*` (k_tilt_, kt_tilt_,
  km_tilt_; 52 PNGs): the flat face in perspective, narrower at the top (TILT_TOP 0.84, TILT_SQUASH 0.80), front edge
  below (TILT_DEPTH 6), labels upright. Previews preview_tilt.png in chat. The `_iso_` set can be deleted if unused.
  **Decision (09:53): flat keys** (`k_*`, `kt_*`, `km_*`): the game's own prompts are all flat, so the tilted and
  isometric sets don't fit. Their PNGs (`*_iso_*`, `*_tilt_*`) can be deleted; the tool still has both functions.
  **10:01:** user would like 3D keys for the takedown diamond (Bourne's): keep the
  `_iso_`/`_tilt_` sets. Diamond only is 3D (10:03); the game animates it, so pressed frames were added:
  `k_tilt_<key>_pressed` / `kt_tilt_<key>_pressed` for every single-character key (32 PNGs): face dropped by 4.5 of
  the 6-texel front edge, 14% darker, tighter shadow. Assumed the tilted set (user's last 3D pick); iso pressed not made.
  **Correction (10:05): the 3D diamond keys are for Bourne's takedown diamond, not 007's.** 007 stays all flat (its
  diamond scales up and fades one picture, user). The `_tilt_` up/pressed PNGs here are a starting point for the
  Bourne project: redo them there in Bourne's prompt colours, and check how its diamond animates (frame swap or not).
  **Bourne WASD diamond made (21 Nov, 10:10):** Bourne's originals are in `tbc-test/assets/` (ButtonPresses*.dds,
  128x512 DXT5, rows A B X Y; the diamond already drawn tilted back as ellipses). New `tbc-test/assets/kbm-test/`:
  make_kbm_diamond.py + the three .dds (same layout, positions measured from the originals): Y top -> W, X left -> A,
  A bottom -> S, B right -> D as tilted-back key caps; lit key in the original button colour with the black ring,
  unlit keys dark grey with a light rim and faint letters. Comparison: kbm_diamond_compare.png. Not wired up in
  Bourne (its ps-test set shows how replacements are loaded).
  Light grey version (10:12): `kbm-test/grey/` (make_kbm_diamond.py --grey): lit key light grey (216,218,216) with a
  dark grey letter, same ring and unlit keys. **Decision (10:14): QTE diamond in colour; every other key glyph flat
  light grey.** Bourne's `tbc-test/assets/keys/*.png` (read by its src/key_glyphs.cpp: scaled into the button font's
  40 px cells, 80 px when wide) replaced (10:16) by own flat light grey caps (make_key_glyphs.py in kbm-test; 128x128,
  wide keys 256x128): a c d e f g q r s v w x 1-4, space shift enter ctrl tab alt escape backspace_icon, mouse
  left/right/scroll. The old Kenney-style ones are in tbc-test's git history. Not test-run in Bourne yet.
  **3D diamond wired into Bourne (10:22), not built:** tbc-test `src/key_glyphs.cpp` (HudTexture.whole): the three QTE
  textures get `keys/qte/<texture>.png` (assets/keys/qte, colour version; grey PNGs in kbm-test/grey) drawn over the
  whole texture while their binds are the default W A S D (--qte_wasd, on by default); otherwise the old per-badge
  drawing. Log "key_glyphs: ... replaced by its 3D picture" / "QTE picture <name>: 128x512". Needs Bourne's own
  build (its build_native first: the shared SDK folder was last built by 007).
  To use them later: a second prompt list (e.g. prompts/keyboard.txt) chosen when keyboard/mouse is the last device.
- Notes for then: the SDK already has mouse-to-stick and keyboard binds (SDK patches 0004, 0008, 0009, used by Bourne
  and Eat Lead); keyboard prompts would need glyph swaps like the PlayStation ones (prompts/, native 0021/0022).

## Next

1. Rebuild (codegen reruns for the toml change); test leaving a level for the main menu, and B on Press Start
   (hint shows after 0.4 s; B quits; B on the main menu still goes back; idle 90 s for the demo: B ends it, no quit).
2. Play further on native; compare with Xenos.
3. Then: frame rate above 30 (see the Xenia patch note), launcher (from Eat Lead's), leak-scan git hooks.

**Launcher Screen option (13 Dec, user, from WWOF; not committed):** Display > Window "Screen" (SDK monitor: "0"
main, "2", "3"... as text; shown with 2+ screens, GetSystemMetrics(SM_CMONITORS), or a saved second screen); written
into both tomls. WWOF's translations.

**Gyro aiming (13 Dec, user): works (user 21:01: Always and While aiming, PlayStation pad, dev build):** SDK patch 0048-pad-gyro (own48, bundle qos27): --pad_gyro turns
on SDL3's gyro sensor on controllers that have one; SDL_EVENT_GAMEPAD_SENSOR_UPDATE is integrated in the event watch
(not queued; per-pad sensor_timestamp, gaps over 50 ms dropped) into degrees; rex::input::ConsumeGyroDelta /
GyroAvailable / GyroLeftTrigger (pad_style.h, input_system.cpp). src/gyro_aim.cpp (both programs): --gyro_aim 0 off /
1 always / 2 while aiming (left trigger >= 0.3), --gyro_sensitivity (1 = the view turns as far as the pad: counts =
degrees / 0.11, the game's sensitivity 5 x m_yaw 0.022), --gyro_invert; mouse_look.cpp (SP sub_821B8908, MP
sub_821BF478) adds the counts to cl.mouseDx/Dy before CL_MouseMove, so aiming's zoom slows it like a mouse. No new
game addresses (editions unaffected). Launcher Controls > controller > its own block (user 21:08): "Gyro aiming"
(gyro_enabled -> --gyro_aim 1), "Only while aiming down sights" (gyro_ads, L2 -> --gyro_aim 2), "Gyro sensitivity
(%)" 50-300, "Invert gyro up/down"; pad_gyro on with it. Hidden (and off) for Xbox controller, heading "Gyro aiming
(PS only)" under Auto; the brief Off/Always/While aiming choice migrates. The other three show only while Gyro aiming is on.
Test: build_native (own48), game build, PlayStation pad: log "SDL Controller: has a gyro (on...)", "gyro aim: turned
N degrees...", both modes, SP and MP; Steam Input may take the gyro.

**Launcher mockup (13 Dec, user liked VODKA's launcher):** design canvas "QoS launcher: settings in rows"
(https://claude.ai/artifact/FxXw4wCh6JstQF71uWRgso): sidebar (Play, Settings, Saves, Achievements, Multiplayer,
Credits, version + Check for updates), Settings with underlined sub-tabs, search, "Saved" + Reset tab, one column of
rows with the description always shown, footer status + Play MP / Play SP. Dark frame with VODKA's controls
(segmented, drop-downs, switches), light frame with our arrow selectors. Not decided / not built.

**Discord Rich Presence (13 Dec, user: on by default, mission + difficulty; written, not built):** SDK patch
0049-presence-contexts (own49, bundle qos28): xgi_app.h presence::Contexts() = the XUserSetContext values (XGI
0xB0006; X_CONTEXT_PRESENCE 0x8001 the mode). The title's XLAST (XDBF block XSRC, gzip'd UTF-16 XML) has the presence
modes (0 main menu, 1 playing_mp "Playing {c7} in {c0}", 2 playing_sp "{c2}", 3 lobby, 4 party, 5 watching) and the
context values: 0 mp map, 2 sp mission, 7 base game type, 6 playlists, 0x800A ranked/standard. tools/make_discord_strings.py
(decrypted default.img) writes src/discord_strings.h (those texts in en/de/fr/es/it). src/discord_presence.cpp (both
programs): Discord IPC (named pipe \\.\pipe\discord-ipc-N / Unix socket), handshake + SET_ACTIVITY (details, state,
start time, large_image "logo"), resent on change or every 60 s, reconnect every 15 s; started from Com_Frame
(qos::discord::Frame: SP fps_unlock.cpp reads g_gameskill, dvar pointer 0x83724478 (it: 83724578, edition_map rerun),
MP frame_rate_fov.cpp passes -1). Cvars --discord_presence (on), --discord_app_id (empty = off: the user's Discord
application, its ID to fill in as the default). Launcher Game Setup "Discord activity" (on). Needs: the Discord app
(name "007: Quantum of Solace", art asset "logo"), then a test with Discord running.

**Launcher redesign built (13 Dec, user picked: build now, VODKA controls, dark):** installer/qos_launcher.py's
SettingsView rewritten after the mockup: sidebar (title, PC PORT, Play / Settings / Saves / Achievements / Multiplayer /
Credits, version box with Check for updates or the update notice), the page on a card, footer (status dot + message,
last save, Play MP outline, Play SP copper). Settings: sub-tabs (SubTab, underline), search (_filter: every tab, counts
in the tab names, skips to a tab with matches), Saved mark, Reset tab (asks). Rows (_row): name + description always
shown, control on the right: Segmented (<= 4 short choices), Dropdown, Switch, slider, PillButton; Group blocks for the
controller / keyboard / gyro settings. Saved half a second after each change (_autosave; no Save settings / Quit /
Defaults buttons; closing saves a pending change). Theme: dark by default, migrated once (settings "layout": 2),
Light on Game Setup > Launcher theme. Close launcher when the game starts moved to Game Setup > Launcher. Play page:
the poster header, last save card, update card, shortcuts. Window 1000x780. Tested only against a stand-in Tk (no Tk
in the cloud): every page, search, update, device switch built in en/de/fr, dark and light; not yet seen on screen.
Later on 13 Dec (user): Play page without the poster: last save, then Quick settings (display mode, output and render
resolution, SP frame rate, input device; the same variables as the Settings rows: _choice/_toggle/_slider reuse an
existing var) and a line about the PC (game_gpu(): the card the game uses and its VRAM from Vulkan, the game folder,
the build). Display: Single player and Multiplayer headings, each with Frame rate and Field of view (MP's moved from
the Multiplayer page). Control maps: a Settings tab of its own, the controller map with Xbox and PlayStation names side
by side, then the keyboard's. Two hangs fixed on real Tk: descriptions now wrap at a fixed width (wrapping(), ROW_WIDTH)
and scroll bars keep their room (a <Configure> rewrap loop stopped the window from ever drawing).
Discord application created (user, 14 Dec): Application ID 1581912794272497756 is now --discord_app_id's default (art
asset "logo" = the launcher icon at 1024 px). Footer status (14 Dec): "Reinstall needed" (red, Reinstall now link) when
the game is older than the launcher or the wrong qos.exe, an available update otherwise, else "Ready to play".

**Release 0.4.1 prepared (14 Dec, user: "release as 0.4.1")**: QOS_RELEASE, launcher VERSION and GAME_VERSION 0.4.1
(installs rebuild: gyro, Discord, SDK own49), SDK bundle qos28 (own49: 0048 pad gyro, 0049 presence contexts), notes
docs/releases/0.4.1.md. qos28 must be uploaded to the "sdk" release before the tag (gh release upload sdk
payload\sdk\rexglue-sdk-0.10.1-qos28-win-amd64.zip, after build_installer.bat). Then tag v0.4.1, wait for
launcher.yml and linux.yml, check the draft, publish.

**Title screen prompts during the first start's setup (user, 15 Dec, Steam Deck):** "A SELECT / B QUIT (HOLD)" showed
on the brightness setup and the other first-start screens after Press Start, which keep ui_reachedIIS at 2 (and holding
B there would have quit). First try (A or Start on the title screen marks it left) didn't help: logs qos_308/309
(fresh --user_data_root, 16 Dec) show the brightness setup comes up straight after the intro with ui_reachedIIS **1**
and background bink_bkg_loop_0, while the Press Start screen is ui_reachedIIS **2** with bink_bkg_loop_1 (qos_306).
src/menu_quit.cpp now counts only 2 as the title screen. (UiContext's menu stack, 0x83725CD0 +0x134/+0x174, read
nothing here: the front end isn't CoD menus on that stack.) Not enough (user, 16 Dec, fresh --user_data_root on the PC: ENTER SELECT /
ESC QUIT (HOLD) over the brightness screen, which comes up with ui_reachedIIS 2, no press before it). Now also the UI's
top menu (UiContext 0x83725CD0, it 0x83725DD8: menuStack +0x134, openMenuCount +0x174, from UI_SetActiveMenu
sub_822CF7C0 -> Menus_OpenByName sub_822D69F8 -> sub_822D6850; menuDef_t's first word is its name): no hint on a menu
with "bright" in its name. Log "menu_b_quit: top menu <name>" (first 40 changes) shows the names: if the brightness
menu isn't named so, or is a Scaleform movie inside the same menu, it shows there.

**Parked (user, 15 Dec):** written 14-15 Dec, not built or committed, kept out of main for now: Steam Deck / read-only Linux build container (qos_installer setup_box / relaunch_in_box,
docs/linux.md section); SDK 0050-renderdoc-noload (own50: RenderDoc's overlay and cost on the Deck when merely
installed); render resolutions 854x480 / 960x540. On the PC: git stash "parked 15 Dec ..." (git stash list).
Findings kept: the Deck is CPU-bound (YouTube Siena: GPU 12 of 29 ms); Deck controls need starting through Steam
(Steam Input); a minimal Arch container needs fontconfig + fonts for the launcher.

**Auto with keyboard and mouse, unparked (user, 16 Dec; not built yet):** Auto passes mnk_mode / mnk_mouse with
input_backend sdl (controllers and keyboard both work, the prompts follow the last used); the Controls tab shows the
controller's and the keyboard's settings under Auto; src/aim_assist.cpp holds keyboard aim assist (Follow/Stick off,
--aim_kbm_target_snap) only while KeyboardMouseActive(). Tutorial hints: src/tutorial_keys.cpp gives +dash, +stance and
+cover their spare library pictures (btn_left, btn_right, btn_navigate_h; btn_navigate_all for the keyboard's sprint
rewording) in every mode, and each prompt list shows them as its device's button: keyboard.txt keys, playstation.txt
t_l3 / ps_circle / ps_cross / t_l, new prompts/xbox.txt x_ls / x_b / x_a / x_ls (art: tools/make_ps_buttons.py). Mode 0
had no list: native 0124-xbox-prompt-list reads xbox.txt for it (the "any list" query is kAnyPromptMode -1). Bundle
qos29 (native changed; SDK own49 as released). The rewording itself (sprint, weapons, fire mode, silencer, the long
boxes' text) is still chosen when a hint is shown. Test: build_native, game; Auto: Xbox pad cover/stance/sprint hints
A/B/LS; a hint up, press a key: E/C/Ctrl, touch the pad: back; DualSense cross/circle/L3; log "...xbox.txt: 0
textures, 0 images, 4 replaced textures".
Fire mode and silencer hints on the pad (user, 16 Dec, from footage of the hint with a D-pad picture): the reworded
"Press [[{nextfiretype}]] to change the fire mode" and "Press [[{togglesilencer}]] to attach/remove" are now used with
every device (kRewords every_device; the cache is keyed per keyboard / pad), so the pad shows the game's own
btn_nav_up / btn_nav_down D-pad pictures (no pad list replaces them) instead of "up/Down on the D-Pad" in words, and
the keyboard the X / 4 keys. Sprint and weapons rewording stays keyboard-only.
PlayStation D-pad for those two hints (user, 16 Dec: the fire mode hint kept the game's Xbox-style D-pad with the
DualSense): playstation.txt replaces btn_nav_up / btn_nav_down with t_dpad_up / t_dpad_down (tools/make_ps_buttons.py
dpad(): four PS arrow keys, the pressed one lit).
Xbox D-pad for those hints (user, 16 Dec: blank with the Xbox pad, so the library's btn_nav_up / btn_nav_down have no
art of their own): xbox.txt replaces them with x_dpad_up / x_dpad_down (make_ps_buttons.py xdpad(): a plus-shaped pad,
the pressed arm and arrow lit).
Xbox keeps the game's own pictures for sprint, stance and cover (user, 16 Dec: our LS block instead of the game's LS
in the sprint hint): src/tutorial_keys.cpp swaps them only with PlayStation or keyboard prompts (Swap::xbox false);
the D-pad ones (nextfiretype, togglesilencer) swap with Xbox too. Trade-off: a hint shown with the Xbox pad and then
switched to the keyboard shows the game's picture's keyboard key (tutorial_ls -> S, not Ctrl) until the next hint.
xbox.txt's x_ls / x_b / x_a stay for the other way round (shown on keyboard or PS, then switched to Xbox).
Sprint rewording (user, 16 Dec: shown on the keyboard, switched to the Xbox pad, it read "Holding LS while pressing
LS"): now "Holding [[{+dash}]] while moving forward to sprint" (no kbm_w picture), which reads right on either device.
The weapons rewording "Press [[{weapnext}]] / [[{kbm_2}]]" still has a keyboard-only second picture.
Then (user, 16 Dec): sprint and weapons hints not reworded at all any more, the game's own words with every device
("Click [[{+dash}]] while pushing forward to sprint", "Press [[{weapnext}]] to switch weapons"), one picture each as
on the consoles. Only fire mode and silencer are reworded (words -> D-pad picture), for every device. kbm_w / kbm_2
and their pictures are now unused.
Slot B for Xbox too (user, 16 Dec, after the sprint hint showed S on the keyboard when it had come up on the Xbox pad
with the game's shared tutorial_ls): native patch 0125-prompt-copy-texture: "replace ... from=<hash>" shows another
of the game's own textures in a texture's place (same size and format; NoteTexture remembers where each from-texture
was loaded, CopySource gives it when the bytes and format match and the memory still hashes to it; LoadTexture then
decodes from there, base_page swapped; single-level only). xbox.txt: btn_left from tutorial_ls, btn_right from
btn_back, btn_navigate_h from btn_accept (fallback x_ls / x_b / x_a until the game has loaded them).
src/tutorial_keys.cpp swaps sprint / stance / cover with Xbox prompts again (Swap::xbox true). Log "pad prompts:
btn_left shows the game's 748B7606A1F93C3C (xbox.txt)". With a loaded save the game hadn't drawn tutorial_ls yet, so
the sprint hint fell back to x_ls; 0125 now also looks for an unseen source in guest memory within 4 MiB of the slot
(readable pages only, QueryProtect; once per slot address; log "the game's ... found at ... near ..."). Tested on the
PC 16 Dec: the Xbox sprint hint shows the game's left stick, switching to the keyboard shows Shift.

## Player report: first-person gun flickering in the Mitchell chase (16 Dec, open)
A player reports the gun appearing and disappearing rapidly at certain points of the Siena rooftops chase (renders at
4K; their screenshot, SAF with ARO scope, looks like the default FOV 65). siena_rooftops.gsc only hides the view model
during two camera moves (event_5_to_6_camera, hideviewmodel / showviewmodel), nothing repeated; src/lod.cpp's FOV
correction only matters above 65. Not reproduced on the PC (16 Dec, the user's own save copied to a test root, render
scale 1 and 3). Waiting on the player's version, GPU and driver, settings, OS, a video and a log.

**Release 0.4.2 prepared (16 Dec, user: "release as 0.4.2 for both windows and linux")**: QOS_RELEASE, launcher
VERSION and GAME_VERSION 0.4.2 (installs rebuild: KBM in Auto, hint pictures, native 0124-0125), SDK bundle qos29,
notes docs/releases/0.4.2.md. qos29 must be uploaded to the "sdk" release before the tag (gh release upload sdk
payload\sdk\rexglue-sdk-0.10.1-qos29-win-amd64.zip, after build_installer.bat; Linux builds its own in linux.yml).
Then tag v0.4.2, wait for launcher.yml and linux.yml, check the draft, publish.

**Discord stuck on "Watching their buddy play Quantum of Solace" (17 Dec, player report, open since 0.4.1):** the game
sets every controller's presence (sub_82308728: the active one its real mode and mission, then mode 5 "watching" for
the other three user indices), and SDK patch 0049 kept one map for all users, so the last (user 3, mode 5) always won.
0049 now also keeps the contexts per user index (presence::Contexts(user_index)); src/discord_presence.cpp shows the
first user whose mode isn't 5. build_sdk tag own49b (the edited 0049), SDK bundle qos30.

Player report on the flickering gun (17 Dec): their session (0.4.1, RTX 5080) had Detail distance Max (lod_scale 0),
Sun shadow range 4x, 60 FPS and render scale 3. Not reproduced at lod_scale 0 alone (skeleton memory peaked at 66 KB of
the game's 512 KB, so CL_SKEL_MEMORY_SIZE isn't it; that test hook was removed). Next: their full set
(--lod_scale=0 --sun_shadow_range=4 --frame_rate=60, BOTS_GFX_RENDER_SCALE=3), then without the shadow range.

**First-person gun flickering, fixed (17 Dec):** reproduced with the player's set (Detail distance Max + Sun shadow
range 4x, 60 FPS, render scale 3; either setting alone is fine). The skinned vertex cache (two 0x4B0000 = 4.7 MB
buffers made by sub_8257BE88 at 0x843DE890; sub_82593B38 skips a model when the frame's use passes the limit, lis
r11,0x4B / cmplw r3,r11 at 0x82593F04) overflowed: the Siena stairwell needed 5.5 MB. src/skin_cache.cpp replaces
sub_8257BE88 with 4x buffers (falls back to 2x, then 1x) and a mid-asm hook (default_functions.toml [[midasm_hook]]
qos_skin_cache_limit, the project's first) sets r11 to the real size; logs "skinned vertex cache: ..." peaks. Codegen
must rerun (installs rebuild). it/sp.map: the new addresses (hook 0x82593FC4 there). Multiplayer not done (its own
cache; fewer characters).

**Release 0.4.3 prepared (17 Dec, user: "release as 0.4.3")**: QOS_RELEASE, launcher VERSION and GAME_VERSION 0.4.3
(installs rebuild: Discord per-user presence in SDK 0049 / own49b, the skinned vertex cache and its mid-asm hook),
SDK bundle qos30, notes docs/releases/0.4.3.md. Before the tag: build_sdk (own49b) / build_native, build_installer.bat,
gh release upload sdk payload\sdk\rexglue-sdk-0.10.1-qos30-win-amd64.zip (Linux builds its own in linux.yml). Then tag
v0.4.3 on the release commit (git fetch first: tag the commit by its ID), wait for launcher.yml and linux.yml, check
the draft, publish.

**0.4.3's skinned vertex cache ran the Casino out of memory (17 Dec, fixed):** loading the Casino hung after its
video: the game's Sys_Error (sub_82307258: message in the launch data at 0x838B0030 +4, then a title launch of
default.xex, which ReXGlue can't do) said "Out of memory". 4x buffers (+28 MB of the game's memory) were too much;
2x (+9.4 MB) loads. src/skin_cache.cpp: --skin_cache_scale (0 = 2x only with lod_scale < 1 and sun_shadow_range > 1,
else the game's size; 1-4 by hand). src/multiplayer_launch.cpp logs "game error (Sys_Error): <message>" on that
relaunch. it/sp.map: 838B0030 -> 838B0130.

**Smooth ledges and mantles (17 Dec, tested):** --traversal_fix's 33 ms steps made the third-person ledge and mantle
animations step at 30 Hz (smooth with the fix off, Casino Royale ledges). sub_8218C178 is the client's prediction of
the player's move (calls Pmove); sub_82227BE0 the server's (from sub_822282E8 / sub_822C1D18). traversal_fix.cpp hooks
sub_8218C178 (thread_local flag) and doesn't hold prediction's moves back (--traversal_smooth, on): smooth, and the
mission 10 train gaps still work at 60 FPS (user). it/sp.map: 8218C178 -> 8218C2B8.

**Release 0.4.4 prepared (17 Dec, user: "release as 0.4.4")**: QOS_RELEASE, launcher VERSION and GAME_VERSION 0.4.4
(installs rebuild: the Casino memory fix, smooth traversals), SDK bundle qos30 unchanged (already uploaded for
0.4.3), notes docs/releases/0.4.4.md. Then build_installer.bat, tag v0.4.4 on the release commit by its ID, wait for
launcher.yml and linux.yml, check the draft, publish.

**Crash on exit when the game ends itself (17 Dec, player report on 0.4.3, for 0.4.5):** crash-1884: access violation
in Window::RemoveInputListener from MnkInputDriver::DetachFromWindow in InputSystem::Shutdown (Runtime::~Runtime in
ReXApp::OnDestroy). OnDestroy reset window_ before runtime_; destroying an open window (EnterDestructor) sends no
OnClosing, so after a title launch (SP -> MP switch, Sys_Error) the mnk driver was still attached to the freed window.
SDK patch 0050-shutdown-order resets the runtime first. build_sdk tag own50, bundle qos31. Test: MULTIPLAYER from the
main menu, single player closes without a crash report. (The parked RenderDoc patch, also 0050, becomes 0051.)

**PlayStation touchpad (19 Dec, user, tested: lockpick swipes, map pan, two-finger zoom):** SDK patch 0051-pad-touchpad
(own51e; bundle qos31 with 0050): --pad_touchpad_back (on) maps SDL_GAMEPAD_BUTTON_TOUCHPAD to BACK (was GUIDE, unused;
our PS prompts draw the touchpad for BACK); rex::input::SetTouchSwipes (a swipe = that direction on the left stick and
D-pad for 120 ms, one per touch, 0.12 of the width) and SetTouchRightStick (finger 0's offset from where it touched =
the right stick, full at 0.25 width; a second finger down, finger 1 on a DualSense, = R3 for 120 ms), applied to the
state and keystrokes. src/touchpad.cpp hooks sub_822D0868 (open an in-game menu, r4 its name; IT 822D0AC8): the last
menu "sp_ig_lockpick" turns swipes on (--lockpick_touch), "sp_ig_obmap" (the phone's map, opened with
sp_ig_obcamera / sp_ig_obdata by sub_82260548) the right stick (--map_touch), while the in-game UI state at 0x8372F054
(IT 8372F15C) isn't 0 (the lockpick has 10; hud_phoneMap never changes). Updated before pad 0's XInputGetState
(menu_quit.cpp). Mechanical lock: level 1 at the start. Balancing stays on the stick (user agreed: gyro tilt would be
the PS option if ever).

**Italian / Spanish installs failed to link since 0.4.3 (19 Dec, player's install.log):** skin_cache.cpp's copy of
sub_8257BE88 called sub_8254B4E8, an empty function (blr) that the Italian build doesn't register:
"undefined symbol: sub_8254B6B0". The call is left out (it/sp.map line removed). All other new Italian addresses
(8257C098, 822E9DF8, 8229A818, 82415B30, 82416010, 8218C2B8, 822D0AC8) checked as function starts (mfspr r12).

**Release 0.4.5 prepared (19 Dec, user: "release as 0.4.5")**: QOS_RELEASE, launcher VERSION and GAME_VERSION 0.4.5
(installs rebuild: exit-crash fix SDK 0050, the touchpad SDK 0051 + touchpad.cpp, the Italian link fix), SDK bundle
qos31 (own51e), notes docs/releases/0.4.5.md. Before the tag: build_native (own51e), build_installer.bat, gh release
upload sdk payload\sdk\rexglue-sdk-0.10.1-qos31-win-amd64.zip (Linux builds its own in linux.yml). Then tag v0.4.5 on
the release commit by its ID, wait for launcher.yml and linux.yml, check the draft, publish.

**PS3 save import (20 Dec, player request):** installer/ps3_save.py decrypts a PS3 save's PARAM.PFD-protected files
(secure file ID D0 x16, same on every region's disc; the PS3 syscon key is supplied by the player, typed or read from
Apollo's source/pfd_util.c, never shipped or stored). GPAD0_SP.PRF / GPAD0_CM.PRF are the 360's 63E83FFE / 63E83FFF
as they are. SAVEGAME.SVG can't come over: G_LoadGame (sub_8224BB28) compares the header's three script values at
0x14 (checksum, program size, buffer size) with the loaded scripts', and the PS3 build's scripts are ~38 KB larger.
mis_difficulty: one digit per chapter in spchapterselect.gfx's order (whites_estate, siena, operahouse, sink_hole,
shantytown, constructionsite, sciencecenter_a/b, airport, montenegrotrain, casino, casino_poison, barge, gettler,
eco_hotel), 0 none, 1-4 = difficulty 0-3; loadMissionDifficultyOffset copies five into ui_level01-05.
Title screen hint: hidden while the popup name at 0x827C9A80 (IT 0x827C9B80; popupopen sub_8218FFD0) isn't empty.

**Release 0.4.6 prepared (20 Dec, user: "release as 0.4.6")**: QOS_RELEASE, launcher VERSION and GAME_VERSION 0.4.6
(installs rebuild: the popup hint fix), SDK bundle qos31 unchanged (already uploaded for 0.4.5), notes
docs/releases/0.4.6.md. Then build_installer.bat, tag v0.4.6 on the release commit by its ID, wait for launcher.yml
and linux.yml, check the draft, publish.

**Ultrawide finished for a first release (23 Dec; picks up the 28 Nov plan, 21:9 only):** tested by the user at
2560x1080 windowed and 3440x1440 full screen (gameplay, hint boxes, pause, phone, cameras, lockpick, computer hacking,
fades, Save and Quit, a takedown). How it works is at the top of src/widescreen.cpp. What was wrong in November:
- the HUD's safe margins came out 0 and unshifted for a box inside the display (sub_821C11E8 measures from the
  display's edges): placements get +52 / +60 / +28 / +36 set after the original;
- "Scaleform HUD" was a wrong lead: ammo, weapon and stance are engine owner-draws through sub_821C1710. They were
  squeezed only while a movie was displayed, whose viewport stayed set (sub_82589B08; the engine sets no viewport for
  the 2D drawing after it): the display's is set again (sub_82597CE8, device at 0x843E0038);
- --gpu_plugin is empty when the native renderer is the default pick.
Black sides: sub_82571E38 queues a movie; 'cm_ig' holds every in-game menu. Full-screen ones are told by
touchpad.cpp's FullScreenMenu (sp_ig_lockpick, sp_ig_ob*, or cl_paused with none opened by name), and wait until the
movie's triangles (sub_823DA7A0) span -1..1.
Launcher: screen_ratio / uw_resolution settings; --screen_ratio and --resolution get the size, video_mode stays
1920x1080 because the presenter would stretch multiplayer's 16:9 frame to a 21:9 mode.
Not checked: every cutscene at 21:9 for actors or sets ending at the old edge; an Italian build; 3840x1600.
**The menus' background videos at 21:9 (24 Dec, user: "try this next"; the videos work in the game):** they aren't drawn inside the Scaleform movies, as noted on 23 Dec: the movies only ask for them
(stream_video) and the engine draws them behind with the cinematic material, sub_82566978 (called by sub_821701B0, the
in-play drawing) for the pause menu and the menu's own page for the title screen and main menu. widescreen.cpp draws them mirrored
at each side, darker outwards (black at 0 to 75% in 8-pixel steps), and widens the movies' fades with them.
Title screen confirmed by the user (08:24). Then the menus' panel, bars, lines and photo strip too (user, 08:27, after a
mock-up; they work in the game): WatchTriangles finds wide rectangles ending at the picture's edge, DrawToEdge
stretches plain ones and mirrors ones with a picture. The log lists the first 40 ("menu shape/picture ... carried to").
The mirrored pictures showed whole at the sides (the 512x512 flames of the orange bar, the main menu's photo; user, 08:32):
a mask clears the stencil only in the movie's viewport; sub_823D8B60 (IT 823D8D80) clears the display's now: the flames are gone in
the pause menu. The pause menu's shapes extend from the moment it opens (they waited for its video, 0.3 s later).
--menu_video_sides=false brings the black back. The log says "menu video ... with its sides" once per video. The phone and
the lockpick keep their handset. Multiplayer has no ultrawide.
Tools: a uv-installed Python 3.12 has tkinter, so the launcher can be run and looked at under Xvfb in the cloud.

**Wide phone at 21:9 (24 Dec, user: "looks good"; tested at 3440x1440 with the phone and the lockpick):** the phone and
lockpick have a 21:9 handset instead of black sides; the pause menu keeps the black. src/phone_sides.cpp makes one wide
picture in memory (35 ms on a thread, when the HUD first shows) from the player's own sp_ig_ob_frame and
hints/phone_sides.png, which is our own drawing after the real C902 (tools/make_phone_sides.py). The pad's missing half
is mirrored from the game's picture at run time, so none of it is in the repository. widescreen.cpp draws the handset
with that texture and the whole display's viewport (sub_823DA7A0). At 16:9 none of it is loaded.
- Tried first: pieces drawn beside the handset with stretch pics. A frame late, a hairline at the join, no fade.
- The fades: the phone's movies (sp_ig_obmap, obcamera, obdata) end under a black 100x100 square scaled over the stage,
  and the lockpick starts from a blue one. Those are drawn wide too, found by the area their triangles fill: their
  colour is in the vertices, see-through at the smoothed edges (fill kind 3, 12 vertices, 10 triangles).
- Movies start at x 163 at 1280x536 while the HUD's placements start at 164: use the movie's own rect.
- Not checked: an Italian build; a ratio wider than 2.4:1 (black past the drawn parts).
