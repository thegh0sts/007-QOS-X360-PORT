// qosmp - ultrawide (--screen_ratio, native renderer only), as single player's src/widescreen.cpp (see there for how it
// works), at default_mp.xex's addresses (24 Dec, from the decrypted image). The engine's functions are the same ones,
// instruction for instruction, except the script overlays' (sub_821832C8) and the HUD placement's (a splitscreen scale):
//   display setup sub_824C20C8 (sp sub_8256F478), video config sub_824C1D60 (sp sub_8256F110) at 0x8518DDD8,
//   R_AddCmdDrawStretchPic sub_824C38A0 (sp sub_82570C08), placement setup sub_821E0780, rect sub_821E0BB8, x
//   sub_821E09D8 (sp sub_821C1318, sub_821C1710, sub_821C1570), movie display sub_824E3980 and queue sub_824C4A58 (sp
//   sub_82589B08, sub_82571E38), viewport sub_824E7DF8 (sp sub_82597CE8), Scaleform's triangles sub_82334AE0 and masks
//   sub_82332EA0 (sp sub_823DA7A0, sub_823D8B60).
// The placements are four local clients' (0x83476848, 0x4C each) and two of the whole display (0x83476980, and
// 0x834769D0 without a safe area).
//
// Different from single player: there is no phone or lockpick, no full-screen video of the engine's own (sp
// sub_82566A48) and no pause. The menus of a match ('cm_ig': the UI key catcher is set) are drawn over the running
// game, so their sides aren't filled black; their full-width shapes go on to the display's edges like the main menu's.
// (The options and class menus and the scoreboard aren't movies: see WidenBar.)
// So does what the sniper scope's movie ('cm_ig_scope') draws up to its edges.

#include "generated/default/qosmp_pch.h"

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
                    "Ultrawide: the menus' background videos and the loading pictures go on to the display's edges, mirrored and darker "
                    "(off: black sides)");

REX_EXTERN(__imp__sub_824C20C8);  // display setup query (r3 = struct to fill)
REX_EXTERN(__imp__sub_824C1D60);  // video config from that struct
REX_EXTERN(__imp__sub_824C38A0);  // R_AddCmdDrawStretchPic
REX_EXTERN(__imp__sub_821E0780);  // ScrPlace setup
REX_EXTERN(__imp__sub_821E0BB8);  // ScrPlace_ApplyRect
REX_EXTERN(__imp__sub_821E09D8);  // ScrPlace_ApplyX
REX_EXTERN(__imp__sub_824E3980);  // displays a Scaleform movie (r3 entry, r4-r7 viewport)
REX_EXTERN(__imp__sub_824E7DF8);  // sets the viewport (r3 D3D device, r4 x y w h, f1 max z, f2 min z)
REX_EXTERN(__imp__sub_824C4A58);  // queues a Scaleform movie's display
REX_EXTERN(__imp__sub_821832C8);  // draws a script overlay (hud element)
REX_EXTERN(__imp__sub_82334AE0);  // Scaleform's renderer: triangles
REX_EXTERN(__imp__sub_82332EA0);  // Scaleform's renderer: begins a mask (r4 0: clears the stencil first)

