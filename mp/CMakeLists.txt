# qosmp - 007: Quantum of Solace multiplayer (game/default_mp.xex), recompiled with ReXGlue: a second project beside
# single player (the folder above), sharing its game folder, crash handler and SDK. HANDOFF.md, "Multiplayer".
#
# SDK boilerplate lives in generated/rexglue.cmake (single player's, renamed to qosmp).

cmake_minimum_required(VERSION 3.25)
project(qosmp LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 23)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# The game's edition, as single player (../cmake/edition.cmake): picked from default_mp.xex.
include(${CMAKE_CURRENT_SOURCE_DIR}/../cmake/edition.cmake)
qos_edition_setup(mp qosmp_manifest.toml)

qos_keep_manifest("${CMAKE_CURRENT_SOURCE_DIR}/generated/rexglue.cmake")
include(generated/rexglue.cmake)

set(QOS_SP_DIR ${CMAKE_CURRENT_SOURCE_DIR}/..)

set(QOS_MP_SOURCES
    src/main.cpp
    src/relaunch_log.cpp
    src/frame_rate_fov.cpp
    src/widescreen.cpp
    src/bots.cpp
    src/achievements.cpp
    src/glow_hook.cpp
    src/console_log.cpp
    src/dlc_folder.cpp
    src/dlc_content.cpp
    ${QOS_SP_DIR}/src/crash_win.cpp
    ${QOS_SP_DIR}/src/kbm_binds.cpp
    ${QOS_SP_DIR}/src/pad_prompts.cpp
    ${QOS_SP_DIR}/src/gyro_aim.cpp
    ${QOS_SP_DIR}/src/discord_presence.cpp
    ${QOS_SP_DIR}/src/dof.cpp
    ${QOS_SP_DIR}/src/motion_blur.cpp
    ${QOS_SP_DIR}/src/effects.cpp
    ${QOS_SP_DIR}/src/lod.cpp
    ${QOS_SP_DIR}/src/shadows.cpp
    ${QOS_SP_DIR}/src/audio_options.cpp
    src/mouse_look.cpp
    src/menu_keys.cpp
    src/hit_markers.cpp
)
qos_edition_sources(QOS_MP_SOURCES)

if(WIN32)
    add_executable(qosmp WIN32 ${QOS_MP_SOURCES})
else()
    add_executable(qosmp ${QOS_MP_SOURCES})
endif()

# The FidelityFX DLL is optional with SDK patch 0037 (as single player): then the SDK doesn't copy it.
file(STRINGS "${rexglue_DIR}/rexglue_helpers.cmake" QOS_FFX_OPTIONAL REGEX "REXGLUE_COPY_FIDELITYFX")
if(QOS_FFX_OPTIONAL)
    set(REXGLUE_COPY_FIDELITYFX OFF)
endif()

# Native renderer only, as single player (tools/sdk-patches/0035: the SDK has no Xenos plugin).
rexglue_setup_target(qosmp)
target_include_directories(qosmp PRIVATE ${QOS_SP_DIR}/src)
qos_edition_include_dirs(qosmp)

# Single player's renderer assets (shader refs, button pictures), so the native renderer behaves the same.
qos_edition_refs_command(QOS_EDITION_REFS_COMMAND $<TARGET_FILE_DIR:qosmp>/pipelines)
add_custom_target(qosmp_assets ALL
    COMMAND ${CMAKE_COMMAND} -E copy_directory ${QOS_SP_DIR}/prompts $<TARGET_FILE_DIR:qosmp>/prompts
    COMMAND ${CMAKE_COMMAND} -E copy_directory ${QOS_SP_DIR}/pipelines $<TARGET_FILE_DIR:qosmp>/pipelines
    ${QOS_EDITION_REFS_COMMAND}
    COMMENT "Copying button pictures and shader refs")
add_dependencies(qosmp_assets qosmp)

