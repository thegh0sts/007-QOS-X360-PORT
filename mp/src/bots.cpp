// qosmp - bots to fill the matches this PC hosts (--mp_bots=N; not in online matches), on every map and in every
// mode. They join under names of their own (Name), pick a kit, find their way (the maps have no route data), fight and do
// what the mode is about (Objective, Defuse).
//
// The game still has its developers' test clients (default_mp.xex, from the decrypted image):
// - the script maps/mp/gametypes/_dev.gsc runs in every match and can add test clients (addtestclient()). OnScript puts
//   our own script (kScript) in its place as it loads (hit_markers.cpp has the hook). It and the code here talk through
//   dvars: bots_in (which players are bots), bots_count (how many there should be), bots_kit_N (N's weapon and grenade),
//   bots_even (whether there are two sides, which it keeps as large as each other) and bots_goal (what the mode is
//   about just now).
// - Another person takes a bot's place (Room): SV_DropClient sub_82289C08 (r3 client_t, r4 why, r5 tell it). In a full
//   match that's done as they connect (SV_DirectConnect sub_8228B1B8, r3 and r4 their address: +0x20 of a client_t).
// - SV_AddTestClient sub_8228BAC0 has them join as bot0, bot1...; the name is changed on the way (Rename).
// - SV_BotFrame sub_82290680 calls SV_BotUserMove sub_822904A0 (r3 = client_t) for each, every server frame, which
//   makes a random usercmd and runs it (sub_8228AA60). Replaced by Think.
//     usercmd (44 bytes): +0 time, +4 buttons, +8 weapon (16 bit), +10 a byte for +0x10D4 of the player state, +16
//     angles (3 ints, 65536 a turn, before ps.delta_angles), +28 forward, +30 right (signed bytes), +31 the player
//     type (+0x10CC of the player state). A type that isn't the player's own is taken over and fills the health up; 0
//     is made 1 again every frame, so with 0 here nothing could hurt a bot (user, 25 Dec).
//     client_t: 0xA8794 each from the pointer at 0x83F24A0C; +8 delta message, +16 outgoing sequence, +0x2128C entity.
//     gentity: 0x838B10A0 + n * 0x290, +0x184 gclient. gclient (the player state first): +32 origin, +0x74 delta
//     angles (degrees), +0x80 ground entity (0x3FF: none), +0x2C velocity, +0xF0 weapon,
//     +0xF4 weapon state (7 to 11 reloading), +0x11C view angles, +0x12C view height,
//     +0x3240 session state (0 playing, 1 dead), +0x3310 team (0 none, 1, 2, 3 spectator), +0x33D4 buttons. The
//     gentity's +0x1CC: health. level.time at 0x83983764.
//
// Finding the way: G_TraceCapsule sub_82227AC0 (r3 result, r4 start, r5 mins, r6 maxs, r7 end, r8 entity to pass,
// r9 contents) moves a player-sized shape through the map, as the player's own movement does. From where players
// stand, the ground is walked in steps of kGrid to all four sides (stepping up, jumping, dropping), and what's reached
// is a node; a few milliseconds of it a server frame. Nothing about the maps is stored or shipped.
//     Result: +0 fraction, +4 normal, +0x28 all solid, +0x29 start solid.
//
// Fighting (Fight): a bot sees who is in front of it and not behind anything (SV_SightTrace sub_82295D10, as the
// scripts' sighttracepassed), or anyone in sight just after it's hit; aims after a moment, with an error that gets
// smaller, turns at a person's speed and shoots in bursts through the same buttons as a player. --mp_bots_skill sets how
// well; each bot has habits of its own (Traits). What they do beyond that was learnt from reading Bot Warfare for Call of
// Duty 4 (by INeedGames, github.com/ineedbots/iw3_bot_warfare; ideas, no code): melee up close, watching where somebody
// went out of sight, grenades after them, jumping and crouching in fights, hearing steps, holding a spot for a while.
//
// Weapons: in Classic (the mode "os") everybody starts with a pistol and the rest lies about (user, 25 Dec). Walking
// over one takes it while there's room for another, but changing to it is the player's own game's doing, which a bot
// hasn't: so the weapon in its usercmd is picked here (Choose), by the weapons' own numbers and how far the enemy is.
//     An item on the ground is an entity of type 4 (+4), in use (+0x128), with the weapon at +0x9C and who dropped it at
//     +0xA0. The player state has a bit for each weapon it carries from +0xD84. Weapon definitions: pointers from
//     0x825BA118 (the last one's number at 0x825BAF04); +0 name, +0xAC class, +0xBC slot (0 primary, 4 sidearm, 5 power),
//     +0xC0 how it fires (0 automatic, 1 single shots, 3 bursts), +0x2A0 rounds, +0x2A4 pellets, +0x2B4 damage up to
//     the range at +0x8BC, +0x8B4 from the range at +0x8C0 on, +0x2D4 ms between shots, +0x2F8 ms to reload.
//     Rounds: the player state's +0x584 + 4 * (+0x298 of the definition) in the weapon, +0x184 + 4 * (+0x290) besides.
//
// What a bot knows of the others (Notice): where it last saw or heard each of them, or somebody on its side did. That's
// what it hunts and what it goes by; it looks through the map when it knows of nobody.
//
// Grenades: the usercmd's +12 (16 bit) is the grenade to have ready (+0xEC of the player state, if it's carried); the
// button throws it once it's let go. In flight it's an entity of type 5: weapon at +0xD8, its thrower's number at +0x17C.
// Weapon definition: +0x5D8 speed, +0x5DC speed upwards. A flash or a concussion leaves the player state with when it
// began (+0x1120) and how long it lasts (+0x1124, ms): players' screens show it, and bots act on it here (Dazed).
//
// Apart (user, 25 Dec: "around 2 in such close proximity"): the game brings a side back at one place, one after another (it
// keeps off places the other side has just used, not its own: _spawnlogic.gsc, avoidSpawnReuse), so in the modes where
// that's so our script has bots come back 700 from anybody of theirs (BotSpawn); and a third one next to two goes elsewhere
// (Third).
//
// Ways (Route, Unwelcome): each route has a taste of its own, and in team modes keeps off where others on its side are or
// go; and some go round by the side (Round; user, 25 Dec: most battles were on one side of the map, as the game has teams respawn together).
//
// Ladders (Ladder, Climb): surfaces with the flag 8 that the pmove climbs by itself (sub_8215EA78): walking up to one, facing
// it, starts it (not standing against it: the speed counts); it goes up as long as the stick's forward and gets off at the top (pm_flags, +0xC of the player state, has 8
// meanwhile). Down it's simply the drop beside it: falls hurt from 256 on (bg_fallDamageMinHeight).
//
// Sides (--mp_bots_with, --mp_bots_against; user, 25 Dec): so many bots on the host's side and so many on the other. Each has
// a side of its own, by its number (Axis); our script only sends it there, when it isn't playing or has only just joined (team deathmatch has no warm-up). It mustn't work that out itself:
// its variables got mixed up after the restart at the end of the warm-up, and the whole side changed over (log 065). How good they are (Level) may differ too (--mp_bots_skill_with), and with --mp_bots_skill=4 the ones against
// people get better or worse with every kill and death of theirs (ReadScore).
//
// Types (Type, Traits): soldiers, rushers, flankers, snipers and campers, each with weapons to suit. The last two stay at
// places looked for once the map's known (FindPerches, ChoosePerch) and move on after a while or once they're shot at.
//
// The golden gun (Seeker): most go for it while it's free, and two in three of those for whoever has it.
//
// Helping (Help): whoever on its side has just lost health, person or bot, gets the nearest two who aren't fighting, if few are there.
//
// Cover (TakeCover): hurt, or out of rounds, a bot looks over the ground around it for the nearest place its enemies can't
// see it crouching at, goes there shooting, and comes out when it's well (health is back 5 s after the last hit, by the
// script _healthoverlay.gsc) and loaded. The maps don't mark any.
//
//     Then against the wall that hides it (Shelter; user, 25 Dec), in the game's own cover, which the pmove does for bots
//     as for people (sub_8213CEA8; entering, leaving: sub_82148950): button 0x80000 with some in reach enters it; pulling away from the wall leaves it, or 0x400000;
//     aiming leans out round its end or over it, firing without aiming fires blindly. Player state: +0xFE0 and +0x1068
//     flags (kInCover...), +0x102C the wall's normal, +0x1044 where on it.
//
// Mines (Mines): proximity mines are the one thing in the maps that blows up (no barrels in any of the 12).
//
// --mp_bots_view draws the nodes near the camera and the bots' routes over the picture: after CG_Draw2D sub_821771D8,
// with the camera in cg (0x82851220: +0x51A78 the tangents of half the view's angles, +0x51A80 origin, +0x51A8C axes
// forward, left, up).

#include "generated/default/qosmp_pch.h"

#include <algorithm>
#include <cctype>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <iterator>
#include <mutex>
#include <queue>
#include <random>
#include <string>
#include <string_view>
#include <unordered_map>
#include <vector>

#include <rex/cvar.h>
#include <rex/logging.h>

REXCVAR_DEFINE_INT32(mp_bots, 0, "Game", "Bots in multiplayer matches (0 to 11); not in Xbox LIVE matches")
    .range(0, 11);
REXCVAR_DEFINE_BOOL(mp_bots_fill, false, "Game", "--mp_bots is with one person there: one bot less for each other person");
REXCVAR_DEFINE_INT32(mp_bots_skill, 2, "Game",
                     "How good the bots are: 1 easy, 2 normal, 3 hard, 0 a mix of them, 4 as good as the people playing")
    .range(0, 4);
REXCVAR_DEFINE_INT32(mp_bots_skill_with, -1, "Game",
                     "How good the bots on the host's side are, as --mp_bots_skill (0 to 3); -1: like the others")
    .range(-1, 3);
REXCVAR_DEFINE_INT32(mp_bots_with, -1, "Game",
                     "With --mp_bots_against: bots on the host's side in team modes (0 to 10); -1: the sides are kept even")
    .range(-1, 10);
REXCVAR_DEFINE_INT32(mp_bots_against, 0, "Game", "With --mp_bots_with: bots on the other side (0 to 11)").range(0, 11);
REXCVAR_DEFINE_BOOL(mp_bots_view, false, "Game", "Test: draw where bots can walk and their routes");
REXCVAR_DEFINE_DOUBLE(mp_bots_budget, 3.0, "Game", "Test: milliseconds a server frame spent on finding where bots can walk")
    .range(0.5, 50.0);

REX_EXTERN(__imp__sub_82290680);  // SV_BotFrame
REX_EXTERN(__imp__sub_822AC038);  // fills a list of the menus (f1 which)
REX_EXTERN(__imp__sub_8232CE28);
REX_EXTERN(__imp__sub_8232CE98);
REX_EXTERN(__imp__sub_8232CF00);
REX_EXTERN(__imp__sub_8232CF98);
REX_EXTERN(__imp__sub_822BAFB0);  // a dvar's value as a yes or no (r3 its name)
REX_EXTERN(__imp__sub_821D2858);  // whether this PC hosts a party (r3)
REX_EXTERN(__imp__sub_822904A0);  // SV_BotUserMove (r3 client_t)
REX_EXTERN(__imp__sub_8228AA60);  // SV_ClientThink (r3 client_t, r4 usercmd)
REX_EXTERN(__imp__sub_82227AC0);  // G_TraceCapsule
REX_EXTERN(__imp__sub_82295D10);  // SV_SightTrace
REX_EXTERN(__imp__sub_821771D8);  // CG_Draw2D
REX_EXTERN(__imp__sub_8228BAC0);  // SV_AddTestClient
REX_EXTERN(__imp__sub_82289C08);  // SV_DropClient
REX_EXTERN(__imp__sub_8228B1B8);  // SV_DirectConnect
REX_EXTERN(__imp__sub_8225BCC0);  // Cmd_TokenizeString (r3 text)
REX_EXTERN(__imp__sub_822BB0F8);  // Dvar_GetVariantString (r3 name)
REX_EXTERN(__imp__sub_822BCA28);  // Dvar_SetFromStringByName (r3 name, r4 value)
REX_EXTERN(__imp__sub_824C38A0);  // R_AddCmdDrawStretchPic

namespace qosmp::widescreen {
uint32_t Height();  // widescreen.cpp: the back buffer's
}  // namespace qosmp::widescreen

namespace qosmp::bots {

constexpr uint32_t kClients = 0x83F24A0C, kClientSize = 0xA8794;
constexpr uint32_t kMaxClientsDvar = 0x83ED4114;  // sv_maxclients
constexpr uint32_t kLevelTime = 0x83983764;
constexpr uint32_t kEntities = 0x838B10A0, kEntitySize = 0x290;
constexpr uint32_t kWeapons = 0x825BA118, kWeaponsLoaded = 0x825BAF04, kWeaponCount = 256;
constexpr uint32_t kMaxEntities = 1022;
constexpr uint32_t kCg = 0x82851220;
constexpr uint32_t kWhiteMaterial = 0x8518C298 + 6544;
constexpr int kMaxClients = 18;
constexpr uint32_t kIsBot = 0xA6784;  // of a client_t: made by addtestclient()

constexpr uint32_t kButtonAttack = 0x1, kButtonReload = 0x10, kButtonUse = 0x28, kButtonJump = 0x400;
constexpr uint32_t kButtonAim = 0x800, kButtonSprint = 0x2, kButtonMelee = 0x4, kButtonCrouch = 0x200;
constexpr uint32_t kButtonGrenade = 0x4000;
constexpr uint32_t kButtonCover = 0x80000, kButtonUncover = 0x400000;  // into cover, and out of it
// The game's cover: what the player state's flags at +0xFE0 say...
constexpr uint32_t kInCover = 0x1, kFacesRight = 0x2;
constexpr uint32_t kEdgeRight = 0x400000, kEdgeLeft = 0x800000;  // the end of the wall is here, to lean out round
constexpr uint32_t kCoverNear = 0x8, kOverTop = 0x100;           // ... and those at +0x1068: some's in reach; can aim over it

uint32_t LoadBE32(const uint8_t* p) { return uint32_t(p[0]) << 24 | uint32_t(p[1]) << 16 | uint32_t(p[2]) << 8 | p[3]; }
void StoreBE32(uint8_t* p, uint32_t v) {
  p[0] = uint8_t(v >> 24), p[1] = uint8_t(v >> 16), p[2] = uint8_t(v >> 8), p[3] = uint8_t(v);
}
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

struct Vec {
  float x = 0.0f, y = 0.0f, z = 0.0f;
};
Vec LoadVec(const uint8_t* p) { return {LoadBEFloat(p), LoadBEFloat(p + 4), LoadBEFloat(p + 8)}; }
void StoreVec(uint8_t* p, const Vec& v) { StoreBEFloat(p, v.x), StoreBEFloat(p + 4, v.y), StoreBEFloat(p + 8, v.z); }
float Flat(const Vec& a, const Vec& b) { return std::hypot(a.x - b.x, a.y - b.y); }

double Milliseconds() {
  return std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now().time_since_epoch()).count();
}

// --- The walkable ground -------------------------------------------------------------------------------------------

constexpr float kGrid = 20.0f, kStep = 18.0f, kDrop = 100.0f, kFloor = 0.7f;
constexpr uint32_t kJumpDvar = 0x825ACDB4;  // jump_height: 39, but 64 in Classic (_globallogic.gsc)
float g_jump = 34.0f;  // what a bot gets onto: a little less (user's log, 25 Dec: 37 to 39 failed at 39)
constexpr size_t kMaxNodes = 80000;
constexpr uint32_t kPlayerSolid = 0x00810011;  // what stops a player, without other players
constexpr int kDx[8] = {1, 0, -1, 0, 1, -1, -1, 1}, kDy[8] = {0, 1, 0, -1, 1, 1, -1, -1};

constexpr int kBeside[4][2] = {{0, 1}, {2, 1}, {2, 3}, {0, 3}};  // the sides next to a diagonal

enum Way : uint8_t { kNone, kWalk, kJumpUp, kDropDown, kClimb };

struct Node {
  Vec at;
  int32_t to[8] = {-1, -1, -1, -1, -1, -1, -1, -1};  // the neighbours to the four sides, and diagonally beside walls
  Way way[8] = {};
  uint8_t trouble = 0;  // bots got stuck here
};

std::mutex g_mutex;  // all of the below: the server's frame and the drawing may be on different threads
std::string g_map;
std::vector<Node> g_nodes;
std::unordered_multimap<uint64_t, int32_t> g_cells;
size_t g_open = 0;  // the first node whose sides haven't been looked at
uint64_t g_traces = 0;
uint32_t g_ladders = 0, g_climbs = 0;  // ways up, and how often they're taken
double g_spent = 0.0, g_worst = 0.0, g_logged_at = 0.0;
bool g_done_logged = false;

struct Trace {
  float fraction = 0.0f, up = 0.0f;
  bool solid = false;
  uint32_t flags = 0;  // of the surface
  Vec end;
};
constexpr uint32_t kLadder = 0x8, kMantle = 0x02000000, kTraversal = 0x01000000;  // surface flags, and contents
constexpr float kClimbs = 300.0f;  // the highest ladder it takes: further than that hurts on the way down

// The guest memory for a trace's arguments; made once a slice.
struct Tracer {
  PPCContext& ctx;
  uint8_t* base;
  PPCContext saved;
  uint32_t at;
  Tracer(PPCContext& c, uint8_t* b) : ctx(c), base(b), saved(c) {
    ctx.r1.u64 = (ctx.r1.u32 - 320) & ~15u;
    StoreBE32(base + ctx.r1.u32, saved.r1.u32);
    at = ctx.r1.u32 + 128;
    StoreVec(base + at + 96, {-15.0f, -15.0f, 0.0f});
    StoreVec(base + at + 112, {15.0f, 15.0f, 70.0f});
  }
  ~Tracer() { ctx = saved; }
  Trace operator()(const Vec& from, const Vec& to) { return Go(from, to, 96, kPlayerSolid); }
  // Whether there's a ladder straight on from a point.
  bool Ladder(const Vec& from, float dx, float dy) {
    StoreVec(base + at + 128, {});
    const Trace t = Go(from, {from.x + dx, from.y + dy, from.z}, 128, kTraversal);
    return t.fraction < 1.0f && (t.flags & (kLadder | kMantle)) == kLadder;
  }
  Trace Go(const Vec& from, const Vec& to, uint32_t size, uint32_t stops) {
    std::memset(base + at, 0, 64);
    StoreVec(base + at + 64, from), StoreVec(base + at + 80, to);
    ctx.r3.u64 = at, ctx.r4.u64 = at + 64, ctx.r5.u64 = at + size, ctx.r6.u64 = size == 96 ? at + 112 : at + size, ctx.r7.u64 = at + 80;
    ctx.r8.u64 = 0x3FF, ctx.r9.u64 = stops;
    __imp__sub_82227AC0(ctx, base);
    ++g_traces;
    Trace t;
    const uint8_t* r = base + at;
    t.fraction = LoadBEFloat(r), t.up = LoadBEFloat(r + 12), t.solid = r[0x28] || r[0x29], t.flags = LoadBE32(r + 16);
    t.end = {from.x + (to.x - from.x) * t.fraction, from.y + (to.y - from.y) * t.fraction,
             from.z + (to.z - from.z) * t.fraction};
    return t;
  }
  // Nothing between two points but players.
  bool Sees(const Vec& from, const Vec& to) {
    std::memset(base + at, 0, 64);  // the result, and no size
    StoreVec(base + at + 64, from), StoreVec(base + at + 80, to);
    ctx.r3.u64 = at, ctx.r4.u64 = at + 64, ctx.r5.u64 = at + 16, ctx.r6.u64 = at + 16, ctx.r7.u64 = at + 80;
    ctx.r8.u64 = 0x3FF, ctx.r9.u64 = 0x3FF, ctx.r10.u64 = 0x00801803;
    __imp__sub_82295D10(ctx, base);
    return LoadBE32(base + at) == 0;
  }
};

bool g_at_ladder = false, g_deep = false;  // why the last Move came to nothing: a ladder's in the way, or it's a long way down

// The place a ladder to one side of another leads up to. False if there's none it can climb.
bool Climb(Tracer& trace, const Vec& from, int side, Vec& out) {
  auto ladder = [&](float z) { return trace.Ladder({from.x, from.y, z}, kDx[side] * 36.0f, kDy[side] * 36.0f); };
  float top = from.z + 6.0f;
  if (!ladder(top)) return false;
  while (top - from.z <= kClimbs && ladder(top + 8.0f)) top += 8.0f;
  if (top - from.z < 40.0f || top - from.z > kClimbs) return false;
  const Vec above{from.x, from.y, top + 24.0f};
  if (const Trace up = trace(from, above); up.solid || up.fraction < 1.0f) return false;
  for (int far = 2; far <= 4; ++far) {
    const float x = (std::round(from.x / kGrid) + kDx[side] * far) * kGrid, y = (std::round(from.y / kGrid) + kDy[side] * far) * kGrid;
    const Trace over = trace(above, {x, y, above.z});
    if (over.solid || over.fraction < 1.0f) return false;
    const Trace down = trace({x, y, above.z}, {x, y, above.z - 48.0f});
    if (down.solid || down.fraction >= 1.0f || down.up < kFloor) continue;
    out = down.end;
    return true;
  }
  return false;
}

// One step over the ground to (x, y), as a player would: straight on, over a step, jumping, or down a drop.
Way Move(Tracer& trace, const Vec& from, float x, float y, Vec& out) {
  Way way = kWalk;
  float lift = 0.0f;
  const Trace ahead = trace(from, {x, y, from.z});
  g_deep = false, g_at_ladder = ahead.fraction < 1.0f && (ahead.flags & (kLadder | kMantle)) == kLadder;
  if (ahead.solid) return kNone;
  if (ahead.fraction < 1.0f) {
    const Trace up = trace(from, {from.x, from.y, from.z + g_jump});
    for (const float height : {kStep, g_jump}) {
      const float z = std::min(height, up.end.z - from.z);
      if (z <= lift + 0.5f) break;  // the ceiling
      lift = z;
      const Trace over = trace({from.x, from.y, from.z + z}, {x, y, from.z + z});
      way = over.fraction < 1.0f || over.solid ? kNone : height == kStep ? kWalk : kJumpUp;
      if (way != kNone) break;
    }
    if (way == kNone) return kNone;
  }
  const Vec above{x, y, from.z + lift};
  Trace down = trace(above, {x, y, from.z - kStep});
  if (down.solid) return kNone;
  if (down.fraction >= 1.0f) {
    if (way != kWalk) return kNone;
    down = trace(above, {x, y, from.z - kDrop});
    g_deep = down.fraction >= 1.0f;
    if (g_deep) return kNone;
    way = kDropDown;
  }
  if (down.up < kFloor) return kNone;
  if (way == kJumpUp && down.end.z - from.z <= kStep) way = kWalk;  // over a low edge
  out = down.end;
  return way;
}

uint64_t Cell(float x, float y) {
  return uint64_t(uint32_t(int32_t(std::lround(x / kGrid)))) << 32 | uint32_t(int32_t(std::lround(y / kGrid)));
}

int32_t Find(const Vec& at, float height) {
  int32_t best = -1;
  for (auto [i, end] = g_cells.equal_range(Cell(at.x, at.y)); i != end; ++i) {
    const float off = std::abs(g_nodes[i->second].at.z - at.z);
    if (off < height) height = off, best = i->second;
  }
  return best;
}

int32_t AddNode(const Vec& at) {
  if (const int32_t known = Find(at, 12.0f); known >= 0) return known;
  if (g_nodes.size() >= kMaxNodes) return -1;
  g_nodes.push_back({at});
  g_cells.emplace(Cell(at.x, at.y), int32_t(g_nodes.size() - 1));
  return int32_t(g_nodes.size() - 1);
}

int32_t Nearest(const Vec& at) {
  int32_t best = -1;
  float best_off = 1e9f;
  for (int dx = -2; dx <= 2; ++dx)
    for (int dy = -2; dy <= 2; ++dy) {
      const Vec there{at.x + dx * kGrid, at.y + dy * kGrid, at.z};
      const int32_t n = Find(there, 40.0f);
      if (n < 0) continue;
      const float off = Flat(g_nodes[n].at, at) + std::abs(g_nodes[n].at.z - at.z) * 2.0f;
      if (off < best_off) best_off = off, best = n;
    }
  return best;
}

// Starts from where a player stands, if nothing there is known yet.
void Seed(Tracer& trace, const Vec& at) {
  if (Nearest(at) >= 0) return;
  const float x0 = std::floor(at.x / kGrid) * kGrid, y0 = std::floor(at.y / kGrid) * kGrid;
  for (int i = 0; i < 4; ++i) {
    Vec out;
    if (Move(trace, at, x0 + (i & 1) * kGrid, y0 + (i >> 1) * kGrid, out) != kNone) AddNode(out);
  }
}

