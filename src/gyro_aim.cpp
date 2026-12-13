// qos / qosmp - gyro aiming (user, 13 Dec): --gyro_aim 0 off / 1 always / 2 while aiming (left trigger held),
// --gyro_sensitivity, --gyro_invert. Both programs (mp/CMakeLists.txt builds this file too).
//
// The SDK turns on the gyro of controllers that have one (SDK patch 0048, --pad_gyro: DualShock 4, DualSense,
// Switch Pro; Xbox pads have none) and adds up how far the pad turned (rex::input::ConsumeGyroDelta, degrees). That
// becomes mouse counts for the game's own PC mouse code (mouse_look.cpp), so the zoom's slower turning while aiming
// and the pitch limits apply as for a mouse. One count is sensitivity 5 x m_yaw / m_pitch 0.022 = 0.11 degrees (the
// game's defaults; the console never changes those PC dvars), so at --gyro_sensitivity 1 the view turns as far as
// the pad does (outside of aiming's zoom). Turning while the game isn't asking (menus, loading, pause) is dropped.

#if __has_include("generated/default/qos_pch.h")
#include "generated/default/qos_pch.h"
#elif __has_include("generated/default/qosmp_pch.h")
#include "generated/default/qosmp_pch.h"
#endif

#include "gyro_aim.h"

#include <chrono>
#include <cmath>

#include <rex/cvar.h>
#include <rex/input/pad_style.h>
#include <rex/logging.h>

REXCVAR_DEFINE_INT32(gyro_aim, 0, "Input",
                     "Gyro aiming with a controller that has a gyro: 0 off, 1 always, 2 while aiming (left trigger "
                     "held). Needs --pad_gyro")
    .range(0, 2);
REXCVAR_DEFINE_DOUBLE(gyro_sensitivity, 1.0, "Input",
                      "Gyro aiming speed: 1 turns the view as far as the controller turns")
    .range(0.1, 10.0);
REXCVAR_DEFINE_BOOL(gyro_invert, false, "Input", "Gyro aiming: tilting the controller up looks down");

namespace qos::gyro {

namespace {

constexpr double kDegreesPerCount = 5.0 * 0.022;
constexpr float kAimTrigger = 0.3f;  // the left trigger counts as held from about a third of the way
constexpr auto kGap = std::chrono::milliseconds(250);

struct State {
  std::chrono::steady_clock::time_point last{};
  double rest_x = 0.0, rest_y = 0.0;
  int mode = -1;
  bool told_available = false;
  int logged = 0;
  double sum_x = 0.0, sum_y = 0.0;
  std::chrono::steady_clock::time_point log_since{};
} g;

}  // namespace

bool TakeCounts(int32_t* x, int32_t* y) {
  float yaw = 0.0f, pitch = 0.0f;
  const bool turned = rex::input::ConsumeGyroDelta(&yaw, &pitch);  // always taken, so nothing piles up
  const int mode = REXCVAR_GET(gyro_aim);
  if (mode != g.mode) {
    g.mode = mode;
    REXLOG_INFO("gyro aim: {}", mode == 0 ? "off" : mode == 1 ? "always" : "while aiming (left trigger)");
  }
  if (mode != 0 && !g.told_available && rex::input::GyroAvailable()) {
    g.told_available = true;
    REXLOG_INFO("gyro aim: a controller with a gyro is connected");
  }
  const auto now = std::chrono::steady_clock::now();
  const bool fresh = g.last.time_since_epoch().count() != 0 && now - g.last < kGap;
  g.last = now;
  const bool aiming = mode == 1 || (mode == 2 && rex::input::GyroLeftTrigger() >= kAimTrigger);
  if (!turned || !fresh || !aiming) {
    if (!fresh || !aiming) g.rest_x = g.rest_y = 0.0;
    return false;
  }
  const double k = REXCVAR_GET(gyro_sensitivity) / kDegreesPerCount;
  // The pad turning left (yaw positive) is the mouse moving left; tilting it up is the mouse moving up.
  const double fx = -yaw * k + g.rest_x;
  const double fy = (REXCVAR_GET(gyro_invert) ? pitch : -pitch) * k + g.rest_y;
  const double ix = std::trunc(fx), iy = std::trunc(fy);
  g.rest_x = fx - ix, g.rest_y = fy - iy;
  *x = int32_t(ix), *y = int32_t(iy);
  if (g.logged < 3) {
    if (g.log_since.time_since_epoch().count() == 0) g.log_since = now;
    g.sum_x += yaw, g.sum_y += pitch;
    if (now - g.log_since >= std::chrono::seconds(1)) {
      ++g.logged;
      REXLOG_INFO("gyro aim: turned {:.1f} degrees left, {:.1f} up in the last second", g.sum_x, g.sum_y);
      g.sum_x = g.sum_y = 0.0;
      g.log_since = now;
    }
  }
  return *x != 0 || *y != 0;
}

}  // namespace qos::gyro
