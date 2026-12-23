// qos - the phone on an ultrawide display (--screen_ratio; user, 24 Dec: a wide phone instead of black sides, and the
// 16:9 picture swapped for it).
//
// The handset round the phone's screens and the lockpick is one 16:9 picture, sp_ig_ob_frame (1024x512, DXT5), that
// ends in the middle of its pad and of its maker's name. On an ultrawide display one as wide as the display is made
// from it once, in memory: the game's own picture in the middle, the pad's other half mirrored from it, and the rest
// from hints/phone_sides.png (tools/make_phone_sides.py, our own art; its layout is described there). widescreen.cpp
// has Scaleform draw the handset with it, over the whole display. Nothing of the game's is changed, and at 16:9 none of
// this is loaded.
//
// The picture is found through its material (+80 its texture table, 12 bytes with the image at +8; the image's D3D
// texture at +4, 52 bytes with the fetch constant at +28). The wide one is a copy of that D3D texture with another
// address, format and size.

#include "generated/default/qos_pch.h"

#include "phone_sides.h"

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <thread>
#include <vector>

#include <rex/filesystem.h>
#include <rex/logging.h>
#include <rex/system/kernel_state.h>
#include <rex/system/xmemory.h>

#include "miniz.h"

REX_EXTERN(__imp__sub_82565398);  // the material with a name (r3)

