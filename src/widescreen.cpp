// qos - ultrawide (--screen_ratio, native renderer only; first test: 2560x1080).
//
// The game always uses a 1280x720 back buffer. Its renderer asks for the display setup in sub_8256F478 (fills a
// struct: +0 widescreen byte, +8/+12 the 3D scene's size 1024x608 (rendered smaller and stretched, 2x MSAA), +16/+20
// the back buffer 1280x720), and sub_8256F110 copies that into the video config at 0x841ED128 (CoD4's vidConfig:
// +0 scene width, +4 scene height, +8 display width, +12 display height, +32 aspectRatioWindow (16/9 from a constant
// when widescreen, else 4/3), +36 aspectRatioScenePixel = sceneHeight * aspect / sceneWidth, +40
// aspectRatioDisplayPixel = displayHeight * aspect / displayWidth).
//
// With a wider ratio the back buffer keeps its width and gets shorter (2560x1080: 2.37:1 -> 1280x540), the scene
// height shrinks with it (608 -> 456), and aspectRatioWindow becomes width / height, so the camera sees more at the
// sides (Hor+), as Skullburglar's widescreen.cpp does for Bourne. The native renderer presents a frame wider than the
// display's shape at its own shape (native.cpp). --screen_ratio_height overrides the back buffer height (tests: the
// GPU's resolves align to 8 rows, so 544 may be needed).
//
// Full-screen videos (the splash logos, pre-rendered cutscenes) are drawn by sub_82566A48: black bars above and below
// when the window is narrower than 16:9, then the movie as one stretch pic (sub_82570C08: f1-f8 x, y, w, h, s0, t0,
// s1, t1; color pointer at the caller's r1+84, material at r1+92) over the whole display. When wider, the movie is
// drawn 16:9 in the middle and the sides are filled black (the white material with the black color the 4:3 bars use).
//
// The HUD (CoD4's ScreenPlacement): sub_821BCB18 sets up three placements (0x828A1708, 0x828A1758, 0x828A17A8)
// with sub_821C1318 (r3 placement, f1-f4 x, y, w, h = 0, 0, display width, display height). Elements are placed
// from a 640x480 virtual screen by sub_821C1710 (rect: r4-r7 pointers to x, y, w, h; r8 horizontal alignment, r9
// vertical) and sub_821C1570 (x: f1, r5 alignment): 0 the 4:3 area in the middle (+68 its left edge), 1 left of the
// safe area (+52), 2 the middle (+44 the width, halved), 3 right of the safe area (+60), 4 the full width (+8 =
// width / 640, no offset), 5 unscaled, 6 to 640, 7 the middle of the safe area. When wider than 16:9 the placements
// are set up for the 16:9 area in the middle (x = (width - 16:9 width) / 2), then +68 gets that x added, +52 and +60
// the 16:9 area's safe sides and +44 the whole width (the middle stays the middle); full-width elements are moved into
// the 16:9 area too, except the ones that cover the whole virtual width (fades, damage, scope masks), which keep
// stretching to the edges.
//
// Most of the HUD, the hints, menus, the phone and the loading screen are Scaleform movies. Each is drawn by
// sub_82589B08 (r3 the movie's entry, its short name at +0 and the movie at +552; r4-r7 left, top, width, height):
// it sets the movie's viewport (the buffer's size from 0x841ED170 +4/+8) and displays it. The movies are 16:9 and
// shown whole in the middle of a wider viewport, but they place things from the edges of the viewport (the HUD at
// the far left, the loading bar), so a full-width viewport is narrowed to the 16:9 area in the middle. The display's
// own viewport is set again afterwards: the 2D drawing that follows in the frame (ammo, stance, compass, crosshair)
// doesn't set one, so while a hint box showed it was squeezed into the movie's (23 Dec).
//
// sub_82571E38 queues a movie's display (r3 the entry, f1-f4 x, y, w, h). The pause menu, the phone and the lockpick
// ('cm_ig') cover the screen at 16:9, so when wider the sides are filled black with it (user, 23 Dec). Not with the
// other things shown in 'cm_ig' (touchpad.cpp's FullScreenMenu: the ring while hacking), and only once what the movie
// draws covers its picture: a menu opens up to half a second before it's loaded, with nothing in 'cm_ig' (the lockpick)
// or still the ring (the phone's cameras). Scaleform's renderer is watched for that while the movie is displayed:
// sub_823DA7A0 draws triangles (r4 the first vertex, r5 the lowest index, r6 how many vertices) from the vertices at
// +328 in the format at +336 (x and y as 16-bit integers first; 4, 8 or 12 bytes each), placed by the matrix at +252
// and then the one at +228 (each a, b, tx, c, d, ty) into -1..1; sub_823DAAE8 draws bitmaps (text).
// Once on, the sides stay black until the menu closes: "Saving content", after Save and Quit, is the paused menu
// drawing nothing over a black background of the engine's own (widened too, ApplyRect).
// The phone and the lockpick have a handset round them; that one is drawn as wide as the display instead, with a picture
// to match (phone_sides.cpp). It's found among the triangles by the texture they're filled with: +8620 is the fill (+0
// its kind, 2 and 3 with a picture; +44 the picture, its D3D texture at +40), and drawn with the other texture and the
// viewport of the whole display: the shape covers the viewport, so nothing else changes. So are the
// plain rectangles over all of it: the phone fades to black under one when it closes, and the lockpick opens from a blue
// one (a 100x100 square stretched over the stage; its opacity isn't looked at: with smoothed edges the corners' colours
// are see-through). A fill without a picture is kind 1 (its colour at +8, alpha first), or 3 with the colour in the
// vertices. That the triangles really fill the picture is measured from the indices (+332; 16-bit when +340 is 1).
//
// The menus' looping background videos (bink_bkg_loop_0/1 on the title screen and in the main menu, bink_ig_bkg_loop_1
// in the pause menu) aren't in the movies, which only ask for them (stream_video): the engine draws them behind, as one
// stretch pic of the cinematic material (0x841EB5E8 +6680), placed on the 16:9 area: by sub_82566978 in play, by the
// menu's own page on the title screen and in the main menu. Those go on to the display's edges (user, 24 Dec): the same picture mirrored at each side,
// darker further out. The plain rectangles the movies cover their picture with (fades) are then drawn over the whole
// display too, like the phone's. The phone's and the lockpick's video stays in the handset.
// So do the wide rectangles of the menu that end at the picture's edge (user, 24 Dec: the panel, the orange bar, the
// lines and the photos stopped short of the wider video): a plain one is stretched to the display's edge, one filled
// with a picture is drawn again mirrored beside itself (twice as wide, so it stays with what's next to the edge), in a
// viewport that is only the side. Many pictures are larger than what shows of them, cut out by a mask (the orange bar's
// is 512x512): sub_823D8B60 begins one, clearing the stencil when r4 is 0, but only in the movie's viewport, so at the
// sides the whole picture showed. It clears the display's now (the masks are shapes like the others, so stretched).
// Both by the view matrix
// (+228), which goes into the shader's constants with every draw (sub_823D92F8). Text, and anything narrow that only
// passes the edge (the letters running along the bottom), stays as it is.
//
// Script overlays (fades, title texts) are drawn by sub_8217CBF0 from an x and a width worked out apart, so the ones
// that cover the whole 16:9 area are widened to the display where they're drawn (user, 23 Dec: a fade from black left
// the sides showing).