void Explore(Tracer& trace, bool watched) {
  const double start = Milliseconds(), budget = REXCVAR_GET(mp_bots_budget) * (watched ? 1.0 : 4.0);
  double now = start;
  while (g_open < g_nodes.size() && now - start < budget) {
    const int32_t n = int32_t(g_open++);
    const Vec at = g_nodes[n].at;
    for (int side = 0; side < 8; ++side) {
      // Diagonally only where a corner's in the way: narrow doorways that aren't along the grid (Miami has one).
      if (side >= 4 && g_nodes[n].way[kBeside[side - 4][0]] == kWalk && g_nodes[n].way[kBeside[side - 4][1]] == kWalk)
        continue;
      Vec out;
      const float x = (std::round(at.x / kGrid) + kDx[side]) * kGrid, y = (std::round(at.y / kGrid) + kDy[side]) * kGrid;
      Way way = Move(trace, at, x, y, out);
      if (way == kNone && side < 4 && g_at_ladder && Climb(trace, at, side, out)) way = kClimb;
      if (way == kNone && side < 4 && g_deep && trace.Ladder({x, y, at.z - 30.0f}, kDx[side] * -48.0f, kDy[side] * -48.0f)) {
        const Trace down = trace({x, y, at.z}, {x, y, at.z - kClimbs});  // off the top of one
        if (!down.solid && down.fraction < 1.0f && down.up >= kFloor) out = down.end, way = kDropDown;
      }
      g_ladders += way == kClimb;
      if (way == kNone || (side >= 4 && way != kWalk)) continue;
      const int32_t to = AddNode(out);  // (may move g_nodes)
      if (to >= 0) g_nodes[n].to[side] = to, g_nodes[n].way[side] = way;
    }
    now = Milliseconds();
  }
  const double took = now - start;
  g_spent += took, g_worst = std::max(g_worst, took);
  const bool done = g_open == g_nodes.size();
  if (g_nodes.empty() || (done && g_done_logged) || (!done && now - g_logged_at < 2000.0)) return;
  g_logged_at = now, g_done_logged = done;
  REXLOG_INFO("bots: {}: {} places to walk {}, {} ways up a ladder, {} traces, {:.0f} ms in all, {:.1f} ms at most in a frame", g_map,
              g_nodes.size(), done ? "(all found so far)" : fmt::format("({} looked at)", g_open), g_ladders, g_traces, g_spent,
              g_worst);
}

// --- Routes ---------------------------------------------------------------------------------------------------------

// The node to a side (4 to 7: diagonally, when both ways round the corner can be walked).
int32_t Side(int32_t n, int side, Way& way) {
  if (side < 4 || g_nodes[n].way[side] != kNone) {
    way = g_nodes[n].way[side];
    return g_nodes[n].to[side];
  }
  const int a = kBeside[side - 4][0], b = kBeside[side - 4][1];
  way = kWalk;
  if (g_nodes[n].way[a] != kWalk || g_nodes[n].way[b] != kWalk) return -1;
  const Node &na = g_nodes[g_nodes[n].to[a]], &nb = g_nodes[g_nodes[n].to[b]];
  return na.way[b] == kWalk && nb.way[a] == kWalk && na.to[b] == nb.to[a] ? na.to[b] : -1;
}

struct Visit {
  uint32_t round = 0;
  int32_t from = -1;
  float cost = 0.0f;
  bool closed = false;
};
std::vector<Visit> g_visits;
uint32_t g_round = 0;
std::vector<int32_t> g_reachable;  // what the last search went through

void Retrace(int32_t to, std::vector<int32_t>& route) {
  for (int32_t i = to; i >= 0; i = g_visits[i].from) route.push_back(i);
  std::reverse(route.begin(), route.end());
}

// What makes a way less welcome than its length, by squares of kPatch: where others on a bot's side are or go already, and
// a taste of its own, so that they don't all come through the same door.
constexpr float kPatch = 160.0f;
std::unordered_map<uint64_t, float> g_crowd;
uint32_t g_taste = 0;  // 0: the shortest way

// Places to stay at: for a sniper those with a long view, for a camper corners few ways lead to.
struct Perch {
  int32_t node = -1;
  float yaw = 0.0f;               // along the view
  float sniper = 0.0f, camper = 0.0f;  // how good for either; 0: not
};
std::vector<Perch> g_perches;
uint32_t g_perches_tried = 0;

uint64_t Patch(const Vec& at) {
  return uint64_t(uint32_t(int32_t(std::floor(at.x / kPatch)))) << 32 | uint32_t(int32_t(std::floor(at.y / kPatch)));
}

std::vector<Vec> g_kept_off;  // mines that the bot whose route it is knows of
float Unwelcome(const Vec& at) {
  for (const Vec& mine : g_kept_off)
    if (std::abs(mine.x - at.x) < 200.0f && std::abs(mine.y - at.y) < 200.0f && std::abs(mine.z - at.z) < 90.0f) return 15.0f;
  if (!g_taste) return 0.0f;
  const uint64_t patch = Patch(at);
  uint64_t h = (patch ^ (uint64_t(g_taste) << 17)) * 0x9E3779B97F4A7C15ull;
  h ^= h >> 32;
  const auto crowd = g_crowd.find(patch);
  return float(h & 0xFF) / 255.0f * 0.9f + (crowd == g_crowd.end() ? 0.0f : crowd->second);
}

bool Route(int32_t from, int32_t to, std::vector<int32_t>& route) {
  route.clear();
  g_visits.resize(g_nodes.size());
  ++g_round;
  g_reachable.clear();
  auto ahead = [&](int32_t n) { return Flat(g_nodes[n].at, g_nodes[to].at); };
  std::priority_queue<std::pair<float, int32_t>, std::vector<std::pair<float, int32_t>>, std::greater<>> open;
  g_visits[from] = {g_round, -1, 0.0f, false};
  open.push({ahead(from), from});
  while (!open.empty()) {
    const int32_t n = open.top().second;
    open.pop();
    if (g_visits[n].closed) continue;
    g_visits[n].closed = true;
    g_reachable.push_back(n);
    if (n == to) {
      Retrace(to, route);
      return true;
    }
    for (int side = 0; side < 8; ++side) {
      Way way;
      const int32_t next = Side(n, side, way);
      if (next < 0) continue;
      const Node& node = g_nodes[next];
      int walls = 0;
      for (int i = 0; i < 4; ++i) walls += node.way[i] != kWalk;
      const float cost = g_visits[n].cost + kGrid * (side < 4 ? 1.0f : 1.414f) * (1.0f + Unwelcome(node.at)) + walls * 8.0f + node.trouble * 100.0f +
                         (way == kJumpUp ? 80.0f : way == kDropDown ? 60.0f : way == kClimb ? 100.0f + 2.0f * (node.at.z - g_nodes[n].at.z) : 0.0f);
      Visit& v = g_visits[next];
      if (v.round == g_round && (v.closed || v.cost <= cost)) continue;
      v = {g_round, n, cost, false};
      open.push({cost + ahead(next), next});
    }
  }
  return false;
}

// --- The bots -------------------------------------------------------------------------------------------------------

struct Skill {
  int32_t reaction;  // ms from seeing someone to shooting
  float turn;        // degrees a second
  float error;       // degrees
  int32_t remember;  // ms it keeps watching where somebody went out of sight
  int32_t melee;     // ms between two swings
  float hearing;     // how far off it hears somebody run
  float alert;       // how often it notices a grenade in time
};
constexpr Skill kSkills[3] = {{900, 200.0f, 9.0f, 1200, 1900, 0.0f, 0.45f},
                              {420, 340.0f, 5.0f, 2000, 1200, 350.0f, 0.8f},
                              {220, 500.0f, 2.2f, 3000, 850, 550.0f, 0.95f}};

// What sort of player a bot is: its weapons, where it goes and how it fights.
enum Type : uint8_t { kSoldier, kRusher, kFlanker, kMarksman, kGuard, kTypes };
constexpr const char* kTypeNames[kTypes] = {"soldier", "rusher", "flanker", "sniper", "camper"};
// Their kits: one of the weapons, one of the grenades (our script asks for them: Kit).
constexpr const char* kPrimaries[kTypes][6] = {{"m4_mp", "scar_mp", "aug_mp", "aksu_mp", "m14_mp", "vkp08_mp"},
                                               {"s1300_pump_mp", "s1300_auto_mp", "saf45_mp", "mp5_mp"},
                                               {"mp5_mp", "saf45_mp", "aksu_mp", "calico_mp"},
                                               {"svd_dragunov_mp", "wa2000_mp"},
                                               {"m60e3_mp", "aug_mp", "calico_mp", "m14_mp"}};
constexpr const char* kGrenadeKits[kTypes][3] = {{"frag_grenade_mp", "frag_grenade_mp", "flash_grenade_mp"},
                                                 {"flash_grenade_mp", "concussion_grenade_mp", "frag_grenade_mp"},
                                                 {"flash_grenade_mp", "concussion_grenade_mp", "flash_grenade_mp"},
                                                 {"concussion_grenade_mp", "frag_grenade_mp", "frag_grenade_mp"},
                                                 {"frag_grenade_mp", "frag_grenade_mp", "concussion_grenade_mp"}};

// A bot's habits, for as long as the map lasts: chances from 0 to 1.
struct Traits {
  Type type = kSoldier;
  int skill = 0;  // 1 to 3; 0: not chosen yet
  float rush = 0.5f, jump = 0.2f, crouch = 0.2f, grenade = 0.2f, hold = 0.05f, cover = 0.5f, flank = 0.2f;
};

enum Kind : uint8_t { kUnarmed, kRifle, kMachineGun, kSubmachineGun, kShotgun, kPistol, kLauncher, kSniper };
struct Weapon {
  Kind kind = kUnarmed;
  float near_damage = 0.0f, far_damage = 0.0f;  // up to near_range, and from far_range on
  float near_range = 0.0f, far_range = 0.0f;
  float interval = 100.0f, reload = 2000.0f;  // ms
  float rounds = 30.0f, pellets = 1.0f;
  uint32_t clip = 0, stock = 0;  // which of the player state's counts its rounds are in
  float good = 0.0f;  // in general
};
constexpr float kArmed = 1.5f;  // with less than this it looks for something better
Weapon g_weapons[kWeaponCount];
uint32_t g_weapons_known = 0;  // how many the game had loaded when they were looked at

enum Throw : uint8_t { kNoThrow, kFrag, kFlash, kStun };
struct Throwable {
  Throw kind = kNoThrow;
  float speed = 0.0f, up = 0.0f;
  uint32_t clip = 0, stock = 0;
};
Throwable g_throwables[kWeaponCount];
struct Burst {  // a flash or a concussion that just went off
  Vec at;
  Throw kind = kNoThrow;
  int owner = -1;
  int32_t when = -1000000;
};
Burst g_bursts[8];
uint32_t g_burst = 0;
struct Missile {
  uint32_t entity = 0;
  Vec at;
  Throw kind = kNoThrow;
  int owner = -1;
};
std::vector<Missile> g_missiles;
bool g_is_mine[kWeaponCount] = {};
std::vector<Missile> g_mines;  // proximity mines lying about

struct Item {
  Vec at;
  uint32_t weapon = 0, dropped_by = 0;
};
std::vector<Item> g_items;
int32_t g_items_at = 0;

// How good a weapon is at a distance, by how soon it takes somebody's 100 health with two shots in five hitting (a
// Glock about 1.1, an M4 2.2, the best 3.3); 0: not one to fight with.
float Suits(const Weapon& w, float far) {
  if (w.kind == kUnarmed) return 0.0f;
  if (w.kind == kLauncher) return far < 300.0f ? 0.2f : 1.6f;
  const float t = std::clamp((far - w.near_range) / std::max(w.far_range - w.near_range, 1.0f), 0.0f, 1.0f);
  float damage = w.near_damage + (w.far_damage - w.near_damage) * t;
  if (w.pellets > 1.0f) damage *= std::max(1.0f, w.pellets * std::min(1.0f, 200.0f / std::max(far, 1.0f)));
  const float shots = 1.0f + 100.0f / std::max(damage, 1.0f) / 0.4f;
  const float time = (shots - 1.0f) * w.interval + shots / std::max(w.rounds, 1.0f) * w.reload;
  float good = 3000.0f / (time + 400.0f);
  if (w.kind == kSniper) good *= far < 400.0f ? 0.5f : far < 900.0f ? 1.2f : 2.0f;
  if (w.kind == kPistol) good *= far < 600.0f ? 0.55f : 0.4f;  // little to aim with
  return good;
}
float Suits(uint32_t weapon, float far) { return weapon < kWeaponCount ? Suits(g_weapons[weapon], far) : 0.0f; }

void LearnWeapons(const uint8_t* base) {
  const uint32_t loaded = LoadBE32(base + kWeaponsLoaded);
  if (g_weapons_known == loaded) return;
  g_weapons_known = loaded;
  int known = 0;
  for (uint32_t i = 1; i < kWeaponCount; ++i) {
    g_weapons[i] = Weapon{}, g_throwables[i] = Throwable{}, g_is_mine[i] = false;
    const uint32_t def = i <= loaded ? LoadBE32(base + kWeapons + i * 4) : 0;
    if (!def) continue;
    const uint32_t name_at = LoadBE32(base + def), kind = LoadBE32(base + def + 0xAC);
    const uint32_t slot = LoadBE32(base + def + 0xBC);
    if (const char* called = name_at ? reinterpret_cast<const char*>(base + name_at) : ""; std::strstr(called, "_grenade_mp")) {
      Throwable& t = g_throwables[i];
      t.kind = std::strncmp(called, "frag", 4) == 0 ? kFrag : std::strncmp(called, "flash", 5) == 0 ? kFlash
               : std::strncmp(called, "concussion", 10) == 0 ? kStun : kNoThrow;
      t.speed = float(int32_t(LoadBE32(base + def + 0x5D8))), t.up = float(int32_t(LoadBE32(base + def + 0x5DC)));
      t.clip = LoadBE32(base + def + 0x298), t.stock = LoadBE32(base + def + 0x290);
      if (t.clip >= kWeaponCount || t.stock >= kWeaponCount || t.speed < 100.0f) t = Throwable{};
      if (t.kind != kNoThrow) REXLOG_INFO("bots: {} thrown at {}, {} up", called, t.speed, t.up);
      continue;
    }
    if (!name_at) continue;
    const char* name = reinterpret_cast<const char*>(base + name_at);
    if (std::strncmp(name, "proxmine", 8) == 0) {
      g_is_mine[i] = true;
      continue;
    }
    if (slot != 0 && slot != 4 && slot != 5) continue;
    Weapon& w = g_weapons[i];
    const uint8_t* d = base + def;
    if (std::strncmp(name, "svd", 3) == 0 || std::strncmp(name, "wa2000", 6) == 0) w.kind = kSniper;
    else if (kind >= 1 && kind <= 5) w.kind = Kind(kind);
    else if (kind == 6 || kind == 7) w.kind = kLauncher;
    if (w.kind == kUnarmed) continue;
    w.near_damage = float(int32_t(LoadBE32(d + 0x2B4))), w.far_damage = float(int32_t(LoadBE32(d + 0x8B4)));
    w.near_range = LoadBEFloat(d + 0x8BC), w.far_range = LoadBEFloat(d + 0x8C0);
    w.interval = float(int32_t(LoadBE32(d + 0x2D4))), w.reload = float(int32_t(LoadBE32(d + 0x2F8)));
    if (LoadBE32(d + 0xC0) == 1) w.interval = std::max(w.interval, 200.0f);  // one shot a press: as fast as they press
    w.rounds = float(int32_t(LoadBE32(d + 0x2A0))), w.pellets = std::max(1.0f, float(int32_t(LoadBE32(d + 0x2A4))));
    w.clip = LoadBE32(d + 0x298), w.stock = LoadBE32(d + 0x290);
    if (w.clip >= kWeaponCount || w.stock >= kWeaponCount) {
      w = Weapon{};
      continue;
    }
    w.good = (std::max({Suits(w, 150.0f), Suits(w, 500.0f), Suits(w, 1500.0f)}) + Suits(w, 500.0f)) / 2.0f;
    known += w.kind != kUnarmed;
  }
  REXLOG_INFO("bots: {} weapons to fight with, of {}", known, loaded);
}

struct Held {
  uint32_t weapon = 0;
  int32_t clip = 0, stock = 0;
};

// How well off somebody is with the rounds they have for a weapon: 1 with a full magazine's worth, 0 with none.
float Supplied(const Held& held) {
  const float full = (held.clip + held.stock) / std::max(g_weapons[held.weapon].rounds, 1.0f);
  return full <= 0.0f ? 0.0f : full >= 1.0f ? 1.0f : 0.4f + 0.6f * full;
}

// A weapon somebody carries, for an enemy at a distance; pressed: the enemy is on them, no time to reload.
float Worth(const Held& held, float far, bool pressed) {
  const float loaded = held.clip / std::max(g_weapons[held.weapon].rounds, 1.0f);
  return Suits(held.weapon, far) * Supplied(held) *
         (!pressed ? 1.0f : loaded <= 0.0f ? 0.25f : loaded < 0.25f ? 0.7f : 1.0f);
}

struct Player {
  uint32_t weapon = 0;
  std::vector<Held> held;
  std::vector<uint32_t> grenades;  // to throw
  int32_t dazed_until = 0;         // by a flash or a concussion
  int32_t hurt_at = -1000000;      // when it last lost health
  float best = 0.0f;  // the best it carries, in general, with the rounds it has for it
  bool playing = false, ground = false, shooting = false, reloading = false, climbing = false;
  uint32_t cover = 0, near_cover = 0;  // the game's cover: its flags (kInCover...), and what's in reach (kCoverNear...)
  Vec wall;                            // the way out from the wall it's at
  Vec at;
  float speed = 0.0f;
  float eyes = 60.0f, yaw = 0.0f;
  uint32_t team = 0;
  int32_t health = 0;
};
Player g_players[kMaxClients];

// What the match is about, as our script tells it every quarter of a second (kScript, Goals).
enum Mode : uint8_t { kFight, kCapture, kEscape, kBombs, kGoldenGun };
struct Goal {
  Mode mode = kFight;
  int who = -1;          // Bond, or who has the golden gun; the zone's state (2: the allies' side has it, 3: the axis)
  std::vector<Vec> at;   // the zone to hold, the way out, the bombs left, the golden gun
};
Goal g_goal;
std::string g_goal_text, g_bots_in, g_bots_count, g_bots_axis;
int32_t g_too_many_since = 0;
int32_t g_moving_at = 0;  // somebody last moved
int g_least = 0;  // players on the smaller side
bool g_sided = false;  // so many bots on either side (Sides)
bool g_even = false;  // the mode has two sides of the same size (bots_even)
bool g_kits[kMaxClients] = {};  // our script has been told what kit it wants

struct Sighting {
  Vec at;
  int32_t when = -1000000;
};

struct Bot {
  bool playing = false;
  Sighting known[kMaxClients];                         // where it takes the others to be
  Vec searched[5];                                     // where it went to look for somebody
  uint32_t searches = 0;
  uint32_t grenade = 0;                                // the one it's throwing, and how far up it aims
  float lob = 0.0f;
  uint32_t danger = 0;                                 // a grenade near it (its entity), and when it runs from it
  int32_t flee_at = 0;                                 // 0: it hasn't noticed
  int32_t stagger_until = 0;
  int perch = -1;                                      // which of g_perches its route goes to
  Vec last_perch;
  size_t flank = 0;                                    // its route goes round by a place this far along; 0: it doesn't
  bool split = false;                                  // it goes elsewhere, as there are two here already
  int32_t split_at = 0;
  int helping = -1;                                    // somebody on its side it goes to help, and since when
  int32_t help_at = -1000000;
  bool covering = false;                               // on its way into cover (its route), or in it
  int32_t cover_at = 0, no_cover = 0, most_health = 0;  // in it since; no more before; what it had at its best
  float stagger = 0.0f;
  std::vector<int32_t> route;
  size_t next = 0;
  float yaw = 0.0f, pitch = 0.0f;
  Vec was;              // where it was when it last got on
  int32_t was_at = 0;   // and when (level time)
  int32_t rest = 0;     // no new route before
  int32_t last = 0;     // its last turn
  bool moved = false;   // since it spawned
  uint32_t thinks = 0;
  // Fighting. Times are level times.
  int enemy = -1;
  int32_t seen_since = 0, seen_at = 0;
  Vec seen;                // where it last saw the enemy
  bool head = false;       // and only the head
  int32_t enemy_health = 0, hit_at = 0;                // when the enemy last lost any; a fight that goes nowhere ends
  int ignored = -1;
  int32_t ignored_until = 0;
  bool chase = false;      // going there is still to do
  int32_t health = 0, hurt_at = -10000, heard_at = 0;
  float error_x = 0.0f, error_y = 0.0f, to_error_x = 0.0f, to_error_y = 0.0f;
  int32_t error_until = 0, burst_until = 0, pause_until = 0, strafe_until = 0;
  float strafe = 1.0f;
  bool reload = false;
  int prey = -1;           // whom its route goes to, and since when
  int32_t route_at = 0;
  int last_enemy = -1;     // whom it lost sight of
  int32_t watch_until = 0, fire_until = 0;             // still watching (and shooting at) where it was
  int32_t grenade_at = 0, no_grenade = 0;              // when it pulled the pin; none before
  int32_t melee_at = 0, melee_until = 0;               // no swing before; the button's down until
  int32_t jump_at = 0, stance_at = 0, look_at = 0;     // not before
  bool crouch = false;
  int32_t hold_until = 0;                              // staying where it is, looking along hold_yaw
  float hold_yaw = 0.0f;
  bool fetching = false;                               // its route goes to a weapon
  Vec item;
  uint32_t item_weapon = 0;
  int32_t item_since = 0;
  Vec not_item;                                        // one it couldn't get
  int32_t not_item_until = 0;
  uint32_t weapon = 0;                                 // what it wants in its hands
  int32_t swap_at = 0;
  uint32_t put_away = 0;                               // what it had before, and since when it hasn't
  int32_t put_away_at = -1000000, swaps_since = -1000000;
  int swaps = 0;
  bool exact = false;                                  // its route ends right at a place: the gun, the way out, a bomb
  Vec place;
  int follow = -1;                                     // or goes along with somebody on its side
  int32_t defuse_since = 0;
  int32_t off_since = 0;                               // since when it's been where no known ground is
  int32_t off_to = -1;
  int32_t climb_since = 0, climb_to = -1;              // on a ladder, and the place at its top
  int32_t foot_since = 0, foot_seen = 0;               // at its foot
  int watch = -1;                                      // which of g_ways_in it guards, or goes to
  int32_t wall_at = 0;                                 // in the game's cover since (0: not), or trying to get there since
  int32_t leave_at = 0;                                // leaving it since
  bool walled = false;                                 // it is, or was
  int32_t lean_at = 0, lean_until = 0;                 // comes out to aim from then until then
  int leans = 0;                                       // how often it has, seeing nobody
  int32_t along_at = 0;                                // looking for the end of the wall since
  float along = 1.0f;
  int32_t wary = 0;                                    // the fight (its start) it thought about cover in
  std::vector<uint32_t> judged, minds;                 // mines it has come across, and those of them it noticed
  uint32_t mine = 0;                                   // the one it's shooting at, and since when
  int32_t mine_at = 0;
};
Bot g_bots[kMaxClients];
Traits g_traits[kMaxClients];
int32_t g_together_at = 0;
uint32_t g_together = 0, g_together_of = 0;  // looks at a bot, and those with two or more of its side close by
uint32_t g_dodges = 0, g_dazed = 0, g_covers = 0, g_recovered = 0, g_helps = 0, g_flanks = 0, g_stays = 0, g_splits = 0, g_guards = 0;
uint32_t g_walls = 0, g_no_wall = 0, g_leans = 0, g_blind = 0, g_mines_shot = 0, g_mines_seen = 0;
uint32_t g_swings = 0, g_grenades = 0, g_fetched = 0, g_places = 0, g_defused = 0;
uint32_t g_reached = 0, g_stuck = 0, g_spawns = 0, g_detours = 0, g_fights = 0;
int32_t g_last_time = 0, g_summary_at = 0;
std::mt19937 g_random{std::random_device{}()};
bool g_route_made = false;  // one search a frame

constexpr float kDegrees = 57.29578f;
float Turn(float a) { return a - 360.0f * std::floor(a / 360.0f + 0.5f); }  // to -180..180
float Random(float from, float to) { return std::uniform_real_distribution<float>(from, to)(g_random); }

bool Chance(float chance) { return Random(0.0f, 1.0f) < chance; }