namespace qos::phone_sides {

namespace {
constexpr uint32_t kDefaultMaterial = 0x841EB5E8 + 6540;
constexpr uint32_t kWidth = 512, kHeight = 1024;            // of our art
constexpr uint32_t kFrameWidth = 1024, kFrameHeight = 512;  // of the game's picture
constexpr uint32_t kWideWidth = 2048, kWideHeight = 1024;   // of the one made from both
constexpr float kPixels = 1024.0f / 720.0f;                 // our art's pixels per unit of the 1280x720 stage
constexpr float kLeft = 224.0f, kRightAt = 324.0f, kRight = (kWidth - kRightAt) / kPixels;
// The pad's place left of the game's picture, and the column it's mirrored about, in units.
constexpr float kPadWidth = 96.0f, kPadTop = 203.0f, kPadBottom = 516.0f, kPadAxis = 48.75f;

std::atomic<uint32_t> g_frame_address{0};  // the handset texture's address (fetch constant word 1, bits 12-31)
std::atomic<uint32_t> g_wide{0};           // the wide D3D texture, once it's made
bool g_started = false;

uint32_t Load(const uint8_t* p) { return uint32_t(p[0]) << 24 | uint32_t(p[1]) << 16 | uint32_t(p[2]) << 8 | p[3]; }
void Store(uint8_t* p, uint32_t v) { p[0] = uint8_t(v >> 24), p[1] = uint8_t(v >> 16), p[2] = uint8_t(v >> 8), p[3] = uint8_t(v); }

// An 8-bit RGBA PNG without interlacing, kWidth x kHeight; empty when it can't be read.
std::vector<uint8_t> LoadPng(const std::filesystem::path& path) {
  std::ifstream file(path, std::ios::binary);
  const std::vector<uint8_t> in((std::istreambuf_iterator<char>(file)), std::istreambuf_iterator<char>());
  if (in.size() < 33 || std::memcmp(in.data() + 12, "IHDR", 4) != 0) return {};
  if (Load(&in[16]) != kWidth || Load(&in[20]) != kHeight || in[24] != 8 || in[25] != 6 || in[28] != 0) return {};
  std::vector<uint8_t> packed;
  for (size_t at = 8; at + 12 <= in.size();) {
    const size_t n = Load(&in[at]);
    if (n > in.size() - at - 12) return {};
    if (std::memcmp(&in[at + 4], "IDAT", 4) == 0) packed.insert(packed.end(), in.begin() + at + 8, in.begin() + at + 8 + n);
    at += n + 12;
  }
  constexpr size_t kRow = kWidth * 4;
  std::vector<uint8_t> raw((kRow + 1) * kHeight), out(kRow * kHeight);
  mz_ulong size = mz_ulong(raw.size());
  if (packed.empty() || mz_uncompress(raw.data(), &size, packed.data(), mz_ulong(packed.size())) != MZ_OK ||
      size != raw.size())
    return {};
  for (size_t y = 0; y < kHeight; ++y) {
    const uint8_t* src = &raw[y * (kRow + 1)];
    uint8_t* dst = &out[y * kRow];
    const int filter = *src++;
    for (size_t x = 0; x < kRow; ++x) {
      const int a = x >= 4 ? dst[x - 4] : 0, b = y ? dst[x - kRow] : 0, c = x >= 4 && y ? dst[x - kRow - 4] : 0;
      int add = 0;
      if (filter == 1) add = a;
      if (filter == 2) add = b;
      if (filter == 3) add = (a + b) / 2;
      if (filter == 4) {
        const int p = a + b - c, pa = std::abs(p - a), pb = std::abs(p - b), pc = std::abs(p - c);
        add = pa <= pb && pa <= pc ? a : pb <= pc ? b : c;
      }
      dst[x] = uint8_t(src[x] + add);
    }
  }
  return out;
}

// Where the GPU keeps block (x, y) of a tiled texture, in bytes; pitch in blocks, 1 << log2 bytes each.
uint32_t TiledOffset(uint32_t x, uint32_t y, uint32_t pitch, uint32_t log2) {
  const uint32_t macro = ((x >> 5) + (y >> 5) * (pitch >> 5)) << (log2 + 7);
  const uint32_t micro = ((x & 7) + ((y & 0xE) << 2)) << log2;
  const uint32_t offset = macro + ((micro & ~0xFu) << 1) + (micro & 0xF) + ((y & 1) << 4);
  return ((offset & ~0x1FFu) << 3) + ((y & 16) << 7) + ((offset & 0x1C0) << 2) +
         (((((y & 8) >> 2) + (x >> 3)) & 3) << 6) + (offset & 0x3F);
}

// The game's picture (DXT5, tiled, bytes swapped in pairs) as RGBA.
std::vector<uint8_t> DecodeFrame(const uint8_t* data) {
  std::vector<uint8_t> out(size_t(kFrameWidth) * kFrameHeight * 4);
  for (uint32_t by = 0; by < kFrameHeight / 4; ++by)
    for (uint32_t bx = 0; bx < kFrameWidth / 4; ++bx) {
      const uint8_t* src = data + TiledOffset(bx, by, kFrameWidth / 4, 4);
      uint8_t b[16];
      for (int i = 0; i < 16; ++i) b[i] = src[i ^ 1];
      int a[8] = {b[0], b[1]};
      for (int i = 2; i < 8; ++i)
        a[i] = a[0] > a[1] ? ((8 - i) * a[0] + (i - 1) * a[1]) / 7 : i < 6 ? ((6 - i) * a[0] + (i - 1) * a[1]) / 5 : i == 6 ? 0 : 255;
      uint64_t alpha = 0;
      for (int i = 0; i < 6; ++i) alpha |= uint64_t(b[2 + i]) << (8 * i);
      int c[4][3];
      for (int i = 0; i < 2; ++i) {
        const int v = b[8 + i * 2] | b[9 + i * 2] << 8;
        c[i][0] = (v >> 11) * 255 / 31, c[i][1] = (v >> 5 & 63) * 255 / 63, c[i][2] = (v & 31) * 255 / 31;
      }
      for (int k = 0; k < 3; ++k) c[2][k] = (2 * c[0][k] + c[1][k]) / 3, c[3][k] = (c[0][k] + 2 * c[1][k]) / 3;
      for (int i = 0; i < 16; ++i) {
        const int* rgb = c[b[12 + i / 4] >> (i % 4 * 2) & 3];
        uint8_t* q = &out[(size_t(by * 4 + i / 4) * kFrameWidth + bx * 4 + i % 4) * 4];
        q[0] = uint8_t(rgb[0]), q[1] = uint8_t(rgb[1]), q[2] = uint8_t(rgb[2]), q[3] = uint8_t(a[alpha >> (3 * i) & 7]);
      }
    }
  return out;
}

// One output column's (or row's) four source pixels and their weights (Catmull-Rom, keeps the picture's sharpness).
struct Taps {
  int at[4];
  float weight[4];
};
Taps TapsFor(float x, int first, int last) {
  const float base = std::floor(x), t = x - base;
  Taps r{{}, {((-t + 2) * t - 1) * t / 2, ((3 * t - 5) * t * t + 2) / 2, ((-3 * t + 4) * t + 1) * t / 2, (t - 1) * t * t / 2}};
  for (int i = 0; i < 4; ++i) r.at[i] = std::clamp(int(base) - 1 + i, first, last);
  return r;
}

// Row y of a picture of ours or the game's, resized down the picture only.
void Row(const std::vector<uint8_t>& image, uint32_t width, const Taps& taps, std::vector<float>& out) {
  out.resize(size_t(width) * 4);
  const uint8_t* rows[4];
  for (int i = 0; i < 4; ++i) rows[i] = &image[size_t(taps.at[i]) * width * 4];
  for (size_t x = 0; x < out.size(); ++x)
    out[x] = rows[0][x] * taps.weight[0] + rows[1][x] * taps.weight[1] + rows[2][x] * taps.weight[2] + rows[3][x] * taps.weight[3];
}

// The wide picture, kWideWidth x kWideHeight RGBA, for a display of width pixels with the 16:9 area at box_x, box_w.
std::vector<uint8_t> Compose(const std::vector<uint8_t>& frame, const std::vector<uint8_t>& sides, float box_x, float box_w,
                             float width) {
  std::vector<uint8_t> out(size_t(kWideWidth) * kWideHeight * 4);
  enum : uint8_t { kBlack, kGame, kArt, kPad };
  struct Column {
    uint8_t part = kBlack;
    Taps game{}, art{};
  };
  std::vector<Column> columns(kWideWidth);
  for (uint32_t i = 0; i < kWideWidth; ++i) {
    const float u = ((i + 0.5f) / kWideWidth * width - box_x) * 1280.0f / box_w;  // units from the game's picture's left
    Column& c = columns[i];
    const auto game = [](float at) { return TapsFor(at * kFrameWidth / 1280.0f - 0.5f, 0, kFrameWidth - 1); };
    if (u >= 0.0f && u < 1280.0f) {
      c.part = kGame, c.game = game(u);
    } else if (u < 0.0f && u >= -kLeft) {
      c.part = u >= -kPadWidth ? kPad : kArt;
      c.game = game(2.0f * kPadAxis - u);
      c.art = TapsFor((u + kLeft) * kPixels - 0.5f, 0, 319);
    } else if (u >= 1280.0f && u < 1280.0f + kRight) {
      c.part = kArt, c.art = TapsFor(kRightAt + (u - 1280.0f) * kPixels - 0.5f, int(kRightAt), int(kWidth) - 1);
    }
  }
  std::vector<float> game_row, art_row;
  for (uint32_t y = 0; y < kWideHeight; ++y) {
    const float v = (y + 0.5f) / kWideHeight;
    const bool pad_row = v * 720.0f >= kPadTop && v * 720.0f < kPadBottom;
    Row(frame, kFrameWidth, TapsFor(v * kFrameHeight - 0.5f, 0, kFrameHeight - 1), game_row);
    Row(sides, kWidth, TapsFor(v * kHeight - 0.5f, 0, kHeight - 1), art_row);
    for (uint32_t x = 0; x < kWideWidth; ++x) {
      const Column& c = columns[x];
      const auto pick = [](const std::vector<float>& row, const Taps& t, int k) {
        float sum = 0.0f;
        for (int i = 0; i < 4; ++i) sum += row[size_t(t.at[i]) * 4 + k] * t.weight[i];
        return std::clamp(sum, 0.0f, 255.0f);
      };
      float rgba[4] = {0.0f, 0.0f, 0.0f, 255.0f};
      if (c.part == kGame) {
        for (int k = 0; k < 4; ++k) rgba[k] = pick(game_row, c.game, k);
      } else if (c.part == kPad && pad_row) {  // the mirrored pad under our shade
        const float shade = pick(art_row, c.art, 3) / 255.0f;
        for (int k = 0; k < 3; ++k) rgba[k] = pick(game_row, c.game, k) * (1.0f - shade);
      } else if (c.part != kBlack) {
        for (int k = 0; k < 3; ++k) rgba[k] = pick(art_row, c.art, k);
      }
      for (int k = 0; k < 4; ++k) out[(size_t(y) * kWideWidth + x) * 4 + k] = uint8_t(rgba[k] + 0.5f);
    }
  }
  return out;
}

// Makes the wide picture and its D3D texture (a thread of its own: some tens of milliseconds, during play).
void Make(uint8_t* base, uint32_t texture, float box_x, float box_w, float width) {
  const auto start = std::chrono::steady_clock::now();
  auto* memory = rex::system::kernel_state()->memory();
  const std::vector<uint8_t> sides = LoadPng(rex::filesystem::GetExecutableFolder() / "hints" / "phone_sides.png");
  if (sides.empty()) {
    REXLOG_WARN("phone sides: hints/phone_sides.png is missing or can't be read; black sides instead");
    return;
  }
  const uint32_t pixels =
      memory->SystemHeapAlloc(kWideWidth * kWideHeight * 4, 4096, rex::memory::kSystemHeapPhysical);
  const uint32_t copy = memory->SystemHeapAlloc(64);
  if (!pixels || !copy) {
    REXLOG_WARN("phone sides: no memory for the wide picture; black sides instead");
    return;
  }
  const auto frame = DecodeFrame(memory->TranslateVirtual<uint8_t*>(Load(base + texture + 32) & 0xFFFFF000));
  const auto wide = Compose(frame, sides, box_x, box_w, width);
  uint8_t* to = memory->TranslateVirtual<uint8_t*>(pixels);
  for (uint32_t y = 0; y < kWideHeight; ++y)
    for (uint32_t x = 0; x < kWideWidth; ++x) {
      const uint8_t* p = &wide[(size_t(y) * kWideWidth + x) * 4];
      uint8_t* q = to + TiledOffset(x, y, kWideWidth, 2);
      q[0] = p[3], q[1] = p[2], q[2] = p[1], q[3] = p[0];  // big-endian (8 in 32)
    }
  std::memcpy(base + copy, base + texture, 52);
  uint8_t* fetch = base + copy + 28;
  // pitch (in 32s) and tiled; the address, 8 in 32 and k_8_8_8_8; the size; no mips
  Store(fetch, (Load(fetch) & 0x003FFFFF) | (kWideWidth / 32) << 22 | 0x80000000);
  Store(fetch + 4, (Load(fetch + 4) & 0xF00) | (pixels & 0xFFFFF000) | 2 << 6 | 6);
  Store(fetch + 8, (kWideWidth - 1) | (kWideHeight - 1) << 13);
  Store(fetch + 16, Load(fetch + 16) & ~0x3FCu);
  Store(fetch + 20, Load(fetch + 20) & 0xFFF);
  g_wide = copy;
  REXLOG_INFO("phone sides: wide phone made in {} ms (16:9 area {}+{} of {})",
              std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now() - start).count(),
              box_x, box_w, width);
}
}  // namespace

