// qos - a bigger skinned vertex cache: the first-person gun no longer flickers with Detail distance at Max and a
// long sun shadow range (a player in the Siena rooftop chase, 16-17 Dec).
//
// Each frame the renderer poses (skins) every animated model it draws into a vertex buffer, 32 bytes a vertex:
// sub_82593B38 takes the model's vertices from a frame counter and gives up on the model, which then isn't drawn,
// when the frame's total would pass 0x4B0000 (4.7 MB, lis r11,0x4B; cmplw r3,r11 at 0x82593F00). sub_8257BE88 makes
// two such buffers at start (one per frame in flight, 0x843DE890: 44 bytes each, the used and size words, then
// the vertex buffer header, its data address at +40). The original game never fills it, but with Detail distance at
// 4x or Max (src/lod.cpp, r_lodScale 0.25 or 0) every character is posed at full detail, and with a long sun shadow
// range (src/shadows.cpp) many more of them are drawn into the shadow map too: in a busy spot the frame passes
// 4.7 MB (5.5 MB at the Siena stairwell, 17 Dec), and the models posed last, often the gun and hand, are skipped
// (Detail distance or shadow range alone is fine; both together flicker).
//
// The extra memory comes out of the game's own: at 4x (+28 MB) loading the Casino ran out of memory (Sys_Error "Out of
// memory", 17 Dec; 0.4.3 shipped that), 2x (+9.4 MB) loads it and still holds the stairwell's 5.5 MB. So by default
// (--skin_cache_scale 0) the buffers are only made bigger, 2x, when both settings that fill them are raised; the
// game's settings keep the game's size and memory. Otherwise --skin_cache_scale times (halved while the memory
// can't hold it),
// and a mid-asm hook before the compare (default_functions.toml, qos_skin_cache_limit) puts the new size in r11.
// The hook also logs each new high of a frame's use, so a log shows how close a scene came.

#include "generated/default/qos_pch.h"

#include <algorithm>
#include <atomic>
#include <cstdint>

#include <rex/cvar.h>
#include <rex/logging.h>

REXCVAR_DEFINE_INT32(skin_cache_scale, 0, "Game",
                     "Size of the skinned vertex cache as a multiple of the game's 4.7 MB (1-4; 0: 2 with Detail "
                     "distance above Original and a longer sun shadow range, else 1). Bigger keeps busy scenes from "
                     "skipping models, but takes the game's memory: 4 runs out loading the Casino");
REXCVAR_DECLARE(double, lod_scale);         // lod.cpp: Detail distance (1 the game's, below 1 further)
REXCVAR_DECLARE(double, sun_shadow_range);  // shadows.cpp: the sun shadow range (1 the game's)

REX_EXTERN(sub_822E9A98);  // physical memory allocation (r3 size, r4 alignment shift, r5 protection, r6 ...)
REX_EXTERN(sub_8229A700);  // the game's error (r3 format, r4 code, r5 1, r6 name, r7 size)
REX_EXTERN(sub_82415908);  // vertex buffer header init (r3 size, r4-r6 0, r7 header)
REX_EXTERN(sub_82415DE8);  // vertex buffer header data (r3 header, r4 data)

namespace {

constexpr uint32_t kOriginal = 0x4B0000;
std::atomic<uint32_t> g_size{kOriginal};  // the smaller of the two buffers' sizes
std::atomic<uint32_t> g_peak{0};
std::atomic<bool> g_full_warned{false};

void Store32(uint8_t* base, uint32_t address, uint32_t value) {
  uint8_t* p = base + address;
  p[0] = uint8_t(value >> 24);
  p[1] = uint8_t(value >> 16);
  p[2] = uint8_t(value >> 8);
  p[3] = uint8_t(value);
}

}  // namespace

// The skinned vertex cache's setup, as the game's but with bigger buffers.
extern "C" REX_FUNC(sub_8257BE88) {
  constexpr uint32_t kCaches = 0x843DE890;  // two of {used, size, vertex buffer header (data address at +40)}
  uint32_t smallest = 0;
  for (uint32_t i = 0; i < 2; ++i) {
    const uint32_t header = kCaches + i * 44 + 8;
    uint32_t size = 0, data = 0;
    int32_t wanted = REXCVAR_GET(skin_cache_scale);
    if (wanted <= 0) wanted = REXCVAR_GET(lod_scale) < 1.0 && REXCVAR_GET(sun_shadow_range) > 1.0 ? 2 : 1;
    wanted = std::clamp(wanted, 1, 4);
    for (uint32_t scale = uint32_t(wanted); scale >= 1; scale /= 2) {
      size = kOriginal * scale;
      ctx.r3.u64 = size;
      ctx.r4.u64 = 4;
      ctx.r5.u64 = 0x404;
      ctx.r6.u64 = 1;
      sub_822E9A98(ctx, base);
      data = ctx.r3.u32;
      if (data) break;
      REXLOG_WARN("skinned vertex cache: no room for {} MB", size / (1024 * 1024));
    }
    if (!data) {  // as the game: its error (the original size didn't fit either)
      ctx.r3.u64 = 0x820ABAF4;
      ctx.r4.u64 = 39;
      ctx.r5.u64 = 1;
      ctx.r6.u64 = 0x820ABB20;
      ctx.r7.u64 = kOriginal;
      sub_8229A700(ctx, base);
    }
    Store32(base, header - 8, 0);
    Store32(base, header - 4, size);
    ctx.r3.u64 = size;
    ctx.r4.u64 = 0;
    ctx.r5.u64 = 0;
    ctx.r6.u64 = 0;
    ctx.r7.u64 = header;
    sub_82415908(ctx, base);
    ctx.r3.u64 = header;
    ctx.r4.u64 = data;
    sub_82415DE8(ctx, base);
    Store32(base, header + 32, data);
    if (!smallest || size < smallest) smallest = size;
  }
  g_size = smallest;
  REXLOG_INFO("skinned vertex cache: 2 x {:.1f} MB (the game's {:.1f} MB)", smallest / 1048576.0,
              kOriginal / 1048576.0);
  // The original ends with a call to sub_8254B4E8, an empty function (a lone blr) that the Italian build doesn't even
  // have as a function: left out (calling it broke the Italian and Spanish builds' link, 0.4.3 and 0.4.4).
}

// Mid-asm hook before sub_82593B38's "cmplw r3,r11" (0x82593F04): r3 the frame's use with this model's vertices,
// r11 the limit the game just loaded (0x4B0000).
void qos_skin_cache_limit(PPCRegister& r3, PPCRegister& r11) {
  const uint32_t size = g_size.load(std::memory_order_relaxed);
  r11.u64 = size;
  const uint32_t used = r3.u32;
  uint32_t peak = g_peak.load(std::memory_order_relaxed);
  while (used > peak && used <= 0x7FFFFFFF && !g_peak.compare_exchange_weak(peak, used)) {
  }
  // Each new high, in 512 KB steps.
  if (used > peak && used <= 0x7FFFFFFF && (used >> 19) != (peak >> 19)) {
    REXLOG_INFO("skinned vertex cache: {:.1f} MB used in a frame (the game's {:.1f} MB, now {:.1f} MB)",
                used / 1048576.0, kOriginal / 1048576.0, size / 1048576.0);
  }
  if (used > size && used <= 0x7FFFFFFF && !g_full_warned.exchange(true)) {
    REXLOG_WARN("skinned vertex cache: full ({:.1f} MB needed), a model skipped", used / 1048576.0);
  }
}
