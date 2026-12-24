"""Writes `src/enums.dz`, `src/enums_test.dz` and `src/names.dz` from SDL's headers.

Each enum below names the C constants it is made of, by the enum that declares them or by
a prefix of `#define`s. Their names come from the header and their values from SDL itself:
a C program printing each one is compiled against the headers and run, so no value here is
written by hand. Run it again on a new SDL with the headers `dz` installed:

    python3 tools/gen_enums.py build/cmake/sdl3/Debug/install/include/SDL3

`enums_test.dz` then holds every variant to SDL's value, through the header, on each system.
"""

import os
import re
import subprocess
import sys
import textwrap
import tempfile

# (Dazzle name, backing, flags, where the constants are, prefix left off, doc, options)
# where: ("enum", "SDL_Scancode") the members of that typedef'd enum, or ("define", "SDL_HAT_")
# every `#define` starting so. Options: skip (C names left out), only (the C names taken),
# starts (only names that start so), rename (C name -> variant).
ENUMS = [
    ("InitFlags", "u32", True, ("define", "SDL_INIT_"), "SDL_INIT_",
     "The subsystems `init` starts, `.{ .VIDEO, .AUDIO }`.", {}),
    ("Scancode", "i32", False, ("enum", "SDL_Scancode"), "SDL_SCANCODE_",
     "A key by where it is on a US keyboard, whatever the layout says it is: `W` is the key "
     "above `S` on every keyboard. What the key types is its `Keycode`.",
     {"skip": ["SDL_SCANCODE_COUNT", "SDL_SCANCODE_RESERVED"], "digits": "DIGIT_"}),
    ("KeyMod", "u16", True, ("define", "SDL_KMOD_"), "SDL_KMOD_",
     "The modifier keys held, each side apart: `mods.has(.LCTRL) || mods.has(.RCTRL)` is "
     "either Ctrl.",
     {"skip": ["SDL_KMOD_NONE", "SDL_KMOD_CTRL", "SDL_KMOD_SHIFT", "SDL_KMOD_ALT",
               "SDL_KMOD_GUI"]}),
    ("TextInputType", "i32", False, ("enum", "SDL_TextInputType"), "SDL_TEXTINPUT_TYPE_",
     "What kind of text a program asks for, which a screen keyboard is laid out for.", {}),
    ("Capitalization", "i32", False, ("enum", "SDL_Capitalization"), "SDL_CAPITALIZE_",
     "Which letters a screen keyboard makes capitals of.", {}),
    ("WindowFlags", "u64", True, ("define", "SDL_WINDOW_"), "SDL_WINDOW_",
     "How a window is made and what it is: `.{ .RESIZABLE, .OPENGL }`.",
     {"skip": ["SDL_WINDOW_SURFACE_VSYNC_DISABLED", "SDL_WINDOW_SURFACE_VSYNC_ADAPTIVE"]}),
    ("EventType", "u32", False, ("enum", "SDL_EventType"), "SDL_EVENT_",
     "SDL's number for each kind of event, which `Event`'s variants gather: "
     "`OtherEvent::event_type` may be one.",
     {"skip": ["SDL_EVENT_FIRST", "SDL_EVENT_LAST", "SDL_EVENT_ENUM_PADDING",
               "SDL_EVENT_DISPLAY_FIRST", "SDL_EVENT_DISPLAY_LAST", "SDL_EVENT_WINDOW_FIRST",
               "SDL_EVENT_WINDOW_LAST", "SDL_EVENT_PRIVATE0", "SDL_EVENT_PRIVATE1",
               "SDL_EVENT_PRIVATE2", "SDL_EVENT_PRIVATE3", "SDL_EVENT_POLL_SENTINEL"]}),
    ("WindowEventId", "u32", False, ("enum", "SDL_EventType"), "SDL_EVENT_WINDOW_",
     "What happened to a window, in a `WindowEvent`.",
     {"starts": "SDL_EVENT_WINDOW_", "skip": ["SDL_EVENT_WINDOW_FIRST", "SDL_EVENT_WINDOW_LAST"]}),
    ("DisplayEventId", "u32", False, ("enum", "SDL_EventType"), "SDL_EVENT_DISPLAY_",
     "What happened to a display, in a `DisplayEvent`.",
     {"starts": "SDL_EVENT_DISPLAY_", "skip": ["SDL_EVENT_DISPLAY_FIRST", "SDL_EVENT_DISPLAY_LAST"]}),
    ("SystemTheme", "i32", False, ("enum", "SDL_SystemTheme"), "SDL_SYSTEM_THEME_",
     "Whether the system's windows are light or dark.", {}),
    ("DisplayOrientation", "i32", False, ("enum", "SDL_DisplayOrientation"),
     "SDL_ORIENTATION_", "Which way a display is turned.", {}),
    ("FlashOperation", "i32", False, ("enum", "SDL_FlashOperation"), "SDL_FLASH_",
     "How `Window::flash` draws the user's eye.", {}),
    ("ProgressState", "i32", False, ("enum", "SDL_ProgressState"), "SDL_PROGRESS_STATE_",
     "What a window's taskbar button shows of a program's progress.", {}),
    ("GlAttr", "i32", False, ("enum", "SDL_GLAttr"), "SDL_GL_",
     "An OpenGL context's property, set by `gl_set_attribute` before the window is made.",
     {}),
    ("GlProfile", "i32", False, ("define", "SDL_GL_CONTEXT_PROFILE_"),
     "SDL_GL_CONTEXT_PROFILE_",
     "The OpenGL profile `GlAttr::CONTEXT_PROFILE_MASK` asks for.", {}),
    ("GlContextFlag", "i32", True, ("define", "SDL_GL_CONTEXT_"), "SDL_GL_CONTEXT_",
     "`GlAttr::CONTEXT_FLAGS`'s flags.",
     {"only": ["SDL_GL_CONTEXT_DEBUG_FLAG", "SDL_GL_CONTEXT_FORWARD_COMPATIBLE_FLAG",
               "SDL_GL_CONTEXT_ROBUST_ACCESS_FLAG", "SDL_GL_CONTEXT_RESET_ISOLATION_FLAG"],
      "strip_suffix": "_FLAG"}),
    ("PixelFormat", "u32", False, ("enum", "SDL_PixelFormat"), "SDL_PIXELFORMAT_",
     "How a pixel is laid out in memory. `RGBA8888` and its kind are named from the highest "
     "bit of a number down; `PIXELFORMAT_RGBA32` and its kind name the bytes in order.", {}),
    ("SystemCursor", "i32", False, ("enum", "SDL_SystemCursor"), "SDL_SYSTEM_CURSOR_",
     "A cursor the system draws.", {"skip": ["SDL_SYSTEM_CURSOR_COUNT"]}),
    ("MouseButton", "u8", False, ("define", "SDL_BUTTON_"), "SDL_BUTTON_",
     "A mouse button.", {"only": ["SDL_BUTTON_LEFT", "SDL_BUTTON_MIDDLE", "SDL_BUTTON_RIGHT",
                                  "SDL_BUTTON_X1", "SDL_BUTTON_X2"]}),
    ("MouseButtons", "u32", True, ("define", "SDL_BUTTON_"), "SDL_BUTTON_",
     "The mouse buttons held, as `get_mouse_state` and a motion event give them.",
     {"only": ["SDL_BUTTON_LMASK", "SDL_BUTTON_MMASK", "SDL_BUTTON_RMASK", "SDL_BUTTON_X1MASK",
               "SDL_BUTTON_X2MASK"], "strip_suffix": "MASK",
      "rename": {"L": "LEFT", "M": "MIDDLE", "R": "RIGHT"}}),
    ("MouseWheelDirection", "i32", False, ("enum", "SDL_MouseWheelDirection"),
     "SDL_MOUSEWHEEL_", "Whether a wheel event's numbers are as the user turned it, or "
     "flipped by the system's \"natural\" scrolling.", {}),
    ("Hat", "u8", True, ("define", "SDL_HAT_"), "SDL_HAT_",
     "Which ways a joystick's hat is pushed; none of them is centred.",
     {"skip": ["SDL_HAT_CENTERED", "SDL_HAT_RIGHTUP", "SDL_HAT_RIGHTDOWN", "SDL_HAT_LEFTUP",
               "SDL_HAT_LEFTDOWN"]}),
    ("JoystickType", "i32", False, ("enum", "SDL_JoystickType"), "SDL_JOYSTICK_TYPE_",
     "What kind of device a joystick is.", {"skip": ["SDL_JOYSTICK_TYPE_COUNT"]}),
    ("ConnectionState", "i32", False, ("enum", "SDL_JoystickConnectionState"),
     "SDL_JOYSTICK_CONNECTION_", "How a joystick or gamepad is connected.", {}),
    ("GamepadType", "i32", False, ("enum", "SDL_GamepadType"), "SDL_GAMEPAD_TYPE_",
     "Which gamepad a gamepad is.", {"skip": ["SDL_GAMEPAD_TYPE_COUNT"]}),
    ("GamepadButton", "i32", False, ("enum", "SDL_GamepadButton"), "SDL_GAMEPAD_BUTTON_",
     "A gamepad's button, by where it is: `SOUTH` is the bottom face button on every pad, "
     "whatever is printed on it (`Gamepad::button_label`).",
     {"skip": ["SDL_GAMEPAD_BUTTON_COUNT"]}),
    ("GamepadButtonLabel", "i32", False, ("enum", "SDL_GamepadButtonLabel"),
     "SDL_GAMEPAD_BUTTON_LABEL_", "What is printed on a gamepad's face button.", {}),
    ("GamepadAxis", "i32", False, ("enum", "SDL_GamepadAxis"), "SDL_GAMEPAD_AXIS_",
     "A gamepad's stick axis or trigger.", {"skip": ["SDL_GAMEPAD_AXIS_COUNT"]}),
    ("SensorType", "i32", False, ("enum", "SDL_SensorType"), "SDL_SENSOR_",
     "A sensor a gamepad may have.", {"skip": ["SDL_SENSOR_COUNT"]}),
    ("AudioFormat", "u32", False, ("enum", "SDL_AudioFormat"), "SDL_AUDIO_",
     "How an audio sample is stored: `LE` little-endian, the byte order of every system "
     "Dazzle builds for, `BE` big-endian.", {}),
    ("PowerState", "i32", False, ("enum", "SDL_PowerState"), "SDL_POWERSTATE_",
     "Whether a machine or a gamepad runs on a battery, and whether it charges.", {}),
    ("MessageBoxKind", "u32", False, ("define", "SDL_MESSAGEBOX_"), "SDL_MESSAGEBOX_",
     "The icon `show_message_box` gives its box.",
     {"only": ["SDL_MESSAGEBOX_ERROR", "SDL_MESSAGEBOX_WARNING",
               "SDL_MESSAGEBOX_INFORMATION"]}),
    ("IoStatus", "i32", False, ("enum", "SDL_IOStatus"), "SDL_IO_STATUS_",
     "How an `IoStream`'s last read or write went.", {}),
    ("IoWhence", "i32", False, ("enum", "SDL_IOWhence"), "SDL_IO_SEEK_",
     "Where `IoStream::seek` counts from.", {}),
    ("Folder", "i32", False, ("enum", "SDL_Folder"), "SDL_FOLDER_",
     "A folder the system keeps for the user.", {"skip": ["SDL_FOLDER_COUNT"]}),
    ("PathType", "i32", False, ("enum", "SDL_PathType"), "SDL_PATHTYPE_",
     "What is at a path.", {}),
    ("PropertyType", "i32", False, ("enum", "SDL_PropertyType"), "SDL_PROPERTY_TYPE_",
     "What kind of value a property holds.", {}),
    ("DateFormat", "i32", False, ("enum", "SDL_DateFormat"), "SDL_DATE_FORMAT_",
     "In which order the user's system writes a date.", {}),
    ("TimeFormat", "i32", False, ("enum", "SDL_TimeFormat"), "SDL_TIME_FORMAT_",
     "Whether the user's system counts 12 hours or 24.", {"digits": "HR_",
      "rename": {"24HR": "HR_24", "12HR": "HR_12"}}),
    ("Sandbox", "i32", False, ("enum", "SDL_Sandbox"), "SDL_SANDBOX_",
     "The sandbox a program runs in.", {}),
    ("Colorspace", "u32", False, ("enum", "SDL_Colorspace"), "SDL_COLORSPACE_",
     "What a pixel's numbers mean as light: which red, green and blue, and on which curve.", {}),
    ("ScaleMode", "i32", False, ("enum", "SDL_ScaleMode"), "SDL_SCALEMODE_",
     "How pixels are read when a picture is drawn larger or smaller.", {}),
    ("FlipMode", "i32", False, ("enum", "SDL_FlipMode"), "SDL_FLIP_",
     "Which way a picture is mirrored.", {}),
    ("BlendOperation", "i32", False, ("enum", "SDL_BlendOperation"), "SDL_BLENDOPERATION_",
     "How `compose_custom_blend_mode` joins what is drawn with what is there.", {}),
    ("BlendFactor", "i32", False, ("enum", "SDL_BlendFactor"), "SDL_BLENDFACTOR_",
     "What `compose_custom_blend_mode` multiplies a colour by first.", {}),
    ("TextureAccess", "i32", False, ("enum", "SDL_TextureAccess"), "SDL_TEXTUREACCESS_",
     "What a texture is for.", {}),
    ("TextureAddressMode", "i32", False, ("enum", "SDL_TextureAddressMode"),
     "SDL_TEXTURE_ADDRESS_", "What `Renderer::geometry` draws past a texture's edge.", {}),
    ("LogicalPresentation", "i32", False, ("enum", "SDL_RendererLogicalPresentation"),
     "SDL_LOGICAL_PRESENTATION_",
     "How a renderer fits a program's own size to its window's.", {}),
    ("CameraPosition", "i32", False, ("enum", "SDL_CameraPosition"), "SDL_CAMERA_POSITION_",
     "Which way a camera on a phone faces.", {}),
    ("CameraPermission", "i32", False, ("enum", "SDL_CameraPermissionState"),
     "SDL_CAMERA_PERMISSION_STATE_", "Whether the user lets the program see a camera.", {}),
    ("PenInputFlags", "u32", True, ("define", "SDL_PEN_INPUT_"), "SDL_PEN_INPUT_",
     "What a pen is doing, in its events.", {}),
    ("PenAxis", "i32", False, ("enum", "SDL_PenAxis"), "SDL_PEN_AXIS_",
     "What a pen measures.", {"skip": ["SDL_PEN_AXIS_COUNT"]}),
    ("PenDeviceType", "i32", False, ("enum", "SDL_PenDeviceType"), "SDL_PEN_DEVICE_TYPE_",
     "Whether a pen touches the display.", {}),
    ("TouchDeviceType", "i32", False, ("enum", "SDL_TouchDeviceType"), "SDL_TOUCH_DEVICE_",
     "What kind of surface fingers touch.", {}),
    ("FileDialogType", "i32", False, ("enum", "SDL_FileDialogType"), "SDL_FILEDIALOG_",
     "What a file dialog asks for.",
     {"rename": {"OPENFILE": "OPEN_FILE", "SAVEFILE": "SAVE_FILE", "OPENFOLDER": "OPEN_FOLDER"}}),
]