#include "generated/default/qos_pch.h"

#include "phone_sides.h"

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <mutex>
#include <string>

#include <rex/cvar.h>
#include <rex/logging.h>

REXCVAR_DEFINE_STRING(screen_ratio, "16:9", "Display",
                      "Shape of the picture: 16:9 (the original) or an ultrawide output size such as 2560x1080 "
                      "(the back buffer keeps 1280 columns and gets shorter; more is seen at the sides). Native "
                      "renderer only; applies when the game starts");
REXCVAR_DEFINE_INT32(screen_ratio_height, 0, "Display",
                     "Test: the back buffer's height for an ultrawide --screen_ratio (0: worked out from the ratio)");

REXCVAR_DEFINE_BOOL(menu_video_sides, true, "Display",
                    "Ultrawide: the menus' background videos go on to the display's edges, mirrored and darker "
                    "(off: black sides)");

REX_EXTERN(__imp__sub_8256F478);  // display setup query (r3 = struct to fill)
REX_EXTERN(__imp__sub_8256F110);  // video config from that struct
REX_EXTERN(__imp__sub_82566A48);  // draws the full-screen video
REX_EXTERN(__imp__sub_82570C08);  // R_AddCmdDrawStretchPic
REX_EXTERN(__imp__sub_821C1318);  // ScrPlace setup
REX_EXTERN(__imp__sub_821C1710);  // ScrPlace_ApplyRect
REX_EXTERN(__imp__sub_821C1570);  // ScrPlace_ApplyX
REX_EXTERN(__imp__sub_82589B08);  // displays a Scaleform movie (r3 entry, r4-r7 viewport)
REX_EXTERN(__imp__sub_82597CE8);  // sets the viewport (r3 D3D device, r4 x y w h, f1 max z, f2 min z)
REX_EXTERN(__imp__sub_82571E38);  // queues a Scaleform movie's display
REX_EXTERN(__imp__sub_8217CBF0);  // draws a script overlay (hud element)
REX_EXTERN(__imp__sub_823DA7A0);  // Scaleform's renderer: triangles
REX_EXTERN(__imp__sub_823D8B60);  // Scaleform's renderer: begins a mask (r4 0: clears the stencil first)
REX_EXTERN(__imp__sub_823DAAE8);  // Scaleform's renderer: bitmaps

namespace qos::touchpad {
bool FullScreenMenu(const uint8_t* base);  // touchpad.cpp
bool PauseMenu(const uint8_t* base);
}

