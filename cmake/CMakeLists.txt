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
# project it builds, and builds this in build/cmake/sdl3/<configuration>/build beside it.

cmake_minimum_required(VERSION 3.16)
project(sdl3_for_dazzle C CXX)
if(APPLE)
  enable_language(OBJC)
endif()

get_filename_component(deps "${CMAKE_BINARY_DIR}/../../../../deps" ABSOLUTE)
string(SUBSTRING "${SDL_REV}" 0 12 sdl_rev)
string(SUBSTRING "${ALSA_REV}" 0 12 alsa_rev)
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

# SDL stops where the headers of any of X11's extensions are missing. Two SDL has another way
# to do without: Xss keeps the screen saver off, which it asks of the desktop first, and Xtst
# moves the mouse, which `XWarpPointer` does too. Without their packages SDL is built without them; a missing one of the rest
# is still SDL's error, which names it.
if(UNIX AND NOT APPLE)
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
endif()

set(SDL_INSTALL ON CACHE BOOL "`dz` reads what SDL installs" FORCE)
add_subdirectory("${sdl}" SDL)
