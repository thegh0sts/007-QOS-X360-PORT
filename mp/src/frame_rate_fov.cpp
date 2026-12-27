// qosmp - frame rate (--mp_frame_rate, 20 to 1000, 0 = no cap) and field of view (--mp_fov, 65-110), as single player's
// src/fps_unlock.cpp
// and src/fov.cpp (see there), at default_mp.xex's addresses (24 Nov, from the decrypted image): Com_Frame
// sub_8225E8B8 (single player sub_8229B7C0; same frame wait on com_maxfps, registered at 30, the dvar pointer at
// 0x83A678D0), Dvar_RegisterInt sub_822BBEB8 (sp sub_822E4188), Dvar_RegisterFloat sub_822BBF00 (sp sub_822E41D0;
// cg_fov registered at 0x82184F20), D3D swap packet sub_820F2188 (the same address and code as single player's,
// presentation interval at device + 13596). Multiplayer's own --mp_fov since 0.3.0 (was single player's --fov), so the launcher
// gives both the same.
//
// Above 60 (6 Dec, for 0.3.0, experimental; was held at 60 until then): as single player, the frame loop's r_vsync
// wait is held off (r_vsync, bool, pointer at 0x8518BECC: single player's 0x84055C2C with the same shift as the other
// r_ dvars) and the swap is passed D3DPRESENT_INTERVAL_IMMEDIATE. Not known yet: whether movement (jump height, speed)
// changes with the frame rate here, as it does in some Call of Duty 4 engine games, which would matter between
// players at different rates.

#include "generated/default/qosmp_pch.h"

namespace qosmp::menu_keys {
void OnFrame(uint8_t* base);  // menu_keys.cpp: Esc goes back in menus
}  // namespace qosmp::menu_keys
namespace qosmp::relaunch {
void OnFrame(PPCContext& ctx, uint8_t* base);  // relaunch_log.cpp: --test_sys_error
}  // namespace qosmp::relaunch
namespace qosmp::achievements {
void OnFrame();  // achievements.cpp: saves System Link's totals
}  // namespace qosmp::achievements
namespace qosmp::dlc {
void OnFrame(PPCContext& ctx, uint8_t* base);  // dlc_content.cpp: loads the map pack's names and pictures
}  // namespace qosmp::dlc

namespace qos::dof {
void OnFrame(uint8_t* base, uint32_t dvar_pointer);  // ../src/dof.cpp: depth of field on or off (--depth_of_field)
}  // namespace qos::dof
namespace qos::motion_blur {
void OnFrame(uint8_t* base, uint32_t dvar_pointer);  // ../src/motion_blur.cpp: motion blur override (--motion_blur)
}  // namespace qos::motion_blur
namespace qos::lod {
void OnFrame(uint8_t* base, uint32_t dvar_pointer, double fov);  // ../src/lod.cpp: detail distance (--lod_scale)
}  // namespace qos::lod
namespace qos::shadows {
void OnFrame(uint8_t* base, uint32_t sample_size_pointer, uint32_t fast_pointer);  // ../src/shadows.cpp
}  // namespace qos::shadows

namespace qos::pad_prompts {
void Update();  // ../src/pad_prompts.cpp: which button pictures the renderer shows
}  // namespace qos::pad_prompts

#include <atomic>
#include <cstdint>
#include <cstring>

#include "discord_presence.h"  // single player's src/

#include <rex/cvar.h>
#include <rex/logging.h>

// Multiplayer's own field of view since 0.3.0 (user, 6 Dec: the launcher's Multiplayer tab), as its frame rate.
REXCVAR_DEFINE_DOUBLE(mp_fov, 65.0, "Game", "Multiplayer field of view in degrees, 65 to 110: 65 is the original")
    .range(65.0, 110.0);

REX_EXTERN(__imp__sub_822BBF00);  // Dvar_RegisterFloat