const Traits& TraitsOf(int number) {
  Traits& t = g_traits[number];
  if (t.skill) return t;
  const int asked = std::clamp(REXCVAR_GET(mp_bots_skill), 0, 4) % 4;
  const float roll = Random(0.0f, 1.0f);
  t.skill = asked && REXCVAR_GET(mp_bots_skill_with) != 0 ? asked : roll < 0.35f ? 1 : roll < 0.8f ? 2 : 3;
  const float better = (t.skill - 1) * 0.12f;
  t.rush = Random(0.25f, 0.9f), t.jump = Random(0.0f, 0.25f) + better, t.crouch = Random(0.05f, 0.45f);
  t.grenade = Random(0.08f, 0.3f) + better * 0.5f, t.hold = Chance(0.25f) ? Random(0.1f, 0.25f) : 0.02f;
  // Most are soldiers; at most one in four of them a sniper or a camper, so that enough goes on.
  int still = 0, all = 1;
  for (const Traits& other : g_traits)
    if (&other != &t && other.skill) ++all, still += other.type == kMarksman || other.type == kGuard;
  const float type = Random(0.0f, 1.0f);
  t.type = type < 0.3f ? kSoldier : type < 0.54f ? kRusher : type < 0.74f ? kFlanker : type < 0.88f ? kMarksman : kGuard;
  if (t.type >= kMarksman && still * 4 >= all) t.type = Chance(0.5f) ? kRusher : kSoldier;
  t.flank = Random(0.0f, 0.45f);
  t.cover = std::clamp(0.3f + 0.2f * t.skill + Random(-0.15f, 0.15f) - (t.rush - 0.5f) * 0.4f, 0.1f, 0.95f);
  if (t.type == kRusher) t.rush = Random(0.85f, 1.0f), t.cover *= 0.5f, t.flank *= 0.4f, t.hold = 0.0f, t.crouch = 0.05f;
  if (t.type == kFlanker) t.flank = Random(0.55f, 0.75f), t.hold = 0.0f;
  if (t.type == kMarksman) t.rush = 0.1f, t.jump *= 0.3f, t.crouch = 0.75f, t.flank = 0.1f;
  if (t.type == kGuard) t.rush = 0.2f, t.jump *= 0.5f, t.crouch = 0.6f, t.flank = 0.05f, t.cover = std::min(t.cover + 0.15f, 0.95f);
  REXLOG_INFO("bots: bot {}: {}, skill {}, rush {:.2f}, jump {:.2f}, crouch {:.2f}, grenade {:.2f}, hold {:.2f}, cover {:.2f}, flank {:.2f}", number,
              kTypeNames[t.type], t.skill, t.rush, t.jump, t.crouch, t.grenade, t.hold, t.cover, t.flank);
  return t;
}
uint32_t g_host_side = 0;  // the side of the first person here; 0: none
float g_level = 1.8f;      // how good those against people are with --mp_bots_skill=4, 1 to 3
int g_kills = -1, g_deaths = -1;  // of the people, so far

bool WithHost(int number) { return g_host_side != 0 && g_players[number].team == g_host_side; }

float Level(int number) {
  const int own = TraitsOf(number).skill, asked = REXCVAR_GET(mp_bots_skill), with = REXCVAR_GET(mp_bots_skill_with);
  const int level = WithHost(number) && with >= 0 ? with : asked;
  if (level == 4) return WithHost(number) ? 2.0f : g_level;
  return float(level >= 1 && level <= 3 ? level : own);
}
Skill SkillOf(int number) {
  const float level = std::clamp(Level(number), 1.0f, 3.0f);
  const int low = std::min(int(level), 2);
  const Skill &a = kSkills[low - 1], &b = kSkills[low];
  const float f = level - low;
  auto between = [&](float x, float y) { return x + (y - x) * f; };
  return {int32_t(between(a.reaction, b.reaction)), between(a.turn, b.turn), between(a.error, b.error),
          int32_t(between(a.remember, b.remember)), int32_t(between(a.melee, b.melee)), between(a.hearing, b.hearing),
          between(a.alert, b.alert)};
}

bool Enemies(int a, int b) {
  const Player &pa = g_players[a], &pb = g_players[b];
  return a != b && pa.playing && pb.playing && pb.team != 3 && (pa.team == 0 || pa.team != pb.team);
}

// How far off the nearest enemy is from a place, of those a bot knows to be somewhere.
float NearestEnemy(int number, const Vec& at) {
  float best = 1e9f;
  for (int who = 0; who < kMaxClients; ++who)
    if (const Sighting& last = g_bots[number].known[who]; Enemies(number, who) && g_last_time - last.when < 6000)
      best = std::min(best, Flat(last.at, at));
  return best;
}

// What it hears of the others, and what those on its side saw or heard.
void Notice(Bot& bot, int number, int32_t time) {
  const Player& me = g_players[number];
  const float hearing = SkillOf(number).hearing;
  for (int who = 0; who < kMaxClients; ++who) {
    Sighting& last = bot.known[who];
    if (!Enemies(number, who)) {
      last.when = -1000000;  // dead: it'll be somewhere else next
      continue;
    }
    const Player& other = g_players[who];
    const float far = Flat(other.at, me.at);
    if (g_goal.mode == kGoldenGun && g_goal.who == who) last = {other.at, time};  // everybody's compass shows it
    const float off = other.shooting && far < 1600.0f ? 120.0f : other.speed > 150.0f && far < hearing ? 60.0f : 0.0f;
    if (off > 0.0f && time - last.when > 400)
      last = {{other.at.x + Random(-off, off), other.at.y + Random(-off, off), other.at.z}, time};
    if (me.team != 0 && bot.thinks % 10 == 0)
      for (int mate = 0; mate < kMaxClients; ++mate)
        if (mate != number && g_bots[mate].playing && g_players[mate].playing && g_players[mate].team == me.team &&
            g_bots[mate].known[who].when > last.when && Flat(g_bots[mate].known[who].at, me.at) < 1800.0f)
          last = g_bots[mate].known[who];
  }
}

// How many on its side are about a place, or on their way there.
int Mates(int number, const Vec& at, float within) {
  int count = 0;
  for (int who = 0; who < kMaxClients; ++who) {
    if (who == number || !g_players[who].playing || g_players[who].team != g_players[number].team) continue;
    const Bot& mate = g_bots[who];
    count += Flat(g_players[who].at, at) < within ||
             (mate.playing && !mate.route.empty() && Flat(g_nodes[mate.route.back()].at, at) < within);
  }
  return count;
}

// Whether a bot is one too many: two or more of its side with a lower number are close by.
bool Third(int number) {
  const Player& me = g_players[number];
  if (me.team == 0) return false;
  int close = 0;
  for (int who = 0; who < number; ++who) {
    const Player& mate = g_players[who];
    close += mate.playing && mate.team == me.team && Flat(mate.at, me.at) < 300.0f && std::abs(mate.at.z - me.at.z) < 100.0f;
  }
  return close >= 2;
}

// Somewhere to look for somebody: far from where it has looked, and not at the other end of the map.
int32_t Search(Bot& bot, int number, const Vec& at) {
  int32_t found = -1;
  float best = -1e9f;
  for (int i = 0; i < 12; ++i) {
    const int32_t n = int32_t(g_random() % g_nodes.size());
    const float far = Flat(g_nodes[n].at, at);
    if (far < 400.0f) continue;
    float good = 1500.0f;
    for (uint32_t k = 0; k < std::min<uint32_t>(bot.searches, 5); ++k)
      good = std::min(good, Flat(g_nodes[n].at, bot.searched[k]));
    if (g_players[number].team != 0) good -= 500.0f * Mates(number, g_nodes[n].at, 700.0f);
    if (good -= far * 0.35f; good > best) best = good, found = n;
  }
  if (found >= 0) bot.searched[bot.searches++ % 5] = g_nodes[found].at;
  return found;
}

const Held* InHand(const Player& player) {
  for (const Held& held : player.held)
    if (held.weapon == player.weapon) return &held;
  return nullptr;
}

// The weapon to have in its hands: the best for the distance and the rounds in it, without changing all the time.
void Choose(Bot& bot, int number, float far, bool pressed, int32_t time) {
  const Player& me = g_players[number];
  const Held* hand = InHand(me);
  const float now = hand ? Worth(*hand, far, pressed) : 0.0f;
  float best = now;
  uint32_t weapon = me.weapon;
  for (const Held& held : me.held)
    if (const float good = Worth(held, far, pressed); good > best) best = good, weapon = held.weapon;
  const bool empty = hand && hand->clip <= 0;
  if (!hand && weapon == me.weapon && !me.held.empty()) weapon = me.held.front().weapon;  // nothing in its hands
  // An empty one is changed at once only with somebody close, or nothing left for it; else it's loaded, and that finished.
  // (User, 25 Dec: one kept changing. Its rifle was empty: the pistol while an enemy was in sight, back to the rifle when not,
  // and never the time to load it.)
  const bool dry = empty && hand->stock <= 0;
  const bool loads = hand && !dry && (empty || me.reloading) && far > 300.0f;
  const bool back = weapon == bot.put_away && time - bot.put_away_at < 8000 && !dry && !(empty && far < 300.0f);
  if (weapon == me.weapon || (hand && best < now + 0.35f) || (hand && time < bot.swap_at && !dry) || loads || back) {
    const bool carried =
        std::any_of(me.held.begin(), me.held.end(), [&](const Held& held) { return held.weapon == bot.weapon; });
    if (!carried || (hand && time >= bot.swap_at)) bot.weapon = me.weapon;
    return;
  }
  if (weapon != bot.weapon) {
    if (time - bot.swaps_since > 12000) bot.swaps_since = time, bot.swaps = 0;
    if (++bot.swaps == 5)
      REXLOG_INFO("bots: bot {} keeps changing weapons: {} ({}/{}) to {}, the enemy {:.0f} off", number, me.weapon, hand ? hand->clip : 0,
                  hand ? hand->stock : 0, weapon, far);
    bot.put_away = me.weapon, bot.put_away_at = time;
  }
  bot.weapon = weapon, bot.swap_at = time + 2500;
}

// How much more a weapon's worth to a sort of player.
float Taste(Type type, Kind kind) {
  switch (type) {
    case kRusher: return kind == kShotgun ? 1.4f : kind == kSubmachineGun ? 1.2f : kind == kSniper ? 0.6f : 1.0f;
    case kFlanker: return kind == kSubmachineGun ? 1.4f : kind == kSniper ? 0.6f : 1.0f;
    case kMarksman: return kind == kSniper ? 2.0f : 1.0f;
    case kGuard: return kind == kMachineGun ? 1.4f : 1.0f;
    default: return kind == kRifle ? 1.2f : 1.0f;
  }
}

// The weapon on the ground to go for, if it needs one (one like its own for the rounds, too); -1: none. How far it is
// counts, and who else is about: whether an enemy would be there first or waits beside it, or another bot is on its way.
int Wanted(int number, const Vec& at, int32_t time) {
  const Bot& bot = g_bots[number];
  const float have = g_players[number].best;
  if (have >= kArmed && NearestEnemy(number, at) < 500.0f) return -1;  // no time for that now
  const float reach = have < kArmed ? 3000.0f : 700.0f;
  int found = -1;
  float best = 1e9f;
  for (size_t i = 0; i < g_items.size(); ++i) {
    const Item& item = g_items[i];
    const float good = g_weapons[item.weapon].good * Taste(TraitsOf(number).type, g_weapons[item.weapon].kind);
    const float far = Flat(item.at, at) + 3.0f * std::abs(item.at.z - at.z);
    const bool throws = g_throwables[item.weapon].kind != kNoThrow;  // a grenade: once it has a gun, and none to throw
    if (throws ? have < kArmed || !g_players[number].grenades.empty() || far > 1200.0f : good < have + 0.4f || far > reach)
      continue;
    if (item.dropped_by == uint32_t(number)) continue;
    if (time < bot.not_item_until && Flat(item.at, bot.not_item) < 20.0f) continue;
    float cost = far - good * 150.0f;
    const float enemy = NearestEnemy(number, item.at);
    if (enemy < far * 0.7f) cost += 350.0f;
    if (enemy < 250.0f) cost += have < kArmed ? 600.0f : 300.0f;
    for (int who = 0; who < kMaxClients; ++who)
      if (who != number && g_bots[who].fetching && g_players[who].playing && Flat(g_bots[who].item, item.at) < 20.0f &&
          Flat(g_players[who].at, item.at) < far)
        cost += 700.0f;
    if (cost < best) best = cost, found = int(i);
  }
  return found;
}

// Somewhere to walk to within so far of a place; -1 if there's nowhere.
int32_t About(const Vec& place, float within, float height = 70.0f) {
  for (int i = 0; i < 10; ++i) {
    const float turn = Random(0.0f, 6.283f), far = within * std::sqrt(Random(0.0f, 1.0f));
    const int32_t n = Find({place.x + std::cos(turn) * far, place.y + std::sin(turn) * far, place.z}, height);
    if (n >= 0) return n;
  }
  return Nearest(place);
}

bool Runner(int number) {  // Bond where he has something to do himself
  return (g_goal.mode == kEscape || g_goal.mode == kBombs) && g_goal.who == number;
}

bool InZone(const Vec& at, float within) {
  return g_goal.mode == kCapture && !g_goal.at.empty() && Flat(at, g_goal.at[0]) < within &&
         at.z > g_goal.at[0].z - 60.0f && at.z < g_goal.at[0].z + 120.0f;  // from its floor up, not the one below
}

// Who goes for the zone and stays in it, whatever goes on around: a side takes it by being in it alone for 5 seconds. All
// of them but the snipers while it isn't theirs, half of them once it is (user, 25 Dec: they weren't capturing it).
bool Capturer(int number) {
  if (g_goal.mode != kCapture || g_goal.at.empty()) return false;
  const uint32_t team = g_players[number].team;
  const bool ours = (g_goal.who == 2 && team == 2) || (g_goal.who == 3 && team == 1);
  if (!ours) return TraitsOf(number).type != kMarksman;
  int before = 0;  // how many of its side come before it
  for (int who = 0; who < number; ++who)
    before += g_bots[who].playing && g_players[who].team == team && TraitsOf(who).type != kMarksman;
  return TraitsOf(number).type != kMarksman && before % 2 == 0;
}

// Who's after the golden gun whatever goes on around: while it's free all but the snipers and campers, while somebody has it
// two in three of those are after them (user, 25 Dec: they did neither; every shot nearby led them off).
bool Seeker(int number) {
  if (g_goal.mode != kGoldenGun || g_goal.at.empty() || g_goal.who == number || TraitsOf(number).type >= kMarksman) return false;
  return g_goal.who < 0 || (number + g_goal.who) % 3 != 0;
}

// On the way to what the mode is about, and not to be led off it.
bool OnTheWay(int number) {
  return (Capturer(number) && !InZone(g_players[number].at, 200.0f)) || Seeker(number);
}

// The ways into the zone, for those who guard them: a place on each, 350 or so from it, and which way they'd come from.
struct WayIn {
  int32_t node;
  float yaw;
};
std::vector<WayIn> g_ways_in;
Vec g_ways_zone;
size_t g_ways_nodes = 0;

void FindWaysIn() {
  const Vec& zone = g_goal.at[0];
  if (Flat(zone, g_ways_zone) < 50.0f && g_nodes.size() < g_ways_nodes + g_ways_nodes / 10 + 1) return;
  g_ways_in.clear(), g_ways_zone = zone, g_ways_nodes = g_nodes.size();
  constexpr float kNear = 380.0f;
  std::vector<float> far(g_nodes.size(), 1e9f);
  std::vector<int32_t> from(g_nodes.size(), -1), open, ring;
  std::priority_queue<std::pair<float, int32_t>, std::vector<std::pair<float, int32_t>>, std::greater<>> next;
  for (size_t i = 0; i < g_nodes.size(); ++i)
    if (InZone(g_nodes[i].at, 120.0f)) far[i] = 0.0f, next.push({0.0f, int32_t(i)});
  while (!next.empty()) {
    const auto [so_far, n] = next.top();
    next.pop();
    if (so_far > far[n]) continue;
    if (so_far >= kNear) {
      ring.push_back(n);
      continue;
    }
    for (int side = 0; side < 8; ++side) {
      Way way;
      const int32_t to = Side(n, side, way);
      if (to < 0 || (way != kWalk && way != kJumpUp)) continue;
      const float cost = so_far + kGrid * (side < 4 ? 1.0f : 1.414f);
      if (cost < far[to]) far[to] = cost, from[to] = n, next.push({cost, to});
    }
  }
  while (!ring.empty() && g_ways_in.size() < 8) {  // those close to each other are one way
    std::vector<int32_t> group{ring[0]}, rest;
    for (size_t i = 1; i < ring.size(); ++i) {
      const bool joins = std::any_of(group.begin(), group.end(), [&](int32_t n) {
        return Flat(g_nodes[n].at, g_nodes[ring[i]].at) < 45.0f && std::abs(g_nodes[n].at.z - g_nodes[ring[i]].at.z) < 60.0f;
      }) && Flat(g_nodes[group[0]].at, g_nodes[ring[i]].at) < 260.0f;
      (joins ? group : rest).push_back(ring[i]);
    }
    const bool leads_on = std::any_of(group.begin(), group.end(), [](int32_t n) {
      return std::count(std::begin(g_nodes[n].way), std::end(g_nodes[n].way), kWalk) >= 3;
    });
    int32_t back = group[group.size() / 2], here = back;
    for (int i = 0; i < 8 && from[back] >= 0; ++i) back = from[back];
    // Beside a wall if there's one near.
    float best = -1.0f;
    for (const int32_t n : group) {
      const int walls = int(std::count(g_nodes[n].way, g_nodes[n].way + 4, kNone));
      if (const float good = std::min(walls, 2) * 60.0f - Flat(g_nodes[n].at, g_nodes[here].at) * 0.5f + 200.0f; good > best)
        best = good, back = n;
    }
    here = back;
    for (int i = 0; i < 8 && from[back] >= 0; ++i) back = from[back];
    if (leads_on)
      g_ways_in.push_back({here, std::atan2(g_nodes[here].at.y - g_nodes[back].at.y, g_nodes[here].at.x - g_nodes[back].at.x) * kDegrees});
    ring = std::move(rest);
  }
  REXLOG_INFO("bots: {} ways into the zone at {:.0f} {:.0f}", g_ways_in.size(), zone.x, zone.y);
}

// Who guards the ways in once the zone is its side's: two of those who don't stay in it, or one of a small side.
bool Guards(int number) {
  if (g_goal.mode != kCapture || g_goal.at.empty() || g_goal.who < 2 || Capturer(number) || TraitsOf(number).type == kMarksman) return false;
  const uint32_t team = g_players[number].team;
  if (team != (g_goal.who == 2 ? 2u : 1u)) return false;
  int before = 0, side = 0;
  for (int who = 0; who < kMaxClients; ++who) {
    if (g_players[who].team != team || !(g_bots[who].playing || g_players[who].playing)) continue;
    ++side;
    before += who < number && g_bots[who].playing && !Capturer(who) && TraitsOf(who).type != kMarksman;
  }
  return before < (side >= 5 ? 2 : 1);
}

// The way in to guard: one nobody else has, where the others were seen last.
int ChooseWay(int number) {
  int found = -1;
  float best = 1e9f;
  for (size_t i = 0; i < g_ways_in.size(); ++i) {
    bool taken = false;
    for (int who = 0; who < kMaxClients; ++who)
      taken |= who != number && g_bots[who].playing && g_bots[who].watch == int(i) && g_players[who].team == g_players[number].team;
    if (taken) continue;
    const float near = std::min(NearestEnemy(number, g_nodes[g_ways_in[i].node].at), 2500.0f) + Random(0.0f, 500.0f);
    if (near < best) best = near, found = int(i);
  }
  return found;
}

// How many of its side's bots, Bond apart, come before one: to share out what there is to do.
int Rank(int number) {
  int before = 0;
  for (int who = 0; who < number; ++who)
    before += g_bots[who].playing && g_players[who].team == g_players[number].team && !Runner(who);
  return before;
}

// Where the mode wants a bot to go; -1: nowhere in particular, it goes for the others.
int32_t Objective(Bot& bot, int number, const Vec& at) {
  if (g_goal.at.empty()) return -1;
  const int who = g_goal.who;
  const bool known = who >= 0 && who < kMaxClients && g_players[who].playing;
  const bool friendly = known && g_players[number].team != 0 && g_players[number].team == g_players[who].team;
  auto exactly = [&](const Vec& place) {
    bot.exact = true, bot.place = place;
    int32_t found = Nearest(place);
    if (found >= 0) return found;
    float best = 200.0f;  // on something it can't walk up to: beside that, to jump up from there
    for (size_t i = 0; i < g_nodes.size(); ++i) {
      const float up = std::abs(g_nodes[i].at.z - place.z), off = Flat(g_nodes[i].at, place) + up;
      if (up < 100.0f && off < best) best = off, found = int32_t(i);
    }
    return found;
  };
  switch (g_goal.mode) {
    case kCapture:  // into the zone, and about in it (the smallest are 256 across half)
      return Capturer(number) || Chance(0.5f) ? About(g_goal.at[0], 170.0f, 45.0f) : -1;
    case kEscape:
      if (who == number) return exactly(g_goal.at[0]);
      if (friendly) {  // one in three ahead at the way out, one ahead of Bond on his way there, one beside him
        const int part = Rank(number) % 3;
        if (part == 2) return About(g_goal.at[0], 250.0f);
        if (part == 1) {
          std::vector<int32_t> way;
          const int32_t from = Nearest(g_players[who].at), to = Nearest(g_goal.at[0]);
          const Bot& bond = g_bots[who];
          if (bond.playing && bond.next < bond.route.size()) way.assign(bond.route.begin() + bond.next, bond.route.end());
          else if (from >= 0 && to >= 0) Route(from, to, way);
          if (way.size() > 12) return About(g_nodes[way[std::min<size_t>(24, way.size() - 1)]].at, 80.0f);
        }
        bot.follow = who;
        return About(g_players[who].at, 150.0f);
      }
      return known && Rank(number) % 5 < 2 ? About(g_goal.at[0], 450.0f) : -1;  // two in five wait there, the rest hunt him
    case kBombs: {
      if (who == number) {
        const Vec* best = nullptr;
        float nearest = 1e9f;
        for (const Vec& bomb : g_goal.at) {
          const bool failed = bot.not_item_until > g_last_time && Flat(bomb, bot.not_item) < 20.0f;
          // The nearest, but not into the arms of those he knows to be there.
          float far = Flat(bomb, at) + Random(0.0f, 150.0f);
          for (int foe = 0; foe < kMaxClients; ++foe)
            if (Enemies(number, foe) && g_last_time - bot.known[foe].when < 8000 && Flat(bot.known[foe].at, bomb) < 600.0f) far += 700.0f;
          if (!failed && far < nearest) nearest = far, best = &bomb;
        }
        return exactly(best ? *best : g_goal.at[g_random() % g_goal.at.size()]);
      }
      // Three in five guard the bombs, shared out among those that are left; the rest hunt Bond.
      return known && Rank(number) % 5 < 3 ? About(g_goal.at[Rank(number) % g_goal.at.size()], 350.0f) : -1;
    }
    case kGoldenGun:
      if (who < 0) return Seeker(number) || Chance(0.3f) ? exactly(g_goal.at[0]) : -1;
      if (known && who != number && (Seeker(number) || Chance(0.2f))) {
        bot.prey = who;
        return Nearest(g_players[who].at);
      }
      return -1;
    default: return -1;
  }
}

// A place to stay at for a sniper or a camper: near, good, not the last one, nobody of its own there. Where the mode is
// about a place that its side holds or guards, one from which to watch it. -1: none.
int ChoosePerch(const Bot& bot, int number, const Vec& at) {
  const bool sniper = TraitsOf(number).type == kMarksman;
  const bool about = !g_goal.at.empty() && g_goal.mode != kGoldenGun;
  int found = -1;
  float best = 0.0f;
  for (size_t i = 0; i < g_perches.size(); ++i) {
    const Perch& perch = g_perches[i];
    const Vec& there = g_nodes[perch.node].at;
    float good = sniper ? perch.sniper : perch.camper;
    if (good <= 0.0f || Flat(there, bot.last_perch) < 400.0f) continue;
    const float far = Flat(there, at);
    if (far > 3000.0f) continue;
    if (sniper) {  // where there's somebody to look at
      const float near = NearestEnemy(number, there);
      good += near < 500.0f ? -500.0f : near < 2200.0f ? 500.0f : 0.0f;
    }
    good += Random(0.0f, 700.0f) + 500.0f - far * 0.35f - 400.0f * Mates(number, there, 250.0f);
    if (about) {
      const float off = Flat(there, g_goal.at[number % g_goal.at.size()]);
      if (off > (sniper ? 1600.0f : 900.0f)) continue;
    }
    if (good > best) best = good, found = int(i);
  }
  return found;
}

