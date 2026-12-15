# After TV for TouchDesigner

After TV's listening and editing modules, as bricks you can wire into a TouchDesigner network. Each brick does one thing TouchDesigner does not do natively. Wire it to native operators, to another brick, or to your own network.

The bricks call the project's own Python modules (`scripts/beatgrid`) unchanged. The same code runs the After TV web page, so a brick hears what the page hears.

## What TouchDesigner already does, and what the bricks add

TouchDesigner already handles these, so the bricks don't redo any of them:

| You need | Use the native tool |
|---|---|
| Sound in | Audio Device In CHOP, Audio File In CHOP |
| Spectrum, filters, levels | Audio Spectrum, Audio Filter, Analyze CHOPs; low/mid/high levels from the `audioAnalysis` palette component |
| A simple kick or snare pulse | `audioAnalysis` (Palette > Tools) |
| Tempo | Beat CHOP (timeline, tap tempo), Ableton Link CHOP, TDAbleton |
| Sending and receiving OSC | OSC In / OSC Out CHOP and DAT |
| Playing and mixing the loops | Movie File In TOP, Level TOP, Composite TOP |

No native operator does any of the following, so these are the bricks:

| Brick | What it adds | Built on |
|---|---|---|
| `aftertv_kick` | Kick (30 to 120 Hz), snare and hi-hat pulses, the bass level in dB, and the melody: a pulse for each note and its MIDI pitch (also sent over OSC and MIDI, see below). The kick is the detector the rest of the listening was tuned on. | `kick.py`, `kick_libre.py`, `motifs.py` |
| `aftertv_grid` | A beat grid locked to the kick. Tempo comes from your Beat CHOP, Ableton Link or taps; the brick snaps the phase to the music and re-locks when the grid drifts off-beat. | `clock.py` |
| `aftertv_sections` | **Break or drop**, beat by beat, and a prediction of when the section should change. It runs from the sound, or from channels you already have (for example the `audioAnalysis` kick and low level). | `sections.py` |
| `aftertv_ear` | The whole After TV ear: break and drop, the part of the track (intro, verse, build, chorus, break, outro), the position in the phrase, the drop countdown, a section coming back, and optionally fine listening (density, rhythm pattern, groove, texture, mix build-up, chorus). | `oreille_web.py`, `structure.py` |
| `aftertv_montage` | The After TV editor, applied to your loops: which loop goes on which of 3 layers, where to start it, opacity and additive blend, a pulse on every cut. It also decides the suspension, hyper and one-shot modes. | `pilote_web.py`, `regles_montage.json` |
| `aftertv_library` | Loops from the online After TV library, downloaded for the montage. | `aftertv_td/bibliotheque.py` |

Every brick has a **sound** input (input 1) and a **control** input (input 2). It reads control channels by name, so any operator can feed it: a Beat CHOP, another brick, a button, a Select CHOP that renames channels.

## The example project (plug and play)

1. Get the repository (clone or ZIP).
2. Open `touchdesigner/aftertv_example.toe` in TouchDesigner 2023.11290 or later.

It plays straight away. A track that ships with TouchDesigner goes through `aftertv_grid` → `aftertv_ear` → `aftertv_montage`, and the montage edits the repository's 8 example loops on 3 layers. `aftertv_kick` and `aftertv_sections` run beside them. The output is the Null TOP `image`; press F1 to open it in the perform window.

On `/project1`, the **After TV** page has two parameters:

- `Source`: `file` plays the Audio File In CHOP `sound_file` (put your own track there), `card` listens to the Audio Device In CHOP `sound_card` (a microphone or a loopback input).
- `Listen`: plays the sound through your speakers. Off by default.

### More loops: `aftertv_library`

