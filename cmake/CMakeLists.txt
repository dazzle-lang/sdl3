# SDL 3, built by its own CMake, with sound on Linux whatever is installed.
#
# SDL loads ALSA's library when a program starts its audio, so a program built here names no
# sound library to link; but SDL compiles its ALSA driver only where ALSA's headers are,
# which a desktop has in a package of their own (`libasound2-dev`) and most do not have at
# all. Without them SDL would build, with no driver for a sound card. So where the system
# has none, the driver is compiled against the headers of alsa-lib's own source, which
# `dazzle.toml` pins and `dz` fetches as it does SDL's. Nothing of alsa-lib is compiled or
# linked: only declarations are read. A system with the headers has its own used.
#
# `dz` fetches each source into build/deps/<repository>-<commit's first 12 digits> of the
# project it builds, and builds this in build/cmake/sdl3/<configuration>/build beside it, or in
# build/cmake/web/sdl3/<configuration>/build for a browser.

cmake_minimum_required(VERSION 3.16)
project(sdl3_for_dazzle C CXX)
if(APPLE)
  enable_language(OBJC)
endif()

string(SUBSTRING "${SDL_REV}" 0 12 sdl_rev)
string(SUBSTRING "${ALSA_REV}" 0 12 alsa_rev)
get_filename_component(deps "${CMAKE_BINARY_DIR}/../../../../deps" ABSOLUTE)
if(EMSCRIPTEN)
  get_filename_component(deps "${CMAKE_BINARY_DIR}/../../../../../deps" ABSOLUTE)
endif()
set(sdl "${deps}/SDL-${sdl_rev}")
set(alsa "${deps}/alsa-lib-${alsa_rev}/include")
if(NOT EXISTS "${sdl}/CMakeLists.txt")
  message(FATAL_ERROR "SDL's source is not at ${sdl}, where `dz` fetches it")
endif()