namespace qos::widescreen {

namespace {
constexpr uint32_t kWidth = 1280, kHeight = 720, kSceneHeight = 608;
constexpr uint32_t kVidConfig = 0x841ED128;
constexpr uint32_t kWhiteMaterial = 0x841EB5E8 + 6544;  // the material sub_82566A48 draws its bars with
constexpr uint32_t kCinematicMaterial = 0x841EB5E8 + 6680;
constexpr uint32_t kVideoName = 0x841E56A0 + 256;       // the video that's playing
constexpr uint32_t kBlack = 0x82049A90;                 // {0, 0, 0, 1}
constexpr uint32_t kDevice = 0x843E0038;                // the renderer's D3D device (its state 0x843DFFB0 +136)
constexpr int kPictureDraws = 4;                        // a menu movie drawing less than this shows nothing

std::once_flag g_once;
uint32_t g_height = kHeight;

uint32_t LoadBE32(const uint8_t* p) { return uint32_t(p[0]) << 24 | uint32_t(p[1]) << 16 | uint32_t(p[2]) << 8 | p[3]; }
void StoreBE32(uint8_t* p, uint32_t v) { p[0] = uint8_t(v >> 24), p[1] = uint8_t(v >> 16), p[2] = uint8_t(v >> 8), p[3] = uint8_t(v); }
float LoadBEFloat(const uint8_t* p) {
  const uint32_t u = LoadBE32(p);
  float f;
  std::memcpy(&f, &u, 4);
  return f;
}
void StoreBEFloat(uint8_t* p, float f) {
  uint32_t u;
  std::memcpy(&u, &f, 4);
  StoreBE32(p, u);
}

// "2560x1080", "21:9", "2.37"; 0 when it can't be read.
float Requested(const std::string& s) {
  const size_t sep = s.find_first_of("x:");
  if (sep == std::string::npos) return std::strtof(s.c_str(), nullptr);
  const float a = std::strtof(s.c_str(), nullptr), b = std::strtof(s.c_str() + sep + 1, nullptr);
  return b > 0 ? a / b : 0.0f;
}

void Decide() {
  const std::string want = REXCVAR_GET(screen_ratio);
  // Empty is the native renderer too: qos_app.h picks it when --gpu_plugin isn't given, without setting the cvar.
  const std::string plugin = rex::cvar::GetFlagByName("gpu_plugin");
  if (!plugin.empty() && plugin != "native") {
    if (want != "16:9") REXLOG_INFO("widescreen: 16:9 (--screen_ratio needs the native renderer)");
    return;
  }
  const float aspect = Requested(want);
  if (!(aspect > 16.0f / 9.0f * 1.02f)) {
    if (want != "16:9") REXLOG_INFO("widescreen: 16:9 (--screen_ratio {} is not wider)", want);
    return;
  }
  uint32_t h = uint32_t(std::lround(float(kWidth) / std::min(aspect, 32.0f / 9.0f) / 2.0f)) * 2;  // even
  if (const int32_t forced = REXCVAR_GET(screen_ratio_height); forced >= 360 && forced < int32_t(kHeight)) h = forced;
  g_height = h;
  REXLOG_INFO("widescreen: {:.3f}:1 (--screen_ratio {}), back buffer {}x{}, scene height {}", float(kWidth) / float(h),
              want, kWidth, h, kSceneHeight * h / kHeight);
}
}  // namespace

uint32_t Height() {
  std::call_once(g_once, Decide);
  return g_height;
}
bool Wide() { return Height() != kHeight; }

void FixDisplaySetup(uint8_t* s) {
  if (!Wide() || LoadBE32(s + 20) != kHeight || LoadBE32(s + 16) != kWidth) return;
  const uint32_t h = Height();
  const uint32_t scene_h = LoadBE32(s + 12) * h / kHeight & ~1u;
  StoreBE32(s + 20, h);
  StoreBE32(s + 12, scene_h);
  static bool logged = false;
  if (!logged) {
    logged = true;
    REXLOG_INFO("widescreen: display setup {}x{}, scene {}x{}", LoadBE32(s + 16), h, LoadBE32(s + 8), scene_h);
  }
}

void FixVidConfig(uint8_t* base) {
  if (!Wide()) return;
  uint8_t* v = base + kVidConfig;
  const float scene_w = float(LoadBE32(v + 0)), scene_h = float(LoadBE32(v + 4));
  const float disp_w = float(LoadBE32(v + 8)), disp_h = float(LoadBE32(v + 12));
  if (!(scene_w > 0 && disp_w > 0 && disp_h > 0)) return;
  const float aspect = disp_w / disp_h;
  const float old = LoadBEFloat(v + 32);
  StoreBEFloat(v + 32, aspect);
  StoreBEFloat(v + 36, scene_h * aspect / scene_w);
  StoreBEFloat(v + 40, disp_h * aspect / disp_w);
  static bool logged = false;
  if (!logged) {
    logged = true;
    REXLOG_INFO("widescreen: video config aspect {:.4f} (was {:.4f}), scene pixel {:.4f}", aspect, old,
                scene_h * aspect / scene_w);
  }
}

bool g_in_video = false;
std::atomic<int64_t> g_sides_at{0};  // when a menu's video was last drawn with its sides, in ms

int64_t Now() {
  return std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now().time_since_epoch())
      .count();
}
bool VideoSides() { return Now() - g_sides_at.load(std::memory_order_relaxed) < 100; }
std::atomic<int64_t> g_paused_at{0};  // when the pause menu was last queued, in ms
struct Drawn {
  int draws = 0;
  float x0 = 9.0f, x1 = -9.0f, y0 = 9.0f, y1 = -9.0f;  // what the triangles span; the picture is -1..1
  bool handset = false;           // the phone's wide picture is in it
  bool other_covers = false;      // something else, that isn't black, covers the picture
  bool Covers() const { return x0 < -0.95f && x1 > 0.95f && y0 < -0.95f && y1 > 0.95f; }
};
thread_local Drawn t_drawn;            // by the movie being displayed (render thread)
thread_local bool t_watch = false;     // it's 'cm_ig' or the main menu's
// Its shapes go on to the display's edges: the main menu's while its video does, the pause menu's from the moment it
// opens (its video starts a third of a second later, and the sides came in with it; user, 24 Dec).
thread_local bool t_extend = false;
thread_local uint32_t t_movie[4] = {};  // where: x, y, w, h
std::atomic<uint32_t> g_movie_x{0}, g_movie_w{0};  // where the movies are, across
std::atomic<bool> g_other_covers{false};
std::atomic<int> g_menu_draws{0};      // drawn by 'cm_ig' the last time it was displayed
std::atomic<bool> g_menu_covers{false};  // and whether that covered the picture
std::atomic<bool> g_handset{false};    // the handset was in it too
bool g_menu_shown = false;             // the open full-screen menu has shown its picture

constexpr uint32_t kPlacements[] = {0x828A1708, 0x828A1758, 0x828A17A8};
float g_box_x = 0.0f, g_full_w = 0.0f;  // the 16:9 area's left edge and the display width, once boxed

bool Boxed(uint32_t placement) {
  if (g_box_x <= 0.0f) return false;
  for (uint32_t p : kPlacements)
    if (p == placement) return true;
  return false;
}

