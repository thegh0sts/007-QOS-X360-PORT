// qos / qosmp - gyro aiming (src/gyro_aim.cpp).
#pragma once

#include <cstdint>

namespace qos::gyro {

// Mouse counts (x right, y down) for the controller's turning since the last call, as the game's mouse code takes
// them (mouse_look.cpp adds them to cl.mouseDx/mouseDy before CL_MouseMove). False when there's nothing to add.
// Called once a frame from CL_MouseMove's hook.
bool TakeCounts(int32_t* x, int32_t* y);

}  // namespace qos::gyro