namespace qosmp::widescreen {

namespace {
constexpr uint32_t kWidth = 1280, kHeight = 720, kSceneHeight = 608;
constexpr uint32_t kVidConfig = 0x8518DDD8;
constexpr uint32_t kWhiteMaterial = 0x8518C298 + 6544;
constexpr uint32_t kCinematicMaterial = 0x8518C298 + 6680;
constexpr uint32_t kVideoName = 0x854FFF78 + 256;       // the video that's playing
constexpr uint32_t kKeyCatchers = 0x82C3A1D8 + 4;       // local client 0 (menu_keys.cpp)
constexpr uint32_t kKeyCatchUi = 0x10;
constexpr uint32_t kDevice = 0x85516338;                // the renderer's D3D device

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

std::atomic<int64_t> g_sides_at{0};  // when a menu's video was last drawn with its sides, in ms

int64_t Now() {
  return std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now().time_since_epoch())
      .count();
}
bool VideoSides() { return Now() - g_sides_at.load(std::memory_order_relaxed) < 100; }
std::atomic<int64_t> g_menu_at{0};   // when a match's menu was last queued, in ms
thread_local bool t_watch = false;     // the movie being displayed (render thread) is a menu's or the scope's
// Its shapes go on to the display's edges: the main menu's while its video does, a match's menu's while it's open.
thread_local bool t_extend = false;
thread_local uint32_t t_movie[4] = {};  // where: x, y, w, h

constexpr uint32_t kPlacements[] = {0x83476848, 0x83476894, 0x834768E0, 0x8347692C, 0x83476980, 0x834769D0};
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
  if (!Wide() || !known || ctx.f1.f64 != 0.0 || h != double(Height()) || !(w > box_w + 2.0)) {
    __imp__sub_821E0780(ctx, base);
    return;
  }
  const double x = (w - box_w) / 2.0;
  uint8_t* s = base + p;
  // The safe area (sub_821E0650) is measured from the display's edges, so set up for the box its side margins come out
  // as 0, and from the box's own left edge, so elements aligned left or right (ammo, stance) were drawn at the
  // display's left edge (23 Dec). Take the margin from a full-width set-up instead, in proportion.
  const PPCContext saved = ctx;
  __imp__sub_821E0780(ctx, base);
  const double margin = double(LoadBEFloat(s + 52)) * box_w / w;
  ctx = saved;
  ctx.f1.f64 = x, ctx.f3.f64 = box_w;
  __imp__sub_821E0780(ctx, base);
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
  static int logged = 0;  // each placement
  if (logged < 6) {
    ++logged;
    REXLOG_INFO("widescreen: HUD in the middle {}x{} of {} (from x {}, side margin {:.1f})", box_w, h, w, x, margin);
  }
}

// After the original: full-width (alignment 4) rects into the 16:9 area unless they span the whole virtual width.
void ApplyRect(PPCContext& ctx, uint8_t* base) {
  const uint32_t p = ctx.r3.u32, px = ctx.r4.u32, pw = ctx.r6.u32, horz = ctx.r8.u32;
  const bool fix = horz == 4 && Boxed(p) && px && pw;
  const float vx = fix ? LoadBEFloat(base + px) : 0.0f, vw = fix ? LoadBEFloat(base + pw) : 0.0f;
  __imp__sub_821E0BB8(ctx, base);
  if (!fix) return;
  const bool whole = vx <= 0.5f && vx + vw >= 639.5f;
  const float scale = (whole ? g_full_w : g_full_w - 2.0f * g_box_x) / 640.0f;
  StoreBEFloat(base + px, vx * scale + (whole ? 0.0f : g_box_x));
  StoreBEFloat(base + pw, vw * scale);
}

void ApplyX(PPCContext& ctx, uint8_t* base) {
  const bool fix = ctx.r5.u32 == 4 && Boxed(ctx.r3.u32);
  __imp__sub_821E09D8(ctx, base);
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
  __imp__sub_824E7DF8(ctx, base);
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
  const bool menu = std::strncmp(name, "cm_ig", 6) == 0, scope = std::strncmp(name, "cm_ig_scope", 12) == 0;
  t_watch = Wide() && REXCVAR_GET(menu_video_sides) && (menu || scope || std::strncmp(name, "cmfrontend", 11) == 0);
  t_movie[0] = ctx.r4.u32, t_movie[1] = ctx.r5.u32, t_movie[2] = ctx.r6.u32, t_movie[3] = ctx.r7.u32;
  t_extend = t_watch && (scope || (menu ? Now() - g_menu_at < 100 : VideoSides()));
  __imp__sub_824E3980(ctx, base);
  t_watch = false;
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
  __imp__sub_824C38A0(ctx, base);
  ctx = saved;
}