void SetUpPlacement(PPCContext& ctx, uint8_t* base) {
  const uint32_t p = ctx.r3.u32;
  const double w = ctx.f3.f64, h = ctx.f4.f64;
  const double box_w = std::floor(h * 16.0 / 9.0 / 2.0) * 2.0;
  bool known = false;
  for (uint32_t k : kPlacements) known |= k == p;
  if (!Wide() || !known || ctx.f1.f64 != 0.0 || !(w > box_w + 2.0)) {
    __imp__sub_821C1318(ctx, base);
    return;
  }
  const double x = (w - box_w) / 2.0;
  uint8_t* s = base + p;
  // The safe area (sub_821C11E8) is measured from the display's edges, so set up for the box its side margins come out
  // as 0, and from the box's own left edge, so elements aligned left or right (ammo, stance) were drawn at the
  // display's left edge (23 Dec). Take the margin from a full-width set-up instead, in proportion.
  const PPCContext saved = ctx;
  __imp__sub_821C1318(ctx, base);
  const double margin = double(LoadBEFloat(s + 52)) * box_w / w;
  ctx = saved;
  ctx.f1.f64 = x, ctx.f3.f64 = box_w;
  __imp__sub_821C1318(ctx, base);
  const float unit = LoadBEFloat(s + 0);  // pixels per virtual unit
  if (unit > 0.0f) {
    StoreBEFloat(s + 28, float(margin) / unit);  // the safe area's sides in virtual units, from the box's left edge
    StoreBEFloat(s + 36, float(box_w - margin) / unit);
  }
  StoreBEFloat(s + 52, float(x + margin));  // and in pixels of the display
  StoreBEFloat(s + 60, float(x + box_w - margin));
  StoreBEFloat(s + 68, LoadBEFloat(s + 68) + float(x));
  StoreBEFloat(s + 44, float(w));
  g_box_x = float(x), g_full_w = float(w);
  static int logged = 0;  // the three placements, one without a margin
  if (logged < 3) {
    ++logged;
    REXLOG_INFO("widescreen: HUD in the middle {}x{} of {} (from x {}, side margin {:.1f})", box_w, h, w, x, margin);
  }
}

// After the original: full-width (alignment 4) rects into the 16:9 area unless they span the whole virtual width.
void ApplyRect(PPCContext& ctx, uint8_t* base) {
  const uint32_t p = ctx.r3.u32, px = ctx.r4.u32, pw = ctx.r6.u32, horz = ctx.r8.u32;
  const bool fix = horz == 4 && Boxed(p) && px && pw;
  const float vx = fix ? LoadBEFloat(base + px) : 0.0f, vw = fix ? LoadBEFloat(base + pw) : 0.0f;
  const bool boxed = Boxed(p) && px && pw;
  __imp__sub_821C1710(ctx, base);
  // The menu has closed (the HUD is drawn all through play): the next one waits for its picture again.
  if (g_menu_shown && !qos::touchpad::FullScreenMenu(base)) g_menu_shown = false;
  if (boxed && g_menu_shown && g_menu_draws < kPictureDraws) {
    // The saving screen's background: 16:9 wide, now the display's.
    const float x = LoadBEFloat(base + px), w = LoadBEFloat(base + pw);
    if (x <= g_box_x + 2.0f && x + w >= g_full_w - g_box_x - 2.0f) {
      StoreBEFloat(base + px, 0.0f);
      StoreBEFloat(base + pw, g_full_w);
      return;
    }
  }
  if (!fix) return;
  const bool whole = vx <= 0.5f && vx + vw >= 639.5f;
  const float scale = (whole ? g_full_w : g_full_w - 2.0f * g_box_x) / 640.0f;
  StoreBEFloat(base + px, vx * scale + (whole ? 0.0f : g_box_x));
  StoreBEFloat(base + pw, vw * scale);
}

void ApplyX(PPCContext& ctx, uint8_t* base) {
  const bool fix = ctx.r5.u32 == 4 && Boxed(ctx.r3.u32);
  __imp__sub_821C1570(ctx, base);
  if (fix) ctx.f1.f64 = double(float(ctx.f1.f64 + g_box_x));
}

void SetViewport(PPCContext& ctx, uint8_t* base, uint32_t device, uint32_t x, uint32_t y, uint32_t w, uint32_t h) {
  const PPCContext saved = ctx;
  ctx.r1.u64 = ctx.r1.u32 - 128;
  StoreBE32(base + ctx.r1.u32, saved.r1.u32);
  const uint32_t rect = ctx.r1.u32 + 96;
  const uint32_t values[4] = {x, y, w, h};
  for (uint32_t i = 0; i < 4; ++i) StoreBE32(base + rect + i * 4, values[i]);
  ctx.r3.u64 = device, ctx.r4.u64 = rect;
  ctx.f1.f64 = 0.0, ctx.f2.f64 = 0.0;
  __imp__sub_82597CE8(ctx, base);
  ctx = saved;
}

void DisplayMovie(PPCContext& ctx, uint8_t* base) {
  char name[32] = {};
  std::memcpy(name, base + ctx.r3.u32, sizeof(name) - 1);
  const uint32_t w = ctx.r6.u32, h = ctx.r7.u32;
  const uint32_t box_w = h * 16 / 9 & ~1u;
  if (Wide() && ctx.r4.u32 == 0 && w > box_w + 2) {
    ctx.r4.u64 = (w + 1 - box_w) / 2;
    ctx.r6.u64 = box_w;
  }
  static std::mutex m;
  static std::string seen;
  {
    const std::string key = std::string("|") + name + "|";
    std::lock_guard<std::mutex> lock(m);
    if (seen.find(key) == std::string::npos) {
      seen += key;
      REXLOG_INFO("widescreen: movie '{}' at {},{} {}x{}", name, ctx.r4.u32, ctx.r5.u32, ctx.r6.u32, ctx.r7.u32);
    }
  }
  const bool menu = Wide() && std::strncmp(name, "cm_ig", 6) == 0;
  t_watch = menu || (Wide() && std::strncmp(name, "cmfrontend", 11) == 0);
  t_movie[0] = ctx.r4.u32, t_movie[1] = ctx.r5.u32, t_movie[2] = ctx.r6.u32, t_movie[3] = ctx.r7.u32;
  if (Wide()) g_movie_x = t_movie[0], g_movie_w = t_movie[2];
  t_extend = t_watch && REXCVAR_GET(menu_video_sides) && (menu ? Now() - g_paused_at < 100 : VideoSides());
  t_drawn = {};
  __imp__sub_82589B08(ctx, base);
  t_watch = false;
  if (menu) {
    g_menu_draws = t_drawn.draws;
    g_menu_covers = t_drawn.Covers();
    g_handset = t_drawn.handset;
    g_other_covers = t_drawn.other_covers;
  }
  const uint32_t device = Wide() ? LoadBE32(base + kDevice) : 0;
  if (!device) return;
  // The whole display's viewport again, as the movie leaves it at 16:9 (z 0 to 0 too). Always: most movies come with
  // the 16:9 area already, from their placement.
  SetViewport(ctx, base, device, 0, 0, kWidth, Height());
}

