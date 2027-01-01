# SDL 3 for Dazzle

[SDL](https://www.libsdl.org) 3.4 for [Dazzle](https://github.com/dazzle-lang/Dazzle):
windows, a 2D renderer, pictures, OpenGL contexts, the keyboard, mouse, gamepads, touch and
pens, sound, cameras, files and other programs, spelt as Dazzle spells it.
`sdl::Window::create` calls the header's `SDL_CreateWindow`, and each function's doc comment
names the one it calls and its C declaration.

It is not the C functions under other names. A program that uses it writes no `unsafe`,
cannot use a handle that is gone or free one twice, and gets SDL's own message where SDL can
fail.

```toml
[dependencies]
sdl = { git = "https://github.com/dazzle-lang/sdl3", version = "0.3.0" }
std = { open = true }
```

It needs Dazzle 0.7, which until its release is a `dz` built from Dazzle's `master`. On
Dazzle 0.6, use `version = "0.2.0"`.

```dz
const SPEED: f32 = 4

struct Game {
    pub window: sdl::Window
    pub view:   sdl::Renderer
    pub at:     Vec2 = Vec2{ x: 300, y: 160 }
}

on sdl::app_init() !-> Game {
    sdl::init(.{ .VIDEO }) or return
    let window = sdl::Window::create("Dazzle + SDL 3", 640, 360, .{ .RESIZABLE }) or return
    let view = sdl::Renderer::create(&window) or return
    view.set_vsync(1) or return
    return Game{ window: window, view: view }
}

on sdl::app_event(game: &mut Game, ev: &sdl::Event) -> Flow {
    switch ev {
        case QuitEvent {
            return .Stop
        }
        case KeyboardEvent(k) {
            if k.down && k.key == sdl::Keycode::SPACE {
                game.at = Vec2{ x: 300, y: 160 }
            }
        }
        default {}
    }
    return .Continue
}

on sdl::app_iterate(game: &mut Game) -> Flow {
    if sdl::is_key_down(.LEFT) {
        game.at.x -= SPEED
    }
    if sdl::is_key_down(.RIGHT) {
        game.at.x += SPEED
    }
    let view = &game.view
    view.set_draw_color(sdl::Color{ r: 20, g: 20, b: 30, a: 255 })
    view.clear()
    view.set_draw_color(sdl::Color{ r: 240, g: 170, b: 60, a: 255 })
    view.fill_rect(sdl::FRect{ x: game.at.x, y: game.at.y, w: 40, h: 40 })
    view.present() or return .Stop
    return .Continue
}
```

SDL calls the three: `on sdl::app_init` is its `SDL_AppInit`, and makes what the program keeps;
`on sdl::app_event` its `SDL_AppEvent`; `on sdl::app_iterate` its `SDL_AppIterate`, once a frame. There is
no event for `SDL_AppQuit`: what the program keeps is dropped, and SDL quits. So a phone or a browser, which
will not wait for a program's loop, needs nothing else, and `dz dev` puts new code in between two frames.

A program that wants the loop has an `on start` and an `on tick` instead, where it calls `sdl::poll_event`
itself. It is one or the other, never both.

[`examples/events`](examples/events) is the program above,
[`examples/hello`](examples/hello) is a window drawn with SDL's renderer, gamepads and a tone
made as it is played, and
[`examples/opengl`](examples/opengl) a triangle in OpenGL 3.3, with glad.

`dz build` fetches this module and SDL itself, at the commits your project's `dazzle.lock`
pins, and builds SDL with its own CMake from the recipe in [`dazzle.toml`](dazzle.toml), as
a static library, for Windows, Linux and macOS. `SDL_MAIN_HANDLED` is defined: `main` is
Dazzle's, and it hands SDL the program's functions, by `SDL_EnterAppMainCallbacks`.

**On Linux** SDL builds the window drivers whose headers it finds, and will not be built with
none. X11's are in `libx11-dev`, `libxext-dev`, `libxrandr-dev`, `libxcursor-dev`, `libxi-dev`
and `libxfixes-dev`, and Wayland's in `pkg-config`, `libwayland-dev`, `libwayland-bin`,
`libxkbcommon-dev` and `libegl-dev`. Either is enough, and an error of the recipe's names what
is missing where neither is whole. For sound nothing needs installing: SDL's driver for ALSA
is compiled against alsa-lib's own headers, which the recipe fetches at a pinned commit where
the system has none ([`cmake/CMakeLists.txt`](cmake/CMakeLists.txt)), and the program loads
the system's `libasound.so.2` as its sound starts. On a desktop with PipeWire or PulseAudio,
ALSA's default device is theirs; a Linux with only one of those, and nothing that answers for
ALSA, needs its own headers there when SDL is built. A machine without the library, or an SDL
with no driver for a sound card, is an error from `sdl::init(.{ .AUDIO })` that says so, and
`sdl::get_audio_driver` lists what was built in.

**In a browser**, `dz run --target web examples/hello` draws, plays and reads the mouse as on
a desktop: Dazzle builds SDL and the program with Emscripten, whose `emcc` it needs on the
`PATH`. There are no threads there, so an `AudioSource`'s function runs on the main one, while
the program waits in `present` or `delay`; what takes long between them is heard as a gap. A
page may not make a sound before it is clicked or a key pressed. There are no file dialogs.

## Who keeps what alive

- **A handle is a type of this module, which frees it in `drop`**: `Window`, `GlContext`,
  `Cursor`, `Joystick`, `Gamepad`, `AudioDevice`, `AudioStream`, `AudioSource`, `IoStream`,
  `Storage`, `Process`, `Properties`, `Surface`, `Palette`, `Renderer`, `Texture`, `Camera`,
  `Sensor`, `FileDialog`. It moves and is not copied, so it is freed once and
  `dz check` refuses its use after.
- **What SDL destroys with something else keeps that open**: a `GlContext` keeps its window,
  and a popup or child window its parent, so they are dropped in any order.
  `window.share()` is another handle to the same window, open until both are gone. A window
  cannot be made its own parent's parent.
- **A `Texture` keeps its renderer and a `Renderer` its window**, for SDL destroys them
  together: dropped in any order, each goes when nothing needs it. A texture drawn by a
  renderer that did not make it stops the program.
- **`Renderer::software` takes the `Surface` it draws into**, and lends it back with
  `surface()` for as long as the renderer is.
- **Locked pixels are lent by the lock.** `texture.lock(rect)` returns a `TextureLock`, whose
  `pixels()` are of the lock and whose drop unlocks: `dz check` refuses the pixels after it, and
  a lock that outlives its texture. While it lives, `present`, `quit`, and a second lock,
  update or drawing of that texture stop the program, which no signature can refuse. A
  `CameraFrame` is lent by its `Camera`, and its picture by the frame, in the same way.
- **An audio device and its streams keep nothing of each other's.** SDL unbinds a stream as
  its device closes, and the stream still holds its samples. `AudioStream::open` makes a
  device for the one stream, and closes it with it.
- **After `quit`, SDL has destroyed its windows, contexts, renderers, textures, pads, devices
  and streams.** A
  handle that is left does nothing when it is dropped, and a call with it panics: "sdl: this
  window was destroyed when SDL was shut down". That holds after SDL is started again too: a
  handle knows which start it is of. It is checked as the program runs, at each call, for no
  signature can say what `quit` ends. A `Process`, an `IoStream`, a `Storage` and a stream made
  while sound was not started are the program's, and work on; a `Surface`'s pixels are still
  there to read, and nothing else of it.
- **What SDL lends is copied, or has the life of what lends it.** Text and lists in an event
  are copied as it is read, so an `Event` may be kept. What SDL returns in memory of its own
  is a `String` or a `List`, copied and freed; text SDL keeps for the program's life is a
  `const &str`. `window.native()`, `context.native()` and `raw_event.native()`, for a library
  over SDL's own C such as Dear ImGui's SDL 3 backend, are pointers tied to what they are of.
- **An object is never lent under another's name.** An event has a `window_id`, and
  `sdl::keyboard_focus()` is a window's number to compare with `window.id()`: SDL's functions
  from a number to a window would give a second owner, and are not bound.

## What is reviewed

`dz bind` wrote the first draft from `SDL.h` (Dazzle's spec §15.2). Every function has been
reviewed since, against SDL 3.4.18's source, and is safe to call. Nothing is left under
`#[review]`, and `dz bind` run again over the binding adds nothing.

- **What can fail returns an error with SDL's message in it**:
  `sdl::Window::create(…) or return`, and `e.message` is `SDL_CreateWindow: …`.
- **Everything is the main thread's**, as SDL's headers say of most of it, and `dz check`
  refuses SDL called on another: all but the clock, `delay` and rectangles, and what an
  `AudioSource`'s function does. SDL lets some of the rest be called on any thread; here it
  cannot be, so a WAV is loaded on the main thread too.
- **Sound is pushed or pulled.** An `AudioStream` is given samples when `queued()` runs low.
  An `AudioSource` asks a function of the program's for them on SDL's audio thread: its state
  is moved in, must be `Send`, and is reached afterwards only through `with`, which holds the
  stream while it runs. So the two threads never have it at once, and the function cannot call
  SDL's windows.
- **A file dialog is asked, not waited for.** `show_open_file_dialog` returns a `FileDialog` at
  once. SDL answers later, on a thread of its own or on the main one, and its answer goes to a
  function of the binding's, which keeps it under a lock and puts a `FileDialogEvent` in the
  queue. The program reads it on the main thread with `answer()`: the files, an empty list if
  the user closed the dialog, or SDL's error. So nothing of the program's is called on SDL's
  thread or lent to it, and a `FileDialog` may be dropped, SDL quit or the program ended with
  the dialog still open.
- **SDL's other callbacks are not bound**: event filters and watches, timers, log functions,
  hint callbacks. SDL runs them on whatever thread it is on with a pointer it keeps.
- **SDL's drawing is held to numbers it can draw.** Its software renderer and its functions for
  surfaces turn a float or a sum into C's `int` without asking whether it fits, and read and
  write outside of their memory where it does not. So nothing is drawn that is a NaN or more
  than a million pixels away, sizes, scales and corners of that kind are errors, and rows, parts
  and pixels are measured before SDL sees them. A surface is never empty, and one of a
  palette's colours always has a palette.
- **Properties have types**: `set_number`, `get_string`, `type_of`. A pointer is neither given
  nor taken. A `Properties` the program made is freed with it. SDL's own, such as
  `window.properties()`, are written only under names that are not SDL's, since some are
  addresses it trusts.
- **Events are one union**, `sdl::Event`, of structs of this module, with times in
  nanoseconds and floats where SDL 3 has them. An event with no struct here is an
  `OtherEvent` with SDL's number for it.
- **SDL's enums are the binding's own**, written from the headers by
  [`tools/gen_enums.py`](tools/gen_enums.py) into [`src/enums.dz`](src/enums.dz) and held to
  SDL's values by `dz test`: `sdl::Scancode`, `sdl::GamepadButton`, with `name()`,
  `from_value` and `variants()`. Sets of bits are `#[flags]` enums, `.{ .VIDEO, .AUDIO }`.
  SDL's names for hints and properties are constants too, `sdl::HINT_VIDEO_DRIVER`.
- **A point is `std`'s vector**: `SDL_FPoint` is a `Vec2` and `SDL_Point` a `Vec2i`. A
  rectangle is the binding's own, `sdl::Rect` and `sdl::FRect`.
- **A pointer and a count are a slice**, measured before SDL sees it: a cursor's bits, a
  channel map, the samples of each channel, a texture's rows.
- **OpenGL's functions** come from a loader: `sdl::gl_load(gl::gladLoadGL)`. The binding vouches
  that SDL finds them, not for what is done with them: called through a C header such as
  glad's, they are pointers the driver gave, and each call is `unsafe`.

**What is not bound** says so beside what is, in a `// Not bound:` comment naming each C
function and why, and [`src/not_bound.dz`](src/not_bound.dz) lists the headers left out whole.
The GPU API is not bound yet. Cameras, sensors and pens are written from SDL's source, and tested
as far as a machine without one goes: no real one has been tried yet.

## What 0.3.0 changed

- **SDL's main callbacks are events**: `on sdl::app_init`, `on sdl::app_event` and `on
  sdl::app_iterate`, which SDL runs the program by.
- **A lock ends with its texture, and a camera's frame with its camera**: `dz check` refuses one
  used after another was written over what it was taken from, which it let through.
- **The examples start at an event**, as a program does in Dazzle 0.7, which has no `fn main`.

## Working on it

`dz test` runs the tests, which need no screen, sound card or pad: SDL's `dummy` drivers, its
virtual gamepad, its software renderer, a WAV in memory, a file dialog of the tests' own on
Linux, and every enum held to SDL's value. The one test of an
OpenGL context uses SDL's `offscreen` driver, and passes without testing where the machine
has no EGL.

[`misuse/`](misuse) holds what the binding is to stop: programs `dz check` must refuse, each
with the error it is refused with, and programs that must end with a panic that says why, or
end well.

```sh
python3 misuse/run.py path/to/dz
```

To look for a leak or a bad address, have the compiler watch for them:

```sh
DZ_CFLAGS="-fsanitize=address,undefined" DZ_LDFLAGS="-fsanitize=address,undefined" dz test .
```

To change the enums, edit `tools/gen_enums.py` and run it with SDL's headers, which
`dz build` fetches under `build/deps/`:

```sh
python3 tools/gen_enums.py build/deps/SDL-829a65d769d9/include/SDL3
```

To bring in a newer SDL 3, change `rev` in `dazzle.toml` and `SDL_REV` beside it, and run
`dz bind` from a project that depends on SDL's recipe, `--out` this repository: it keeps what
is written, adds what the header has that the binding does not, and marks for review each
function the header changed.

SDL is under the zlib licence; this binding is under the [MIT licence](LICENSE). alsa-lib is
under the LGPL 2.1: its source is fetched for the declarations in its headers, none of it is
compiled, copied here or linked, and a program finds the system's own library as it runs.
