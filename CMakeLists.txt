# qos - ReXGlue Recompiled Project
#
# SDK boilerplate lives in generated/rexglue.cmake.

cmake_minimum_required(VERSION 3.25)
project(qos LANGUAGES CXX)

# The release number, shown in the log's first line (version_log.cpp). Keep it the same as
# installer/qos_launcher.py's VERSION.
set(QOS_RELEASE "0.6.2-test1")

set(CMAKE_CXX_STANDARD 23)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# The game's edition (another region's disc is built from slightly different code): cmake/edition.cmake,
# editions/README.md. Picks the edition and the manifest codegen runs on, before the SDK's boilerplate uses it.
include(cmake/edition.cmake)
qos_edition_setup(sp qos_manifest.toml)

qos_keep_manifest("${CMAKE_CURRENT_SOURCE_DIR}/generated/rexglue.cmake")
include(generated/rexglue.cmake)

# Sources
set(QOS_SOURCES
    src/main.cpp
    src/crash_win.cpp
    src/fps_unlock.cpp
    src/balance_fix.cpp
    src/traversal_fix.cpp
    src/skin_profile.cpp
    src/fov.cpp
    src/letterbox.cpp
    src/widescreen.cpp
    src/phone_sides.cpp
    src/skip_intro.cpp
    src/aim_assist.cpp
    src/cheats.cpp
    src/dof.cpp
    src/motion_blur.cpp
    src/effects.cpp
    src/glow_hook.cpp
    src/hit_markers.cpp
    src/lod.cpp
    src/skin_cache.cpp
    src/shadows.cpp
    src/menu_quit.cpp
    src/audio_options.cpp
    src/pad_prompts.cpp
    src/mouse_look.cpp
    src/gyro_aim.cpp
    src/discord_presence.cpp
    src/kbm_binds.cpp
    src/takedown_keys.cpp
    src/menu_keys.cpp
    src/touchpad.cpp
    src/tutorial_keys.cpp
    src/native_inflate.cpp
    src/multiplayer_launch.cpp
    thirdparty/miniz/miniz.c
    thirdparty/miniz/miniz_tinfl.c
    src/version_log.cpp
    src/achievement_list.cpp
)
# For another edition: copies of the sources with that edition's addresses.
qos_edition_sources(QOS_SOURCES)

if(WIN32)
    add_executable(qos WIN32 ${QOS_SOURCES})
else()
    add_executable(qos ${QOS_SOURCES})
endif()

# The FidelityFX DLL is optional with SDK patch 0037 (see below): then the SDK doesn't copy it beside qos.exe.
file(STRINGS "${rexglue_DIR}/rexglue_helpers.cmake" QOS_FFX_OPTIONAL REGEX "REXGLUE_COPY_FIDELITYFX")
if(QOS_FFX_OPTIONAL)
    set(REXGLUE_COPY_FIDELITYFX OFF)
endif()

# No GPU plugin staged by the SDK: the game uses only the native renderer, copied beside qos.exe below (the SDK is
# built without its Xenos plugin, tools\sdk-patches\0035).
rexglue_setup_target(qos)
qos_edition_include_dirs(qos)

# miniz (native inflate for fastfiles and menu movies, src/native_inflate.cpp): its C files built as C++ (the project
# is C++ only), inflate side only, without the precompiled header.
set(QOS_MINIZ_DEFS MINIZ_NO_ZLIB_COMPATIBLE_NAMES MINIZ_NO_DEFLATE_APIS MINIZ_NO_ARCHIVE_APIS MINIZ_NO_STDIO MINIZ_NO_TIME)
set_source_files_properties(thirdparty/miniz/miniz.c thirdparty/miniz/miniz_tinfl.c PROPERTIES
    LANGUAGE CXX SKIP_PRECOMPILE_HEADERS ON COMPILE_DEFINITIONS "${QOS_MINIZ_DEFS}")
target_include_directories(qos PRIVATE ${CMAKE_SOURCE_DIR}/thirdparty/miniz)
target_compile_definitions(qos PRIVATE QOS_VERSION="${QOS_RELEASE}")