namespace {

constexpr float kGameFov = 65.0f;
std::atomic<uint32_t> g_cg_fov{0};  // guest address of the cg_fov dvar, 0 until registered

float Fov() {
  const double fov = REXCVAR_GET(mp_fov);
  return float(fov < 65.0 ? 65.0 : fov > 110.0 ? 110.0 : fov);
}

uint32_t Bits(float f) {
  uint32_t u;
  std::memcpy(&u, &f, 4);
  return u;
}

}  // namespace

namespace qosmp::fov {

// Called at the start of every frame (fps_unlock.cpp's Com_Frame hook).
void OnFrame(uint8_t* base) {
  const uint32_t dvar = g_cg_fov.load();
  if (!dvar) return;
  const float fov = Fov();
  if (fov == kGameFov) return;
  uint8_t* p = base + dvar + 12;
  const uint32_t current = uint32_t(p[0]) << 24 | uint32_t(p[1]) << 16 | uint32_t(p[2]) << 8 | p[3];
  if (current != Bits(kGameFov)) return;
  const uint32_t v = Bits(fov);
  p[0] = uint8_t(v >> 24), p[1] = uint8_t(v >> 16), p[2] = uint8_t(v >> 8), p[3] = uint8_t(v);
  static int logged = 0;
  if (logged < 4) {
    ++logged;
    REXLOG_INFO("fov: cg_fov back at 65, set to {}", fov);
  }
}

}  // namespace qosmp::fov

extern "C" REX_FUNC(sub_822BBF00) {
  const char* name = reinterpret_cast<const char*>(base + ctx.r3.u32);
  const bool cg_fov = std::strcmp(name, "cg_fov") == 0;
  if (cg_fov) {
    ctx.f1.f64 = double(Fov());
    REXLOG_INFO("fov: cg_fov default {} (the game's is 65)", Fov());
  }
  __imp__sub_822BBF00(ctx, base);
  if (cg_fov) g_cg_fov.store(ctx.r3.u32);
}


// Multiplayer's own frame rate since 0.3.0 (the launcher's Multiplayer tab), so single player can run above 60
// without multiplayer and the other way round. Until then the two shared --frame_rate, held at 60 here; a frame_rate
// left in qosmp.toml is now ignored.
REXCVAR_DEFINE_INT32(mp_frame_rate, 30, "Game",
                     "Multiplayer frame rate cap (com_maxfps), 20 to 1000, 0 = no cap: 30 is the original, 60 is "
                     "smoother (above 60 is experimental)")
    .range(0, 1000);

REX_EXTERN(__imp__sub_822BBEB8);  // Dvar_RegisterInt
REX_EXTERN(__imp__sub_8225E8B8);  // Com_Frame
REX_EXTERN(__imp__sub_820F2188);  // D3D: writes the swap packet (presentation interval at device + 13596)


namespace {

std::atomic<uint32_t> g_maxfps{0};  // guest address of the com_maxfps dvar, 0 until registered

int32_t FrameRate() {
  const int32_t fps = REXCVAR_GET(mp_frame_rate);
  if (fps == 0) return 1000;  // no cap: com_maxfps's registered maximum
  return fps < 20 ? 20 : fps > 1000 ? 1000 : fps;
}

constexpr uint32_t kRVsyncPointer = 0x8518BECC;     // r_vsync (bool)
constexpr uint32_t kPresentImmediate = 0x80000000;  // D3DPRESENT_INTERVAL_IMMEDIATE

uint32_t LoadBE32(const uint8_t* p) { return uint32_t(p[0]) << 24 | uint32_t(p[1]) << 16 | uint32_t(p[2]) << 8 | p[3]; }
void StoreBE32(uint8_t* p, uint32_t v) { p[0] = uint8_t(v >> 24), p[1] = uint8_t(v >> 16), p[2] = uint8_t(v >> 8), p[3] = uint8_t(v); }

}  // namespace