if(CMAKE_SYSTEM_NAME STREQUAL "Linux")
  find_path(ALSA_INCLUDE_DIR NAMES alsa/asoundlib.h)
  find_library(ALSA_LIBRARY NAMES asound)
  if(NOT ALSA_INCLUDE_DIR OR NOT ALSA_LIBRARY)
    if(NOT EXISTS "${alsa}/pcm.h")
      message(FATAL_ERROR "ALSA's headers are not at ${alsa}, where `dz` fetches them")
    endif()
    # What alsa-lib's own configure does to its headers: it writes `version.h`, and puts
    # `asoundlib.h` together from a head, the headers it is to have, and a tail.
    set(headers "${CMAKE_BINARY_DIR}/alsa/include")
    file(STRINGS "${alsa}/../configure.ac" version REGEX "^AC_INIT\\(alsa-lib, *[0-9.]+")
    string(REGEX MATCH "([0-9]+)\\.([0-9]+)\\.([0-9]+)" version "${version}")
    file(WRITE "${headers}/alsa/version.h"
"#define SND_LIB_MAJOR ${CMAKE_MATCH_1}
#define SND_LIB_MINOR ${CMAKE_MATCH_2}
#define SND_LIB_SUBMINOR ${CMAKE_MATCH_3}
#define SND_LIB_EXTRAVER 0
#define SND_LIB_VER(maj, min, sub) (((maj)<<16)|((min)<<8)|(sub))
#define SND_LIB_VERSION SND_LIB_VER(SND_LIB_MAJOR, SND_LIB_MINOR, SND_LIB_SUBMINOR)
#define SND_LIB_VERSION_STR \"${version}\"
")
    set(parts asoundef.h version.h global.h input.h output.h error.h conf.h pcm.h rawmidi.h
              ump.h timer.h hwdep.h control.h mixer.h)
    set(includes "#include <endian.h>\n")
    foreach(part ${parts})
      string(APPEND includes "#include <alsa/${part}>\n")
    endforeach()
    foreach(part ${parts} mixer_abst.h ump_msg.h)
      if(NOT part STREQUAL "version.h")
        configure_file("${alsa}/${part}" "${headers}/alsa/${part}" COPYONLY)
      endif()
    endforeach()
    file(READ "${alsa}/asoundlib-head.h" head)
    file(READ "${alsa}/asoundlib-tail.h" tail)
    file(WRITE "${headers}/alsa/asoundlib.h" "${head}${includes}${tail}")
    # SDL takes from the library's file its name alone, which is what it loads at run time;
    # an empty file of that name says it as well.
    file(WRITE "${CMAKE_BINARY_DIR}/alsa/libasound.so.2" "")
    set(ALSA_INCLUDE_DIR "${headers}" CACHE PATH "ALSA's headers" FORCE)
    set(ALSA_LIBRARY "${CMAKE_BINARY_DIR}/alsa/libasound.so.2" CACHE FILEPATH "ALSA's name" FORCE)
    set(ASOUND_LIB "${ALSA_LIBRARY}" CACHE FILEPATH "ALSA's name" FORCE)
  endif()
endif()

# What a window is made with on a desktop that is neither Windows nor macOS: X11 or Wayland,
# or both, of which SDL builds what it finds the development packages of. SDL's own error for
# a missing one names a CMake option; this names the packages, all of them at once.
if(UNIX AND NOT APPLE AND NOT ANDROID AND NOT EMSCRIPTEN)
  set(packages "  Debian, Ubuntu   sudo apt install libx11-dev libxext-dev libxrandr-dev libxcursor-dev libxi-dev libxfixes-dev
  Fedora           sudo dnf install libX11-devel libXext-devel libXrandr-devel libXcursor-devel libXi-devel libXfixes-devel
  Arch             sudo pacman -S libx11 libxext libxrandr libxcursor libxi libxfixes
")
  find_path(X11_HEADER NAMES "X11/Xlib.h" PATHS /usr/X11R6/include /usr/X11R7/include /usr/pkg/include)
  find_path(XEXT_HEADER NAMES "X11/extensions/Xext.h" PATHS /usr/X11R6/include /usr/X11R7/include /usr/pkg/include)
  find_library(X11_LIBRARY NAMES X11 PATHS /usr/X11R6/lib /usr/X11R7/lib /usr/pkg/lib)
  find_program(WAYLAND_SCANNER_PROGRAM NAMES wayland-scanner)
  find_package(PkgConfig QUIET)
  if(PKG_CONFIG_FOUND)
    # What SDL asks for (its cmake/sdlchecks.cmake).
    pkg_check_modules(SDL3_FOR_DAZZLE_WAYLAND QUIET "wayland-client>=1.18" wayland-egl wayland-cursor egl "xkbcommon>=0.5.0")
  endif()
  if(X11_HEADER AND XEXT_HEADER AND X11_LIBRARY)
    # X11 is here: SDL stops where the headers of any of these extensions are missing.
    set(missing "")
    foreach(extension "Xcursor/Xcursor.h;Xcursor" "extensions/XInput2.h;Xi" "extensions/Xfixes.h;Xfixes"
                      "extensions/Xrandr.h;Xrandr")
      list(GET extension 0 header)
      list(GET extension 1 library)
      find_path(${library}_HEADER NAMES "X11/${header}" PATHS /usr/X11R6/include /usr/X11R7/include /usr/pkg/include)
      if(NOT ${library}_HEADER)
        list(APPEND missing "lib${library}")
      endif()
    endforeach()
    if(missing)
      list(JOIN missing ", " missing)
      message(FATAL_ERROR "SDL needs the development packages of X11's extensions, and these are not installed: ${missing}. "
                          "SDL's X11 driver needs all of:\n${packages}")
    endif()
    # Two SDL has another way to do without: Xss keeps the screen saver off, which it asks of
    # the desktop first, and Xtst moves the mouse, which `XWarpPointer` does too. Without their
    # packages SDL is built without them.
    foreach(extension "XSCRNSAVER;scrnsaver.h;Xss" "XTEST;XTest.h;Xtst")
      list(GET extension 0 name)
      list(GET extension 1 header)
      list(GET extension 2 library)
      find_path(${name}_HEADER NAMES "X11/extensions/${header}")
      find_library(${name}_LIBRARY NAMES ${library})
      if(NOT ${name}_HEADER OR NOT ${name}_LIBRARY)
        message(STATUS "SDL without X11's ${name}: its development package is not installed")
        set(SDL_X11_${name} OFF CACHE BOOL "not installed" FORCE)
      endif()
    endforeach()
  elseif(NOT SDL3_FOR_DAZZLE_WAYLAND_FOUND OR NOT WAYLAND_SCANNER_PROGRAM)
    message(FATAL_ERROR "SDL needs the development packages of X11 or of Wayland to open a window, and has neither here. "
                        "For X11, which works on a Wayland desktop too:\n${packages}\n"
                        "For Wayland:\n"
                        "  Debian, Ubuntu   sudo apt install pkg-config libwayland-dev libwayland-bin libxkbcommon-dev libegl-dev\n"
                        "  Fedora           sudo dnf install wayland-devel libxkbcommon-devel mesa-libEGL-devel\n"
                        "  Arch             sudo pacman -S wayland libxkbcommon mesa\n")
  endif()
endif()

set(SDL_INSTALL ON CACHE BOOL "`dz` reads what SDL installs" FORCE)
add_subdirectory("${sdl}" SDL)