// The movie's rect (f1-f4) is the 16:9 area by now, a hair under 160 after the float sums, and gets cut to whole pixels:
// rounded here.
void QueueMovie(PPCContext& ctx, uint8_t* base) {
  if (Wide()) {
    if (ctx.r4.u32 == 0) ctx.f1.f64 = std::round(ctx.f1.f64), ctx.f3.f64 = std::round(ctx.f3.f64);
    if ((LoadBE32(base + kKeyCatchers) & kKeyCatchUi) != 0 &&
        std::strncmp(reinterpret_cast<const char*>(base + ctx.r3.u32), "cm_ig", 6) == 0)
      g_menu_at = Now();
  }
  __imp__sub_824C4A58(ctx, base);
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

enum class Widen { kNo, kPlain, kEdge };
struct Edge {  // a rectangle of a menu that ends at the picture's edge (kEdge)
  bool left = false, right = false, picture = false;
  float x0 = 0.0f, x1 = 0.0f;
};
thread_local Edge t_edge;

// Whether it's one of those: wide enough, on the stage, and it reaches one of the sides.
bool ReachesEdge(float x0, float x1, float y0, float y1, float area, bool picture) {
  constexpr float kAt = 0.98f, kWide = 0.3f;  // of -1..1 (the menus here sit 8 of 1280 to the right: the orange bar)
  if (x0 > 1.0f - kWide / 2.0f || x1 < -1.0f + kWide / 2.0f || y0 > 1.0f || y1 < -1.0f) return false;
  if (x1 - x0 < kWide || !(area > 0.9f * (x1 - x0) * (y1 - y0))) return false;
  t_edge = {x0 < -kAt, x1 > kAt, picture, x0, x1};
  return t_edge.left || t_edge.right;
}

// Whether a triangle draw goes over the whole display (kPlain: a plain rectangle over all of the picture) or on to its
// edges (kEdge).
Widen WatchTriangles(const PPCContext& ctx, const uint8_t* base) {
  constexpr uint32_t kFew = 64;  // it can be a rectangle
  if (!t_extend || ctx.r6.u32 > kFew || ctx.r8.u32 > kFew) return Widen::kNo;
  const uint8_t* renderer = base + ctx.r3.u32;
  const uint8_t* fill = renderer + 8620;
  const uint32_t vertices = LoadBE32(renderer + 328), format = LoadBE32(renderer + 336);
  if (!vertices || (format != 1 && format != 3 && format != 4)) return Widen::kNo;
  const uint32_t stride = format == 3 ? 8 : format == 4 ? 12 : 4;
  float m[6], v[6];
  for (int i = 0; i < 6; ++i) m[i] = LoadBEFloat(renderer + 252 + i * 4), v[i] = LoadBEFloat(renderer + 228 + i * 4);
  const uint8_t* at = base + vertices + (ctx.r4.u32 + ctx.r5.u32) * stride;
  const uint32_t count = ctx.r6.u32;
  float x0 = 9.0f, x1 = -9.0f, y0 = 9.0f, y1 = -9.0f, points[kFew * 2];
  for (uint32_t i = 0; i < count; ++i, at += stride) {
    const float x = int16_t(at[0] << 8 | at[1]), y = int16_t(at[2] << 8 | at[3]);
    const float px = m[0] * x + m[1] * y + m[2], py = m[3] * x + m[4] * y + m[5];
    const float sx = v[0] * px + v[1] * py + v[2], sy = v[3] * px + v[4] * py + v[5];
    points[i * 2] = sx, points[i * 2 + 1] = sy;
    x0 = std::min(x0, sx), x1 = std::max(x1, sx), y0 = std::min(y0, sy), y1 = std::max(y1, sy);
  }
  const bool picture = LoadBE32(fill) != 1 && LoadBE32(fill + 44) != 0;
  const float area = Area(ctx, base, points, count);
  const bool covers = x0 < -0.95f && x1 > 0.95f && y0 < -0.95f && y1 > 0.95f;
  if (covers && !picture) return area > 3.6f ? Widen::kPlain : Widen::kNo;
  return ReachesEdge(x0, x1, y0, y1, area, picture) ? Widen::kEdge : Widen::kNo;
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
  __imp__sub_82334AE0(ctx, base);
  std::memcpy(view, kept, sizeof(kept));
  ctx = saved;
  SetViewport(ctx, base, device, t_movie[0], t_movie[1], t_movie[2], t_movie[3]);
}

void DrawToEdge(PPCContext& ctx, uint8_t* base, uint32_t device) {
  const Edge e = t_edge;
  const float left = float(t_movie[0]), width = float(t_movie[2]);
  const uint32_t right_at = t_movie[0] + t_movie[2];
  static int logged = 0;
  if (logged < 40) {
    ++logged;
    REXLOG_INFO("widescreen: menu {} {:.3f} to {:.3f} carried to the {}", e.picture ? "picture" : "shape", e.x0, e.x1,
                e.left && e.right ? "sides" : e.left ? "left" : "right");
  }
  if (!e.picture) {
    constexpr float kPast = 1.005f;  // its edges are smoothed too: outside the display
    // The movie's x in the display's -1..1, then the ends that reach the picture's edge out to the display's.
    const float unit = width / float(kWidth), middle = (2.0f * left + width) / float(kWidth) - 1.0f;
    const float from = middle + unit * e.x0, to = middle + unit * e.x1;
    const float new_from = e.left ? std::min(-kPast, from) : from, new_to = e.right ? std::max(kPast, to) : to;
    const float scale = (new_to - new_from) / (e.x1 - e.x0);
    DrawMoved(ctx, base, device, 0, kWidth, scale, new_from - scale * e.x0);
    return;
  }
  // The picture up to a whole pixel just inside its (smoothed) edge, and from there on mirrored, twice as wide: each in
  // a viewport of its own, so there's neither a gap (a dark line, 24 Dec) nor a pixel drawn twice.
  const PPCContext saved = ctx;
  auto at = [&](float x) { return left + (std::clamp(x, -1.0f, 1.0f) + 1.0f) / 2.0f * width; };
  auto draw = [&](uint32_t from, uint32_t to, float scale, float move) {  // x in pixels: scale * x + move
    if (to <= from) return;
    ctx = saved;
    const float w = float(to - from);
    DrawMoved(ctx, base, device, from, to - from, scale * width / w,
              2.0f * (scale * (left + width / 2.0f) + move - float(from)) / w - 1.0f);
  };
  constexpr float kStretch = 2.0f;
  uint32_t from = t_movie[0], to = right_at;
  if (e.left) {
    from = uint32_t(std::ceil(at(e.x0))) + 1;
    draw(0, from, -kStretch, (1.0f + kStretch) * float(from));
  }
  if (e.right) {
    to = uint32_t(std::floor(at(e.x1))) - 1;
    draw(to, kWidth, -kStretch, (1.0f + kStretch) * float(to));
  }
  draw(from, to, 1.0f, 0.0f);
}

void DrawTriangles(PPCContext& ctx, uint8_t* base) {
  const Widen widen = t_watch ? WatchTriangles(ctx, base) : Widen::kNo;
  const uint32_t device = widen != Widen::kNo ? LoadBE32(base + kDevice) : 0;
  if (!device) {
    __imp__sub_82334AE0(ctx, base);
    return;
  }
  if (widen == Widen::kEdge) {
    DrawToEdge(ctx, base, device);
    return;
  }
  SetViewport(ctx, base, device, 0, 0, kWidth, Height());
  __imp__sub_82334AE0(ctx, base);
  SetViewport(ctx, base, device, t_movie[0], t_movie[1], t_movie[2], t_movie[3]);
}

void BeginMask(PPCContext& ctx, uint8_t* base) {
  const uint32_t device = t_extend && ctx.r4.u32 == 0 ? LoadBE32(base + kDevice) : 0;
  if (device) SetViewport(ctx, base, device, 0, 0, kWidth, Height());
  __imp__sub_82332EA0(ctx, base);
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

// The menus of a match and the scoreboard are the engine's own (menudef) and mostly full-width. The rest goes to the
// display's edges here (user, 24 Dec), by what's drawn, so text and buttons stay where they are:
// - the scoreboard's lower lines, as wide as the 16:9 area but placed from the safe area, so they start left of it;
// - the dark panels, with the strips and lines across them: in common_mp.ff the menus' are at x 48, 544 to 546 wide of
//   the 640x480 screen (options, equipment, end of the round), the scoreboard's 483 wide around the middle;
// - the banners behind the scoreboard's column headings, one a team: 480x36, placed by ui_sb_headerxpos;
// - the loading screen's dark bands ('connect' in code_post_gfx_mp.ff), 896 wide around the middle.
void WidenBar(PPCContext& ctx) {
  if (g_box_x <= 0.0f) return;
  const double x = ctx.f1.f64, w = ctx.f3.f64, h = ctx.f4.f64, box_w = g_full_w - 2.0f * g_box_x;
  const double unit = Height() / 480.0, middle = g_full_w / 2.0;
  auto is = [&](double vx, double vw, double by) {  // x from the middle, in virtual units
    return std::abs(x - (middle + vx * unit)) < 1.5 && std::abs(w - vw * unit) < by * unit;
  };
  const bool line = h <= Height() * 0.2 && std::abs(w - box_w) <= box_w * 0.02 && std::abs(x - g_box_x) <= 40.0;
  const bool heading = h <= 38.0 * unit && std::abs(w - 480.0 * unit) < 2.0 * unit &&
                       std::abs(x - (middle - 241.0 * unit)) < 6.0 * unit;
  const bool band = h <= Height() * 0.2 && is(-448.0, 896.0, 2.5);
  if (!line && !heading && !band && !is(48.0 - 320.0, 545.0, 2.5) && !is(-242.0, 483.0, 2.5)) return;
  static int logged = 0;
  if (logged < 24) {
    ++logged;
    REXLOG_INFO("widescreen: {} at {:.1f},{:.1f} {:.1f}x{:.1f} drawn over the display's width",
                line ? "bar" : heading ? "heading" : band ? "band" : "panel",
                x, ctx.f2.f64, w, h);
  }
  ctx.f1.f64 = 0.0;
  ctx.f3.f64 = g_full_w;
}

// A menu's background video is playing (and goes to the display's edges).
bool MenuVideo(const uint8_t* base) {
  const char* name = reinterpret_cast<const char*>(base + kVideoName);
  return REXCVAR_GET(menu_video_sides) &&
         (std::strncmp(name, "bink_bkg_loop", 13) == 0 || std::strncmp(name, "bink_ig_bkg_loop", 16) == 0);
}

// A menu's video or the loading screen's picture (the call's stretch pic): in the middle, from x and w wide, and
// mirrored beyond both edges, under black that gets stronger towards the display's edge.
void DrawWithSides(PPCContext& ctx, uint8_t* base, double x, double w, double full, const char* name) {
  constexpr double kStep = 8.0;
  constexpr float kDarkest = 0.75f;
  const PPCContext saved = ctx;
  const double s0 = ctx.f5.f64, s1 = ctx.f7.f64;
  auto part = [&](double px, double pw, double from, double to) {
    ctx = saved;
    ctx.f1.f64 = px, ctx.f3.f64 = pw, ctx.f5.f64 = double(float(from)), ctx.f7.f64 = double(float(to));
    __imp__sub_824C38A0(ctx, base);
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
  static std::string logged;
  if (logged != std::string(name, strnlen(name, 63))) {
    logged.assign(name, strnlen(name, 63));
    REXLOG_INFO("widescreen: {} with its sides, {}+{} of {}, picture {:.3f} to {:.3f}", logged, left,
                right - left, full, s0, s1);
  }
}

// A menu's video placed on the 16:9 area. False: not that.
bool DrawPlacedVideo(PPCContext& ctx, uint8_t* base) {
  if (g_box_x <= 0.0f || !MenuVideo(base)) return false;
  const double box_w = g_full_w - 2.0f * g_box_x;
  if (ctx.f1.f64 > g_box_x + 2.0 || ctx.f1.f64 + ctx.f3.f64 < g_box_x + box_w - 2.0) return false;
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
  DrawWithSides(ctx, base, g_box_x, box_w, g_full_w, reinterpret_cast<const char*>(base + kVideoName));
  g_sides_at = Now();
  return true;
}

// The loading screen's picture of the map ('connect': -107, 0, 853.4x480; the lines across it are in the picture, so
// they go on to the edges with it). False: not that.
bool DrawLoadingPicture(PPCContext& ctx, uint8_t* base) {
  if (g_box_x <= 0.0f || !REXCVAR_GET(menu_video_sides) || ctx.f4.f64 < Height() - 4.0) return false;
  const double x = ctx.f1.f64, w = ctx.f3.f64, box_w = g_full_w - 2.0f * g_box_x;
  if (std::abs(x - g_box_x) > 4.0 || std::abs(w - box_w) > 8.0) return false;
  const uint32_t material = LoadBE32(base + ctx.r1.u32 + 92);
  const uint32_t name = material ? LoadBE32(base + material) : 0;
  if (!name) return false;
  const char* text = reinterpret_cast<const char*>(base + name);
  if (*text == ',') ++text;  // a reference to another fastfile's
  if (std::strncmp(text, "$levelbriefing", 15) != 0) return false;
  DrawWithSides(ctx, base, x, w, g_full_w, text);
  return true;
}

}  // namespace qosmp::widescreen

extern "C" REX_FUNC(sub_824C20C8) {
  const uint32_t out = ctx.r3.u32;
  __imp__sub_824C20C8(ctx, base);
  if (out) qosmp::widescreen::FixDisplaySetup(base + out);
}

extern "C" REX_FUNC(sub_824C1D60) {
  __imp__sub_824C1D60(ctx, base);
  qosmp::widescreen::FixVidConfig(base);
}

extern "C" REX_FUNC(sub_824C38A0) {
  if (qosmp::widescreen::DrawPlacedVideo(ctx, base) || qosmp::widescreen::DrawLoadingPicture(ctx, base)) return;
  if (qosmp::widescreen::g_in_overlay) qosmp::widescreen::WidenOverlay(ctx);
  else qosmp::widescreen::WidenBar(ctx);
  __imp__sub_824C38A0(ctx, base);
}

extern "C" REX_FUNC(sub_821E0780) { qosmp::widescreen::SetUpPlacement(ctx, base); }
extern "C" REX_FUNC(sub_821E0BB8) { qosmp::widescreen::ApplyRect(ctx, base); }
extern "C" REX_FUNC(sub_821E09D8) { qosmp::widescreen::ApplyX(ctx, base); }
extern "C" REX_FUNC(sub_824E3980) { qosmp::widescreen::DisplayMovie(ctx, base); }
extern "C" REX_FUNC(sub_824C4A58) { qosmp::widescreen::QueueMovie(ctx, base); }

extern "C" REX_FUNC(sub_821832C8) {
  qosmp::widescreen::g_in_overlay = qosmp::widescreen::Wide();
  __imp__sub_821832C8(ctx, base);
  qosmp::widescreen::g_in_overlay = false;
}

extern "C" REX_FUNC(sub_82334AE0) {
  qosmp::widescreen::DrawTriangles(ctx, base);
}

extern "C" REX_FUNC(sub_82332EA0) {
  qosmp::widescreen::BeginMask(ctx, base);
}
