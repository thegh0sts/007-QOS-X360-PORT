// qosmp - multiplayer's achievements in System Link matches (user, 25 Dec).
//
// The game gives them only in public Xbox LIVE matches: the script function giveAchievement() (sub_8221C758, r3 the
// player's entity) does nothing while the dvar systemlink or xblive_privatematch is on. In System Link it now works, but
// not for bots, and only with names the game knows: _globallogic.gsc also gives "7_QUICK_KILLS", which isn't in its
// table (0x8254C288, 36 bytes each: the name, then the number), and an unknown name is an error.
//
// Nine of them need totals (1000 kills, 100 matches...). The scripts keep those as the player's Xbox LIVE statistics and
// count nothing elsewhere (_persistence_util.gsc: statGet, statAdd). In matches that aren't on Xbox LIVE they now count
// those seven totals, but not in the player's statistics, which their rank and money on Xbox LIVE come from: getStat
// (sub_822896F0: r3 client, r4 which) and setStat (sub_82289648, r5 the value) go to a file of ours,
// <user data>/achievements/system-link-totals.txt on the host's PC, a line for each: XUID, which, value.
// (A client_t has the player's userinfo at +0x644, with \xuid\ and \name\.)

#include "generated/default/qosmp_pch.h"

#include <chrono>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <map>
#include <mutex>
#include <string>
#include <utility>

#include <rex/logging.h>

REX_EXTERN(__imp__sub_8221C758);  // giveAchievement()
REX_EXTERN(__imp__sub_82283538);  // a script function's text argument (r3 which)
REX_EXTERN(__imp__sub_822BAFB0);  // a dvar's value as a yes or no (r3 its name)
REX_EXTERN(__imp__sub_822896F0);  // getStat
REX_EXTERN(__imp__sub_82289648);  // setStat

namespace qosmp::achievements {
namespace {
constexpr uint32_t kNames = 0x8254C288, kNameSize = 36;
constexpr uint32_t kClients = 0x83F24A0C, kClientSize = 0xA8794, kIsBot = 0xA6784, kUserinfo = 0x644;

std::mutex g_mutex;
std::filesystem::path g_file;
std::map<std::pair<std::string, uint32_t>, int32_t> g_totals;  // XUID and which
bool g_changed = false;
std::chrono::steady_clock::time_point g_changed_at;
thread_local bool g_giving = false;  // giveAchievement() is running, in a match that isn't on Xbox LIVE

uint32_t LoadBE32(const uint8_t* p) { return uint32_t(p[0]) << 24 | uint32_t(p[1]) << 16 | uint32_t(p[2]) << 8 | p[3]; }

const uint8_t* Client(const uint8_t* base, uint32_t number) {
  const uint32_t first = LoadBE32(base + kClients);
  return first && number < 18 ? base + first + number * kClientSize : nullptr;
}
bool IsBot(const uint8_t* client) { return LoadBE32(client + kIsBot) == 1; }

// A player's XUID as the game has it, 16 hex digits; empty for bots and nobody.
std::string Xuid(const uint8_t* client) {
  if (!client || LoadBE32(client) < 2 || IsBot(client)) return {};
  const char* info = reinterpret_cast<const char*>(client + kUserinfo);
  const std::string text(info, strnlen(info, 1024));
  const size_t at = text.find("\\xuid\\");
  if (at == std::string::npos) return {};
  const std::string xuid = text.substr(at + 6, text.find('\\', at + 6) - (at + 6));
  return xuid.size() <= 16 && xuid.find_first_not_of("0123456789abcdefABCDEF") == std::string::npos ? xuid : std::string();
}

bool Online(PPCContext& ctx, uint8_t* base) {
  const PPCContext saved = ctx;
  ctx.r1.u64 = (ctx.r1.u32 - 256) & ~15u;
  std::strcpy(reinterpret_cast<char*>(base + ctx.r1.u32 + 128), "onlinegame");
  ctx.r3.u64 = ctx.r1.u32 + 128;
  __imp__sub_822BAFB0(ctx, base);
  const bool on = (ctx.r3.u32 & 0xFF) != 0;
  ctx = saved;
  return on;
}

bool Known(const uint8_t* base, const char* name) {
  for (uint32_t at = kNames; base[at]; at += kNameSize)
    if (std::strcmp(reinterpret_cast<const char*>(base + at), name) == 0) return true;
  return false;
}
}  // namespace

// The totals of earlier matches (qosmp_app.h, once the user data folder is known).
void Load(const std::filesystem::path& user_data) {
  std::lock_guard<std::mutex> lock(g_mutex);
  g_file = user_data / "achievements" / "system-link-totals.txt";
  std::ifstream file(g_file);
  std::string xuid;
  uint32_t which;
  int32_t value;
  while (file >> xuid >> which >> value) g_totals[{xuid, which}] = value;
  if (!g_totals.empty()) REXLOG_INFO("achievements: {} totals from earlier System Link matches", g_totals.size());
}

// From Com_Frame (frame_rate_fov.cpp): saves what has changed, two seconds later, whole or not at all.
void OnFrame() {
  std::lock_guard<std::mutex> lock(g_mutex);
  if (!g_changed || g_file.empty() || std::chrono::steady_clock::now() - g_changed_at < std::chrono::seconds(2)) return;
  g_changed = false;
  std::error_code error;
  std::filesystem::create_directories(g_file.parent_path(), error);
  std::filesystem::path part = g_file;
  part += ".new";
  {
    std::ofstream file(part, std::ios::trunc);
    for (const auto& [key, value] : g_totals) file << key.first << ' ' << key.second << ' ' << value << '\n';
    if (!file.flush()) error = std::make_error_code(std::errc::io_error);
  }
  if (!error) std::filesystem::rename(part, g_file, error);
  if (error) REXLOG_WARN("achievements: couldn't save the System Link totals ({})", error.message());
}

// A script's text as it loads (hit_markers.cpp).
void OnScript(const char* name, char* text) {
  if (std::strcmp(name, "maps/mp/gametypes/_persistence_util.gsc") != 0) return;
  if (std::strstr(text, "\nKept(n)")) return;  // done at an earlier map: the text stays in memory
  const size_t room = std::strlen(text);
  std::string now(text);
  // Room for our function: the description at the top goes.
  const size_t from = now.find("/*"), to = now.find("*/", from == std::string::npos ? 0 : from);
  if (from == std::string::npos || to == std::string::npos) return;
  now.erase(from, to + 2 - from);
  auto replace = [&](const char* function, const char* old, const char* put) {
    size_t at = now.find(function);
    if (at != std::string::npos) at = now.find(old, at);
    if (at == std::string::npos) return false;
    now.replace(at, std::strlen(old), put);
    return true;
  };
  const bool found = replace("\nstatGet( dataBlock, dataName )", "!level.onlineGame", "!level.onlineGame&&!Kept(dataName)") &&
                     replace("\nstatAdd( dataBlock, dataName, value )", "!level.rankedMatch", "!level.rankedMatch&&!Kept(dataName)");
  now += "\nKept(n)\n{\n\treturn !level.onlineGame&&(n==\"kills\"||n==\"games_played\"||n==\"money\"||n==\"koth_games_won\"||"
         "n==\"GOLDEN_GUN_KILLS\"||n==\"COVER_KILLS\"||n==\"BLIND_FIRE_KILLS\");\n}\n";
  if (!found || now.size() > room) {
    REXLOG_WARN("achievements: _persistence_util.gsc isn't as expected; System Link counts no totals");
    return;
  }
  std::memset(text, ' ', room);
  std::memcpy(text, now.data(), now.size());
  REXLOG_INFO("achievements: totals count in System Link");
}
}  // namespace qosmp::achievements