extern "C" REX_FUNC(sub_822BBEB8) {
  const char* name = reinterpret_cast<const char*>(base + ctx.r3.u32);
  const bool maxfps = std::strcmp(name, "com_maxfps") == 0;
  if (maxfps) {
    const int32_t fps = FrameRate();
    ctx.r4.u64 = uint32_t(fps);
    REXLOG_INFO("frame rate: com_maxfps default {} (the game's is 30)", fps);
  }
  __imp__sub_822BBEB8(ctx, base);
  if (maxfps) g_maxfps.store(ctx.r3.u32);
}

extern "C" REX_FUNC(sub_8225E8B8) {
  qos::discord::Frame(-1);  // Discord (src/discord_presence.cpp); multiplayer has no difficulty
  if (const uint32_t dvar = g_maxfps.load()) {
    const int32_t fps = FrameRate();
    uint8_t* value = base + dvar + 12;
    if (int32_t(LoadBE32(value)) != fps) {
      static int logged = 0;
      if (logged < 4) {
        ++logged;
        REXLOG_INFO("frame rate: com_maxfps was {}, set to {}", int32_t(LoadBE32(value)), fps);
      }
      StoreBE32(value, uint32_t(fps));
    }
  }
  if (FrameRate() > 60) {  // no refresh wait in the frame loop
    if (const uint32_t vsync = LoadBE32(base + kRVsyncPointer)) {
      uint8_t* on = base + vsync + 12;
      if (*on) {
        static int logged = 0;
        if (logged < 2) {
          ++logged;
          REXLOG_INFO("frame rate: r_vsync held at 0 (above 60)");
        }
        *on = 0;
      }
    }
  }
  qosmp::fov::OnFrame(base);
  qosmp::menu_keys::OnFrame(base);
  qos::pad_prompts::Update();
  qos::dof::OnFrame(base, 0x8518C0E0);  // r_dof_enable
  qos::motion_blur::OnFrame(base, 0x8518C260);  // r_motionblur_enable
  qos::lod::OnFrame(base, 0x8518BF18, REXCVAR_GET(mp_fov));  // r_lodScale, at multiplayer's own field of view
  qos::shadows::OnFrame(base, 0x8518C0FC, 0x8518C038);  // sm_sunSampleSizeNear, sm_fastSunShadow
  qosmp::dlc::OnFrame(ctx, base);
  qosmp::relaunch::OnFrame(ctx, base);
  qosmp::achievements::OnFrame();
  __imp__sub_8225E8B8(ctx, base);
}

extern "C" REX_FUNC(sub_820F2188) {
  const uint32_t field = ctx.r3.u32 + 13596;
  const uint32_t interval = LoadBE32(base + field);
  static bool logged = false;
  if (!logged) {
    logged = true;
    REXLOG_INFO("frame rate: D3D presentation interval {} (1 = every vblank, 2 = every second one)", interval);
    // On, the runtime's vblank is a 60 Hz timer of its own and a late frame waits for its next tick (17 ms -> 33).
    REXLOG_INFO("frame rate: the runtime's vblank timer {}", rex::cvar::Query<bool>("vsync")
                                                                 ? "at 60 Hz (--vsync=true): late frames wait for its next tick"
                                                                 : "off (--vsync=false): late frames show at once");
  }
  if (FrameRate() > 60 && interval != kPresentImmediate) {  // no vblank wait at the swap
    static bool logged_immediate = false;
    if (!logged_immediate) {
      logged_immediate = true;
      REXLOG_INFO("frame rate: above 60, swaps passed as immediate (interval {} -> 0x80000000)", interval);
    }
    StoreBE32(base + field, kPresentImmediate);
    __imp__sub_820F2188(ctx, base);
    StoreBE32(base + field, interval);
    return;
  }
  if (interval == 2 && FrameRate() > 30) {
    StoreBE32(base + field, 1);
    __imp__sub_820F2188(ctx, base);
    StoreBE32(base + field, 2);
    return;
  }
  __imp__sub_820F2188(ctx, base);
}