`aftertv_library` fetches loops from the online After TV library (the same loops as [odcstudio.fr/after-tv/library.html](https://odcstudio.fr/after-tv/library.html), MP4 720p, with their tags and English names). On its **Library** page:

- `Count`: how many loops to take;
- `Mood`: `all`, `house` or `techno`;
- `Search`: words to look for in the name, theme and tags (for example `tunnel`, `drop`). A loop is kept when it has all the words;
- `Seed`: change it to draw other loops with the same settings;
- `Folder`: where the loops go (empty: `aftertv_loops/` next to the project);
- **Download**.

The download runs in the background, so TouchDesigner keeps playing. The `loops` table shows each loop's progress, and the `texts` table the overall status. When it is done, the brick writes a `manifest.json` in the folder and sets its `Manifest` parameter, and the montage switches to the new loops by itself. Loops already on disk are not downloaded again, and the catalog is kept in the folder, so the same settings work offline next time. Clear `Manifest` to go back to the example loops.

## Building the bricks yourself

1. Get the repository (clone or ZIP). The bricks read `touchdesigner/` and `scripts/` from it.
2. TouchDesigner 2023.11290 or later (Python 3.11 with numpy built in). Nothing else to install.
3. Open the Textport (Alt+T) and run this line, with your own path:

   ```
   p = r"C:\path\to\after-tv\touchdesigner\build.py"; exec(open(p, encoding="utf-8").read(), {"__file__": p})
   ```

   The script builds each brick in `/project1` and saves it as a `.tox` in `touchdesigner/tox/`. It also builds the demo chain, `aftertv_demo`, the same as the example project. Any step that fails is reported in the Textport, and the other steps still run.

A `.tox` saved this way holds no path from your computer. When it opens, it looks for `touchdesigner/` here, in order:

1. the component's `Tdfolder` parameter (Info page);
2. the `AFTERTV_TD` environment variable;
3. the project folder itself (the example `.toe` sits in `touchdesigner/`);
4. `<project folder>/touchdesigner`;
5. `<project folder>/after-tv/touchdesigner`.

To rebuild the example project from scratch, load `build.py` without running it, then call `example()`:

```
p = r"C:\path\to\after-tv\touchdesigner\build.py"; g = {"__file__": p, "NO_RUN": True}; exec(open(p, encoding="utf-8").read(), g); g["example"]()
```

## The bricks, input by input

Pulses are 1 for one frame. Values hold until they change. Text values that are not numbers go to the `texts` Table DAT inside the component, among them the part name, the rhythm pattern, the chord and the key. Every brick also has a **Reset** button.

### aftertv_kick

- **In:** sound, and on the control input the beats of a grid: the output of `aftertv_grid` (`beat`, `downbeat`, `ramp`, `bpm`) or a Beat CHOP (`pulse`, `bar`). A `break` channel at 1 (from `aftertv_sections` or `aftertv_ear`) stops the prediction.
- **Out:**
  - `kick`, `snare`, `hihat`, `note` (pulses; `note` fires once per melody note, when its pitch is sure; the OSC program sends the attack and the pitch separately, see the OSC section);
  - `kick_predicted`, `snare_predicted`, `hihat_predicted`, `note_predicted` (1 while that instrument's pulse is predicted, 0 while it is heard);
  - `note_pitch` (MIDI pitch of the melody note that sounds, 0 without one);
  - `bass_db` (bass level, dB);
  - `since_kick` (seconds since the last kick).
- **Text:** `source` (`predicted`, or `heard` when prediction is off).

**Predicted and heard hits.** A detector can only decide a hit once it has heard part of it: the kick pulse leaves about 70 ms after the kick's attack, the snare about 16 ms after, the hi-hat about 20 ms after. With a grid on the control input, the brick learns each instrument's pattern over the last bars (1, 2, 4 or 8 bars). After two repetitions the pattern is armed, and the pulse leaves at the time the hit is due, at most one frame (plus 3 ms) early. The melody works the same way, sixteenth by sixteenth, when it repeats a riff. A predicted hit that does not come disarms that instrument. So do a break, a fill at the end of a phrase, a grid that does not hold, or two bars without beats. Until it re-arms, the pulse goes back to the heard hit. Without a grid on the control input nothing is predicted, and the brick works as before. Two parameters: `Hits` (`predicted`, the default, or `heard` only) and `Advance` (ms), to fire predicted hits earlier for a light or a video with its own latency (the OSC program has `--advance-ms`). Built by `build.py`, the example project connects `aftertv_grid` to the kick's second input. The shipped `aftertv_example.toe` predates this: rebuild it with `example()` in the Textport, or connect the grid's output to the kick's second input by hand. Without a phrase length (the first minute of a track), the first beat of a break or of a new pattern can still get a predicted hit before the brick hears the change.

### aftertv_grid

- **In:**
  - sound;
  - control `bpm` (for example the `bpm` of a Beat CHOP or of Ableton Link);
  - `tap` (pulses, tap tempo);
  - `one` (pulse: this is beat one).
- **Parameters:** `Bpm` (starting tempo), `Phrase` (bars per phrase).
- **Out:**
  - `beat` (beat pulse);
  - `downbeat` (downbeat pulse);
  - `beat_in_bar` (1 to 4);
  - `bar` (bar count);
  - `phrase` (0 to 1 through the phrase);
  - `ramp` (0 to 1 through the beat);
  - `bpm`;
  - `confidence`;
  - `kick_locked` (pulse when a kick landed on the grid).

Without `one`, the grid starts on the first kick that is followed by another one or two beats later. With no kick at all (an intro, a break), it starts anyway after 4 seconds of sound, at the `Bpm` tempo, so the edit never freezes. It re-locks on the kick by itself when it falls off-beat.

### aftertv_sections

- **In:** a beat channel `beat` or `pulse` (from `aftertv_grid` or a Beat CHOP), `downbeat` or `bar` for the downbeat, and `force_drop` / `force_break` (pulses, for manual buttons).
- **Parameters:**
  - `Source`: `sound` measures the bass and the kick from the sound input. `channels` reads them from the control input: a `kick` pulse, plus `bass_db` in dB or `low` (linear) from `audioAnalysis` with `Linearbass` on.
- **Out:**
  - `drop`, `break`;
  - `section` (1 drop, 2 break);
  - `switch` (pulse on each switch);
  - `bars_in_section`;
  - `bars_to_next`, plus `next_drop` / `next_break`: what the prediction expects next, and in how many bars;
  - `level_db`, `reference_db`, `kick_beat`.

How it decides: each beat's bass level is compared with the median of the current section, and the kick confirms it. A clear step of 10 dB or more across two beats, with the kick agreeing, switches after two beats. A weaker step takes two bars. A build that never reaches the previous drop's level waits up to four bars. The prediction is only shown; it never triggers anything.

### aftertv_ear

- **In:** sound; a beat channel (`beat` / `pulse`), `downbeat` / `bar`, `bpm` (passed through for the montage), `force_drop` / `force_break`.
- **Parameters:**
  - `Fine`: fine listening. It costs most of the CPU; see Costs below.
  - `Kick`: `sound` uses the project's kick detector. `channel` reads a `kick` pulse from the control input instead.
- **Out:**
  - `drop`, `break`;
  - `part` (1 to 6: intro, verse, build, chorus, break, outro) and one channel per part (`part_intro`…);
  - `confidence`, `bar`, `rank`;
  - `phrase_bar` (bar within the 8-bar phrase);
  - `drop_in` (bars until the announced drop, -1 when no drop is announced);
  - `returns`, `returns_as`, `return_ends_in` (a section you already heard is back);
  - `build_sign`;
  - `low_db`, `mid_db`, `high_db`;
  - with `Fine`: the `fine_*` channels (`fine_full`, `fine_rising`, `fine_fill`, `fine_crash`, `fine_build`, `fine_chorus`…).

### aftertv_montage

- **In:** the output of `aftertv_ear` (or your own `beat`, `drop`, `break`, `part`, `kick_beat`, `bpm` channels).
- **Parameters:**
  - `Loops`: a `tags.json` written by the tagger (`scripts/aftertv/tagueur.py`), or a `manifest.json` written by `prepare.py` or by `aftertv_library`;
  - `Loopsfolder`: the folder of loops;
  - `Mood`;
  - `Ear`: the path of an `aftertv_ear` component. With it, the editor also reacts to fine listening, as the web page does.
- **Out:**
  - for each layer `cN` (N = 1 to 3): `cN_loop` (row in the loop list, -1 when there is none), `cN_start` (start point, 0 to 1 of the loop), `cN_opacity`, `cN_add` (additive blend), `cN_cut` (cut pulse);
  - `suspension`, `hyper`, `one_shot`, `screens`, `bpm`.

  The `layers` Table DAT gives the file of each layer: `op('aftertv_montage/layers')[1, 'file']` drives a Movie File In TOP.

## Mixing bricks and native operators

Two examples:

- **Break/drop from `audioAnalysis` alone.** Use Select CHOPs to rename its kick to `kick` and its low level to `low`, add a beat (`pulse` from a Beat CHOP), and merge them into the control input of `aftertv_sections`. Set `Source` to `channels` and turn `Linearbass` on.
- **Your own tempo source.** Feed an Ableton Link CHOP into the control input of `aftertv_grid`. Its `bpm` sets the tempo, and the brick locks the phase on the kick.

## Running the ear outside TouchDesigner (OSC)

`touchdesigner/osc/aftertv_osc.py` runs the chain grid → ear → montage in its own process and sends every channel over OSC, so the listening takes nothing from TouchDesigner's frame time.

```
pip install numpy python-osc sounddevice
python touchdesigner/osc/aftertv_osc.py --list
python touchdesigner/osc/aftertv_osc.py --input "Loopback" --bpm 126 --port 10000
python touchdesigner/osc/aftertv_osc.py --file track.wav --loops examples/tags.json --folder examples/loops
```

In TouchDesigner:

1. Add an OSC In CHOP on port 10000 for the numbers. It receives `/aftertv/grid/*`, `/aftertv/ear/*` and `/aftertv/montage/*`, and the hits. The channel names below are what the OSC In CHOP shows, the address without its leading slash (`aftertv/kick`) with the default settings; you can rename them with its Channel Name Parse option.
   - `/aftertv/kick`, `/aftertv/snare`, `/aftertv/hihat`, `/aftertv/note`: one pulse per hit (1, then 0 on the next block), even when several fall in the same block. Channels `aftertv/kick`, `aftertv/snare`, `aftertv/hihat`, `aftertv/note`.
   - Every heard hit, kick included, is dated at its attack (the OSC program takes the kick from the same detector the prediction learns from, not from `aftertv_kick`'s kick.py detector); the heard kick pulse leaves about 40 ms after the attack, the snare about 16 ms, the hi-hat about 20 ms.
   - One pulse per hit, never two. When an instrument is armed, the predicted pulse leaves first and the heard hit that matches it (attack within 100 ms of the instant the predicted hit is due, whatever `--advance-ms` is) is not sent again. A heard hit with no prediction within 100 ms is a hit of its own and is sent; a prediction that no heard hit confirms stays a lone predicted pulse.
   - `/aftertv/<instrument>/info` (`kick`, `snare`, `hihat`, `note`): `predicted, instant`, sent with each pulse. `predicted` is 1 for a predicted hit and 0 for a heard one; `instant` is the time of the hit in seconds since the start of the stream. Channels `aftertv/kick/info`, ... If a CHOP gives a message with several values suffixed names (`aftertv/kick/info0`, `aftertv/kick/info1`, or `.../info1`, `.../info2`), those suffixes are what to select: this has not been checked in TouchDesigner yet.
   - `/aftertv/note` leaves at the attack, before the pitch is known. `/aftertv/note/pitch` (MIDI pitch to 1/100 of a semitone, 0 when the note ends) is the confirmation, about 47 ms after the attack: an attack with no pitch within about 50 ms can be ignored (a drum hit, a note too short). `/aftertv/note/velocity` (1 to 127, from the note's level) goes with it, and `/aftertv/note/onset` is the time of the attack.
   - The predicted hits alone, as before: `/aftertv/kick/predicted`, `/aftertv/snare/predicted`, `/aftertv/hihat/predicted`, `/aftertv/note/predicted` (with `/aftertv/note/predicted/pitch`), and `/aftertv/<instrument>/armed`, 1 while the prediction holds (see `aftertv_kick` above). A predicted pulse leaves at the time the hit is due, at most one block (12 ms) plus a few milliseconds early; `--advance-ms 30` sends it 30 ms earlier still.
2. Add an OSC In DAT for the text, under `/aftertv/text/...`: the part, the rhythm pattern, and each layer's file.
3. To send your tempo, add an OSC Out CHOP to port 10001 carrying `bpm`. You can also send `tap`, `one`, `force_drop` and `force_break`.

### MIDI

```
pip install -r requirements-midi.txt   # mido and python-rtmidi, only for --midi
python touchdesigner/osc/aftertv_osc.py --input "Loopback" --bpm 126 --midi "After TV"
```

`--midi PORT` also plays the hits and the melody on a MIDI output, for Resolume, Ableton or a synth. Drums go on channel 10: kick 36, snare 38, hi-hat 42, each note-off 30 ms after its note-on. The melody goes on channel 1, the pitch rounded to a note, with its note-off when the note ends (a note is always released before the next one starts). `--midi-source` picks the hits that play: `auto` (default) the predicted ones while the pattern is armed and the heard ones otherwise, never both for the same hit; `heard`; `predicted`. On macOS and Linux the port is created if it does not exist. On Windows, create a virtual port with [loopMIDI](https://www.tobias-erichsen.de/software/loopmidi.html) first and pass its name.

To hear the computer's own sound, pick a loopback input: Stereo Mix, BlackHole or VB-Cable. `--no-fine` drops fine listening.

## Costs

Measured on a single core, for a 60 fps network:

| Brick | Core usage | Per frame |
|---|---|---|
| aftertv_kick (heard, or no grid connected) | 6 % | 1.1 ms |
| aftertv_kick (predicted, with a grid) | 13 % | 2.2 ms |
| aftertv_grid | 6 % | 1.1 ms |
| aftertv_sections (from sound) | 3 % | 0.6 ms |
| aftertv_ear without fine listening | 18 % | 3.0 ms |
| aftertv_ear with fine listening | 47 % | 7.8 ms |

TouchDesigner runs Python on its main thread. In a heavy network, keep `Fine` off, or run the ear in the OSC program. On a laptop in power-saving mode the bricks run two to four times slower. Plug it in and pick a high-performance power plan.

## Status

The bricks are tested frame by frame, the way TouchDesigner slices audio, on a synthetic track (`touchdesigner/tests`). The full ear is checked to return the same verdicts as the web page. The bridge to TouchDesigner (`build.py`, `aftertv_td/td.py`) is tested against a stand-in for the TouchDesigner API, and the example project was opened and run in TouchDesigner 2025.33230.

Tuned for kick-driven dance music (house, techno), like the rest of After TV.