// A black rectangle, queued with the 2D drawing (its colour is copied then).
void DrawBlack(PPCContext& ctx, uint8_t* base, double x, double y, double w, double h, float opacity = 1.0f) {
  const PPCContext saved = ctx;
  ctx.r1.u64 = ctx.r1.u32 - 160;
  uint8_t* args = base + ctx.r1.u32;
  std::memset(args, 0, 160);
  StoreBE32(args, saved.r1.u32);
  StoreBEFloat(args + 128 + 12, opacity);
  StoreBE32(args + 84, ctx.r1.u32 + 128);
  StoreBE32(args + 92, LoadBE32(base + kWhiteMaterial));
  ctx.f1.f64 = x, ctx.f2.f64 = y, ctx.f3.f64 = w, ctx.f4.f64 = h;
  ctx.f5.f64 = 0.0, ctx.f6.f64 = 0.0, ctx.f7.f64 = 1.0, ctx.f8.f64 = 1.0;
  __imp__sub_82570C08(ctx, base);
  ctx = saved;
}

void PreparePhone(PPCContext& ctx, uint8_t* base) {
  if (g_movie_w) qos::phone_sides::Prepare(ctx, base, float(g_movie_x), float(g_movie_w), float(kWidth));
}

// Black at the sides of the full-screen menus over the game. The movie's rect (f1-f4) is the 16:9 area by now, a hair
// under 160 after the float sums, and gets cut to whole pixels: rounded here.
void QueueMovie(PPCContext& ctx, uint8_t* base) {
  if (Wide()) {
    if (ctx.r4.u32 == 0) ctx.f1.f64 = std::round(ctx.f1.f64), ctx.f3.f64 = std::round(ctx.f3.f64);
    // The HUD's movie: play has begun, time to make the wide phone.
    static bool prepared = false;
    if (!prepared && g_movie_w && std::strncmp(reinterpret_cast<const char*>(base + ctx.r3.u32), "cm_ig_hud", 10) == 0)
      prepared = true, PreparePhone(ctx, base);
    if (g_box_x > 0.0f && std::strncmp(reinterpret_cast<const char*>(base + ctx.r3.u32), "cm_ig", 6) == 0) {
      // Just opened (not queued for a while): the count is still the last menu's.
      static std::chrono::steady_clock::time_point last, handset_seen;
      static bool was_menu = false, phone = false;  // the open menu has the handset
      const auto time = std::chrono::steady_clock::now();
      if (time - last > std::chrono::milliseconds(150)) {
        g_handset = phone = was_menu = false;
        if (!g_menu_shown) g_menu_draws = 0, g_menu_covers = false;
      }
      const bool handset = g_handset;
      last = time;
      const bool menu = qos::touchpad::FullScreenMenu(base);
      if (qos::touchpad::PauseMenu(base)) g_paused_at = Now();
      if (menu && !was_menu) PreparePhone(ctx, base);
      if (menu != was_menu) phone = false;
      was_menu = menu;
      if (handset) phone = true, handset_seen = time;
      if (!menu && time - handset_seen > std::chrono::milliseconds(250)) phone = false;
      const int draws = g_menu_draws;
      g_menu_shown = menu && (g_menu_shown || g_menu_covers);
      const bool sides = handset;
      const bool black = !sides && g_menu_shown && (!phone || g_other_covers) && !VideoSides();
      if (black) {
        DrawBlack(ctx, base, 0.0, 0.0, g_box_x, Height());
        DrawBlack(ctx, base, g_full_w - g_box_x, 0.0, g_box_x, Height());
      }
      static int state = 0, logged = 0;
      const int now = sides ? 4 : black ? 3 : menu ? 2 : 1;
      if (now != state && logged < 60) {
        ++logged;
        REXLOG_INFO("widescreen: menu {}, {} draws{}",
                    sides ? "with the phone's sides" : black ? "with black sides" : menu ? "loading" : "over the game",
                    draws, g_menu_covers ? ", covers the picture" : "");
      }
      state = now;
    }
  }
  __imp__sub_82571E38(ctx, base);
}

// How much of the picture (4: all of -1..1 both ways) a few triangles fill.
float Area(const PPCContext& ctx, const uint8_t* base, const float* points, uint32_t count) {
  const uint8_t* renderer = base + ctx.r3.u32;
  const uint32_t indices = LoadBE32(renderer + 332), size = LoadBE32(renderer + 340) == 1 ? 2 : 4;
  if (!indices) return 0.0f;
  const uint8_t* at = base + indices + ctx.r7.u32 * size;
  float area = 0.0f;
  for (uint32_t t = 0; t < ctx.r8.u32; ++t) {
    const float* p[3];
    for (int i = 0; i < 3; ++i, at += size) {
      const uint32_t index = (size == 2 ? uint32_t(at[0] << 8 | at[1]) : LoadBE32(at)) - ctx.r5.u32;
      if (index >= count) return 0.0f;
      p[i] = points + index * 2;
    }
    area += std::abs((p[1][0] - p[0][0]) * (p[2][1] - p[0][1]) - (p[2][0] - p[0][0]) * (p[1][1] - p[0][1])) / 2.0f;
  }
  return area;
}

enum class Widen { kNo, kHandset, kPlain, kEdge };
struct Edge {  // a rectangle of a menu that ends at the picture's edge (kEdge)
  bool left = false, right = false, picture = false;
  float x0 = 0.0f, x1 = 0.0f;
};
thread_local Edge t_edge;