# The C enums SDL's functions take, which get a conversion from the binding's.
TO_C = {"SDL_GLAttr", "SDL_FlashOperation", "SDL_ProgressState", "SDL_Scancode",
        "SDL_GamepadButton", "SDL_GamepadAxis", "SDL_SensorType", "SDL_SystemCursor",
        "SDL_GamepadType", "SDL_AudioFormat", "SDL_JoystickType", "SDL_IOWhence", "SDL_Folder",
        "SDL_PixelFormat", "SDL_Colorspace", "SDL_ScaleMode", "SDL_FlipMode", "SDL_BlendOperation",
        "SDL_BlendFactor", "SDL_TextureAccess", "SDL_TextureAddressMode",
        "SDL_RendererLogicalPresentation", "SDL_FileDialogType"}


# The headers whose properties a program may name; those of what is not bound are left out.
PROP_HEADERS = ["SDL_init.h", "SDL_video.h", "SDL_iostream.h", "SDL_process.h", "SDL_joystick.h",
                "SDL_gamepad.h", "SDL_keyboard.h", "SDL_filesystem.h", "SDL_storage.h",
                "SDL_audio.h", "SDL_surface.h", "SDL_render.h", "SDL_hints.h"]


def names(inc, root):
    """Writes src/names.dz: SDL's hints and its properties that are not pointers."""
    out = ["// SDL's names for its hints (`set_hint`) and properties (`Properties`), as constants, so",
           "// that one misspelt does not compile. Written by `tools/gen_enums.py` from SDL 3.4's",
           "// headers; do not edit by hand.", ""]
    for h in PROP_HEADERS:
        t = open(os.path.join(inc, h), encoding="utf-8").read()
        for doc, name, value in re.findall(
                r'(?:/\*\*((?:(?!\*/).)*)\*/\s*)?#define (SDL_(?:HINT|PROP)_\w+)\s+"([^"]*)"', t, re.S):
            if name.endswith("_POINTER"):
                continue
            # `RendererOptions` and `TextureOptions`; some hold a driver's own handles.
            if h == "SDL_render.h" and "_CREATE_" in name:
                continue
            brief = " ".join(re.sub(r"^\s*\* ?", "", l) for l in doc.strip().splitlines())
            brief = re.sub(r"\s+", " ", brief.split("  ")[0]).strip()
            if name.startswith("SDL_PROP_"):
                brief = ""
            kind = "hint" if "HINT" in name else "property"
            out += textwrap.wrap(brief or f"SDL's {kind} `{name}`.", 92, initial_indent="/// ",
                                 subsequent_indent="/// ")
            out += [f'pub const {name[4:]}: &cstr = "{value}"', ""]
    open(os.path.join(root, "src", "names.dz"), "w").write("\n".join(out[:-1]) + "\n")