# FidelityFX runtime and the native renderer from the SDK, as single player: with SDK patch 0037 no FidelityFX DLL
# (and leftovers of earlier builds removed), with an older SDK it's copied.
get_filename_component(QOS_SDK_BIN "${rexglue_DIR}/../../../bin" ABSOLUTE)
if(WIN32 AND QOS_FFX_OPTIONAL)
    add_custom_command(TARGET qosmp POST_BUILD
        COMMAND ${CMAKE_COMMAND} -E rm -f
            $<TARGET_FILE_DIR:qosmp>/amd_fidelityfx_dx12.dll
            $<TARGET_FILE_DIR:qosmp>/amd_fidelityfx_dx12drel.dll
            $<TARGET_FILE_DIR:qosmp>/rexgpu-xenos.dll
            $<TARGET_FILE_DIR:qosmp>/rexgpu-xenosrd.dll
        COMMENT "Removing unused DLLs from earlier builds")
elseif(WIN32)
    file(GLOB QOS_FFX_DLLS "${QOS_SDK_BIN}/amd_fidelityfx_dx12*.dll")
    if(QOS_FFX_DLLS)
        add_custom_command(TARGET qosmp POST_BUILD
            COMMAND ${CMAKE_COMMAND} -E copy_if_different ${QOS_FFX_DLLS} $<TARGET_FILE_DIR:qosmp>
            COMMENT "Copying FidelityFX runtime")
    endif()
endif()
# The plugin's file: rexgpu-native[rd].dll in the SDK's bin\ on Windows, librexgpu-native[rd].so in its lib/ on Linux.
set(QOS_NATIVE_POSTFIX "$<$<CONFIG:RelWithDebInfo>:rd>$<$<CONFIG:Debug>:d>")
if(WIN32)
    set(QOS_NATIVE_PLUGIN "${QOS_SDK_BIN}/rexgpu-native${QOS_NATIVE_POSTFIX}.dll")
elseif(APPLE)
    set(QOS_NATIVE_PLUGIN "${QOS_SDK_BIN}/../lib/librexgpu-native${QOS_NATIVE_POSTFIX}.dylib")
else()
    set(QOS_NATIVE_PLUGIN "${QOS_SDK_BIN}/../lib/librexgpu-native${QOS_NATIVE_POSTFIX}.so")
    # FidelityFX's Vulkan library (FSR / CAS output filters), when the SDK was built with it.
    file(GLOB QOS_FFX_VK "${QOS_SDK_BIN}/../lib/libamd_fidelityfx_vk*.so")
    if(QOS_FFX_VK)
        add_custom_command(TARGET qosmp POST_BUILD
            COMMAND ${CMAKE_COMMAND} -E copy_if_different ${QOS_FFX_VK} $<TARGET_FILE_DIR:qosmp>
            COMMENT "Copying FidelityFX runtime")
    endif()
    # The SDK stages its shared runtime (librexruntime, libTracyClient) beside the program on Windows and macOS only;
    # on Linux the program's rpath is $ORIGIN, so it needs them beside it too.
    foreach(_lib rex::runtime rexruntime rex::TracyClient TracyClient)
        if(TARGET ${_lib})
            add_custom_command(TARGET qosmp POST_BUILD
                COMMAND ${CMAKE_COMMAND} -E copy_if_different $<TARGET_FILE:${_lib}> $<TARGET_FILE_DIR:qosmp>
                VERBATIM)
        endif()
    endforeach()
endif()
file(WRITE ${CMAKE_BINARY_DIR}/copy_if_exists.cmake
    "if(EXISTS \"\${SRC}\")\n  file(COPY \"\${SRC}\" DESTINATION \"\${DST}\")\nendif()\n")
add_custom_target(qosmp_native_plugin ALL
    COMMAND ${CMAKE_COMMAND}
        "-DSRC=${QOS_NATIVE_PLUGIN}"
        "-DDST=$<TARGET_FILE_DIR:qosmp>"
        -P ${CMAKE_BINARY_DIR}/copy_if_exists.cmake
    VERBATIM)
add_dependencies(qosmp_native_plugin qosmp)