// Whether it's one of those: wide enough, on the stage, and it reaches one of the sides.
bool ReachesEdge(float x0, float x1, float y0, float y1, float area, bool picture) {
  constexpr float kAt = 0.99f, kWide = 0.3f;  // of -1..1
  if (x0 > 1.0f - kWide / 2.0f || x1 < -1.0f + kWide / 2.0f || y0 > 1.0f || y1 < -1.0f) return false;
  if (x1 - x0 < kWide || !(area > 0.9f * (x1 - x0) * (y1 - y0))) return false;
  t_edge = {x0 < -kAt, x1 > kAt, picture, x0, x1};
  return t_edge.left || t_edge.right;
}

// Adds a triangle draw's bounds to what the movie has drawn, and says whether it goes over the whole display (see the
// top).
Widen WatchTriangles(const PPCContext& ctx, const uint8_t* base) {
  ++t_drawn.draws;
  const uint8_t* renderer = base + ctx.r3.u32;
  const uint8_t* fill = renderer + 8620;
  bool handset = false;
  const uint32_t kind = LoadBE32(fill);
  if (kind == 2 || kind == 3) {
    const uint32_t address = qos::phone_sides::WideTexture() ? qos::phone_sides::FrameAddress() : 0;
    const uint32_t picture = address ? LoadBE32(fill + 44) : 0;
    const uint32_t texture = picture ? LoadBE32(base + picture + 40) : 0;
    handset = texture && (LoadBE32(base + texture + 32) & 0xFFFFF000) == address;
  }
  constexpr uint32_t kFew = 64;
  const bool simple = ctx.r6.u32 <= kFew && ctx.r8.u32 <= kFew;  // it can be a rectangle
  if (t_drawn.other_covers && !handset && !simple) return Widen::kNo;
  const uint32_t vertices = LoadBE32(renderer + 328), format = LoadBE32(renderer + 336);
  if (!vertices || (format != 1 && format != 3 && format != 4)) return Widen::kNo;
  const uint32_t stride = format == 3 ? 8 : format == 4 ? 12 : 4;
  float m[6], v[6];
  for (int i = 0; i < 6; ++i) m[i] = LoadBEFloat(renderer + 252 + i * 4), v[i] = LoadBEFloat(renderer + 228 + i * 4);
  const uint8_t* at = base + vertices + (ctx.r4.u32 + ctx.r5.u32) * stride;
  const uint32_t count = std::min(ctx.r6.u32, 2048u);
  float x0 = 9.0f, x1 = -9.0f, y0 = 9.0f, y1 = -9.0f, points[kFew * 2];
  for (uint32_t i = 0; i < count; ++i, at += stride) {
    const float x = int16_t(at[0] << 8 | at[1]), y = int16_t(at[2] << 8 | at[3]);
    const float px = m[0] * x + m[1] * y + m[2], py = m[3] * x + m[4] * y + m[5];
    const float sx = v[0] * px + v[1] * py + v[2], sy = v[3] * px + v[4] * py + v[5];
    if (simple) points[i * 2] = sx, points[i * 2 + 1] = sy;
    x0 = std::min(x0, sx), x1 = std::max(x1, sx), y0 = std::min(y0, sy), y1 = std::max(y1, sy);
  }
  t_drawn.x0 = std::min(t_drawn.x0, x0), t_drawn.x1 = std::max(t_drawn.x1, x1);
  t_drawn.y0 = std::min(t_drawn.y0, y0), t_drawn.y1 = std::max(t_drawn.y1, y1);
  const bool picture = kind != 1 && LoadBE32(fill + 44) != 0;
  const bool covers = x0 < -0.95f && x1 > 0.95f && y0 < -0.95f && y1 > 0.95f;
  const bool edge = !handset && !t_drawn.handset && (!covers || picture) && simple && t_extend &&
                    ReachesEdge(x0, x1, y0, y1, Area(ctx, base, points, count), picture);
  if (edge && !covers) return Widen::kEdge;
  if (!(x0 < -0.95f && x1 > 0.95f)) return Widen::kNo;
  if (handset) {  // slid in from below: anywhere up or down
    t_drawn.handset = true;
    return Widen::kHandset;
  }
  if (!(y0 < -0.95f && y1 > 0.95f)) return Widen::kNo;
  if ((t_drawn.handset || t_extend) && simple && (kind == 1 || !LoadBE32(fill + 44))) {
    const float area = Area(ctx, base, points, count);
    static int logged = 0;
    if (logged < 6) {
      ++logged;
      REXLOG_INFO("widescreen: plain shape over the {}, fill {} colour {:08X}, {} vertices, {} triangles, area {:.2f}",
                  t_drawn.handset ? "phone" : "menu", kind, LoadBE32(fill + 8), ctx.r6.u32, ctx.r8.u32, area);
    }
    if (area > 3.6f) return Widen::kPlain;
  }
  // a colour that isn't see-through, or a picture
  if (kind == 1 ? fill[8] >= 128 : LoadBE32(fill + 44) != 0) t_drawn.other_covers = true;
  return edge ? Widen::kEdge : Widen::kNo;
}

// Draws with x (-1..1 in the movie's viewport) moved to scale * x + move in another viewport.
void DrawMoved(PPCContext& ctx, uint8_t* base, uint32_t device, uint32_t x, uint32_t w, float scale, float move) {
  const PPCContext saved = ctx;
  uint8_t* view = base + ctx.r3.u32 + 228;
  uint8_t kept[12];
  std::memcpy(kept, view, sizeof(kept));
  StoreBEFloat(view, LoadBEFloat(view) * scale);
  StoreBEFloat(view + 4, LoadBEFloat(view + 4) * scale);
  StoreBEFloat(view + 8, LoadBEFloat(view + 8) * scale + move);
  SetViewport(ctx, base, device, x, 0, w, Height());
  __imp__sub_823DA7A0(ctx, base);
  std::memcpy(view, kept, sizeof(kept));
  ctx = saved;
  SetViewport(ctx, base, device, t_movie[0], t_movie[1], t_movie[2], t_movie[3]);
}