// Somewhere off to a side to go round by, where few of its own are: -1 if nothing suits.
int32_t Round(int number, const Vec& at, const Vec& to) {
  const float straight = Flat(at, to);
  if (straight < 500.0f) return -1;
  int32_t found = -1;
  float best = 250.0f;
  for (int i = 0; i < 24; ++i) {
    const int32_t n = int32_t(g_random() % g_nodes.size());
    const Vec& by = g_nodes[n].at;
    const float length = Flat(at, by) + Flat(by, to);
    if (length > straight * 1.9f + 200.0f || Flat(at, by) < 200.0f || Flat(by, to) < 200.0f) continue;
    const float aside = std::abs((to.x - at.x) * (by.y - at.y) - (to.y - at.y) * (by.x - at.x)) / straight;
    if (const float good = aside - 250.0f * Mates(number, by, 400.0f); good > best) best = good, found = n;
  }
  return found;
}

void NewRoute(Bot& bot, int number, const Vec& at, int32_t time) {
  bot.flank = 0;
  bot.covering = false;
  if (g_route_made || time < bot.rest || g_nodes.size() < 200) return;
  g_route_made = true;
  g_kept_off.clear();
  for (const Missile& mine : g_mines)
    if (std::find(bot.minds.begin(), bot.minds.end(), mine.entity) != bot.minds.end()) g_kept_off.push_back(mine.at);
  bot.rest = time + 500;
  const int32_t from = Nearest(at);
  if (from < 0) return;
  int32_t to = -1;
  bot.prey = bot.follow = -1, bot.route_at = time, bot.fetching = bot.exact = false;
  if (const int item = Runner(number) || ((Capturer(number) || Seeker(number)) && g_players[number].best >= kArmed) ? -1 : Wanted(number, at, time); item >= 0) {
    to = Nearest(g_items[item].at);
    bot.fetching = to >= 0, bot.item = g_items[item].at, bot.item_weapon = g_items[item].weapon, bot.item_since = 0;
  }
  const bool near_zone = g_goal.mode != kCapture || g_goal.at.empty() || Flat(bot.seen, g_goal.at[0]) < 500.0f;
  const bool captures = Capturer(number), split = bot.split;
  bot.split = false;
  if (split || Seeker(number)) bot.chase = false;
  const bool crowded = g_players[number].team != 0 && Mates(number, bot.seen, 450.0f) >= 2;  // enough after that one
  if (Runner(number) || !near_zone || crowded || (captures && !InZone(bot.seen, 200.0f))) bot.chase = false;
  if (split && !captures && to < 0) to = Search(bot, number, at);
  const Type type = TraitsOf(number).type;
  bot.perch = -1;
  if (to < 0 && type >= kMarksman && !Runner(number) && !captures && g_players[number].best >= kArmed && !g_perches.empty()) {
    const auto& held = g_players[number].held;
    const bool suits = type == kGuard || std::any_of(held.begin(), held.end(), [](const Held& gun) {
                         return g_weapons[gun.weapon].kind == kSniper;
                       });
    if (suits && Chance(bot.chase ? 0.6f : 0.8f))
      if (bot.perch = ChoosePerch(bot, number, at); bot.perch >= 0) to = g_perches[bot.perch].node, bot.chase = false;
  }
  bot.watch = -1;
  if (to < 0 && !bot.chase && Guards(number)) {
    FindWaysIn();
    if (bot.watch = ChooseWay(number); bot.watch >= 0) to = g_ways_in[bot.watch].node;
  }
  if (to < 0 && !bot.chase) to = Objective(bot, number, at);
  if (to >= 0) {
  } else if (bot.chase) {
    bot.chase = false;
    to = Nearest(bot.seen);
  } else if (g_random() % 10 < (g_players[number].team ? 7 : 9)) {  // towards somebody: mostly whoever is near
    const float spread = g_random() % 10 < 7 ? 500.0f : 5000.0f;
    float best = 1e9f;
    for (int who = 0; who < kMaxClients; ++who) {
      const Sighting& last = bot.known[who];
      if (!Enemies(number, who) || time - last.when > 15000) continue;
      const float far = Flat(last.at, at) + Random(0.0f, spread) + (time - last.when) * 0.05f +
                        (g_players[number].team ? 450.0f * Mates(number, last.at, 400.0f) : 0.0f);  // enough on that one
      if (far < best) best = far, bot.prey = who;
    }
    if (bot.prey >= 0) to = Nearest(bot.known[bot.prey].at);
  }
  if (to < 0) to = Search(bot, number, at);
  for (int i = 0; i < 12 && (to < 0 || i > 0); ++i) {  // or somewhere else, the first that's far enough
    to = int32_t(g_random() % g_nodes.size());
    if (Flat(g_nodes[to].at, at) > 600.0f) break;
  }
  g_taste = 0;
  if (!bot.fetching && !bot.exact && !Runner(number) && bot.follow < 0) {
    g_taste = g_random() | 1u;
    g_crowd.clear();
    for (int who = 0; who < kMaxClients && g_players[number].team; ++who) {
      const Bot& mate = g_bots[who];
      if (who == number || !g_players[who].playing || g_players[who].team != g_players[number].team) continue;
      g_crowd[Patch(g_players[who].at)] += 1.2f;
      uint64_t last = 0;
      for (size_t i = mate.next; mate.playing && i < mate.route.size(); i += 4)
        if (const uint64_t patch = Patch(g_nodes[mate.route[i]].at); patch != last) g_crowd[patch] += 1.2f, last = patch;
    }
  }
  bool found_way = false;
  // Bond doesn't always take the short way out.
  if (g_goal.mode == kEscape && Runner(number) && bot.exact && Flat(at, g_goal.at[0]) > 1200.0f && Chance(0.5f))
    if (const int32_t by = Round(number, at, g_nodes[to].at); by >= 0 && Route(from, by, bot.route)) {
      std::vector<int32_t> rest;
      if (Route(by, to, rest)) bot.flank = bot.route.size(), bot.route.insert(bot.route.end(), rest.begin() + 1, rest.end()), found_way = true;
    }
  const bool holds = g_goal.mode == kCapture && !g_goal.at.empty() && Flat(at, g_goal.at[0]) < 400.0f;
  if (g_taste && !holds && (split || !(captures && Chance(0.6f))) && Chance(split ? 1.0f : 0.05f + TraitsOf(number).flank + (Mates(number, at, 400.0f) >= 2 ? 0.4f : 0.0f)))
    if (const int32_t by = Round(number, at, g_nodes[to].at); by >= 0 && Route(from, by, bot.route)) {
      std::vector<int32_t> rest;
      if (Route(by, to, rest)) {
        bot.flank = bot.route.size();
        bot.route.insert(bot.route.end(), rest.begin() + 1, rest.end());
        found_way = true, ++g_flanks;
      }
    }
  if (!found_way) found_way = Route(from, to, bot.route);
  g_taste = 0;
  if (!found_way) {  // no way there: to one of the places there is a way to
    ++g_detours;
    bot.exact = false, bot.perch = -1;
    if (bot.fetching) bot.fetching = false, bot.not_item = bot.item, bot.not_item_until = time + 30000;
    for (int i = 0; i < 12; ++i) {
      to = g_reachable[g_random() % g_reachable.size()];
      if (Flat(g_nodes[to].at, at) > 300.0f) break;
    }
    Retrace(to, bot.route);
  }
  bot.next = 0;
}

// On to the next place of the route once at this one, or closer to the one after it.
void Advance(Bot& bot, const Vec& at) {
  while (bot.next < bot.route.size()) {
    const Vec& p = g_nodes[bot.route[bot.next]].at;
    const bool level = std::abs(p.z - at.z) < 40.0f;
    const bool past = level && bot.next + 1 < bot.route.size() &&
                      Flat(g_nodes[bot.route[bot.next + 1]].at, at) < Flat(g_nodes[bot.route[bot.next + 1]].at, p);
    if (!(level && Flat(p, at) < 12.0f) && !past) break;
    ++bot.next;
  }
}

struct Command {
  uint32_t buttons = 0;
  float yaw = 0.0f, pitch = 0.0f;
  float forward = 0.0f, right = 0.0f;
  uint32_t weapon = 0;  // 0: the one it has
  uint32_t grenade = 0;
};

// Walks in a direction of the map while looking along the command's yaw.
void Walk(Command& c, float direction, float speed = 1.0f) {
  const float off = (c.yaw - direction) / kDegrees;
  c.forward = std::cos(off) * speed, c.right = std::sin(off) * speed;
}

// How far up to aim (degrees) for a grenade to come down at a place: the flat way there, or the high one if something's in
// the flat one's way. False if both are blocked.
bool Lob(Tracer& trace, const Throwable& t, const Vec& eyes, const Vec& to, float& aim) {
  const float far = std::max(Flat(to, eyes), 1.0f), up = to.z - eyes.z;
  auto height = [&](float angle, float at) {
    const float when = at / (t.speed * std::cos(angle / kDegrees));
    return (t.speed * std::sin(angle / kDegrees) + t.up) * when - 400.0f * when * when;
  };
  auto clear = [&](float angle) {
    Vec from = eyes;
    for (int i = 1; i <= 8; ++i) {
      const float part = i / 8.0f * 0.95f;
      const Vec next{eyes.x + (to.x - eyes.x) * part, eyes.y + (to.y - eyes.y) * part, eyes.z + height(angle, far * part)};
      if (!trace.Sees(from, next)) return false;
      from = next;
    }
    return true;
  };
  bool reaches = false;
  for (float angle = -60.0f; angle <= 70.0f; angle += 1.0f) {
    const bool over = height(angle, far) >= up;
    if (over == reaches) continue;  // only where it comes down right there
    reaches = over;
    if (!clear(angle)) continue;
    aim = angle;
    return true;
  }
  return false;
}

// Whom the bot sees: the one it's fighting while in sight (unless somebody else comes much closer), else the nearest.
void Look(Bot& bot, int number, Tracer& trace, int32_t time) {
  const Player& me = g_players[number];
  const Skill skill = SkillOf(number);
  const Vec eyes{me.at.x, me.at.y, me.at.z + me.eyes};
  if (me.health < bot.health) bot.hurt_at = time;
  bot.health = me.health;
  bool head = false;
  auto sees = [&](int who) {
    if (who < 0 || !Enemies(number, who)) return false;
    const Player& other = g_players[who];
    const float far = Flat(other.at, me.at);
    if (far > 3500.0f) return false;
    const float off = std::abs(Turn(std::atan2(other.at.y - me.at.y, other.at.x - me.at.x) * kDegrees - bot.yaw));
    const bool heard = far < 150.0f || (far < skill.hearing && other.speed > 150.0f);
    // With only a pistol it goes for a weapon first, and leaves people far off alone.
    if (me.best < kArmed && bot.fetching && far > 900.0f && time - bot.hurt_at > 1500) return false;
    if (who != bot.enemy && off > 70.0f && !heard && time - bot.hurt_at > 1500) return false;
    if (who == bot.ignored && time < bot.ignored_until && far > 200.0f && time - bot.hurt_at > 600) return false;
    head = false;
    if (trace.Sees(eyes, {other.at.x, other.at.y, other.at.z + other.eyes * 0.7f})) return true;
    return head = trace.Sees(eyes, {other.at.x, other.at.y, other.at.z + other.eyes});
  };
  auto nearest = [&](float within) {
    int found = -1;
    for (int who = 0; who < kMaxClients; ++who) {
      // Whoever has the golden gun counts double.
      const float far = Flat(g_players[who].at, me.at) * (g_goal.mode == kGoldenGun && who == g_goal.who ? 0.5f : 1.0f);
      if (who != bot.enemy && far < within && sees(who)) within = far, found = who, bot.head = head;
    }
    return found;
  };
  auto turn_to = [&](int who) {
    const bool again = who == bot.last_enemy && time - bot.seen_at < 4000;  // it was waiting for this one
    bot.enemy = who, bot.seen_since = again ? time - skill.reaction * 2 / 3 : time;
    bot.seen_at = time, bot.seen = g_players[who].at;
    bot.known[who] = {bot.seen, time};
    if (!(me.cover & kInCover) && !Runner(number) && !OnTheWay(number) && !(bot.covering && !bot.cover_at)) bot.route.clear(), bot.next = 0, bot.covering = false;
    bot.reload = false, bot.hold_until = 0;
    bot.error_until = bot.burst_until = bot.pause_until = 0;
    bot.enemy_health = g_players[who].health, bot.hit_at = time;
    ++g_fights;
  };
  if (bot.enemy >= 0 && g_players[bot.enemy].health < bot.enemy_health) bot.hit_at = time;
  if (bot.enemy >= 0) bot.enemy_health = g_players[bot.enemy].health;
  if (bot.enemy >= 0 && time - bot.hit_at > 5000 && Flat(g_players[bot.enemy].at, me.at) > 200.0f) {
    bot.ignored = bot.enemy, bot.ignored_until = time + 5000;  // something's in the way: from somewhere else
    bot.enemy = -1, bot.rest = 0, bot.reload = true;
    return;
  }
  if (sees(bot.enemy)) {
    bot.head = head;
    bot.seen = g_players[bot.enemy].at, bot.seen_at = time;
    bot.known[bot.enemy] = {bot.seen, time};
    if (time >= bot.look_at) {
      bot.look_at = time + 500;
      if (const int closer = nearest(Flat(bot.seen, me.at) * 0.5f); closer >= 0) turn_to(closer);
    }
    return;
  }
  if (bot.enemy >= 0 && (time - bot.seen_at > 350 || !Enemies(number, bot.enemy))) {  // out of sight, or dead
    const bool alive = Enemies(number, bot.enemy);
    bot.last_enemy = bot.enemy, bot.enemy = -1;
    bot.chase = alive, bot.reload = true, bot.rest = 0;
    if (!alive) return;
    bot.watch_until = time + skill.remember;
    bot.fire_until = Chance(0.6f) ? time + int32_t(Random(200.0f, 700.0f)) : 0;
    const float far = Flat(bot.seen, me.at);
    if (far > 280.0f && far < 1300.0f && time > bot.no_grenade && !me.grenades.empty() &&
        Chance(TraitsOf(number).grenade * 3.0f)) {
      const uint32_t grenade = me.grenades[g_random() % me.grenades.size()];
      const float part = g_throwables[grenade].kind == kFrag ? 0.88f : 1.0f;  // a frag rolls on
      const Vec to{me.at.x + (bot.seen.x - me.at.x) * part, me.at.y + (bot.seen.y - me.at.y) * part, bot.seen.z + 12.0f};
      if (!Lob(trace, g_throwables[grenade], eyes, to, bot.lob)) return;
      bot.grenade = grenade;
      bot.grenade_at = time, bot.no_grenade = time + int32_t(Random(12000.0f, 25000.0f));
      bot.fire_until = 0;
      ++g_grenades;
    }
  }
  if (bot.enemy >= 0 || bot.thinks % 2) return;
  if (bot.covering && bot.cover_at && time - bot.cover_at < 600) return;  // getting down
  if (const int who = nearest(1e9f); who >= 0) turn_to(who);
}

// The part of the way to go in a turn, given what it is for a turn of 100 ms: that's how often bots think at 30 FPS, where
// their aim was tried (user, 25 Dec), and it's to be the same at other frame rates.
float g_turn = 0.1f;  // seconds, of the bot whose turn it is
float Part(float of_100ms) { return 1.0f - std::pow(1.0f - of_100ms, g_turn / 0.1f); }

// Turns towards a yaw and pitch, at most so far.
void TurnTo(Bot& bot, float yaw, float pitch, float most) {
  const float part = Part(0.6f);
  bot.yaw = Turn(bot.yaw + std::clamp(Turn(yaw - bot.yaw) * part, -most, most));
  bot.pitch = std::clamp(bot.pitch + std::clamp((pitch - bot.pitch) * part, -most, most), -80.0f, 80.0f);
}

// Somebody of its own side is about where it's aiming, nearer than the enemy.
bool FriendInTheWay(int number, float yaw, float far) {
  const Player& me = g_players[number];
  if (me.team == 0) return false;
  const float x = std::cos(yaw / kDegrees), y = std::sin(yaw / kDegrees);
  for (int who = 0; who < kMaxClients; ++who) {
    const Player& other = g_players[who];
    if (who == number || !other.playing || other.team != me.team) continue;
    const float dx = other.at.x - me.at.x, dy = other.at.y - me.at.y, along = dx * x + dy * y;
    if (along > 0.0f && along < far && std::abs(dx * y - dy * x) < 24.0f) return true;
  }
  return false;
}

Command Fight(Bot& bot, int number, int32_t time, float seconds) {
  const Player &me = g_players[number], &other = g_players[bot.enemy];
  const Skill skill = SkillOf(number);
  const Traits& traits = TraitsOf(number);
  const bool visible = bot.seen_at == time;
  const float far = std::max(Flat(bot.seen, me.at), 1.0f);
  const int32_t since = time - bot.seen_since;
  if (time >= bot.error_until) {  // where it thinks it's aiming, a little off, less so the longer it aims
    float size = skill.error * (1.7f - std::min(since, 2500) / 2500.0f);
    if (time - bot.hurt_at < 400) size *= 1.4f;
    if (bot.crouch) size *= 0.8f;
    if (me.weapon < kWeaponCount && g_weapons[me.weapon].kind == kSniper && far > 250.0f) size *= 0.4f;  // through a scope
    std::normal_distribution<float> spread(0.0f, size);
    bot.to_error_x = spread(g_random), bot.to_error_y = spread(g_random) * 0.5f;
    bot.error_until = time + int32_t(Random(250.0f, 500.0f));
  }
  bot.error_x += (bot.to_error_x - bot.error_x) * Part(0.3f);
  bot.error_y += (bot.to_error_y - bot.error_y) * Part(0.3f);
  const float ahead = std::atan2(bot.seen.y - me.at.y, bot.seen.x - me.at.x) * kDegrees;
  const float drop = me.at.z + me.eyes - (bot.seen.z + other.eyes * (bot.head ? 1.0f : 0.75f));
  const float want_yaw = ahead + bot.error_x;
  const float want_pitch = std::atan2(drop, far) * kDegrees + bot.error_y;  // down is positive
  TurnTo(bot, want_yaw, want_pitch, skill.turn * seconds);

  Choose(bot, number, far, true, time);
  const Held* hand = InHand(me);
  const bool dry = !me.held.empty() && me.best <= 0.0f;  // nothing left to shoot with: only a swing
  const Kind kind = me.weapon < kWeaponCount ? g_weapons[me.weapon].kind : kUnarmed;
  Command c;
  c.yaw = bot.yaw, c.pitch = bot.pitch;
  const bool level = std::abs(bot.seen.z - me.at.z) < 45.0f;
  // A swing at whoever is in reach.
  if (visible && level && far < 72.0f && since > skill.reaction / 2 && time >= bot.melee_at &&
      std::abs(Turn(ahead - bot.yaw)) < 35.0f) {
    bot.melee_at = time + int32_t(skill.melee * Random(0.8f, 1.4f));
    bot.melee_until = time + 120;
    ++g_swings;
  }
  if (time < bot.melee_until) c.buttons |= kButtonMelee;
  const float on_target = (kind == kSniper ? 0.4f : 2.0f) + std::atan2(18.0f, far) * kDegrees;
  if (visible && far > (kind == kSniper ? 250.0f : 800.0f) && !me.reloading) c.buttons |= kButtonAim;
  const bool empty = hand && hand->clip <= 0;
  if (empty && hand->stock > 0 && !me.reloading && bot.thinks % 4 < 2) c.buttons |= kButtonReload;
  if (visible && !dry && !empty && since > skill.reaction && std::abs(Turn(want_yaw - bot.yaw)) < on_target &&
      std::abs(want_pitch - bot.pitch) < on_target && time >= bot.pause_until && time >= bot.melee_until &&
      !FriendInTheWay(number, bot.yaw, far)) {
    if (!bot.burst_until) bot.burst_until = time + int32_t(far < 300.0f ? 900.0f : Random(250.0f, 600.0f));
    if (time % 400 < 300) c.buttons |= kButtonAttack;  // let go now and then: one shot a press for some weapons
    if (time >= bot.burst_until) bot.burst_until = 0, bot.pause_until = time + int32_t(Random(150.0f, 400.0f));
  }
  // Crouches for a longer shot, or jumps sideways, as it's inclined to.
  if (time >= bot.stance_at) {
    bot.crouch = visible && far > 600.0f && Chance(traits.crouch);
    bot.stance_at = time + int32_t(Random(1500.0f, 3000.0f));
  }
  if (far < 400.0f) bot.crouch = false;
  if (bot.crouch) c.buttons |= kButtonCrouch;
  if (visible && me.ground && !bot.crouch && far > 100.0f && far < 700.0f && since > skill.reaction &&
      time >= bot.jump_at) {
    bot.jump_at = time + int32_t(Random(2500.0f, 6000.0f));
    if (Chance(traits.jump)) c.buttons |= kButtonJump;
  }
  // Closer while far, sideways when near, at them when it's about to swing (by temper), away to reload; where there's
  // ground.
  if (time >= bot.strafe_until) {
    bot.strafe = Chance(0.5f) ? 1.0f : -1.0f;
    bot.strafe_until = time + int32_t(Random(500.0f, 1400.0f));
  }
  const bool rush = !bot.covering && far < 160.0f && level && traits.rush > 0.45f;
  const float push = traits.type == kRusher ? 120.0f : traits.type >= kMarksman ? 1400.0f
                     : kind == kShotgun ? 130.0f : kind == kSniper ? 1200.0f : 350.0f;  // closer than this it stays put
  const float lean = rush || dry ? 5.0f : me.reloading ? 125.0f : far > push ? 35.0f : 80.0f;
  auto ground = [&](float direction) {
    const Vec there{me.at.x + std::cos(direction / kDegrees) * 45.0f, me.at.y + std::sin(direction / kDegrees) * 45.0f,
                    me.at.z};
    return Find(there, 25.0f) >= 0;
  };
  bool moved = false;
  const bool captures = Capturer(number), inside = InZone(me.at, 200.0f);
  const bool seeks = Seeker(number) && bot.enemy != g_goal.who;
  if (Runner(number) || bot.covering || ((seeks || (captures && !inside)) && far > 90.0f)) {  // on its way all the same, shooting
    Advance(bot, me.at);
    if (bot.next < bot.route.size()) {
      const Vec& to = g_nodes[bot.route[bot.next]].at;
      Walk(c, std::atan2(to.y - me.at.y, to.x - me.at.x) * kDegrees);
      if (me.ground && to.z - me.at.z > kStep + 1.0f && Flat(to, me.at) < 45.0f) c.buttons |= kButtonJump;
      c.buttons &= ~kButtonCrouch;
      moved = true;
    }
  }
  // Not on top of its own: sideways away from them, and no closer to the enemy while others are at it in front.
  if (me.team != 0 && !moved && !rush && far > 200.0f) {
    float away_x = 0.0f, away_y = 0.0f;
    int close = 0, before = 0;
    for (int who = 0; who < kMaxClients; ++who) {
      const Player& mate = g_players[who];
      const float off = Flat(mate.at, me.at);
      if (who == number || !mate.playing || mate.team != me.team || off > 300.0f || std::abs(mate.at.z - me.at.z) > 80.0f)
        continue;
      ++close, before += Flat(mate.at, bot.seen) < far;
      const float weight = (300.0f - off) / 300.0f / std::max(off, 10.0f);
      away_x += (me.at.x - mate.at.x) * weight, away_y += (me.at.y - mate.at.y) * weight;
    }
    if (close && std::hypot(away_x, away_y) > 0.05f) {
      const float side = Turn(std::atan2(away_y, away_x) * kDegrees - ahead);
      const float towards = ahead + std::clamp(side, before >= 2 ? -110.0f : -85.0f, before >= 2 ? 110.0f : 85.0f);
      const float best = std::abs(side) < 45.0f && before >= 1 ? ahead + (side < 0.0f ? -75.0f : 75.0f) : towards;
      if (ground(best)) Walk(c, best), moved = true;
    }
  }
  if (captures && inside && !moved) {  // about in the zone, not out of it
    const Vec& middle = g_goal.at[0];
    const float side = ahead + 85.0f * bot.strafe;
    const Vec there{me.at.x + std::cos(side / kDegrees) * 45.0f, me.at.y + std::sin(side / kDegrees) * 45.0f, me.at.z};
    const float back = std::atan2(middle.y - me.at.y, middle.x - me.at.x) * kDegrees;
    if (InZone(there, 190.0f) && ground(side)) Walk(c, side), moved = true;
    else if (Flat(middle, me.at) > 60.0f && ground(back)) Walk(c, back), bot.strafe = -bot.strafe, moved = true;
  }
  // With only a pistol, or no rounds: to a weapon nearby, shooting; not when they're close and there's still a shot.
  if (me.best < kArmed && far > 120.0f && (far > 300.0f || empty)) {  // (not for a grenade: that takes a gun first)
    if (const int item = Wanted(number, me.at, time); item >= 0 && Flat(g_items[item].at, me.at) < 700.0f) {
      const float direction = std::atan2(g_items[item].at.y - me.at.y, g_items[item].at.x - me.at.x) * kDegrees;
      if (moved = ground(direction); moved) Walk(c, direction);
    }
  }
  for (int i = 0; i < 2 && !moved && !(rush && far < 40.0f); ++i, bot.strafe = -bot.strafe) {
    const float direction = ahead + lean * bot.strafe;
    if (!ground(direction)) continue;
    Walk(c, direction);
    break;
  }
  bot.was_at = time, bot.was = me.at;
  return c;
}