uint32_t FrameAddress() { return g_frame_address.load(std::memory_order_relaxed); }
uint32_t WideTexture() { return g_wide.load(std::memory_order_acquire); }

void Prepare(PPCContext& ctx, uint8_t* base, float box_x, float box_w, float width) {
  const PPCContext saved = ctx;
  ctx.r1.u64 = ctx.r1.u32 - 160;
  Store(base + ctx.r1.u32, saved.r1.u32);
  std::memcpy(base + ctx.r1.u32 + 112, "sp_ig_ob_frame", 15);
  ctx.r3.u64 = ctx.r1.u32 + 112;
  __imp__sub_82565398(ctx, base);
  const uint32_t material = ctx.r3.u32;
  ctx = saved;
  const uint32_t table = material && material != Load(base + kDefaultMaterial) ? Load(base + material + 80) : 0;
  const uint32_t image = table ? Load(base + table + 8) : 0;
  const uint32_t texture = image ? Load(base + image + 4) : 0;
  const uint32_t format = texture ? Load(base + texture + 32) & 0xFF : 0;
  const uint32_t size = texture ? Load(base + texture + 36) & 0x3FFFFFF : 0;
  // DXT5 with its bytes swapped in pairs, tiled
  if (format != (1 << 6 | 20) || size != ((kFrameWidth - 1) | (kFrameHeight - 1) << 13) ||
      !(Load(base + texture + 28) & 0x80000000)) {
    if (!g_started) REXLOG_WARN("phone sides: not the picture expected (material {:08X}, texture {:08X}, format {:02X}, "
                                "size {:08X}); black sides instead", material, texture, format, size);
    g_started = true;
    g_frame_address = 0;
    return;
  }
  g_frame_address = Load(base + texture + 32) & 0xFFFFF000;  // looked up again later: a level load can move it
  if (g_started) return;
  g_started = true;
  std::thread(Make, base, texture, box_x, box_w, width).detach();
}

}  // namespace qos::phone_sides