def members(text, where):
    kind, name = where
    if kind == "enum":
        # Comments may span lines and hold braces and words that look like members: drop
        # all but the `/**< … */` that documents the member before it. Then the braces of
        # this enum alone, whose body holds no brace of its own.
        plain = re.sub(r"/\*(?!\*<)(.|\n)*?\*/", "", text)
        m = re.search(r"typedef enum\s*\w*\s*\{([^{}]*)\}\s*" + re.escape(name) + r"\s*;", plain)
        if not m:
            sys.exit(f"no enum {name}")
        # A member's doc may go on over lines: one line of it.
        body = re.sub(r"/\*\*<(.*?)\*/", lambda d: "/**< " + " ".join(d.group(1).split()) + " */",
                      m.group(1), flags=re.S)
        out = []
        depth = 0
        for line in body.splitlines():
            # A line that starts inside a macro's brackets, `SDL_DEFINE_PIXELFORMAT(…`, goes on
            # with its arguments and names no member.
            inside = depth > 0
            code = re.sub(r"/\*.*?\*/|'.'", "", line)
            depth += code.count("(") - code.count(")")
            mm = re.match(r"\s*([A-Za-z_]\w*)\s*(=|,|$|/)", line)
            if not inside and mm and not line.strip().startswith(("/*", "*")) and "_" in mm.group(1):
                doc = re.search(r"/\*\*<\s*(.*?)\s*(\*/|$)", line)
                out.append((mm.group(1), doc.group(1) if doc else ""))
        return out
    out = []
    for line in text.splitlines():
        mm = re.match(r"#define\s+(" + re.escape(name) + r"\w*)\s+\S", line)
        if mm:
            doc = re.search(r"/\*\*<\s*(.*?)\s*(\*/|$)", line)
            out.append((mm.group(1), doc.group(1) if doc else ""))
    return out