// Pulls the pin, aims at where the enemy went, and lets go. False once it's over.
bool Grenade(Bot& bot, int number, int32_t time, float seconds, Command& c) {
  constexpr int32_t kHeld = 900, kOver = 1600;
  if (!bot.grenade_at) return false;
  const int32_t since = time - bot.grenade_at;
  if (since > kOver) {
    bot.grenade_at = 0;
    return false;
  }
  const Player& me = g_players[number];
  TurnTo(bot, std::atan2(bot.seen.y - me.at.y, bot.seen.x - me.at.x) * kDegrees, -bot.lob,
         std::max(SkillOf(number).turn, 300.0f) * seconds);
  c.yaw = bot.yaw, c.pitch = bot.pitch;
  c.grenade = bot.grenade;
  if (since < kHeld) c.buttons |= kButtonGrenade;
  bot.was_at = time, bot.was = me.at;
  return true;
}

// The direction from a place that leads furthest from another over known ground; false if none does.
bool Away(const Vec& at, const Vec& from, float& direction) {
  const float straight = std::atan2(at.y - from.y, at.x - from.x) * kDegrees;
  float best = Flat(at, from) + 15.0f;
  bool found = false;
  for (int i = 0; i < 16; ++i) {
    const float yaw = straight + i * 22.5f;
    Vec there = at;
    for (int step = 1; step <= 5; ++step) {
      const Vec next{at.x + std::cos(yaw / kDegrees) * step * 30.0f, at.y + std::sin(yaw / kDegrees) * step * 30.0f, there.z};
      const int32_t n = Find(next, 25.0f);
      if (n < 0) break;
      there = {next.x, next.y, g_nodes[n].at.z};
    }
    if (const float far = Flat(there, from); far > best) best = far, direction = yaw, found = true;
  }
  return found;
}

// Runs from a frag that lands near it, if it notices it: an enemy's or its own.
bool Dodge(Bot& bot, int number, Tracer& trace, int32_t time, float seconds, Command& c) {
  const Player& me = g_players[number];
  const Missile* near = nullptr;
  float best = 330.0f;
  for (const Missile& missile : g_missiles) {
    if (missile.kind != kFrag || std::abs(missile.at.z - me.at.z) > 140.0f) continue;
    if (missile.owner != number && missile.owner >= 0 && missile.owner < kMaxClients && !Enemies(number, missile.owner) &&
        g_players[missile.owner].playing)
      continue;
    if (const float far = Flat(missile.at, me.at); far < best) best = far, near = &missile;
  }
  if (!near) {
    bot.danger = 0;
    return false;
  }
  if (near->entity != bot.danger) {
    const Vec eyes{me.at.x, me.at.y, me.at.z + me.eyes};
    if (best > 120.0f && !trace.Sees(eyes, {near->at.x, near->at.y, near->at.z + 8.0f})) return false;
    const Skill skill = SkillOf(number);
    bot.danger = near->entity;
    bot.flee_at = near->owner == number || Chance(skill.alert) ? time + int32_t(skill.reaction * Random(0.8f, 1.3f)) : 0;
    g_dodges += bot.flee_at != 0;
  }
  float direction = 0.0f;
  if (!bot.flee_at || time < bot.flee_at || !Away(me.at, near->at, direction)) return false;
  TurnTo(bot, direction, 0.0f, 600.0f * seconds);
  c.yaw = bot.yaw, c.pitch = bot.pitch;
  Walk(c, direction);
  if (c.forward > 0.88f) c.forward = 1.0f, c.right = 0.0f, c.buttons |= kButtonSprint;
  bot.route.clear(), bot.next = 0, bot.rest = 0, bot.hold_until = 0, bot.grenade_at = 0, bot.covering = false;
  bot.was_at = time, bot.was = me.at;
  return true;
}

// Blinded: it sees nobody, stumbles about, and shoots for a moment at where its enemy was.
bool Dazed(Bot& bot, int number, int32_t time, float seconds, Command& c) {
  const Player& me = g_players[number];
  if (time >= me.dazed_until) return false;
  if (bot.enemy >= 0) bot.fire_until = time + int32_t(Random(300.0f, 1200.0f)), bot.last_enemy = -1;
  bot.enemy = -1, bot.health = me.health;
  if (time >= bot.stagger_until) {
    if (bot.stagger_until == 0 || time - bot.stagger_until > 1000) {
      ++g_dazed;
      const Burst* by = nullptr;
      for (const Burst& burst : g_bursts)
        if (time - burst.when < 1000 && (!by || Flat(burst.at, me.at) < Flat(by->at, me.at))) by = &burst;
      REXLOG_INFO("bots: bot {} dazed for {:.1f} s by {}", number, (me.dazed_until - time) / 1000.0f,
                  !by ? std::string("something")
                      : fmt::format("a {} of player {}'s, {:.0f} away", by->kind == kFlash ? "flash" : "concussion",
                                    by->owner, Flat(by->at, me.at)));
    }
    bot.stagger = Random(-180.0f, 180.0f), bot.stagger_until = time + int32_t(Random(400.0f, 900.0f));
  }
  TurnTo(bot, bot.yaw + std::sin(time / 250.0f) * 12.0f, 10.0f, 90.0f * seconds);
  c.yaw = bot.yaw, c.pitch = bot.pitch;
  if (time < bot.fire_until && bot.thinks % 4 < 3 && !FriendInTheWay(number, bot.yaw, 800.0f)) c.buttons |= kButtonAttack;
  const Vec there{me.at.x + std::cos(bot.stagger / kDegrees) * 40.0f, me.at.y + std::sin(bot.stagger / kDegrees) * 40.0f,
                  me.at.z};
  if (Find(there, 25.0f) >= 0) Walk(c, bot.stagger, 0.6f);
  bot.route.clear(), bot.next = 0, bot.grenade_at = 0, bot.covering = false;
  bot.was_at = time, bot.was = me.at;
  return true;
}

// The nearest known ground (by steps, 340 at most) that nobody a bot knows to be about can see into: a route there.
bool FindCover(Bot& bot, int number, Tracer& trace, int32_t time, bool wall) {
  const Player& me = g_players[number];
  Vec eyes[3];
  int watching = 0;
  for (int who = 0; who < kMaxClients && watching < 3; ++who)
    if (Enemies(number, who) && (who == bot.enemy || time - bot.known[who].when < 3000))
      eyes[watching++] = {bot.known[who].at.x, bot.known[who].at.y, bot.known[who].at.z + 60.0f};
  const int32_t from = Nearest(me.at);
  if (!watching || from < 0) return false;
  const float far = Flat(bot.seen, me.at);
  g_visits.resize(g_nodes.size());
  ++g_round;
  std::priority_queue<std::pair<float, int32_t>, std::vector<std::pair<float, int32_t>>, std::greater<>> open;
  g_visits[from] = {g_round, -1, 0.0f, false};
  open.push({0.0f, from});
  int looked = 0, tested = 0;
  const bool stays = Capturer(number) && InZone(me.at, 200.0f);  // cover in the zone, or none
  while (!open.empty() && tested < 60) {
    const int32_t n = open.top().second;
    open.pop();
    if (g_visits[n].closed) continue;
    g_visits[n].closed = true;
    const Vec at = g_nodes[n].at;
    if (g_visits[n].cost > 340.0f) break;
    // One place in three is looked at; none closer to the enemy than halfway.
    if (++looked % 3 == 0 && g_visits[n].cost > 30.0f && (!stays || InZone(at, 200.0f)) && Flat(at, bot.seen) > far * 0.55f) {
      ++tested;
      bool hidden = true;
      for (int i = 0; i < watching && hidden; ++i) hidden = !trace.Sees(eyes[i], {at.x, at.y, at.z + 48.0f});
      if (hidden && wall) {  // right in front of it, to lean against
        const float off = std::max(Flat(bot.seen, at), 1.0f);
        const Vec there{at.x + (bot.seen.x - at.x) / off * 48.0f, at.y + (bot.seen.y - at.y) / off * 48.0f, at.z + 30.0f};
        hidden = !trace.Sees({at.x, at.y, at.z + 30.0f}, there);
      }
      if (hidden) {
        bot.route.clear();
        Retrace(n, bot.route);
        bot.next = 0;
        return true;
      }
    }
    for (int side = 0; side < 8; ++side) {
      Way way;
      const int32_t next = Side(n, side, way);
      if (next < 0 || way == kJumpUp || way == kClimb) continue;
      const float cost = g_visits[n].cost + kGrid * (side < 4 ? 1.0f : 1.414f) + g_nodes[next].trouble * 60.0f;
      Visit& v = g_visits[next];
      if (v.round == g_round && (v.closed || v.cost <= cost)) continue;
      v = {g_round, n, cost, false};
      open.push({cost, next});
    }
  }
  return false;
}

// Whether to break off a fight for cover: when it's hurt badly or has to reload, and nobody's on it; or, once a fight, to
// go on with it from behind something.
void TakeCover(Bot& bot, int number, Tracer& trace, int32_t time) {
  const Player& me = g_players[number];
  if (bot.covering || time < bot.no_cover || Runner(number) || g_route_made || !me.ground) return;
  const Held* hand = InHand(me);
  const float far = Flat(bot.seen, me.at);
  const bool hurt = me.health * 9 <= bot.most_health * 5 && time - bot.hurt_at < 2500;
  const bool empty = far > 250.0f && (me.reloading || (hand && hand->clip <= 0 && hand->stock > 0));
  if (!hurt && !empty && far > 380.0f && bot.wary != bot.seen_since && !OnTheWay(number) && time - bot.seen_since > 200) {
    bot.wary = bot.seen_since;
    if (!Chance(TraitsOf(number).cover * 0.7f)) return;
    g_route_made = true;
    if (!FindCover(bot, number, trace, time, true)) return;
    bot.covering = true, bot.cover_at = 0, bot.wall_at = 0, bot.walled = false, bot.route_at = time;
    bot.prey = bot.follow = -1, bot.fetching = bot.exact = false;
    ++g_covers;
    return;
  }
  if ((!hurt && !empty) || far < 150.0f) return;
  // An enemy that's nearly down is finished off rather than run from.
  const bool winning = !empty && g_players[bot.enemy].health < me.health;
  bot.no_cover = time + int32_t(Random(2500.0f, 4000.0f));
  if (!Chance(TraitsOf(number).cover * (winning ? 0.4f : 1.0f))) return;
  g_route_made = true;
  const bool wall = FindCover(bot, number, trace, time, true);
  if (!wall && !FindCover(bot, number, trace, time, false)) return;
  bot.covering = true, bot.cover_at = 0, bot.wall_at = 0, bot.walled = !wall, bot.route_at = time;  // (none to lean against)
  bot.prey = bot.follow = -1, bot.fetching = bot.exact = false;
  ++g_covers;
}

// On the way into cover out of the enemy's sight, and in it. False once it's done.
bool Cover(Bot& bot, int number, int32_t time, float seconds, Command& c) {
  if (!bot.covering) return false;
  const Player& me = g_players[number];
  const Held* hand = InHand(me);
  const float loaded = hand ? hand->clip / std::max(g_weapons[hand->weapon].rounds, 1.0f) : 1.0f;
  const bool wants = hand && hand->stock > 0 && loaded < 0.8f;
  auto over = [&] {
    bot.covering = false, bot.cover_at = 0, bot.route.clear(), bot.next = 0, bot.rest = 0;
    bot.no_cover = time + int32_t(Random(5000.0f, 9000.0f)), bot.was_at = time;
    return false;
  };
  if (wants && !me.reloading && bot.thinks % 6 < 2) c.buttons |= kButtonReload;
  const float drop = me.at.z + me.eyes - (bot.seen.z + 45.0f), far = std::max(Flat(bot.seen, me.at), 1.0f);
  Advance(bot, me.at);
  if (bot.next < bot.route.size()) {
    if (time - bot.route_at > 4000 || me.health < bot.most_health / 8) return over();
    const Vec& to = g_nodes[bot.route[bot.next]].at;
    const float direction = std::atan2(to.y - me.at.y, to.x - me.at.x) * kDegrees;
    TurnTo(bot, direction, 0.0f, 500.0f * seconds);
    c.yaw = bot.yaw, c.pitch = bot.pitch;
    Walk(c, direction);
    if (me.ground && to.z - me.at.z > kStep + 1.0f && Flat(to, me.at) < 45.0f) c.buttons |= kButtonJump;
    if (c.forward > 0.88f && !wants && !me.reloading) c.forward = 1.0f, c.right *= 0.5f, c.buttons |= kButtonSprint;
    return true;
  }
  if (!bot.cover_at) bot.cover_at = time;
  bot.was_at = time, bot.was = me.at;
  const int32_t since = time - bot.cover_at;
  if (since < 1100 && !bot.walled && me.ground) {  // up to the wall that hides it, and against it
    const float ahead = std::atan2(bot.seen.y - me.at.y, bot.seen.x - me.at.x) * kDegrees;
    TurnTo(bot, ahead + (since > 350 ? std::sin((since - 350) / 110.0f) * 40.0f : 0.0f), 0.0f, 600.0f * seconds);
    c.yaw = bot.yaw, c.pitch = bot.pitch;
    if (me.near_cover & kCoverNear) c.buttons |= bot.thinks % 3 == 0 ? kButtonCover : 0;
    else Walk(c, ahead, 0.7f);
    return true;
  }
  if (!bot.walled && since >= 1100) bot.walled = true, ++g_no_wall;
  const bool well = me.health * 10 >= bot.most_health * 9;
  if ((well && !wants && !me.reloading && since > 400) || since > 9000) {  // out again, to where it was
    g_recovered += well;
    bot.chase = time - bot.seen_at < 12000 && !Capturer(number) && !Seeker(number);
    return over();
  }
  // Low, facing where they'd come from, looking about a little.
  TurnTo(bot, std::atan2(bot.seen.y - me.at.y, bot.seen.x - me.at.x) * kDegrees + std::sin(time / 700.0f) * 20.0f,
         std::clamp(std::atan2(drop, far) * kDegrees, -20.0f, 20.0f), 240.0f * seconds);
  c.yaw = bot.yaw, c.pitch = bot.pitch;
  c.buttons |= kButtonCrouch;
  return true;
}

// In the game's own cover: hidden until it's well and has rounds, firing blindly now and then at somebody near; then out to
// aim, over the top or round the end of the wall, and back, until there's nobody or they've got round it. False if it isn't.
bool Shelter(Bot& bot, int number, int32_t time, float seconds, Command& c) {
  const Player& me = g_players[number];
  if (!(me.cover & kInCover)) {
    if (bot.walled && bot.wall_at) {  // it has just come out
      bot.wall_at = 0, bot.covering = false, bot.cover_at = 0, bot.route.clear(), bot.next = 0, bot.rest = 0;
      bot.no_cover = time + int32_t(Random(4000.0f, 8000.0f)), bot.was_at = time;
      bot.chase = bot.enemy < 0 && time - bot.seen_at < 12000 && !Capturer(number) && !Seeker(number);
    }
    return false;
  }
  if (!bot.wall_at) {
    bot.wall_at = time, bot.walled = bot.covering = true, bot.leans = 0, bot.along_at = bot.leave_at = 0;
    bot.lean_at = time + int32_t(Random(300.0f, 900.0f)), bot.lean_until = 0;
    ++g_walls;
    REXLOG_INFO("bots: bot {} leans against the wall at {:.0f} {:.0f} {:.0f}", number, me.at.x, me.at.y, me.at.z);
  }
  bot.was_at = time, bot.was = me.at, bot.grenade_at = 0;
  const Held* hand = InHand(me);
  const float loaded = hand ? hand->clip / std::max(g_weapons[hand->weapon].rounds, 1.0f) : 1.0f;
  const bool wants = hand && hand->stock > 0 && loaded < 0.5f;
  const bool well = me.health * 10 >= bot.most_health * 7;
  const Vec& foe = bot.enemy >= 0 ? g_players[bot.enemy].at : bot.seen;
  const float far = std::max(Flat(foe, me.at), 1.0f), ahead = std::atan2(foe.y - me.at.y, foe.x - me.at.x) * kDegrees;
  const float drop = me.at.z + me.eyes - (foe.z + 45.0f);
  // How far they are round to its side of the wall: 1 right behind it.
  const float round = (me.wall.x * (foe.x - me.at.x) + me.wall.y * (foe.y - me.at.y)) / far;
  bool leaning = time >= bot.lean_at && time < bot.lean_until;
  const bool exposed = !leaning && time - bot.hurt_at < 300 && time - bot.wall_at > 700;
  const bool out = bot.leave_at || round > 0.25f || (far < 110.0f && bot.enemy >= 0) || exposed || bot.leans >= 3 || time - bot.wall_at > 16000 ||
                   time - bot.seen_at > 9000;
  if (out) {  // away from it, as people do with the stick (cover_stick_exit is 1: the cover button doesn't leave it)
    if (!bot.leave_at) bot.leave_at = time;
    TurnTo(bot, ahead, 0.0f, 500.0f * seconds);
    c.yaw = bot.yaw, c.pitch = bot.pitch;
    Walk(c, std::atan2(me.wall.y, me.wall.x) * kDegrees);
    c.buttons |= kButtonUncover;
    if (time - bot.leave_at > 1500 && bot.thinks % 8 == 0) c.buttons |= kButtonJump;
    if (time - g_moving_at > 800) bot.leave_at = time;  // nobody can move: the round is over
    if (time - bot.leave_at > 3000) {
      REXLOG_WARN("bots: bot {} can't leave cover (flags {:x}, {:x})", number, me.cover, me.near_cover);
      bot.leave_at = time;
    }
    return true;
  }
  const bool over = (me.near_cover & kOverTop) != 0;
  const bool end = me.cover & kFacesRight ? (me.cover & kEdgeRight) != 0 : (me.cover & kEdgeLeft) != 0;
  if (time >= bot.lean_at && !bot.lean_until) {
    if (!well || wants || me.reloading) bot.lean_at = time + 200;  // not yet
    else if (over || end) {
      bot.lean_until = time + int32_t(Random(1400.0f, 2600.0f)), bot.along_at = 0;
      leaning = true, ++g_leans;
    } else {  // along the wall to its end, the one nearer to them first
      const float left = std::atan2(me.wall.x, -me.wall.y) * kDegrees;  // facing away from the wall, to the left
      if (!bot.along_at) bot.along_at = time, bot.along = std::cos((left - ahead) / kDegrees) > 0.0f ? 1.0f : -1.0f;
      const int32_t since = time - bot.along_at;
      TurnTo(bot, ahead, 0.0f, 300.0f * seconds);
      c.yaw = bot.yaw, c.pitch = bot.pitch;
      Walk(c, left + ((since < 1300 ? bot.along : -bot.along) > 0.0f ? 0.0f : 180.0f));
      if (since > 3500) bot.leans = 3;  // no end to it
      return true;
    }
  }
  if (leaning) {
    if (bot.enemy >= 0) {
      c = Fight(bot, number, time, seconds);
      c.buttons &= kButtonAttack | kButtonReload;
      if (bot.seen_at == time) bot.leans = 0, bot.lean_until = std::max(bot.lean_until, time + 500);
      if (time - bot.hurt_at < 200 && me.health * 9 <= bot.most_health * 5) bot.lean_until = time;  // back
      c.weapon = bot.weapon;
    } else {
      TurnTo(bot, ahead, std::atan2(drop, far) * kDegrees, SkillOf(number).turn * seconds);
      c.yaw = bot.yaw, c.pitch = bot.pitch;
    }
    c.forward = c.right = 0.0f;
    c.buttons |= kButtonAim;
    return true;
  }
  if (bot.lean_until) ++bot.leans, bot.lean_until = 0, bot.lean_at = time + int32_t(Random(900.0f, 2200.0f));
  TurnTo(bot, ahead, std::clamp(std::atan2(drop, far) * kDegrees, -20.0f, 20.0f), 240.0f * seconds);
  c.yaw = bot.yaw, c.pitch = bot.pitch;
  if (wants && !me.reloading && bot.thinks % 6 < 2) c.buttons |= kButtonReload;
  // A burst without looking, at somebody who's coming.
  if (!wants && !me.reloading && (over || end) && far < 550.0f && time - bot.seen_at < 2500 && !FriendInTheWay(number, bot.yaw, far)) {
    if (time >= bot.pause_until) bot.burst_until = time + int32_t(Random(400.0f, 900.0f)), bot.pause_until = time + int32_t(Random(1800.0f, 4000.0f)), ++g_blind;
    if (time < bot.burst_until && time % 400 < 300) c.buttons |= kButtonAttack;
  }
  return true;
}

// Proximity mines: they go off when anybody within 180 moves faster than 100, whoever laid them (_proxmines.gsc). A bot
// that notices one shoots it from a distance if it isn't its side's, or goes round it.
bool Mines(Bot& bot, int number, Tracer& trace, int32_t time, float seconds, Command& c) {
  const Player& me = g_players[number];
  const Vec eyes{me.at.x, me.at.y, me.at.z + me.eyes};
  auto there = [&](uint32_t entity) {
    return std::any_of(g_mines.begin(), g_mines.end(), [&](const Missile& mine) { return mine.entity == entity; });
  };
  std::erase_if(bot.judged, [&](uint32_t entity) { return !there(entity); });
  std::erase_if(bot.minds, [&](uint32_t entity) { return !there(entity); });
  if (bot.mine && !there(bot.mine)) bot.mine = 0, bot.rest = 0, ++g_mines_shot;
  for (const Missile& mine : g_mines) {
    const float far = Flat(mine.at, me.at);
    if (far > 600.0f || std::abs(mine.at.z - me.at.z) > 200.0f || bot.thinks % 3 != 0) continue;
    if (std::find(bot.judged.begin(), bot.judged.end(), mine.entity) != bot.judged.end()) continue;
    if (mine.owner != number && !trace.Sees(eyes, {mine.at.x, mine.at.y, mine.at.z + 6.0f})) continue;
    bot.judged.push_back(mine.entity);
    const bool ours = mine.owner == number || (me.team != 0 && mine.owner >= 0 && mine.owner < kMaxClients && !Enemies(number, mine.owner));
    if (!ours && !Chance(SkillOf(number).alert * 0.8f)) continue;  // walks right into it
    bot.minds.push_back(mine.entity), ++g_mines_seen;
    bot.rest = 0, bot.route.clear(), bot.next = 0;  // another way
    const Held* hand = InHand(me);
    if (!ours && !bot.mine && far > 270.0f && hand && hand->clip > 0) bot.mine = mine.entity, bot.mine_at = time;
  }
  if (!bot.mine) return false;
  const auto mine = std::find_if(g_mines.begin(), g_mines.end(), [&](const Missile& m) { return m.entity == bot.mine; });
  const float far = Flat(mine->at, me.at);
  if (time - bot.mine_at > 3000 || far < 260.0f || me.reloading) {
    bot.mine = 0;
    return false;
  }
  TurnTo(bot, std::atan2(mine->at.y - me.at.y, mine->at.x - me.at.x) * kDegrees, std::atan2(eyes.z - mine->at.z - 4.0f, far) * kDegrees,
         SkillOf(number).turn * seconds);
  c.yaw = bot.yaw, c.pitch = bot.pitch;
  c.buttons |= kButtonAim;
  if (time - bot.mine_at > 500 && time % 400 < 200 && !FriendInTheWay(number, bot.yaw, far)) c.buttons |= kButtonAttack;
  bot.was_at = time, bot.was = me.at;
  return true;
}

// Looks at a few places a frame once the map's known, until there are enough to choose from.
void FindPerches(Tracer& trace) {
  if (g_open < g_nodes.size() || g_nodes.size() < 500) return;
  for (int tries = 0; tries < 6 && g_perches_tried < 1500 && g_perches.size() < 300; ++tries) {
    ++g_perches_tried;
    const int32_t n = int32_t(g_random() % g_nodes.size());
    const Node& node = g_nodes[n];
    int walls = 0;
    for (int i = 0; i < 4; ++i) walls += node.way[i] == kNone;
    if (!walls) continue;  // its back's to nothing
    const Vec eyes{node.at.x, node.at.y, node.at.z + 45.0f};
    Perch perch{n};
    float longest = 0.0f;
    int open = 0, far_open = 0;
    const float turn = Random(0.0f, 30.0f);
    for (int i = 0; i < 12; ++i) {
      const float yaw = turn + i * 30.0f;
      float far = 0.0f;
      for (const float reach : {300.0f, 700.0f, 1100.0f, 1600.0f, 2200.0f}) {
        const Vec there{eyes.x + std::cos(yaw / kDegrees) * reach, eyes.y + std::sin(yaw / kDegrees) * reach, eyes.z};
        if (!trace.Sees(eyes, there)) break;
        far = reach;
      }
      open += far >= 300.0f, far_open += far >= 700.0f;
      if (far > longest) longest = far, perch.yaw = Turn(yaw);
    }
    if (longest >= 1100.0f && open <= 7) perch.sniper = longest - 150.0f * (far_open - 1);
    if (longest >= 300.0f && longest <= 1600.0f && open <= 3) perch.camper = 900.0f - 200.0f * open + 150.0f * walls;
    if (perch.sniper > 0.0f || perch.camper > 0.0f) g_perches.push_back(perch);
  }
  if (g_perches_tried <= 1500 && (g_perches_tried == 1500 || g_perches.size() == 300)) {
    int snipers = 0;
    for (const Perch& perch : g_perches) snipers += perch.sniper > 0.0f;
    REXLOG_INFO("bots: {} places to stay at, {} of them for a sniper", g_perches.size(), snipers);
    g_perches_tried = 2000;
  }
}