void DrawToEdge(PPCContext& ctx, uint8_t* base, uint32_t device) {
  const Edge e = t_edge;
  const float left = float(t_movie[0]), width = float(t_movie[2]);
  const uint32_t right_at = t_movie[0] + t_movie[2];
  const float right = float(kWidth - right_at);
  static int logged = 0;
  if (logged < 40) {
    ++logged;
    REXLOG_INFO("widescreen: menu {} {:.3f} to {:.3f} carried to the {}", e.picture ? "picture" : "shape", e.x0, e.x1,
                e.left && e.right ? "sides" : e.left ? "left" : "right");
  }
  if (!e.picture) {
    // The movie's x in the display's -1..1, then the ends that reach the picture's edge out to the display's.
    const float unit = width / float(kWidth), middle = (2.0f * left + width) / float(kWidth) - 1.0f;
    const float from = middle + unit * e.x0, to = middle + unit * e.x1;
    const float new_from = e.left ? std::min(-1.0f, from) : from, new_to = e.right ? std::max(1.0f, to) : to;
    const float scale = (new_to - new_from) / (e.x1 - e.x0);
    DrawMoved(ctx, base, device, 0, kWidth, scale, new_from - scale * e.x0);
    return;
  }
  // Mirrored a hair inside the edge: the picture's own edge is smoothed.
  const float inside = 1.0f - 3.0f / width;
  const float wide = 2.0f * width;
  const PPCContext saved = ctx;
  if (e.left && left > 0.0f) DrawMoved(ctx, base, device, 0, t_movie[0], -wide / left, 1.0f - inside * wide / left);
  if (e.right && right > 0.0f)
    DrawMoved(ctx, base, device, right_at, kWidth - right_at, -wide / right, inside * wide / right - 1.0f);
  ctx = saved;
  __imp__sub_823DA7A0(ctx, base);
}

void DrawTriangles(PPCContext& ctx, uint8_t* base) {
  const Widen widen = t_watch ? WatchTriangles(ctx, base) : Widen::kNo;
  const uint32_t device = widen != Widen::kNo ? LoadBE32(base + kDevice) : 0;
  if (!device) {
    __imp__sub_823DA7A0(ctx, base);
    return;
  }
  if (widen == Widen::kEdge) {
    DrawToEdge(ctx, base, device);
    return;
  }
  const uint32_t picture = widen == Widen::kHandset ? LoadBE32(base + ctx.r3.u32 + 8620 + 44) : 0;
  const uint32_t texture = picture ? LoadBE32(base + picture + 40) : 0;
  if (picture) StoreBE32(base + picture + 40, qos::phone_sides::WideTexture());
  SetViewport(ctx, base, device, 0, 0, kWidth, Height());
  __imp__sub_823DA7A0(ctx, base);
  SetViewport(ctx, base, device, t_movie[0], t_movie[1], t_movie[2], t_movie[3]);
  if (picture) StoreBE32(base + picture + 40, texture);
  static bool logged[4] = {};
  if (!logged[int(widen)]) {
    logged[int(widen)] = true;
    REXLOG_INFO("widescreen: {} drawn over the whole display", widen == Widen::kHandset ? "phone" : "plain rectangle");
  }
}

void BeginMask(PPCContext& ctx, uint8_t* base) {
  const uint32_t device = t_watch && ctx.r4.u32 == 0 && t_extend ? LoadBE32(base + kDevice) : 0;
  if (device) SetViewport(ctx, base, device, 0, 0, kWidth, Height());
  __imp__sub_823D8B60(ctx, base);
  if (device) SetViewport(ctx, base, device, t_movie[0], t_movie[1], t_movie[2], t_movie[3]);
}

bool g_in_overlay = false;

// A script overlay's stretch pic: one that covers the 16:9 area's width covers the display's.
void WidenOverlay(PPCContext& ctx) {
  const double x = ctx.f1.f64, right = x + ctx.f3.f64;
  if (g_box_x <= 0.0f || x > g_box_x + 1.0 || right < g_full_w - g_box_x - 1.0) return;
  ctx.f1.f64 = 0.0;
  ctx.f3.f64 = g_full_w;
}

// A menu's background video is playing (and goes to the display's edges).
bool MenuVideo(const uint8_t* base) {
  const char* name = reinterpret_cast<const char*>(base + kVideoName);
  return REXCVAR_GET(menu_video_sides) &&
         (std::strncmp(name, "bink_bkg_loop", 13) == 0 || std::strncmp(name, "bink_ig_bkg_loop", 16) == 0);
}

// A menu's video (the call's stretch pic): in the middle, from x and w wide, and mirrored beyond both edges, under black
// that gets stronger towards the display's edge.
void DrawMenuVideo(PPCContext& ctx, uint8_t* base, double x, double w, double full) {
  constexpr double kStep = 8.0;
  constexpr float kDarkest = 0.75f;
  const PPCContext saved = ctx;
  const double s0 = ctx.f5.f64, s1 = ctx.f7.f64;
  auto part = [&](double px, double pw, double from, double to) {
    ctx = saved;
    ctx.f1.f64 = px, ctx.f3.f64 = pw, ctx.f5.f64 = double(float(from)), ctx.f7.f64 = double(float(to));
    __imp__sub_82570C08(ctx, base);
  };
  const double left = std::round(x), right = std::round(x + w), rest = full - right;
  part(0.0, left, s0 + (s1 - s0) * left / w, s0);
  part(right, rest, s1, s1 - (s1 - s0) * rest / w);
  part(left, right - left, s0, s1);
  ctx = saved;
  const double y = saved.f2.f64, h = saved.f4.f64;
  for (double at = 0.0; at < std::max(left, rest); at += kStep) {  // outwards from the picture
    if (const double pw = std::min(kStep, left - at); pw > 0.0)
      DrawBlack(ctx, base, left - at - pw, y, pw, h, kDarkest * float((at + pw / 2.0) / left));
    if (const double pw = std::min(kStep, rest - at); pw > 0.0)
      DrawBlack(ctx, base, right + at, y, pw, h, kDarkest * float((at + pw / 2.0) / rest));
  }
  g_sides_at = Now();
  static std::string logged;
  const char* name = reinterpret_cast<const char*>(base + kVideoName);
  if (logged != std::string(name, strnlen(name, 63))) {
    logged.assign(name, strnlen(name, 63));
    REXLOG_INFO("widescreen: menu video {} with its sides, {}+{} of {}, picture {:.3f} to {:.3f}", logged, left,
                right - left, full, s0, s1);
  }
}

