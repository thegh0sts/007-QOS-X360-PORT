#!/usr/bin/env bash
# Builds the Linux launcher + installer (one program, dist/QuantumOfSolace) from qos_launcher.py and the project
# files: the Linux counterpart of build_installer.bat. The GitHub workflow (.github/workflows/linux.yml) runs it.
#
#   installer/build_installer.sh [SDK folder]
#
# The SDK folder is a ReXGlue SDK install made by ../tools/build_sdk.sh (our SDK patches and Skullburglar's native
# Vulkan renderer with this project's patches). It's packed into the program as a .tar.gz (a zip would lose the
# programs' execute bits), so the installer needs no SDK download. Default: ~/rexglue-src-007/rexglue-sdk/out/install/
# linux-amd64. Needs Python 3 with tkinter (python3-tk) and pip.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

SDK_FOLDER="${1:-$HOME/rexglue-src-007/rexglue-sdk/out/install/linux-amd64}"
# Name of the bundled SDK: as SDK_BUNDLE in build_installer.bat (bump both when the SDK or the native renderer's
# patches change), so existing installs replace their SDK on the next install.
SDK_BUNDLE="rexglue-sdk-0.10.1-qos33-linux-amd64.tar.gz"
PYTHON="${PYTHON:-python3}"

if ! ls "$SDK_FOLDER"/lib/librexgpu-native*.so >/dev/null 2>&1; then
  echo "Note: no librexgpu-native .so in $SDK_FOLDER/lib. Quantum of Solace needs the native renderer:"
  echo "build the SDK with ../tools/build_sdk.sh first."
fi
[ -d "$SDK_FOLDER/lib/cmake/rexglue" ] || { echo "$SDK_FOLDER doesn't look like a ReXGlue SDK install." >&2; exit 1; }

echo "Collecting project files into payload/project ..."
rm -rf payload
mkdir -p payload/project/src payload/project/generated
for f in qos_manifest.toml default_functions.toml default_functions_scan.toml CMakeLists.txt CMakePresets.json; do
  cp "../$f" payload/project/
done
cp ../src/* payload/project/src/
cp ../generated/rexglue.cmake payload/project/generated/
# Read by the native renderer from beside the game (the game's build copies them there): the menu hint pictures, the
# button pictures and their texture lists, the shader refs; thirdparty/ (miniz, built into the game); cmake/ and
# editions/ (the game's editions: the build picks one from default.xex, both programs).
for d in hints prompts pipelines thirdparty cmake editions; do
  cp -r "../$d" "payload/project/$d"
done
# Multiplayer (mp/: default_mp.xex, built as qosmp beside single player's build; it uses ../src's files and ../prompts,
# ../pipelines).
mkdir -p payload/project/mp/src payload/project/mp/generated
for f in qosmp_manifest.toml mp_functions.toml mp_functions_scan.toml CMakeLists.txt CMakePresets.json; do
  cp "../mp/$f" payload/project/mp/
done
cp ../mp/src/* payload/project/mp/src/
cp ../mp/generated/rexglue.cmake payload/project/mp/generated/
# Codegen writes these two anew when the game is built in this folder, without the line of ours that has it take another
# edition's manifest: the committed ones then (see build_installer.bat).
for f in generated/rexglue.cmake mp/generated/rexglue.cmake; do
  grep -q QOS_CODEGEN_MANIFEST "payload/project/$f" && continue
  echo "$f was written anew by codegen: packing the committed one."
  git -C .. show "HEAD:$f" > "payload/project/$f"
  grep -q QOS_CODEGEN_MANIFEST "payload/project/$f" || { echo "Couldn't get it from git. Run: git restore $f"; exit 1; }
done
mkdir -p payload/licenses
cp ../licenses/*.txt payload/licenses/

echo "Packing the SDK from $SDK_FOLDER ..."
mkdir -p payload/sdk
# Without share/vulkan (the Vulkan registry: reference data nothing reads at build or run time).
tar -czf "payload/sdk/$SDK_BUNDLE" --exclude=./share/vulkan -C "$SDK_FOLDER" .

echo "Installing PyInstaller (first time only) ..."
"$PYTHON" -m pip install --upgrade pyinstaller

echo "Building the installer ..."
"$PYTHON" -m PyInstaller --noconfirm --onefile --windowed --name QuantumOfSolace \
  --add-data "payload:payload" --add-data "icon.png:." --add-data "icon.ico:." qos_launcher.py

echo
echo "Done: $(pwd)/dist/QuantumOfSolace"