// Stays for a few seconds where it is, looking along the longest view.
void Hold(Bot& bot, int number, Tracer& trace, int32_t time) {
  const Player& me = g_players[number];
  const Vec eyes{me.at.x, me.at.y, me.at.z + me.eyes};
  float best = 0.0f;
  const float turn = Random(0.0f, 45.0f);
  for (int i = 0; i < 8; ++i) {
    const float yaw = turn + i * 45.0f;
    float far = 0.0f;
    for (const float reach : {250.0f, 500.0f, 900.0f, 1500.0f}) {
      const Vec there{eyes.x + std::cos(yaw / kDegrees) * reach, eyes.y + std::sin(yaw / kDegrees) * reach, eyes.z};
      if (!trace.Sees(eyes, there)) break;
      far = reach + Random(0.0f, 100.0f);
    }
    if (far > best) best = far, bot.hold_yaw = yaw;
  }
  if (best > 0.0f) bot.hold_until = time + int32_t(Random(2500.0f, 6500.0f));
}

// Bond at a bomb: stands still, faces it and holds the use button until it's off the list (the script wants 3 seconds,
// with the same weapon in hand all the time). False if there's none here, or somebody's on him.
bool Defuse(Bot& bot, int number, int32_t time, float seconds, Command& c) {
  const Player& me = g_players[number];
  const Vec* bomb = nullptr;
  if (g_goal.mode == kBombs && g_goal.who == number)
    for (const Vec& at : g_goal.at)
      if (Flat(at, me.at) < 48.0f && std::abs(at.z - me.at.z) < 70.0f) bomb = &at;
  if (!bomb || (time < bot.not_item_until && Flat(*bomb, bot.not_item) < 20.0f)) {
    if (bot.defuse_since && !bomb) ++g_defused;
    bot.defuse_since = 0;
    return false;
  }
  if (bot.enemy >= 0 && (time - bot.hurt_at < 1200 || Flat(g_players[bot.enemy].at, me.at) < 400.0f)) {
    bot.defuse_since = 0;
    return false;
  }
  if (!bot.defuse_since) bot.defuse_since = time;
  const int32_t since = time - bot.defuse_since;
  if (since > 9000) {  // it doesn't work from here
    bot.not_item = *bomb, bot.not_item_until = time + 15000, bot.defuse_since = 0;
    bot.route.clear(), bot.next = 0, bot.rest = 0;
    return false;
  }
  const float far = Flat(*bomb, me.at);
  const float yaw = far > 3.0f ? std::atan2(bomb->y - me.at.y, bomb->x - me.at.x) * kDegrees : bot.yaw;
  TurnTo(bot, yaw, std::atan2(me.at.z + me.eyes - bomb->z, std::max(far, 1.0f)) * kDegrees, 400.0f * seconds);
  c.yaw = bot.yaw, c.pitch = bot.pitch;
  bot.weapon = c.weapon = me.weapon;
  if (since > 300 && !(since > 4500 && since < 4700)) c.buttons |= kButtonUse;  // a second press if the first missed
  bot.was_at = time, bot.was = me.at;
  return true;
}

// Somewhere it couldn't have walked to (a few spawn points are in the edge of a crate): straight to the nearest ground
// that's known, jumping.
bool Return(Bot& bot, const Player& me, int32_t time, float seconds, Command& c) {
  if (Nearest(me.at) >= 0 || g_nodes.size() < 200) {
    bot.off_since = 0;
    return false;
  }
  if (!bot.off_since) bot.off_since = time, bot.off_to = -1;
  if (time - bot.off_since < 1000) return false;
  if (bot.off_to < 0 || (time - bot.off_since) % 3000 < 50) {
    float best = 1e9f;
    for (size_t i = 0; i < g_nodes.size(); ++i) {
      const float off = Flat(g_nodes[i].at, me.at) + 2.0f * std::abs(g_nodes[i].at.z - me.at.z) + Random(0.0f, 60.0f);
      if (off < best) best = off, bot.off_to = int32_t(i);
    }
  }
  const Vec& to = g_nodes[bot.off_to].at;
  const float direction = std::atan2(to.y - me.at.y, to.x - me.at.x) * kDegrees;
  TurnTo(bot, direction, 0.0f, 300.0f * seconds);
  c.yaw = bot.yaw, c.pitch = bot.pitch;
  Walk(c, direction);
  if (me.ground && bot.thinks % 16 < 2) c.buttons |= kButtonJump;
  bot.was_at = time;
  return true;
}

// Goes to somebody on its side who's being shot at: the two nearest who have nobody to fight themselves, four for Bond.
void Help(Bot& bot, int number, int32_t time) {
  const Player& me = g_players[number];
  if (me.team == 0 || Runner(number) || Capturer(number) || me.best < kArmed || me.health * 2 < bot.most_health || time - bot.help_at < 9000)
    return;
  for (int mate = 0; mate < kMaxClients; ++mate) {
    const Player& other = g_players[mate];
    if (mate == number || !other.playing || other.team != me.team || time - other.hurt_at > 1200) continue;
    const bool bond = Runner(mate);
    const float far = Flat(other.at, me.at);
    if (far < 80.0f || far > (bond ? 2500.0f : 1000.0f)) continue;
    if (!bond && Mates(number, other.at, 450.0f) > 2) continue;  // (one of them is the one who's hurt) enough there
    int nearer = 0;
    for (int who = 0; who < kMaxClients; ++who) {
      const Player& third = g_players[who];
      if (who == number || who == mate || !g_bots[who].playing || !third.playing || third.team != me.team) continue;
      const bool going = g_bots[who].helping == mate && time - g_bots[who].help_at < 5000;
      nearer += going || (g_bots[who].enemy < 0 && !Runner(who) && Flat(third.at, other.at) < far);
    }
    if (!bond && TraitsOf(number).type >= kMarksman) continue;  // they stay where they are
    if (nearer >= (bond ? 4 : 2)) continue;
    // To where the enemy is, if anybody of its side knows; else to the one who's hurt.
    Vec to = other.at;
    float best = 1800.0f;
    for (int who = 0; who < kMaxClients; ++who) {
      const Sighting& last = bot.known[who];
      if (!Enemies(number, who) || time - last.when > 3000) continue;
      if (const float off = Flat(last.at, other.at); off < best) best = off, to = last.at;
    }
    if (g_goal.mode == kCapture && !g_goal.at.empty() && Flat(to, g_goal.at[0]) >= 500.0f) continue;  // the zone first
    bot.helping = mate, bot.help_at = time;
    bot.seen = to, bot.chase = true, bot.rest = 0, bot.hold_until = 0;
    bot.route.clear(), bot.next = 0, bot.exact = false, bot.fetching = false;
    ++g_helps;
    return;
  }
}

Command Decide(Bot& bot, int number, Tracer& trace, int32_t time) {
  const Player& me = g_players[number];
  const Vec at = me.at;
  Command c;
  c.yaw = me.yaw;
  ++bot.thinks;
  if (!me.playing) {
    bot.playing = false;
    if (bot.thinks % 4 < 2) c.buttons = kButtonUse;  // respawn
    return c;
  }
  if (!bot.playing) {
    bot = Bot{};
    bot.playing = true, bot.yaw = me.yaw, bot.was = at, bot.was_at = bot.last = time, bot.health = me.health;
    ++g_spawns;
    REXLOG_INFO("bots: bot {} spawned at {:.0f} {:.0f} {:.0f}", number, at.x, at.y, at.z);
  }
  const float seconds = std::clamp((time - bot.last) / 1000.0f, 0.0f, 0.2f);
  bot.last = time;
  g_turn = std::clamp(seconds, 0.01f, 0.2f);
  c.weapon = bot.weapon;
  Notice(bot, number, time);
  if (me.climbing) {  // up, to the end of it; it jumps off if there is none
    if (!bot.climb_since) bot.climb_since = time, g_climbs += bot.climb_to >= 0;  // (getting over a ledge has the flag too)
    c.yaw = bot.yaw, c.forward = 1.0f;
    if (time - bot.climb_since > 9000) {  // it gets no further: off it, and not up here again
      if (bot.climb_to >= 0 && size_t(bot.climb_to) < g_nodes.size()) g_nodes[bot.climb_to].trouble = 20;
      if (bot.climb_to >= 0) REXLOG_INFO("bots: bot {} didn't get to the top of the ladder at {:.0f} {:.0f} {:.0f}", number, at.x, at.y, at.z);
      bot.climb_to = -1, bot.route.clear(), bot.next = 0;
      if (bot.thinks % 16 < 2) c.buttons |= kButtonJump;
    }
    bot.was = at, bot.was_at = time;
    return c;
  }
  if (bot.climb_since) bot.climb_since = 0, bot.climb_to = -1;
  const uint32_t leave = me.cover & kInCover ? kButtonUncover : 0;
  if (Dodge(bot, number, trace, time, seconds, c)) {
    c.buttons |= leave;
    return c;
  }
  if (Dazed(bot, number, time, seconds, c)) return c;
  Look(bot, number, trace, time);
  if (Defuse(bot, number, time, seconds, c)) return c;
  bot.most_health = std::max(bot.most_health, me.health);
  if (Shelter(bot, number, time, seconds, c)) return c;
  if (bot.enemy < 0 && !bot.covering && Mines(bot, number, trace, time, seconds, c)) return c;
  if (bot.enemy >= 0) {
    bot.grenade_at = 0;
    if (bot.covering && bot.next >= bot.route.size()) {  // there: down, whether or not it's still seen standing
      bot.last_enemy = bot.enemy, bot.enemy = -1;
      if (Cover(bot, number, time, seconds, c)) return c;
    }
    TakeCover(bot, number, trace, time);
    if (!bot.covering && bot.route.empty() && OnTheWay(number) && bot.enemy != (Seeker(number) ? g_goal.who : -1)) NewRoute(bot, number, at, time);
    c = Fight(bot, number, time, seconds);
    c.weapon = bot.weapon;
    return c;
  }
  if (Grenade(bot, number, time, seconds, c)) return c;
  if (Cover(bot, number, time, seconds, c)) return c;
  Help(bot, number, time);

  if (Flat(bot.was, at) > 24.0f) {
    if (bot.was_at) bot.moved = true;
    bot.was = at, bot.was_at = time;
  }
  // For whoever is nearest, if they're about; a magazine that's running low is changed while nobody is.
  const float near = NearestEnemy(number, at);
  Choose(bot, number, near < 900.0f ? near : 700.0f, near < 250.0f, time);
  const Held* hand = InHand(me);
  const float loaded = hand ? hand->clip / std::max(g_weapons[hand->weapon].rounds, 1.0f) : 1.0f;
  const bool reload = hand && hand->stock > 0 && loaded < (near < 250.0f ? 0.1f : bot.reload ? 0.8f : 0.4f);
  c.weapon = bot.weapon;
  if (time - bot.heard_at > 2500 && !bot.chase && !bot.fetching && TraitsOf(number).type < kMarksman && !Capturer(number) && !Seeker(number))  // shots nearby: go and look
    for (int who = 0; who < kMaxClients; ++who)
      if (Enemies(number, who) && g_players[who].shooting && Flat(g_players[who].at, at) < 1600.0f &&
          (me.team == 0 || Mates(number, g_players[who].at, 700.0f) < 2)) {
        bot.heard_at = time, bot.seen = g_players[who].at, bot.chase = true;
        bot.route.clear(), bot.next = 0;
        break;
      }
  if (reload && !me.reloading && bot.thinks % 6 < 2) c.buttons |= kButtonReload;
  if (!reload && !me.reloading) bot.reload = false;
  const bool watching = time < bot.watch_until && Flat(bot.seen, at) > 60.0f;
  if (watching) {  // the gun stays on where they went, on the way there
    const float drop = at.z + me.eyes - (bot.seen.z + 45.0f), far = Flat(bot.seen, at);
    TurnTo(bot, std::atan2(bot.seen.y - at.y, bot.seen.x - at.x) * kDegrees, std::atan2(drop, far) * kDegrees,
           SkillOf(number).turn * seconds);
    const Held* gun = InHand(me);
    if (time < bot.fire_until && gun && gun->clip > 0 && bot.thinks % 4 < 3 && !FriendInTheWay(number, bot.yaw, far))
      c.buttons = (c.buttons & ~kButtonReload) | kButtonAttack;
  } else {
    bot.pitch *= 0.8f;
  }
  c.yaw = bot.yaw, c.pitch = bot.pitch;
  if (time < bot.hold_until && time - bot.hurt_at < 800 && TraitsOf(number).type >= kMarksman)
    bot.hold_until = 0, bot.rest = 0;  // found out: somewhere else
  if (time < bot.hold_until) {
    TurnTo(bot, bot.hold_yaw + std::sin(time / 900.0f) * 25.0f, 0.0f, 160.0f * seconds);
    c.yaw = bot.yaw, c.pitch = bot.pitch;
    c.buttons |= kButtonCrouch;
    bot.was_at = time;
    return c;
  }
  if (time - bot.split_at > 5000 && time >= bot.hold_until && me.ground && !Runner(number) && bot.follow < 0 && !bot.fetching &&
      !InZone(at, 500.0f) && Third(number)) {
    bot.split = true, bot.split_at = time, bot.rest = 0, bot.heard_at = time + 2500;
    ++g_splits;
    NewRoute(bot, number, at, time);
  }
  if (bot.prey >= 0 && !bot.route.empty() && bot.next >= bot.flank && time - bot.route_at > 2000 && me.ground &&
      (!Enemies(number, bot.prey) || Flat(bot.known[bot.prey].at, g_nodes[bot.route.back()].at) > 250.0f))
    NewRoute(bot, number, at, time);  // it has gone elsewhere
  if (bot.follow >= 0 && !bot.route.empty() && time - bot.route_at > 1500 && me.ground &&
      (!g_players[bot.follow].playing || Flat(g_players[bot.follow].at, g_nodes[bot.route.back()].at) > 300.0f))
    NewRoute(bot, number, at, time);  // so has whom it goes along with
  if (bot.exact) {  // to a place itself, as long as it's still what the mode is about
    const bool still = std::any_of(g_goal.at.begin(), g_goal.at.end(),
                                   [&](const Vec& place) { return Flat(place, bot.place) < 16.0f; }) &&
                       (g_goal.mode != kGoldenGun || g_goal.who < 0);
    if (!still) {
      ++g_places;
      bot.exact = false, bot.rest = 0;
      bot.route.clear(), bot.next = 0;
    } else if (bot.next >= bot.route.size() && !bot.route.empty()) {
      const float far = Flat(bot.place, at);
      if (far > 5.0f && far < 130.0f && time - bot.was_at < 1500) {
        const float direction = std::atan2(bot.place.y - at.y, bot.place.x - at.x) * kDegrees;
        TurnTo(bot, direction, 0.0f, 400.0f * seconds);
        c.yaw = bot.yaw, c.pitch = bot.pitch;
        Walk(c, direction);
        if (bot.place.z - at.z > kStep && me.ground && bot.thinks % 16 < 2) c.buttons |= kButtonJump;
        return c;
      }
    }
  }
  if (bot.fetching && time - bot.route_at > 300) {  // somebody else has it, or it has got it
    // (That very weapon: what it carried before lies in the same place once it's swapped, and it kept swapping; user, 25 Dec.)
    const bool there = std::any_of(g_items.begin(), g_items.end(), [&](const Item& item) {
      return item.weapon == bot.item_weapon && item.dropped_by != uint32_t(number) && Flat(item.at, bot.item) < 20.0f && std::abs(item.at.z - bot.item.z) < 30.0f;
    });
    if (!there) {
      g_fetched += Flat(bot.item, at) < 60.0f;
      bot.fetching = false, bot.rest = 0;
      bot.route.clear(), bot.next = 0;
    } else if (bot.next >= bot.route.size() && !bot.route.empty()) {  // the last bit, right over it
      if (!bot.item_since) bot.item_since = time;
      const int32_t since = time - bot.item_since;
      if (since < 2500 && Flat(bot.item, at) < 90.0f) {
        const float direction = std::atan2(bot.item.y - at.y, bot.item.x - at.x) * kDegrees;
        const float far = std::max(Flat(bot.item, at), 1.0f);
        TurnTo(bot, direction, std::atan2(at.z + me.eyes - bot.item.z, far) * kDegrees, 400.0f * seconds);
        c.yaw = bot.yaw, c.pitch = bot.pitch;
        if (far > 6.0f) Walk(c, direction);
        if (since > 600) c.buttons |= since % 900 < 500 ? kButtonUse : 0;  // instead of what it carries
        bot.was_at = time;
        return c;
      }
      bot.fetching = false, bot.not_item = bot.item, bot.not_item_until = time + 30000;
    }
  }
  if (bot.next >= bot.route.size()) {
    if (!bot.route.empty()) {
      ++g_reached;
      if (bot.prey >= 0) bot.known[bot.prey].when = -1000000;  // not here any more
      bot.route.clear();
      if (bot.perch >= 0 && size_t(bot.perch) < g_perches.size()) {  // stays there a while
        bot.hold_yaw = g_perches[bot.perch].yaw, bot.last_perch = at, bot.perch = -1;
        bot.hold_until = time + int32_t(Random(9000.0f, 20000.0f)), ++g_stays;
        return c;
      }
      if (bot.watch >= 0 && size_t(bot.watch) < g_ways_in.size()) {  // guards the way in
        bot.hold_yaw = g_ways_in[bot.watch].yaw, bot.hold_until = time + int32_t(Random(6000.0f, 12000.0f)), ++g_guards;
        return c;
      }
      const bool in_zone = InZone(at, 200.0f);
      const bool guards = (g_goal.mode == kEscape || g_goal.mode == kBombs) && !Runner(number) && bot.follow < 0;
      if (me.best >= kArmed && !bot.exact && Chance(in_zone ? 0.8f : guards ? 0.5f : TraitsOf(number).hold)) {
        Hold(bot, number, trace, time);
        return c;
      }
    }
    if (Return(bot, me, time, seconds, c)) return c;
    bot.was_at = time;
    NewRoute(bot, number, at, time);
    if (bot.route.empty()) return c;
  }
  Advance(bot, at);
  if (bot.next >= bot.route.size()) return c;
  const Node& to = g_nodes[bot.route[bot.next]];
  int ladder = -1;  // up one now: on which side of the last place it is
  for (int side = 0; side < 4 && bot.next > 0; ++side)
    if (const Node& foot = g_nodes[bot.route[bot.next - 1]]; foot.way[side] == kClimb && foot.to[side] == bot.route[bot.next] &&
                                                              std::abs(foot.at.z - at.z) < 40.0f)
      ladder = side;
  if (ladder < 0 && me.ground && (Flat(to.at, at) > 120.0f || to.at.z - at.z > 66.0f)) {  // fell, or was pushed off it
    bot.route.clear(), bot.next = 0;
    return c;
  }
  const int32_t held = time - bot.was_at;
  const float up = to.at.z - at.z;
  if (me.ground && up > kStep + 1.0f && Flat(to.at, at) < 45.0f) c.buttons |= kButtonJump;
  if (held > 800 && ladder < 0 && me.ground && bot.thinks % 8 < 2) c.buttons |= kButtonJump;
  if (held > 1500 && bot.thinks % 10 < 3) c.buttons |= kButtonUse;  // a door?
  if (held > 1000 && time - g_moving_at > 800) {  // nobody can move: before the start, or it's over
    bot.was_at = time;
    return c;
  }
  if (held > 3000) {  // stuck: another way
    if (bot.moved) {
      ++g_stuck;
      Node& bad = g_nodes[bot.route[bot.next]];
      bad.trouble = uint8_t(std::min(bad.trouble + 1, 20));
      REXLOG_INFO("bots: bot {} stuck at {:.0f} {:.0f} {:.0f}, on the way to {:.0f} {:.0f} {:.0f}", number, at.x, at.y,
                  at.z, bad.at.x, bad.at.y, bad.at.z);
    }
    bot.route.clear(), bot.next = 0, bot.was_at = time;
    return c;
  }
  if (ladder >= 0) {  // at its foot: right in front of it, facing it, and on
    if (time - bot.foot_seen > 1000) bot.foot_since = time;
    bot.foot_seen = time;
    const Vec& foot = g_nodes[bot.route[bot.next - 1]].at;
    const float yaw = std::atan2(float(kDy[ladder]), float(kDx[ladder])) * kDegrees;
    bot.climb_to = bot.route[bot.next];
    const float aside = kDx[ladder] ? foot.y - at.y : foot.x - at.x;
    TurnTo(bot, yaw, 0.0f, 540.0f * seconds);
    c.yaw = bot.yaw, c.pitch = bot.pitch;
    if (time - bot.foot_since > 5000) {
      REXLOG_INFO("bots: bot {} can't get on the ladder at {:.0f} {:.0f} {:.0f}", number, at.x, at.y, at.z);
      g_nodes[bot.climb_to].trouble = 20, bot.climb_to = -1, bot.foot_since = time;
      bot.route.clear(), bot.next = 0;
    } else if (Flat(foot, at) > 60.0f) bot.route.clear(), bot.next = 0;
    else if (held > 400 && held < 1000) Walk(c, yaw + 180.0f);  // touching it already: it has to be walked up to
    else if (std::abs(aside) > 4.0f) Walk(c, std::atan2(kDx[ladder] ? aside : 0.0f, kDx[ladder] ? 0.0f : aside) * kDegrees, 0.6f);
    else if (std::abs(Turn(bot.yaw - yaw)) < 12.0f) Walk(c, yaw);
    return c;
  }
  // Look where the route goes a little further on, turning at a person's speed; walk to the next place.
  const Vec& far = g_nodes[bot.route[std::min(bot.next + 6, bot.route.size() - 1)]].at;
  if (!watching && Flat(far, at) > 8.0f) {
    const float want = std::atan2(far.y - at.y, far.x - at.x) * kDegrees, most = 540.0f * seconds;
    bot.yaw = Turn(bot.yaw + std::clamp(Turn(want - bot.yaw), -most, most));
  }
  c.yaw = bot.yaw;
  float direction = std::atan2(to.at.y - at.y, to.at.x - at.x) * kDegrees;
  if (held > 250)  // somebody's in the way: past them on the right, as they'll do
    for (int who = 0; who < kMaxClients; ++who) {
      const Player& other = g_players[who];
      if (who == number || !other.playing || Flat(other.at, at) > 50.0f || std::abs(other.at.z - at.z) > 60.0f) continue;
      if (std::abs(Turn(std::atan2(other.at.y - at.y, other.at.x - at.x) * kDegrees - direction)) > 70.0f) continue;
      for (const float aside : {-70.0f, 70.0f, 180.0f}) {
        const float way = (direction + aside) / kDegrees;
        if (Find({at.x + std::cos(way) * 30.0f, at.y + std::sin(way) * 30.0f, at.z}, 25.0f) < 0) continue;
        direction += aside;
        break;
      }
      break;
    }
  if (me.team != 0 && !Runner(number) && bot.follow < 0 && held < 250) {  // not in a line behind one another
    for (int who = 0; who < number; ++who) {
      const Player& mate = g_players[who];
      const float off = Flat(mate.at, at);
      if (!mate.playing || mate.team != me.team || off > 160.0f || off < 1.0f || std::abs(mate.at.z - at.z) > 60.0f) continue;
      const float side = Turn(std::atan2(at.y - mate.at.y, at.x - mate.at.x) * kDegrees - direction);
      const float turned = direction + (side < 0.0f ? -35.0f : 35.0f);
      const Vec there{at.x + std::cos(turned / kDegrees) * 40.0f, at.y + std::sin(turned / kDegrees) * 40.0f, at.z};
      if (Find(there, 25.0f) >= 0 && Flat(there, to.at) < 90.0f) direction = turned;
      break;
    }
  }
  Walk(c, direction);
  // Runs when it's going about straight ahead (the game wants the stick well forward); let go now and then, as it takes
  // a new press after a pause for breath.
  const bool busy = reload || me.reloading || watching || (c.buttons & (kButtonJump | kButtonUse));
  if (c.forward > 0.88f && !busy && bot.thinks % 24 > 1)
    c.forward = 1.0f, c.right *= 0.5f, c.buttons |= kButtonSprint;
  return c;
}