// A menu's video placed on the 16:9 area. False: not that, or not to be widened (the phone's).
bool DrawPlacedVideo(PPCContext& ctx, uint8_t* base) {
  if (g_box_x <= 0.0f || !MenuVideo(base)) return false;
  const double box_w = g_full_w - 2.0f * g_box_x;
  if (ctx.f1.f64 > g_box_x + 2.0 || ctx.f1.f64 + ctx.f3.f64 < g_box_x + box_w - 2.0) return false;
  const bool in_play = std::strncmp(reinterpret_cast<const char*>(base + kVideoName), "bink_ig", 7) == 0;
  if (in_play && !qos::touchpad::PauseMenu(base)) return false;
  const uint32_t material = LoadBE32(base + ctx.r1.u32 + 92);
  if (material != LoadBE32(base + kCinematicMaterial)) {
    const uint32_t name = material ? LoadBE32(base + material) : 0;
    static uint32_t seen[8];
    static int count = 0;
    if (name && ctx.f4.f64 > Height() - 4.0 && count < 8 && std::find(seen, seen + count, material) == seen + count) {
      seen[count++] = material;
      const char* text = reinterpret_cast<const char*>(base + name);
      REXLOG_INFO("widescreen: with the menu video, a full picture of material {}", std::string(text, strnlen(text, 63)));
    }
    return false;
  }
  DrawMenuVideo(ctx, base, g_box_x, box_w, g_full_w);
  return true;
}

// The movie's stretch pic, drawn 16:9 in the middle of a wider display with black at the sides.
void DrawVideoPillarboxed(PPCContext& ctx, uint8_t* base) {
  const double x = ctx.f1.f64, w = ctx.f3.f64, h = ctx.f4.f64;
  const double inner = h * 16.0 / 9.0;
  if (!(w > inner + 1.0) || x != 0.0) {
    __imp__sub_82570C08(ctx, base);
    return;
  }
  const double side = std::floor((w - inner) / 2.0);
  if (LoadBE32(base + ctx.r1.u32 + 92) == LoadBE32(base + kCinematicMaterial) && MenuVideo(base)) {
    DrawMenuVideo(ctx, base, side, inner, w);
    return;
  }
  uint8_t* args = base + ctx.r1.u32;
  const uint32_t color = LoadBE32(args + 84), material = LoadBE32(args + 92);
  const PPCContext saved = ctx;
  auto bar = [&](double bx, double bw) {
    ctx = saved;
    ctx.f1.f64 = bx, ctx.f3.f64 = bw;
    ctx.f5.f64 = 0.0, ctx.f6.f64 = 0.0, ctx.f7.f64 = 1.0, ctx.f8.f64 = 1.0;
    StoreBE32(args + 84, kBlack);
    StoreBE32(args + 92, LoadBE32(base + kWhiteMaterial));
    __imp__sub_82570C08(ctx, base);
  };
  bar(0.0, side);
  bar(side + inner, w - side - inner);
  StoreBE32(args + 84, color);
  StoreBE32(args + 92, material);
  ctx = saved;
  ctx.f1.f64 = side, ctx.f3.f64 = inner;
  __imp__sub_82570C08(ctx, base);
  static bool logged = false;
  if (!logged) {
    logged = true;
    REXLOG_INFO("widescreen: video pillarboxed, {}x{} in the middle of {}", inner, h, w);
  }
}

}  // namespace qos::widescreen

extern "C" REX_FUNC(sub_8256F478) {
  const uint32_t out = ctx.r3.u32;
  __imp__sub_8256F478(ctx, base);
  if (out) qos::widescreen::FixDisplaySetup(base + out);
}

extern "C" REX_FUNC(sub_8256F110) {
  __imp__sub_8256F110(ctx, base);
  qos::widescreen::FixVidConfig(base);
}

extern "C" REX_FUNC(sub_82566A48) {
  qos::widescreen::g_in_video = qos::widescreen::Wide();
  __imp__sub_82566A48(ctx, base);
  qos::widescreen::g_in_video = false;
}

extern "C" REX_FUNC(sub_82570C08) {
  if (qos::widescreen::g_in_video) {
    qos::widescreen::DrawVideoPillarboxed(ctx, base);
    return;
  }
  if (qos::widescreen::DrawPlacedVideo(ctx, base)) return;
  if (qos::widescreen::g_in_overlay) qos::widescreen::WidenOverlay(ctx);
  __imp__sub_82570C08(ctx, base);
}

extern "C" REX_FUNC(sub_821C1318) { qos::widescreen::SetUpPlacement(ctx, base); }
extern "C" REX_FUNC(sub_821C1710) { qos::widescreen::ApplyRect(ctx, base); }
extern "C" REX_FUNC(sub_821C1570) { qos::widescreen::ApplyX(ctx, base); }
extern "C" REX_FUNC(sub_82589B08) { qos::widescreen::DisplayMovie(ctx, base); }
extern "C" REX_FUNC(sub_82571E38) { qos::widescreen::QueueMovie(ctx, base); }

extern "C" REX_FUNC(sub_8217CBF0) {
  qos::widescreen::g_in_overlay = qos::widescreen::Wide();
  __imp__sub_8217CBF0(ctx, base);
  qos::widescreen::g_in_overlay = false;
}

extern "C" REX_FUNC(sub_823DA7A0) {
  qos::widescreen::DrawTriangles(ctx, base);
}

extern "C" REX_FUNC(sub_823D8B60) {
  qos::widescreen::BeginMask(ctx, base);
}

extern "C" REX_FUNC(sub_823DAAE8) {
  if (qos::widescreen::t_watch) ++qos::widescreen::t_drawn.draws;
  __imp__sub_823DAAE8(ctx, base);
}