using namespace qosmp::achievements;

extern "C" REX_FUNC(sub_8221C758) {
  const uint32_t player = ctx.r3.u32 >> 16;
  if ((ctx.r3.u32 & 0xFFFF) != 0) return __imp__sub_8221C758(ctx, base);
  const uint8_t* client = Client(base, player);
  if (client && IsBot(client)) return;
  const PPCContext saved = ctx;
  ctx.r1.u64 = (ctx.r1.u32 - 256) & ~15u;
  ctx.r3.u64 = 0;
  __imp__sub_82283538(ctx, base);
  const std::string name(ctx.r3.u32 ? reinterpret_cast<const char*>(base + ctx.r3.u32) : "");
  ctx = saved;
  if (!Known(base, name.c_str())) return;
  static std::string last;
  if (const std::string now = name + " for player " + std::to_string(player); now != last) {
    last = now;
    REXLOG_INFO("achievements: {}", now);
  }
  g_giving = !Online(ctx, base);
  __imp__sub_8221C758(ctx, base);
  g_giving = false;
}

extern "C" REX_FUNC(sub_822BAFB0) {
  if (g_giving && ctx.r3.u32) {
    const char* name = reinterpret_cast<const char*>(base + ctx.r3.u32);
    if (std::strcmp(name, "systemlink") == 0 || std::strcmp(name, "xblive_privatematch") == 0) {
      ctx.r3.u64 = 0;
      return;
    }
  }
  __imp__sub_822BAFB0(ctx, base);
}

extern "C" REX_FUNC(sub_822896F0) {
  if (Online(ctx, base)) return __imp__sub_822896F0(ctx, base);
  const std::string xuid = Xuid(Client(base, ctx.r3.u32));
  std::lock_guard<std::mutex> lock(g_mutex);
  const auto total = g_totals.find({xuid, ctx.r4.u32});
  ctx.r3.u64 = xuid.empty() || total == g_totals.end() ? 0 : uint32_t(total->second);
}

extern "C" REX_FUNC(sub_82289648) {
  if (Online(ctx, base)) return __imp__sub_82289648(ctx, base);
  const std::string xuid = Xuid(Client(base, ctx.r3.u32));
  if (xuid.empty()) return;
  std::lock_guard<std::mutex> lock(g_mutex);
  int32_t& total = g_totals[{xuid, ctx.r4.u32}];
  if (total == int32_t(ctx.r5.u32)) return;
  total = int32_t(ctx.r5.u32);
  if (!g_changed) g_changed = true, g_changed_at = std::chrono::steady_clock::now();
}