void Think(PPCContext& ctx, uint8_t* base) {
  const uint32_t client = ctx.r3.u32;
  const uint32_t first = LoadBE32(base + kClients);
  const uint32_t number = first && client >= first ? (client - first) / kClientSize : kMaxClients;
  if (number < uint32_t(kMaxClients) && LoadBE32(base + client) < 2) return;  // it has left
  if (number >= uint32_t(kMaxClients) || !LoadBE32(base + client + 0x2128C)) {
    __imp__sub_822904A0(ctx, base);
    return;
  }
  const uint32_t player = LoadBE32(base + kEntities + number * kEntitySize + 0x184);
  if (!player) return;
  const uint8_t* p = base + player;
  const int32_t time = int32_t(LoadBE32(base + kLevelTime));
  Command c;
  {
    std::lock_guard<std::mutex> lock(g_mutex);
    Tracer trace(ctx, base);
    c = Decide(g_bots[number], int(number), trace, time);
  }
  const PPCContext saved = ctx;
  ctx.r1.u64 = (ctx.r1.u32 - 224) & ~15u;
  StoreBE32(base + ctx.r1.u32, saved.r1.u32);
  uint8_t* cmd = base + ctx.r1.u32 + 128;
  std::memset(cmd, 0, 48);
  StoreBE32(cmd, uint32_t(time));
  StoreBE32(cmd + 4, c.buttons);
  const uint32_t weapon = c.weapon ? c.weapon : LoadBE32(p + 0xF0);
  cmd[8] = uint8_t(weapon >> 8), cmd[9] = uint8_t(weapon);
  cmd[12] = uint8_t(c.grenade >> 8), cmd[13] = uint8_t(c.grenade);
  cmd[10] = p[0x10D4 + 3], cmd[31] = std::max<uint8_t>(p[0x10CC + 3], 1);  // as they are (above), and never 0
  const float angles[3] = {c.pitch, c.yaw, 0.0f};
  for (int i = 0; i < 3; ++i) {
    const float turn = Turn(angles[i] - LoadBEFloat(p + 0x74 + i * 4));
    StoreBE32(cmd + 16 + i * 4, uint32_t(int32_t(std::lround(turn * 65536.0f / 360.0f))) & 0xFFFF);
  }
  cmd[28] = uint8_t(int8_t(std::lround(std::clamp(c.forward, -1.0f, 1.0f) * 127.0f)));
  cmd[30] = uint8_t(int8_t(std::lround(std::clamp(c.right, -1.0f, 1.0f) * 127.0f)));
  StoreBE32(base + client + 8, LoadBE32(base + client + 16) - 1);
  ctx.r3.u64 = client, ctx.r4.u64 = ctx.r1.u32 + 128;
  __imp__sub_8228AA60(ctx, base);
  ctx = saved;
}

int32_t g_goal_at = 0;

// Calls one of the game's functions with one or two texts; returns its r3.
uint32_t WithTexts(PPCContext& ctx, uint8_t* base, void (*call)(PPCContext&, uint8_t*), std::string_view first,
                   std::string_view second = {}) {
  const PPCContext saved = ctx;
  ctx.r1.u64 = (ctx.r1.u32 - 512) & ~15u;
  StoreBE32(base + ctx.r1.u32, saved.r1.u32);
  uint32_t at = ctx.r1.u32 + 128;
  std::memset(base + at, 0, 256);
  std::memcpy(base + at, first.data(), std::min<size_t>(first.size(), 63));
  std::memcpy(base + at + 64, second.data(), std::min<size_t>(second.size(), 191));
  ctx.r3.u64 = at, ctx.r4.u64 = at + 64;
  call(ctx, base);
  const uint32_t result = ctx.r3.u32;
  ctx = saved;
  return result;
}

// Who leaves for a person: from the side with the most players, and not Bond or whoever has the golden gun. -1: no bots.
int Leaver(const uint8_t* base, uint32_t first, uint32_t clients) {
  int on[4] = {}, found = -1;
  for (uint32_t i = 0; i < clients; ++i)
    if (LoadBE32(base + first + i * kClientSize) >= 2) ++on[g_players[i].team & 3];
  float best = -1e9f;
  for (uint32_t i = 0; i < clients; ++i) {
    const uint8_t* client = base + first + i * kClientSize;
    if (LoadBE32(client) < 2 || LoadBE32(client + kIsBot) != 1) continue;
    const float good = on[g_players[i].team & 3] * 10.0f + (g_players[i].playing ? 0.0f : 3.0f) +
                       (g_goal.mode != kCapture && int(i) == g_goal.who ? -1000.0f : 0.0f) + Random(0.0f, 2.0f);
    if (good > best) best = good, found = int(i);
  }
  return found;
}

void Drop(PPCContext& ctx, uint8_t* base, uint32_t client) {
  static constexpr char kWhy[] = "EXE_DISCONNECTED";  // "... left the game"
  const PPCContext saved = ctx;
  ctx.r1.u64 = (ctx.r1.u32 - 256) & ~15u;
  StoreBE32(base + ctx.r1.u32, saved.r1.u32);
  std::memcpy(base + ctx.r1.u32 + 128, kWhy, sizeof(kWhy));
  ctx.r3.u64 = client, ctx.r4.u64 = ctx.r1.u32 + 128, ctx.r5.u64 = 0;
  __imp__sub_82289C08(ctx, base);
  ctx = saved;
}

// Which bots belong on the axis' side (" 4 5 6 ") with --mp_bots_with: the first so many of them are on the host's side, the
// rest on the other. "-": the sides are kept even instead; "?": not known yet, nobody's moved.
std::string Axis(const uint8_t* base, uint32_t first, uint32_t clients) {
  if (REXCVAR_GET(mp_bots_with) < 0) return "-";
  if (!g_sided || !g_host_side) return g_bots_axis.empty() || !g_sided ? "?" : g_bots_axis;
  std::string axis = " ";
  int before = 0;
  for (uint32_t i = 0; i < clients; ++i) {
    const uint8_t* client = base + first + i * kClientSize;
    if (LoadBE32(client) < 2 || LoadBE32(client + kIsBot) != 1) continue;
    const bool with = before++ < REXCVAR_GET(mp_bots_with);
    if (with == (g_host_side == 1)) axis += std::to_string(i) + " ";
  }
  return axis;
}

// How many bots there are to be with so many people, in a match for so many players.
int Asked(int people, int players) {
  const int most = std::max(players - people, 0);
  if (REXCVAR_GET(mp_bots_with) >= 0) return std::clamp(REXCVAR_GET(mp_bots_with) + REXCVAR_GET(mp_bots_against), 0, most);
  return std::clamp(REXCVAR_GET(mp_bots) - (REXCVAR_GET(mp_bots_fill) ? std::max(people - 1, 0) : 0), 0, most);
}

// Which players are bots (" 1 2 3 ") and how many there should be, for our script: as many as asked for, or with
// --mp_bots_fill as many as fill the match up to one size, however many people there are; one more (or less, in a full match) where that makes the sides even. Those too many leave, one at a time.
void TellScript(PPCContext& ctx, uint8_t* base, uint32_t first, uint32_t clients, int32_t time) {
  std::string in = " ";
  int bots = 0, people = 0;
  for (uint32_t i = 0; i < clients; ++i) {
    const uint8_t* client = base + first + i * kClientSize;
    if (LoadBE32(client) < 2) {  // nobody, or just left: the next one there is somebody else
      g_traits[i] = Traits{}, g_kits[i] = false;
      continue;
    }
    if (LoadBE32(client + kIsBot) == 1 && !g_kits[i]) {
      const Type type = TraitsOf(int(i)).type;
      const size_t choices = std::count_if(std::begin(kPrimaries[type]), std::end(kPrimaries[type]),
                                           [](const char* name) { return name != nullptr; });
      g_kits[i] = true;
      WithTexts(ctx, base, __imp__sub_822BCA28, "bots_kit_" + std::to_string(i),
                std::string(kPrimaries[type][g_random() % choices]) + " " + kGrenadeKits[type][g_random() % 3]);
    }
    if (LoadBE32(client + kIsBot) == 1) ++bots, in += std::to_string(i) + " ";
    else ++people;
  }
  int sides[2] = {};
  for (uint32_t i = 0; i < clients; ++i)
    if (LoadBE32(base + first + i * kClientSize) >= 2 && g_players[i].team - 1 < 2) ++sides[g_players[i].team - 1];
  if (const int least = std::max(std::min(sides[0], sides[1]), 1); least != g_least)
    g_least = least, WithTexts(ctx, base, __imp__sub_822BCA28, "bots_least", std::to_string(least));
  if (const std::string axis = Axis(base, first, clients); axis != g_bots_axis)
    g_bots_axis = axis, WithTexts(ctx, base, __imp__sub_822BCA28, "bots_axis", axis);
  int wanted = Asked(people, int(clients));
  if (g_even && !g_sided && people > 0 && wanted > 0 && (people + wanted) % 2) wanted += people + wanted < int(clients) ? 1 : -1;
  if (bots <= wanted) g_too_many_since = 0;
  else if (!g_too_many_since || time < g_too_many_since) g_too_many_since = time;
  else if (time - g_too_many_since > 2000) {
    g_too_many_since = 0;
    if (const int who = Leaver(base, first, clients); who >= 0) {
      REXLOG_INFO("bots: bot {} makes room ({} bots, {} people)", who, bots, people);
      Drop(ctx, base, first + who * kClientSize);
      return;  // the rest on the next frame
    }
  }
  if (in != g_bots_in) g_bots_in = in, WithTexts(ctx, base, __imp__sub_822BCA28, "bots_in", in);
  if (const std::string count = std::to_string(wanted); count != g_bots_count)
    g_bots_count = count, WithTexts(ctx, base, __imp__sub_822BCA28, "bots_count", count);
}

bool g_adding = false;  // the game is making a bot

// Somebody connects: a place for them if there's none.
void Room(PPCContext& ctx, uint8_t* base) {
  const uint32_t first = LoadBE32(base + kClients), limit = LoadBE32(base + kMaxClientsDvar);
  const uint32_t clients = first && limit ? std::min(LoadBE32(base + limit + 12), uint32_t(kMaxClients)) : 0;
  for (uint32_t i = 0; i < clients; ++i) {
    const uint8_t* client = base + first + i * kClientSize;
    if (LoadBE32(client) == 0) return;
    const uint64_t from = uint64_t(LoadBE32(client + 0x20)) << 32 | LoadBE32(client + 0x24);
    if (from == ctx.r3.u64 && LoadBE32(client + 0x28) == uint32_t(ctx.r4.u64 >> 32)) return;  // here already
  }
  int who = -1;
  {
    std::lock_guard<std::mutex> lock(g_mutex);
    who = clients ? Leaver(base, first, clients) : -1;
  }
  if (who < 0) return;
  REXLOG_INFO("bots: bot {} makes room in a full match", who);
  Drop(ctx, base, first + who * kClientSize);
  StoreBE32(base + first + who * kClientSize, 0);  // free at once, not after sv_zombietime
}

const char* ZoneState(int state) {
  return state == 2 ? "MI6's" : state == 3 ? "the Organization's" : state == 1 ? "fought over" : "empty";
}

std::string g_ground_mode;  // the mode the ground was walked in
// Some walls are there in one mode only (Bond Evasion shuts passages on Barge; log 077: Bond walked against one, by the
// ground known from team deathmatch).
void ForgetGround(PPCContext& ctx, uint8_t* base) {
  const uint32_t text = WithTexts(ctx, base, __imp__sub_822BB0F8, "g_gametype");
  const std::string mode = text ? reinterpret_cast<const char*>(base + text) : "";
  if (mode == g_ground_mode) return;
  if (!g_ground_mode.empty() && !g_nodes.empty()) REXLOG_INFO("bots: {} after {}: the ground is looked at again", mode, g_ground_mode);
  g_ground_mode = mode;
  g_nodes.clear(), g_cells.clear(), g_visits.clear(), g_perches.clear(), g_ways_in.clear(), g_ways_nodes = 0, g_perches_tried = 0, g_open = 0, g_ladders = 0, g_done_logged = false;
  for (Bot& bot : g_bots) bot.route.clear(), bot.next = 0, bot.flank = 0, bot.off_to = -1, bot.covering = false, bot.perch = bot.watch = -1, bot.climb_to = -1;
}

void ReadGoal(PPCContext& ctx, uint8_t* base) {
  const uint32_t text = WithTexts(ctx, base, __imp__sub_822BB0F8, "bots_goal");
  std::string now(text ? reinterpret_cast<const char*>(base + text) : "");
  if (now == g_goal_text) return;
  g_goal_text = now;
  Goal goal;
  goal.mode = now.starts_with("koth") ? kCapture : now.starts_with("be ") ? kEscape : now.starts_with("vs ") ? kBombs
              : now.starts_with("as ") ? kGoldenGun : kFight;
  if (goal.mode != kFight) {
    for (char& ch : now)
      if (ch == '(' || ch == ')' || ch == ',') ch = ' ';
    const char* p = now.c_str() + now.find(' ');
    char* end = nullptr;
    goal.who = int(std::strtol(p, &end, 10));
    for (p = end;; p = end) {
      float v[3];
      bool whole = true;
      for (float& f : v) {
        f = std::strtof(p, &end);
        whole &= end != p;
        p = end;
      }
      if (!whole) break;
      goal.at.push_back({v[0], v[1], v[2]});
    }
  }
  if (goal.mode == kCapture && !goal.at.empty() && (g_goal.at.empty() || Flat(goal.at[0], g_goal.at[0]) > 50.0f))
    for (Bot& bot : g_bots) bot.route.clear(), bot.next = 0, bot.rest = 0, bot.hold_until = 0;  // another zone
  if (goal.mode == kCapture && g_goal.mode == kCapture && goal.who != g_goal.who)
    REXLOG_INFO("bots: the zone is {} (it was {})", ZoneState(goal.who), ZoneState(g_goal.who));
  if (goal.mode == kCapture && goal.who != g_goal.who)  // those on guard are needed in it, or it's over
    for (Bot& bot : g_bots)
      if (bot.watch >= 0) bot.watch = -1, bot.route.clear(), bot.next = 0, bot.rest = 0, bot.hold_until = 0;
  const bool moved = goal.mode == kGoldenGun && (goal.who != g_goal.who || (goal.who < 0 && !goal.at.empty() && !g_goal.at.empty() && Flat(goal.at[0], g_goal.at[0]) > 50.0f));
  g_goal = goal;
  if (!moved) return;
  if (goal.who >= 0) REXLOG_INFO("bots: player {} has the golden gun", goal.who);
  else if (!goal.at.empty()) REXLOG_INFO("bots: the golden gun is free at {:.0f} {:.0f} {:.0f}", goal.at[0].x, goal.at[0].y, goal.at[0].z);
  for (int i = 0; i < kMaxClients; ++i)
    if (Bot& bot = g_bots[i]; bot.playing && !bot.covering && Seeker(i)) bot.route.clear(), bot.next = 0, bot.rest = 0, bot.hold_until = 0, bot.exact = false;
}

// How the people do against the bots ("kills deaths" of all of them, from our script): with --mp_bots_skill=4 the bots
// against them get better with their kills and worse with their deaths, to where people have about three kills for two deaths.
void ReadScore(PPCContext& ctx, uint8_t* base) {
  const uint32_t text = WithTexts(ctx, base, __imp__sub_822BB0F8, "bots_score");
  int kills = 0, deaths = 0;
  if (!text || std::sscanf(reinterpret_cast<const char*>(base + text), "%d %d", &kills, &deaths) != 2) return;
  if (g_kills >= 0 && kills >= g_kills && deaths >= g_deaths && REXCVAR_GET(mp_bots_skill) == 4 && kills + deaths > g_kills + g_deaths) {
    g_level = std::clamp(g_level + 0.1f * (kills - g_kills) - 0.15f * (deaths - g_deaths), 1.0f, 3.0f);
    REXLOG_INFO("bots: the people have {} kills and {} deaths; the bots are at {:.2f} of 3", kills, deaths, g_level);
  }
  g_kills = kills, g_deaths = deaths;
}

// --- Names ----------------------------------------------------------------------------------------------------------

bool g_naming = false;  // the game is making a bot
std::vector<std::string> g_names;  // those given lately

// Made up from two words, the way people do: NeonHeron, tiny_otter, Biscuit88. No two alike (Bond Versus keeps count
// of its players by name). "(AI) " goes in front (user, 25 Dec), so that nobody takes them for people; at most 15 characters
// with it, which is what the game takes.
constexpr std::string_view kMark = "(AI) ";
constexpr size_t kLongest = 15 - kMark.size();
std::string Name() {
  static constexpr const char* kFirst[] = {
      "Silent", "Rusty",  "Lucky",  "Turbo",  "Sleepy", "Neon",   "Salty",  "Hidden", "Atomic", "Crimson", "Dusty",
      "Frozen", "Grumpy", "Hollow", "Iron",   "Jolly",  "Lazy",   "Mellow", "Midnite", "Nimble", "Odd",    "Paper",
      "Quiet",  "Rapid",  "Savage", "Secret", "Shady",  "Sneaky", "Solar",  "Static", "Stormy", "Swift",   "Tiny",
      "Toxic",  "Velvet", "Wicked", "Wild",   "Zesty",  "Cosmic", "Copper"};
  static constexpr const char* kSecond[] = {
      "Heron",  "Otter",  "Badger", "Falcon", "Biscuit", "Waffle", "Pickle", "Raven",  "Comet",  "Lemon",  "Mantis",
      "Moose",  "Walrus", "Viper",  "Panda",  "Pepper",  "Rocket", "Shadow", "Signal", "Tango",  "Tiger",  "Turnip",
      "Vector", "Wombat", "Yeti",   "Zebra",  "Bandit",  "Cactus", "Dagger", "Ferret", "Gecko",  "Hornet", "Jackal",
      "Kettle", "Lynx",   "Magpie", "Noodle", "Oyster",  "Pigeon", "Sparrow"};
  std::string name;
  for (int i = 0; i < 100; ++i) {
    const std::string first = kFirst[g_random() % std::size(kFirst)], second = kSecond[g_random() % std::size(kSecond)];
    const int style = int(g_random() % 10);
    name = style < 4 ? first + second : style < 6 ? first + "_" + second : style < 8 ? second : first + second;
    if (style >= 6) name += std::to_string(style == 6 ? 80 + g_random() % 20 : 2 + g_random() % 98);
    if (g_random() % 4 == 0)
      for (char& ch : name) ch = char(std::tolower(static_cast<unsigned char>(ch)));
    if (name.size() > kLongest) continue;
    const auto alike = [&](const std::string& other) {
      return std::equal(name.begin(), name.end(), other.begin(), other.end(), [](unsigned char a, unsigned char b) {
        return std::tolower(a) == std::tolower(b);
      });
    };
    if (std::none_of(g_names.begin(), g_names.end(), alike)) break;
  }
  if (name.size() > kLongest) name.resize(kLongest);
  g_names.push_back(name);
  if (g_names.size() > 200) g_names.erase(g_names.begin());
  return std::string(kMark) + name;
}

// The game's message for a new bot has its name as bot0, bot1...
std::vector<std::string> g_lined_up;  // the names shown in the lobby, for the bots that join next
void Rename(char* message) {
  char* from = std::strstr(message, "\\name\\bot");
  if (!from) return;
  from += 6;
  char* to = from + std::strcspn(from, "\\\"");
  const std::string name = g_lined_up.empty() ? Name() : g_lined_up.front(), rest = to;
  if (!g_lined_up.empty()) g_lined_up.erase(g_lined_up.begin());
  std::memcpy(from, name.data(), name.size());
  std::memcpy(from + name.size(), rest.c_str(), rest.size() + 1);
  REXLOG_INFO("bots: {} joins", name);
}

void Frame(PPCContext& ctx, uint8_t* base) {
  std::lock_guard<std::mutex> lock(g_mutex);
  if (g_map.empty()) return;
  const int32_t time = int32_t(LoadBE32(base + kLevelTime));
  if (time < g_last_time) {  // a new match
    for (Bot& bot : g_bots) bot = Bot{};
    g_summary_at = 0;
  }
  g_last_time = time;
  g_route_made = false;
  if (time - g_goal_at >= 250 || time < g_goal_at) ForgetGround(ctx, base);
  Tracer trace(ctx, base);
  const uint32_t first = LoadBE32(base + kClients);
  const uint32_t limit = LoadBE32(base + kMaxClientsDvar);
  const uint32_t clients = first && limit ? std::min(LoadBE32(base + limit + 12), uint32_t(kMaxClients)) : 0;
  LearnWeapons(base);
  if (const uint32_t dvar = LoadBE32(base + kJumpDvar)) {
    const float jump = std::clamp(LoadBEFloat(base + dvar + 12) - 5.0f, 20.0f, 60.0f);
    if (std::abs(jump - g_jump) > 0.5f) {  // another mode: what can be reached is another matter
      REXLOG_INFO("bots: they jump {:.0f} high", jump);
      g_jump = jump;
      g_nodes.clear(), g_cells.clear(), g_visits.clear(), g_perches.clear(), g_ways_in.clear(), g_ways_nodes = 0, g_perches_tried = 0, g_open = 0, g_ladders = 0, g_done_logged = false;
      for (Bot& bot : g_bots) bot.route.clear(), bot.next = 0, bot.flank = 0, bot.off_to = -1, bot.covering = false, bot.perch = -1;
    }
  }
  if (std::abs(time - g_items_at) >= 200) {
    g_items_at = time;
    g_items.clear();
    for (uint32_t i = kMaxClients; i < kMaxEntities; ++i) {
      const uint8_t* e = base + kEntities + i * kEntitySize;
      const uint32_t weapon = LoadBE32(e + 0x9C);
      if (LoadBE32(e + 4) != 4 || !e[0x128] || weapon >= kWeaponCount) continue;
      if (g_weapons[weapon].kind == kUnarmed && g_throwables[weapon].kind == kNoThrow) continue;
      g_items.push_back({LoadVec(e + 0x164), weapon, LoadBE32(e + 0xA0)});
    }
  }
  const std::vector<Missile> before = std::move(g_missiles);
  g_missiles.clear(), g_mines.clear();
  for (uint32_t i = kMaxClients; i < kMaxEntities; ++i) {
    const uint8_t* e = base + kEntities + i * kEntitySize;
    const uint32_t weapon = LoadBE32(e + 0xD8);
    if (LoadBE32(e + 4) == 5 && e[0x128] && weapon < kWeaponCount && g_is_mine[weapon])
      g_mines.push_back({i, LoadVec(e + 0x164), kNoThrow, int(LoadBE32(e + 0x17C))});
    if (LoadBE32(e + 4) != 5 || !e[0x128] || weapon >= kWeaponCount || g_throwables[weapon].kind == kNoThrow) continue;
    g_missiles.push_back({i, LoadVec(e + 0x164), g_throwables[weapon].kind, int(LoadBE32(e + 0x17C))});
  }
  for (const Missile& was : before)
    if (was.kind != kFrag && std::none_of(g_missiles.begin(), g_missiles.end(),
                                          [&](const Missile& now) { return now.entity == was.entity; }))
      g_bursts[g_burst++ % 8] = {was.at, was.kind, was.owner, time};
  bool people = false;  // somebody who isn't a bot is playing
  g_host_side = 0;
  for (Player& player : g_players) player.playing = false;
  for (uint32_t i = 0; i < clients; ++i) {
    if (LoadBE32(base + first + i * kClientSize) != 4) continue;  // not in the match
    const uint8_t* entity = base + kEntities + i * kEntitySize;
    const uint32_t client = LoadBE32(entity + 0x184);
    if (!client) continue;
    const uint8_t* p = base + client;
    Player& player = g_players[i];
    player.playing = LoadBE32(p + 0x3240) == 0;
    people |= player.playing && LoadBE32(base + first + i * kClientSize + kIsBot) != 1;
    player.weapon = LoadBE32(p + 0xF0), player.best = 0.0f;
    player.held.clear(), player.grenades.clear();
    const int32_t shock = int32_t(LoadBE32(p + 0x1120)), lasts = int32_t(LoadBE32(p + 0x1124));  // (a frag's: half a second)
    player.dazed_until = lasts >= 800 && lasts <= 60000 && shock > 0 && shock <= time ? shock + lasts * 3 / 4 : 0;
    for (uint32_t k = 1; k < kWeaponCount; ++k) {
      const Weapon& w = g_weapons[k];
      if (const Throwable& t = g_throwables[k]; t.kind != kNoThrow && (LoadBE32(p + 0xD84 + k / 32 * 4) >> k % 32 & 1) &&
                                                LoadBE32(p + 0x584 + t.clip * 4) + LoadBE32(p + 0x184 + t.stock * 4) > 0)
        player.grenades.push_back(k);
      if (w.kind == kUnarmed || !(LoadBE32(p + 0xD84 + k / 32 * 4) >> k % 32 & 1)) continue;
      player.held.push_back({k, int32_t(LoadBE32(p + 0x584 + w.clip * 4)), int32_t(LoadBE32(p + 0x184 + w.stock * 4))});
      player.best = std::max(player.best, w.good * Supplied(player.held.back()));
    }
    player.ground = LoadBE32(p + 0x80) != 0x3FF, player.climbing = (LoadBE32(p + 0xC) & 8) != 0;
    player.cover = LoadBE32(p + 0xFE0), player.near_cover = LoadBE32(p + 0x1068), player.wall = LoadVec(p + 0x102C);
    player.speed = std::hypot(LoadBEFloat(p + 0x2C), LoadBEFloat(p + 0x30));
    if (player.speed > 20.0f) g_moving_at = time;
    player.reloading = LoadBE32(p + 0xF4) - 7u <= 4u;
    player.shooting = (LoadBE32(p + 0x33D4) & kButtonAttack) != 0;
    player.at = LoadVec(p + 32), player.yaw = LoadBEFloat(p + 0x120);
    player.eyes = std::clamp(LoadBEFloat(p + 0x12C), 10.0f, 70.0f);
    const int32_t health = int32_t(LoadBE32(entity + 0x1CC));
    if (time < player.hurt_at || !player.playing) player.hurt_at = -1000000;
    else if (health < player.health) player.hurt_at = time;
    if (const uint32_t team = LoadBE32(p + 0x3310); team != player.team)
      REXLOG_INFO("bots: player {} is on side {} now (was {})", i, team, player.team);
    player.team = LoadBE32(p + 0x3310), player.health = health;
    if (!g_host_side && LoadBE32(base + first + i * kClientSize + kIsBot) != 1 && player.team <= 2) g_host_side = player.team;
    if (player.playing && player.ground) Seed(trace, player.at);
  }
  FindPerches(trace);
  Explore(trace, people);  // more of it at a time while the player's still in the menus
  if (std::abs(time - g_together_at) >= 1000) {  // how much they bunch up, for the log
    g_together_at = time;
    for (int i = 0; i < kMaxClients; ++i) {
      if (!g_bots[i].playing || !g_players[i].playing || g_players[i].team == 0) continue;
      int close = 0;
      for (int who = 0; who < kMaxClients; ++who)
        close += who != i && g_players[who].playing && g_players[who].team == g_players[i].team &&
                 Flat(g_players[who].at, g_players[i].at) < 300.0f;
      ++g_together_of, g_together += close >= 2;
    }
  }
  TellScript(ctx, base, first, clients, time);
  if (time - g_goal_at >= 250 || time < g_goal_at) {
    g_goal_at = time, ReadGoal(ctx, base), ReadScore(ctx, base);
    const uint32_t even = WithTexts(ctx, base, __imp__sub_822BB0F8, "bots_even");
    g_even = even && base[even] != '0' && base[even] != 0;
    g_sided = even && base[even] == '2' && REXCVAR_GET(mp_bots_with) >= 0;
  }
  if (time - g_summary_at > 30000) {
    if (g_summary_at)
      REXLOG_INFO("bots: so far {} spawns, {} fights, {} swings, {} grenades ({} run from, {} times dazed), {} times into cover ({} well again, {} against a wall, {} found none; {} times out to aim, {} blind bursts), {} mines noticed ({} shot), {} times to help, {} ways round, {} long stays, {} went elsewhere, {} on guard, {} climbs, {} weapons fetched ({} on the ground), {} "
                  "routes finished, {} stuck, {} places without a way there; {} goals got to, {} bombs defused; "
                  "bunched up {:.0f}% of the time; the mode: {}",
                  g_spawns, g_fights, g_swings, g_grenades, g_dodges, g_dazed, g_covers, g_recovered, g_walls, g_no_wall, g_leans, g_blind, g_mines_seen, g_mines_shot, g_helps, g_flanks, g_stays, g_splits, g_guards, g_climbs, g_fetched, g_items.size(), g_reached, g_stuck, g_detours,
                  g_places, g_defused, 100.0f * g_together / std::max(g_together_of, 1u), g_goal_text);
    for (int i = 0; i < kMaxClients; ++i)
      if (const Player& player = g_players[i]; player.playing)
        REXLOG_INFO("bots: player {} ({}, team {}) at {:.0f} {:.0f} {:.0f}{}{}{}", i,
                      g_bots[i].playing ? kTypeNames[g_traits[i].type] : "a person", player.team, player.at.x, player.at.y,
                      player.at.z,
                      g_goal.at.empty() ? std::string() : fmt::format(", {:.0f} from the goal", Flat(player.at, g_goal.at[0])),
                      InZone(player.at, 256.0f) ? ", in it" : "",
                      Capturer(i) ? ", capturing" : "");
    g_summary_at = time;
  }
}

