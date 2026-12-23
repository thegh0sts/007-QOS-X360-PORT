// qos - the phone on an ultrawide display (phone_sides.cpp).
#pragma once

#include <cstdint>

namespace qos::phone_sides {

// Finds the handset's picture and, the first time, starts making the wide one (main thread, during play); box_x and
// box_w: the 16:9 area of a display of width pixels.
void Prepare(PPCContext& ctx, uint8_t* base, float box_x, float box_w, float width);
// The address of the handset's texture (as in a fetch constant's second word), 0 until known.
uint32_t FrameAddress();
// The D3D texture to draw over the whole display instead, 0 until it's made.
uint32_t WideTexture();

}  // namespace qos::phone_sides