def values(inc, names):
    src = '#define SDL_MAIN_HANDLED\n#include <SDL3/SDL.h>\n#include <stdio.h>\nint main(void){\n'
    for n in names:
        src += f'  printf("%lld\\n", (long long)({n}));\n'
    src += "  return 0;\n}\n"
    with tempfile.TemporaryDirectory() as d:
        c = os.path.join(d, "v.c")
        exe = os.path.join(d, "v")
        open(c, "w").write(src)
        subprocess.run(["cc", "-I", os.path.dirname(os.path.abspath(inc)), c, "-o", exe], check=True)
        out = subprocess.run([exe], check=True, capture_output=True, text=True).stdout
    return [int(x) for x in out.split()]


def variant(c_name, prefix, opts):
    v = c_name[len(prefix):] if c_name.startswith(prefix) else c_name
    if opts.get("strip_suffix") and v.endswith(opts["strip_suffix"]):
        v = v[: -len(opts["strip_suffix"])]
    v = opts.get("rename", {}).get(v, v)
    if opts.get("case") == "upper":
        v = v.upper()
    if v[0].isdigit():
        v = opts.get("digits", "_") + v
    return v


def main():
    inc = sys.argv[1]
    text = ""
    for f in sorted(os.listdir(inc)):
        # `SDL_oldnames.h` gives SDL 2's names, each to an error that says the new one.
        if f.endswith(".h") and f != "SDL_oldnames.h":
            text += open(os.path.join(inc, f), encoding="utf-8", errors="replace").read()
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    enums = ['// SDL\'s enums, as SDL 3.4\'s headers declare them, written from them by',
             '// `tools/gen_enums.py`: each is the binding\'s own, so it has `name`, `from_value`',
             '// and `variants`, and a parameter that takes one takes `.SPACE` (Dazzle\'s D-0175).',
             '// `enums_test.dz` holds every value to SDL\'s.', '']
    tests = ["// Every variant of `enums.dz` is the value SDL's header gives it.", ""]
    for name, backing, flags, where, prefix, doc, opts in ENUMS:
        ms = members(text, where)
        if "only" in opts:
            ms = [m for m in ms if m[0] in opts["only"]]
            ms.sort(key=lambda m: opts["only"].index(m[0]))
        ms = [m for m in ms if m[0].startswith(opts.get("starts", ""))]
        ms = [m for m in ms if m[0] not in opts.get("skip", [])]
        vals = values(inc, [m[0] for m in ms])
        if not flags:
            # A value two C names share is one variant, the first.
            seen = set()
            kept = []
            for (c, d), v in zip(ms, vals):
                if v not in seen:
                    seen.add(v)
                    kept.append(((c, d), v))
        else:
            kept = list(zip(ms, vals))
        for line in textwrap.wrap(doc, 92):
            enums.append(f"/// {line}")
        if flags:
            enums.append("#[flags]")
        enums.append(f"pub enum {name} : {backing} {{")
        tests.append("#[test]")
        snake = re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()
        tests.append(f"fn {snake}_is_sdl_s() {{")
        for (c, d), v in kept:
            if d:
                for line in textwrap.wrap(d.rstrip('.').strip(), 88):
                    enums.append(f"    /// {line}")
            lit = hex(v) if flags else str(v)
            enums.append(f"    {variant(c, prefix, opts)} = {lit}")
            # `dz` imports a macro of 2^31 or more as a negative number.
            sdl = f"native::{c} as u32 as i64" if 2**31 <= v < 2**32 else f"native::{c} as i64"
            tests.append(f"    assert({name}::{variant(c, prefix, opts)} as i64 == {sdl})")
        enums.append("}")
        enums.append("")
        # SDL's own enum, for a function that takes one: `as` makes no C enum from a number,
        # so each variant is matched to its C name.
        if where[0] == "enum" and where[1] in TO_C:
            enums.append(f"/// SDL's `{where[1]}` for a `{name}`.")
            sig = f"pub(module) fn {snake}_to_c(v: {name}) -> native::{where[1]} {{"
            # `dz fmt` breaks a longer one.
            enums += [sig] if len(sig) <= 100 else sig.replace("(v: ", "(\n    v: ").replace(
                ") ->", "\n) ->").split("\n")
            enums.append("    switch v {")
            for (c, d), _ in kept:
                # As `dz fmt` lays it out.
                enums.append(f"        case {variant(c, prefix, opts)} {{")
                enums.append(f"            return .{c}")
                enums.append("        }")
            enums.append("    }")
            enums.append("}")
            enums.append("")
        tests.append("}")
        tests.append("")
    # A key's code is any character a layout types, `é` too, not only those SDL names, so
    # it is a struct with SDL's names as its constants, not an enum, which could not hold
    # the rest.
    ms = [m for m in members(text, ("define", "SDLK_"))
          if m[0] not in ("SDLK_EXTENDED_MASK", "SDLK_SCANCODE_MASK")]
    vals = values(inc, [m[0] for m in ms])
    enums += [
        "/// What a key types in the user's layout: on a French keyboard the key `Scancode::Q` is",
        "/// `Keycode::A`. A letter or other character is its code point, lower case, so a code",
        "/// may be one SDL has no name for; `.ESCAPE` and the rest are SDL's names.",
        "pub struct Keycode {",
        "    pub value: u32",
        "",
    ]
    tests += ["#[test]", "fn keycode_is_sdl_s() {"]
    for (c, d), v in zip(ms, vals):
        name = variant(c, "SDLK_", {"case": "upper", "digits": "DIGIT_"})
        enums.append(f"    pub const {name}: Keycode = Keycode{{ value: {v} }}")
        tests.append(f"    assert(Keycode::{name}.value as i64 == native::{c} as i64)")
    enums += ["}", "",
              "impl Eq for Keycode {",
              "    fn eq(&self, rhs: &Keycode) -> bool {",
              "        return value == rhs.value",
              "    }",
              "}", "",
              "impl Hash for Keycode {",
              "    fn hash(&self) -> u64 {",
              "        return value.hash()",
              "    }",
              "}", ""]
    tests += ["}", ""]
    # `compose_custom_blend_mode` makes modes SDL has no name for.
    ms = members(text, ("define", "SDL_BLENDMODE_"))
    vals = values(inc, [m[0] for m in ms])
    enums += [
        "/// How what is drawn meets what is there: SDL's names, or a mode of",
        "/// `compose_custom_blend_mode`.",
        "pub struct BlendMode {",
        "    pub value: u32",
        "",
    ]
    tests += ["#[test]", "fn blend_mode_is_sdl_s() {"]
    for (c, d), v in zip(ms, vals):
        name = variant(c, "SDL_BLENDMODE_", {})
        for line in textwrap.wrap(d, 88):
            enums.append(f"    /// {line}")
        enums.append(f"    pub const {name}: BlendMode = BlendMode{{ value: {v} }}")
        tests.append(f"    assert(BlendMode::{name}.value as i64 == native::{c} as i64)")
    enums += ["}", "",
              "impl Eq for BlendMode {",
              "    fn eq(&self, rhs: &BlendMode) -> bool {",
              "        return value == rhs.value",
              "    }",
              "}", ""]
    tests += ["}", ""]
    names(inc, root)
    open(os.path.join(root, "src", "enums.dz"), "w").write("\n".join(enums))
    open(os.path.join(root, "src", "enums_test.dz"), "w").write("\n".join(tests))


main()