// --- The lobby ------------------------------------------------------------------------------------------------------

// Bots join once the match runs; the lobby is about people, whom the host's PC talks to. So that they show in it (user, 25
// Dec), their names are added to the list on the host's own screen, and nowhere else. The menus (Flash) get their lists
// from sub_822AC038 (f1 which: 18 the lobby's players, 25 the party's): BeginFeederData sub_8232CE28 (r5 how many), for each
// row AddFeederItem sub_8232CF00 (r5 its name) and sub_8232CE98 (r5 a letter for the headset icon), EndFeederData sub_8232CF98.
constexpr uint32_t kLobby = 0x8346FBA0, kParty = 0x8344D100, kNoHeadset = 0x8204B850;  // "n"
int g_rows = 0;       // so many bots go below the list that's being made
bool g_listing = false;

// How many bots go below a list of so many people: none if this PC doesn't host, or not over System Link.
int LobbyBots(PPCContext& ctx, uint8_t* base, double list, int people) {
  if (REXCVAR_GET(mp_bots) <= 0 || (list != 18.0 && list != 25.0) || people < 1) return 0;
  if (!(WithTexts(ctx, base, __imp__sub_822BAFB0, "systemlink") & 0xFF)) return 0;
  const PPCContext saved = ctx;
  ctx.r1.u64 = (ctx.r1.u32 - 128) & ~15u;
  ctx.r3.u64 = list == 18.0 ? kLobby : kParty;
  __imp__sub_821D2858(ctx, base);  // whether this PC hosts it
  const bool host = ctx.r3.u32 != 0;
  ctx = saved;
  const int bots = host ? Asked(people, 12) : 0;
  static int last = -1;
  if (const int now = int(list) * 10000 + people * 100 + bots; now != last) {
    last = now;
    REXLOG_INFO("bots: lobby list {} with {} people, {} bots shown", int(list), people, bots);
  }
  std::lock_guard<std::mutex> lock(g_mutex);
  while (int(g_lined_up.size()) < bots) g_lined_up.push_back(Name());
  return bots;
}

// --- The test view --------------------------------------------------------------------------------------------------

struct View {
  Vec at, axis[3];
  float tan_x, tan_y;
  double w = 1280.0, h = 720.0;
};

bool Project(const View& view, const Vec& p, double& x, double& y, float& depth) {
  const Vec d{p.x - view.at.x, p.y - view.at.y, p.z - view.at.z};
  auto dot = [&](const Vec& a) { return a.x * d.x + a.y * d.y + a.z * d.z; };
  depth = dot(view.axis[0]);
  if (depth < 8.0f) return false;
  x = view.w * 0.5 * (1.0 - dot(view.axis[1]) / (depth * view.tan_x));
  y = view.h * 0.5 * (1.0 - dot(view.axis[2]) / (depth * view.tan_y));
  return x > 0.0 && y > 0.0 && x < view.w - 8.0 && y < view.h - 8.0;
}

void DrawView(PPCContext& ctx, uint8_t* base) {
  View view;
  const uint8_t* cg = base + kCg;
  view.tan_x = LoadBEFloat(cg + 0x51A78), view.tan_y = LoadBEFloat(cg + 0x51A7C);
  view.at = LoadVec(cg + 0x51A80);
  for (int i = 0; i < 3; ++i) view.axis[i] = LoadVec(cg + 0x51A8C + i * 12);
  view.h = qosmp::widescreen::Height();
  if (!(view.tan_x > 0.01f && view.tan_y > 0.01f)) return;
  std::unique_lock<std::mutex> lock(g_mutex, std::try_to_lock);
  if (!lock || g_nodes.empty()) return;

  const PPCContext saved = ctx;
  auto dot = [&](const Vec& p, float size, float r, float g, float b, float a) {
    double x, y;
    float depth;
    if (!Project(view, p, x, y, depth)) return false;
    const double s = std::clamp(size * view.h / (2.0 * depth * view.tan_y), 2.0, 10.0);
    ctx = saved;
    ctx.r1.u64 = ctx.r1.u32 - 160;
    uint8_t* args = base + ctx.r1.u32;
    std::memset(args, 0, 160);
    StoreBE32(args, saved.r1.u32);
    StoreBEFloat(args + 128, r), StoreBEFloat(args + 132, g), StoreBEFloat(args + 136, b), StoreBEFloat(args + 140, a);
    StoreBE32(args + 84, ctx.r1.u32 + 128);
    StoreBE32(args + 92, LoadBE32(base + kWhiteMaterial));
    ctx.f1.f64 = std::floor(x - s / 2.0), ctx.f2.f64 = std::floor(y - s / 2.0), ctx.f3.f64 = s, ctx.f4.f64 = s;
    ctx.f5.f64 = 0.0, ctx.f6.f64 = 0.0, ctx.f7.f64 = 1.0, ctx.f8.f64 = 1.0;
    __imp__sub_824C38A0(ctx, base);
    return true;
  };
  int left = 350;
  for (int dx = -18; dx <= 18 && left > 0; ++dx)  // the ground near the camera: green, jumps yellow, drops red
    for (int dy = -18; dy <= 18 && left > 0; ++dy) {
      if ((dx * dx + dy * dy > 18 * 18) || ((dx ^ dy) & 1)) continue;
      const Vec at{view.at.x + dx * kGrid, view.at.y + dy * kGrid, view.at.z - 60.0f};
      for (auto [i, end] = g_cells.equal_range(Cell(at.x, at.y)); i != end && left > 0; ++i) {
        const Node& n = g_nodes[i->second];
        if (std::abs(n.at.z - at.z) > 90.0f) continue;
        bool jump = false, drop = false;
        for (const Way w : n.way) jump |= w == kJumpUp, drop |= w == kDropDown;
        left -= dot(n.at, 3.0f, jump || drop ? 1.0f : 0.1f, drop ? 0.2f : 0.9f, 0.1f, 0.6f);
      }
    }
  left = 350;
  for (const Bot& bot : g_bots)  // the routes: blue, their ends white
    for (size_t i = bot.next; i < bot.route.size() && i < bot.next + 60 && left > 0; i += 2) {
      Vec at = g_nodes[bot.route[i]].at;
      at.z += 6.0f;
      const bool end = i + 2 >= bot.route.size();
      left -= dot(at, end ? 12.0f : 5.0f, end ? 1.0f : 0.2f, end ? 1.0f : 0.6f, 1.0f, 0.9f);
    }
  ctx = saved;
}

// --- The script -----------------------------------------------------------------------------------------------------

// Ours in place of the developers' _dev.gsc, of which nothing else is used but init(). It adds the bots (one's enough to
// start the modes that wait for a second player), has them join and pick a kit as a player's menus would, and tells
// bots_goal what the mode is about. Which players are bots it gets from bots_in (TellScript).
constexpr char kScript[] = R"(init()
{
	precacheItem("defaultweapon_mp");
	if(isdefined(level.bots)||getdvarint("onlinegame")||getdvar("mapname")=="mp_background")return;
	level.bots=1;
	even="0";
	if(level.teamBased&&level.gametype!="vs")even="1";
	if(level.gametype=="tdm"||level.gametype=="koth"||level.gametype=="be")even="2";
	setdvar("bots_even",even);
	setdvar("bots_score","0 0");
	score="";
	moved=0;
	i=0;
	id=0;
	from="";
	to="";
	if(level.gametype=="tdm"||level.gametype=="koth")
	{
		level.playersSpawn=level.onSpawnPlayer;
		level.onSpawnPlayer=::BotSpawn;
	}
	thread Goals();
	for(;;)
	{
		bots=getdvar("bots_in");
		n=0;
		people=0;
		sides=0;
		k=0;
		d=0;
		p=getentarray("player","classname");
		for(i=0;i<p.size;i++)
		{
			id=p[i] getentitynumber();
			if(isdefined(p[i].pers["team"])&&p[i].pers["team"]=="allies")sides++;
			if(isdefined(p[i].pers["team"])&&p[i].pers["team"]=="axis")sides--;
			if(!issubstr(bots," "+id+" "))
			{
				people++;
				if(isdefined(p[i].kills)&&isdefined(p[i].deaths))
				{
					k+=p[i].kills;
					d+=p[i].deaths;
				}
				continue;
			}
			n++;
			if(!isdefined(p[i].bot))
			{
				p[i].bot=1;
				p[i] thread Play();
			}
		}
		if(people&&n<getdvarint("bots_count"))addtestclient();
		if(score!=k+" "+d)
		{
			score=k+" "+d;
			setdvar("bots_score",score);
		}
		if(getdvar("bots_axis")!="-")
		{
			for(i=0;i<p.size;i++)p[i] Side();
		}
		else if(moved>0)moved--;
		else if(even=="2"&&level.gametype!="be"&&(sides>1||sides+1<0))
		{
			from="allies";
			to="axis";
			if(sides<0)
			{
				from="axis";
				to="allies";
			}
			for(i=0;i<p.size;i++)
			{
				if(!isdefined(p[i].bot)||!isdefined(p[i].pers["kit"])||p[i].pers["team"]!=from||p[i].sessionstate=="playing")continue;
				p[i].pers["kit"]=undefined;
				p[i] notify("menuresponse",game["menu_team"],to);
				moved=20;
				setdvar("bots_move","even: "+p[i] getentitynumber()+" to "+to);
				break;
			}
		}
		wait .1;
	}
}
Side()
{
	if(level.gametype=="be"&&game["roundsplayed"]>0)return;
	axis=getdvar("bots_axis");
	to="allies";
	if(issubstr(axis," "+self getentitynumber()+" "))to="axis";
	if(axis=="?"||axis==""||!isdefined(self.bot)||!isdefined(self.pers["team"])||self.pers["team"]==to)return;
	if(self.sessionstate=="playing"&&(!isdefined(self.began)||gettime()-self.began>4000))return;
	if(isdefined(self.asked)&&gettime()-self.asked<1000)return;
	self.asked=gettime();
	setdvar("bots_move",self getentitynumber()+" from "+self.pers["team"]+" to "+to+", axis:"+axis);
	self.pers["kit"]=undefined;
	self notify("menuresponse",game["menu_team"],to);
}
BotSpawn()
{
	if(!isdefined(self.bot)||level.useStartSpawns)
	{
		self [[level.playersSpawn]]();
		return;
	}
	all=level.spawn_generic;
	if(level.gametype=="koth"&&isdefined(level.capturePoint)&&isdefined(level.capturePoint.outerSpawns))all=level.capturePoint.outerSpawns;
	free=[];
	if(isdefined(all))
	{
		p=getentarray("player","classname");
		for(i=0;i<all.size;i++)
		{
			near=0;
			for(k=0;k<p.size;k++)
			{
				if(p[k]==self||p[k].sessionstate!="playing"||!isdefined(p[k].pers["team"])||p[k].pers["team"]!=self.pers["team"])continue;
				if(distance(p[k].origin,all[i].origin)<700)near=1;
			}
			if(!near)free[free.size]=all[i];
		}
	}
	at=undefined;
	if(free.size>1)at=maps\mp\gametypes\_spawnlogic::getSpawnpoint_NearTeam(free);
	if(!isdefined(at))
	{
		self [[level.playersSpawn]]();
		return;
	}
	self.usingObj=undefined;
	self.lowerMessageOverride=undefined;
	self spawn(at.origin,at.angles);
}
Kit()
{
	id=self getentitynumber();
	want=strtok(getdvar("bots_kit_"+id)," ");
	w="m4_mp";
	g="frag_grenade_mp";
	if(want.size>1)
	{
		w=want[0];
		g=want[1];
	}
	s=strtok("p99_mp colt1911_mp glock_mp"," ");
	k=strtok("ONE TWO THREE FOUR"," ");
	self.pers["kit"]=1;
	self notify("menuresponse",game["menu_class_"+self.pers["team"]],"class/default_mp/primary/"+w+"/sidearm/"+s[randomint(s.size)]+"/gren/"+g+"=1/skin/SKIN_GENERIC_"+k[randomint(k.size)]);
}
Play()
{
	self endon("disconnect");
	self.began=gettime();
	while(!isdefined(self.pers["team"]))wait .05;
	wait .3;
	if(self.pers["team"]!="allies"&&self.pers["team"]!="axis")
	{
		self notify("menuresponse",game["menu_team"],"autoassign");
		wait .3;
	}
	out=0;
	still=0;
	at=self.origin;
	for(;;)
	{
		if(self.pers["team"]=="allies"||self.pers["team"]=="axis")
		{
			if(!isdefined(self.pers["kit"])&&level.gametype!="os")
				self Kit();
			else if(self.sessionstate=="playing")
			{
				out=0;
				if(distance(self.origin,at)>30)
				{
					at=self.origin;
					still=0;
				}
				still++;
				if(still==40&&game["state"]=="playing"&&!level.numLives)
				{
					still=0;
					self suicide();
				}
			}
			else
			{
				out++;
				if(out==12&&!level.numLives)
				{
					out=0;
					self Kit();
				}
			}
		}
		wait .5;
	}
}
Bond()
{
	if(isdefined(level.player_bond))return level.player_bond getentitynumber();
	return -1;
}
Goals()
{
	for(;;)
	{
		t="";
		if(level.gametype=="koth"&&isdefined(level.capturePoint))
			t="koth "+level.capturePoint.koth_currentState+" "+level.capturePoint.origin;
		if(level.gametype=="be"&&isdefined(level.escapePoint))
			t="be "+Bond()+" "+level.escapePoint.origin;
		if(level.gametype=="vs"&&isdefined(level.bombZones))
		{
			t="vs "+Bond();
			for(i=0;i<level.bombZones.size;i++)
			{
				z=level.bombZones[i];
				if(!isdefined(z.isDisabled)||!z.isDisabled)t=t+" "+z.trigger.origin;
			}
		}
		if(level.gametype=="as"&&isdefined(level.golden_gun))
		{
			who=-1;
			if(isdefined(level.golden_gun.carrier))who=level.golden_gun.carrier getentitynumber();
			t="as "+who+" "+level.golden_gun.trigger.origin;
		}
		setdvar("bots_goal",t);
		wait .25;
	}
}
)";

// A script's text as it loads (hit_markers.cpp).
void OnScript(const char* name, char* text) {
  const int count = REXCVAR_GET(mp_bots);
  if (count <= 0) return;
  if (std::strncmp(name, "maps/mp/mp_", 11) == 0) {  // maps/mp/mp_barge.gsc, not its _fx and _amb
    std::string map(name + 8);
    if (map.size() > 4) map.resize(map.size() - 4);
    if (map.ends_with("_fx") || map.ends_with("_amb") || map == "mp_background") return;
    std::lock_guard<std::mutex> lock(g_mutex);
    if (map == g_map) return;  // played again: its ground is known
    g_map = map;
    g_nodes.clear(), g_cells.clear(), g_visits.clear(), g_perches.clear(), g_ways_in.clear(), g_ways_nodes = 0, g_perches_tried = 0;
    g_open = 0, g_ladders = 0, g_traces = 0, g_mines.clear(), g_spent = g_worst = g_logged_at = 0.0, g_done_logged = false;
    for (Bot& bot : g_bots) bot = Bot{};
    for (Traits& traits : g_traits) traits = Traits{};
    for (bool& told : g_kits) told = false;
    g_bots_axis.clear();
    g_weapons_known = 0, g_items.clear();
    REXLOG_INFO("bots: map {}", map);
    return;
  }
  // Bond Evasion picks Bond from his side as if it had half the players, and picks nobody if it has fewer (pickBond()).
  if (std::strcmp(name, "maps/mp/gametypes/be.gsc") == 0) {
    static constexpr char kHalf[] = "game[\"playercount\"].size / 2", kLeast[] = "getdvarint(\"bots_least\")    ";
    static_assert(sizeof(kHalf) == sizeof(kLeast));
    if (char* at = std::strstr(text, kHalf)) std::memcpy(at, kLeast, sizeof(kHalf) - 1);
    else if (!std::strstr(text, kLeast)) REXLOG_WARN("bots: be.gsc isn't as expected; Bond may be missing with uneven sides");
    g_least = 0;
    return;
  }
  if (std::strcmp(name, "maps/mp/gametypes/_dev.gsc") != 0) return;
  if (std::strstr(text, "bots_axis")) return;  // ours already, from an earlier match: the text stays in memory
  const size_t room = std::strlen(text);
  const std::string ours = kScript;
  if (!std::strstr(text, "addTestClients()") || ours.size() > room) {
    REXLOG_WARN("bots: _dev.gsc isn't as expected ({} bytes, {} needed); no bots", room, ours.size());
    return;
  }
  std::memset(text, ' ', room);
  std::memcpy(text, ours.data(), ours.size());
  REXLOG_INFO("bots: {} asked for (our _dev.gsc, {} of {} bytes)", count, ours.size(), room);
}

}  // namespace qosmp::bots

extern "C" REX_FUNC(sub_82290680) {
  if (REXCVAR_GET(mp_bots) > 0) qosmp::bots::Frame(ctx, base);
  __imp__sub_82290680(ctx, base);
}

extern "C" REX_FUNC(sub_822904A0) {
  if (REXCVAR_GET(mp_bots) > 0) qosmp::bots::Think(ctx, base);
  else __imp__sub_822904A0(ctx, base);
}

extern "C" REX_FUNC(sub_821771D8) {
  __imp__sub_821771D8(ctx, base);
  if (REXCVAR_GET(mp_bots) > 0 && REXCVAR_GET(mp_bots_view)) qosmp::bots::DrawView(ctx, base);
}

extern "C" REX_FUNC(sub_822AC038) {
  qosmp::bots::g_listing = REXCVAR_GET(mp_bots) > 0;
  __imp__sub_822AC038(ctx, base);
  qosmp::bots::g_listing = false, qosmp::bots::g_rows = 0;
}

extern "C" REX_FUNC(sub_8232CE28) {
  if (qosmp::bots::g_listing) {
    qosmp::bots::g_rows = qosmp::bots::LobbyBots(ctx, base, ctx.f1.f64, ctx.r5.s32);
    ctx.r5.s64 = ctx.r5.s32 + qosmp::bots::g_rows;
  }
  __imp__sub_8232CE28(ctx, base);
}

extern "C" REX_FUNC(sub_8232CF98) {
  for (int i = 0; i < qosmp::bots::g_rows; ++i) {
    const PPCContext saved = ctx;
    ctx.r1.u64 = (ctx.r1.u32 - 256) & ~15u;
    const uint32_t text = ctx.r1.u32 + 128;
    std::memset(base + text, 0, 32);
    {
      std::lock_guard<std::mutex> lock(qosmp::bots::g_mutex);
      if (size_t(i) < qosmp::bots::g_lined_up.size())
        std::memcpy(base + text, qosmp::bots::g_lined_up[i].data(), std::min<size_t>(qosmp::bots::g_lined_up[i].size(), 31));
    }
    ctx.r5.u64 = text;
    __imp__sub_8232CF00(ctx, base);
    ctx.r3 = saved.r3, ctx.f1 = saved.f1, ctx.r5.u64 = qosmp::bots::kNoHeadset;
    __imp__sub_8232CE98(ctx, base);
    ctx = saved;
  }
  qosmp::bots::g_rows = 0;
  __imp__sub_8232CF98(ctx, base);
}

extern "C" REX_FUNC(sub_8228BAC0) {
  qosmp::bots::g_naming = REXCVAR_GET(mp_bots) > 0;
  qosmp::bots::g_adding = true;
  __imp__sub_8228BAC0(ctx, base);
  qosmp::bots::g_naming = qosmp::bots::g_adding = false;
}

extern "C" REX_FUNC(sub_8228B1B8) {
  if (REXCVAR_GET(mp_bots) > 0 && !qosmp::bots::g_adding) qosmp::bots::Room(ctx, base);
  __imp__sub_8228B1B8(ctx, base);
}

extern "C" REX_FUNC(sub_8225BCC0) {
  if (qosmp::bots::g_naming && ctx.r3.u32) {
    qosmp::bots::g_naming = false;
    qosmp::bots::Rename(reinterpret_cast<char*>(base + ctx.r3.u32));
  }
  __imp__sub_8225BCC0(ctx, base);
}