# The "B QUIT" title-screen hint images (hints/, tools/make_quit_hint.py) and the PlayStation button pictures with
# the list of the game's textures they replace (prompts/, tools/make_ps_buttons.py), our own art, read by the native
# renderer from beside the exe. Copied on every build (a target of their own, not a POST_BUILD step, which only runs
# when qos.exe is relinked: on 20 Nov a changed playstation.txt didn't reach the build folder). pipelines/: shader refs
# (tools/ff_shader_refs.py, native patch 0027): every shader and pipeline the native renderer has seen, named by where
# the game's fastfiles hold it (no game data), built at startup so levels don't pop in on their first visit.
# Another edition's own shader refs (its fastfiles hold some shaders at other places: editions/<name>/415607FF.refs)
# replace the original edition's in the build folder.
qos_edition_refs_command(QOS_EDITION_REFS_COMMAND $<TARGET_FILE_DIR:qos>/pipelines)
add_custom_target(qos_assets ALL
    COMMAND ${CMAKE_COMMAND} -E copy_directory ${CMAKE_SOURCE_DIR}/hints $<TARGET_FILE_DIR:qos>/hints
    COMMAND ${CMAKE_COMMAND} -E copy_directory ${CMAKE_SOURCE_DIR}/prompts $<TARGET_FILE_DIR:qos>/prompts
    COMMAND ${CMAKE_COMMAND} -E copy_directory ${CMAKE_SOURCE_DIR}/pipelines $<TARGET_FILE_DIR:qos>/pipelines
    ${QOS_EDITION_REFS_COMMAND}
    COMMENT "Copying menu hints, PlayStation button pictures and shader refs")
add_dependencies(qos_assets qos)

# AMD FidelityFX runtime DLL (amd_fidelityfx_dx12*.dll, 5 MB). With SDK patch 0037 the runtime delay-loads it and
# only present_effect=fsr2/fsr3 (not offered by the launcher) would use it, falling back to fsr without it; fsr and
# cas are the SDK's own shaders. So it's left out of the game folder (QOS_FFX_OPTIONAL, set before
# rexglue_setup_target), and copies left there by earlier builds are removed, with the old Xenos plugin. An older
# SDK imports it at start-up: then it's still copied. The stock SDK doesn't have it at all.
get_filename_component(QOS_SDK_BIN "${rexglue_DIR}/../../../bin" ABSOLUTE)
if(WIN32 AND QOS_FFX_OPTIONAL)
    add_custom_command(TARGET qos POST_BUILD
        COMMAND ${CMAKE_COMMAND} -E rm -f
            $<TARGET_FILE_DIR:qos>/amd_fidelityfx_dx12.dll
            $<TARGET_FILE_DIR:qos>/amd_fidelityfx_dx12drel.dll
            $<TARGET_FILE_DIR:qos>/rexgpu-xenos.dll
            $<TARGET_FILE_DIR:qos>/rexgpu-xenosrd.dll
        COMMENT "Removing unused DLLs from earlier builds")
elseif(WIN32)
    file(GLOB QOS_FFX_DLLS "${QOS_SDK_BIN}/amd_fidelityfx_dx12*.dll")
    if(QOS_FFX_DLLS)
        add_custom_command(TARGET qos POST_BUILD
            COMMAND ${CMAKE_COMMAND} -E copy_if_different ${QOS_FFX_DLLS} $<TARGET_FILE_DIR:qos>
            COMMENT "Copying FidelityFX runtime")
    endif()
endif()

# Skullburglar's native Vulkan renderer (--gpu_plugin=native), when the SDK was built with it
# (the Bourne project's tools/build_native.bat). Copied when the build runs; the copy script is
# written into the build folder.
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
        add_custom_command(TARGET qos POST_BUILD
            COMMAND ${CMAKE_COMMAND} -E copy_if_different ${QOS_FFX_VK} $<TARGET_FILE_DIR:qos>
            COMMENT "Copying FidelityFX runtime")
    endif()
    # The SDK stages its shared runtime (librexruntime, libTracyClient) beside the program on Windows and macOS only;
    # on Linux the program's rpath is $ORIGIN, so it needs them beside it too.
    foreach(_lib rex::runtime rexruntime rex::TracyClient TracyClient)
        if(TARGET ${_lib})
            add_custom_command(TARGET qos POST_BUILD
                COMMAND ${CMAKE_COMMAND} -E copy_if_different $<TARGET_FILE:${_lib}> $<TARGET_FILE_DIR:qos>
                VERBATIM)
        endif()
    endforeach()
endif()
file(WRITE ${CMAKE_BINARY_DIR}/copy_if_exists.cmake
    "if(EXISTS \"\${SRC}\")\n  file(COPY \"\${SRC}\" DESTINATION \"\${DST}\")\nendif()\n")
# A target of its own that runs on every build: a POST_BUILD step only runs when qos.exe is relinked, so a rebuilt
# plugin alone (tools\build_native.bat) would otherwise never reach the build folder.
add_custom_target(qos_native_plugin ALL
    COMMAND ${CMAKE_COMMAND}
        "-DSRC=${QOS_NATIVE_PLUGIN}"
        "-DDST=$<TARGET_FILE_DIR:qos>"
        -P ${CMAKE_BINARY_DIR}/copy_if_exists.cmake
    VERBATIM)
add_dependencies(qos_native_plugin qos)
