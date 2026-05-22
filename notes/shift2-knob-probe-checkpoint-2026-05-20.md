# Shifted Setting-2 Knob Probe Checkpoint - 2026-05-20

This is a standalone checkpoint for the OP-1 original #246 custom firmware
work. It captures where we are in the current process of trying to make
shifted setting-2 expose SCALE and TYPE controls, especially the recent probe
campaign around the knob/input path.

Use this file if the conversation context is compacted or lost. The short
version is: the scale audio engine works, the shifted `[2]` labels work, the
safe refresh hook is live, but we have not yet found a live route from knobs
3/4 to our hidden scale/type state.

## Current Pending Hardware Test

Current install candidate:

`firmware/op1_246_scale_shift2_refresh_event_value_mode15_poll_gbundle.op1`

Why it exists:

- The previous `0x018c1880` event-value poll was boot-safe but inert when gated
  on the generic shift-held byte `0xff9077f4`.
- The current candidate uses the same tail-return wrapper and watches the same
  word, but gates on current edit mode `15` at `0xff907d58`.
- Edit mode `15` is the stock shifted setting-2/playmode page context, and it
  may be a better gate than the generic shift byte.

Expected signal:

- Boot should be normal.
- Go to setting `[2]`.
- Hold shift.
- Turn knobs 1-4.
- If the watched word changes while edit mode `15` is active, the keyboard
  should stamp to D/minor and black keys should go silent.
- Visual values may still not update. This is a diagnostic audio/state stamp,
  not the final UI.

Current candidate verification:

- Archive size: `13055020` bytes.
- Archive SHA256:
  `9bc6909b319557a17b221e5b6d13f2fed8fa88e280aed4352ca0907524d66d6e`.
- Payload SHA256:
  `a576bc7b506091b823b54416bb465b72ebbc1086746abbdb61deca5231d4c9d8`.
- Packaged `OP1_vdk.ldr` SHA256:
  `6e2c0b7fccf48b62dc63cff22a6faddd1b57661c36e7c9530fa7609595a495f0`.
- Staged and repacked `te-boot.ldr` both match stock byte-for-byte.
- Stock `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`.

## What Is Already Working

The audio scale engine is online:

- We found a safe payload region in the LDR gap:
  `0x02025800..0x02040000`, currently using base `0x02030000`.
- The note mapper wrapper is installed at the three synth note paths:
  - `0x019ac542`
  - `0x019aca0a`
  - `0x019acdb2`
- The wrapper calls stock `shared::Keys::note_key_to_sound_note` at
  `0x019c3322` first.
- `scale_root == 0` means default/chromatic stock behavior.
- Non-default scale roots remap white physical keys through the scale table.
- Non-white/black physical keys are silent for note-on and still pass note-off
  for safety.
- D-major calibration was fixed with the G-up row adjustment. The user
  confirmed basic key changing works.

The shifted `[2]` label asset is working:

- `playmode-scale-type-gbundle.svg` is the current expected asset.
- It shows SCALE and TYPE.
- It preserves stock SVG structure closely enough for the OP-1 renderer.
- The stock `dt` hide call at `0x01a0d9a2` must remain stock. Hiding/unhiding
  nearby lower groups is delicate.

The firmware package pipeline is working:

- We can unpack and repack #246.
- The stock-order, stock-LZMA-property repacker works.
- Every candidate must verify staged and archived `te-boot.ldr` is stock.
- The user has confirmed stock `te-boot.ldr` recovery works by reinstalling
  vanilla #246 after bad builds.

## The Current Problem

We need to connect real knob motion on shifted `[2]` to hidden `scale_root` and
`scale_type`.

The hard part is not showing the words SCALE and TYPE. The hard part is finding
or creating the binding that says:

```text
physical encoder lane 3 -> scale_root
physical encoder lane 4 -> scale_type
```

The OP-1 stock shifted `[2]` page definitely has live controls for knob 1 and
knob 2: playmode and portamento. But stock #246 appears not to have live
controls behind rows 3 and 4 on that page. Many probes have reached display or
refresh code that runs while the screen is visible, but those have not proven
to be the real knob-turn dispatch path.

## Mental Model Of The Struggle

The firmware seems to layer the work roughly like this:

1. Physical encoders produce low-level events.
2. A global input/event layer classifies those events.
3. The active edit mode/page decides which control lane is active.
4. A value object or state word is changed.
5. Separate display/refresh code renders the visible values.

Most successful non-crashing probes so far have hit layer 5 or nearby state.
The fixed-stamp refresh probe proved that `0x01a0dafa` and `0x01a0db46` execute
while shifted `[2]` is open, but it did not prove that these sites see knob
deltas. They are a safe place to run code, not necessarily the point where the
encoder changes the value.

The decompilation/disassembly helps us see addresses, constants, table entries,
and call patterns. It does not give clean high-level names like
`onEncoderTurn(knobIndex, delta)`. Function boundaries are fuzzy, the firmware
is stripped, and much of the UI framework goes through vtables, tables, and
indirect calls.

## Critical Constants And Addresses

Scale state in payload:

- `scale_root`: `0x02030180`
- `scale_type`: `0x02030181`
- `default` root: `0`
- D diagnostic root: `3`
- minor diagnostic type: `1`

Current payload layout:

- Payload base: `0x02030000`
- Current candidate payload range:
  `0x02030000..0x02033018`
- Playmode refresh root probe: `0x02031e40`
- Playmode refresh type probe: `0x02031ec0`
- Refresh counter poll wrapper: `0x02032d80`
- Refresh loop-counter poll wrapper: `0x02032e80`
- Refresh event-value poll wrapper: `0x02032f80`

Known shifted `[2]` / mode-15 pieces:

- Current edit mode word: `0xff907d58`
- Shift-held byte: `0xff9077f4`
- Existing shifted tune/playmode page is edit mode `15`.
- Generic shift overlay is edit mode `9`.
- Mode-15 knob table:
  - `0x018de1e0`: stock playmode
  - `0x018de1e4`: stock portamento
  - `0x018de1e8`: patched to payload root branch
  - `0x018de1ec`: patched to payload type branch

Proven-live shifted `[2]` refresh instructions:

- `0x01a0dafa`: stock `R7.L = 0x2fac`, patched to call
  `0x02031e40`.
- `0x01a0db46`: stock `R1 = 0x80`, patched to call
  `0x02031ec0`.
- Fixed-stamping from these sites changed hidden scale/type to D/minor when
  shifted `[2]` was opened, proving this path executes.

Candidate input/state words recently tested:

- `0x018c188c` and `0x018c1890`: safe to read, inert.
- `0x018c187c` and `0x018c1884`: safe to read, inert.
- `0x018c1880` gated by shift byte: safe to read, inert.
- `0x018c1880` gated by edit mode `15`: current pending test.

## Probe Timeline Summary

This section summarizes the main probe families and what they taught us.

### Working Foundation

`op1_246_scale_audio_probe_d_major_g_up` lineage:

- Goal: prove note remapping works.
- Result: successful.
- User confirmed key changing works.
- Black keys are silent for non-default scales.
- This is the biggest project milestone so far.

### Shifted `[2]` Visual Asset Work

`playmode-scale-type-gbundle.svg`:

- Goal: make shifted `[2]` show SCALE and TYPE.
- Result: successful.
- Important lesson: edit the stock SVG shell surgically. Flattened or heavily
  rewritten SVGs can corrupt the screen or break the shifted overlay.

Bad/fragile SVG routes:

- `op1_246_scale_shift2_playmode_static_svg.op1` broke the normal `[2]`
  display and shift overlay.
- Some earlier edits showed only SCALE, then later both SCALE and TYPE after
  preserving stock structure more carefully.

### Direct Mode-15 Knob Table Patches

Mode-15 knob entries 2 and 3 were patched to payload handlers:

- `0x018de1e8 -> 0x02030c70`
- `0x018de1ec -> 0x02030cd0`

Result:

- Boot-safe.
- Not sufficient to make knobs 3/4 move hidden scale/type.
- Likely these entries are not reached by the visible shifted `[2]` overlay,
  or the lower lanes are not activated/bound.

### Playmode Control Vtable / Lower Slot Work

`0x019111f8 -> 0x02031300`:

- This lower-action vtable patch is boot-safe.
- It is currently kept in candidates.
- On its own it is inert for knobs 3/4.

Lower hide calls:

- Safe/current patch: no-op lower hide calls at
  `0x01a0d9ac`, `0x01a0d9b6`, and `0x01a0d9c0`.
- Keep `0x01a0d9a2` stock. Removing it broke the display route in earlier
  tests.

Lower dispatch table probes:

- Addresses:
  - `0x018f5918`
  - `0x018f591c`
  - `0x018f59b4`
  - `0x018f59b8`
- Result: boot-safe but inert.

### Handler Call / Constructor-Like Probes

Wrapping internal playmode handler calls froze on boot:

- `0x01a1b638`
- `0x01a1b64e`
- `0x01a1b73c`
- `0x01a1b752`

Status:

- No-touch for installable candidates.
- These probably run during setup/construction or use a delicate calling
  convention.

### Event Classifier Probes

`0x01a0d338`:

- Both the initial and safer classifier-wrapper builds froze on boot.
- Status: no-touch for now.

### Indirect Event-Loop Setup Probes

Sites:

- `0x01a0d42a`
- `0x01a0d44a`
- `0x01a0d4ce`
- `0x01a0d4ee`
- `0x01a0d67e`
- `0x01a0d69c`
- `0x01a0d74a`
- `0x01a0d76a`

Result:

- Boot-safe when patched with broad/unfiltered stamps.
- Inert for observed shifted `[2]` knob motion.

### Getter / Top Vtable / Generic Commit Probes

Routes tried:

- Playmode getter returns at `0x01a0d0c4` and `0x01a0d0f4`.
- Top action vtable slots around `0x01a08ffc`, `0x01a086ee`,
  `0x019886a8`, and `0x01987c9e`.
- Mode-15 generic commit calls at `0x019ada8a` and `0x019adafe`.
- Playmode vtable `+0x3c` at `0x01911208 -> 0x01a0ef9c`.

Result:

- Boot-safe but inert, or superseded by more focused refresh probes.

### Refresh Value Probes

Refresh-value probe:

- Hooked `0x01a0dafa` and `0x01a0db46`.
- Tried reading/decoding stock refresh values.
- Result: boot-safe but inert.

Fixed-stamp refresh probe:

- Same hook sites.
- Built with `REFRESH_FIXED_STAMP=1`.
- Result: booted and holding shift on `[2]` stamped hidden state to D/minor.
- This proved the refresh hook sites execute in the target context.

No-gate refresh value probe:

- Removed the shift gate from the value-decoding probe.
- Result: booted, but knobs still did not change visual/audio state.
- User also reproduced a mono/legato note-bookkeeping assertion:
  `..\src\main\ctls\global_controller.cpp:240 !s_note_ons_at(physical_key)`.
- Treat it as incomplete/crash-prone.

Refresh delta-proxy probe:

- Watched for changing refresh values and stepped scale/type on deltas.
- Result: boot-safe but inert; mono/legato path could still crash.

### Refresh Global / Counter Poll Probes

Broad global poll:

- Candidate:
  `firmware/op1_246_scale_shift2_refresh_global_poll_gbundle.op1`
- Watched ten words from `0x018c1870..0x018c1894`.
- Used a nested helper `CALL` from a frameless replacement probe.
- Result: booted, then crashed violently when shift was pressed on `[2]`
  with corrupted colors, high-pitched sound, and freeze.
- Lesson: do not make nested calls from this hook shape.

Tail-return counter poll:

- Candidate:
  `firmware/op1_246_scale_shift2_refresh_counter_poll_gbundle.op1`
- Watched `0x018c188c` and `0x018c1890`.
- Result: boot-safe but inert.

Tail-return loop-counter poll:

- Candidate:
  `firmware/op1_246_scale_shift2_refresh_loop_counter_poll_gbundle.op1`
- Watched `0x018c187c` and `0x018c1884`.
- Result: boot-safe but inert.

Tail-return event-value poll:

- Candidate:
  `firmware/op1_246_scale_shift2_refresh_event_value_poll_gbundle.op1`
- Watched `0x018c1880` behind the generic shift-held byte.
- Result: boot-safe but inert.

Tail-return event-value mode-15 poll:

- Candidate:
  `firmware/op1_246_scale_shift2_refresh_event_value_mode15_poll_gbundle.op1`
- Watches `0x018c1880` while edit mode `15` is active.
- Status: pending user hardware result at the time this checkpoint was created.

## Hard No-Touch Rules

Do not modify `te-boot.ldr`.

- This is our recovery line.
- Every package must prove staged and repacked `te-boot.ldr` match stock.

Do not place payload in zero-fill/BSS regions.

- The old BSS area around `0x01aa7078` must remain zero-filled.
- Payload belongs in the verified LDR gap at `0x02030000`.

Do not call custom payload code from helper bind routines.

- Stock mode-15/tune helper bind vtable:
  `0x019101f0 -> 0x019ade10`
- Stock mode-15/tune helper refresh vtable:
  `0x019101e8 -> 0x019add9c`
- Stock playmode helper refresh vtable:
  `0x019111b0 -> 0x01a0dad8`
- Keep these stock.

Do not patch or wrap these playmode handler-call sites in installable builds:

- `0x01a1b638`
- `0x01a1b64e`
- `0x01a1b73c`
- `0x01a1b752`

Do not hook the event classifier at `0x01a0d338` for now.

- Both wrapper attempts froze on boot.

Do not remove or no-op the `playmode.svg` `dt` hide call at `0x01a0d9a2`.

- Keeping it stock lets the current stock-shell SVG display work.
- No-oping it previously broke the normal `[2]`/shift overlay behavior.

Do not use nested `CALL`s from the tiny refresh instruction-replacement probe.

- Use tail-return leaf wrappers that save/restore clobbered registers, restore
  original `P0`, replay the replaced stock instruction, and return directly.

## Important Project Files

Patch assembly:

- `scratch/op1_scale_patch.S`

Patch scripts:

- `tools/patch_op1_scale_mode.py`
- `tools/verify_op1_scale_patch.py`
- `tools/repack_op1_preserve_stock.py`

Firmware source/stock:

- `firmware/op1_246/`
- `firmware/op1_246.op1`

Current display assets:

- `playmode-scale-type-gbundle.svg`
- `firmware/op1_246_scale_shift2_vtable_adjusted_probe_gbundle/content/display/scale.svg`

Living notes:

- `notes/recovery-and-scale-mode-plan.md`
- `notes/crash-and-no-touch-ledger.md`
- `notes/op-forums-custom-firmware-thread-findings.md`

Current checkpoint:

- `notes/shift2-knob-probe-checkpoint-2026-05-20.md`

## Current Candidate Build Shape

Current assembler flag:

```sh
-defsym SCALE_D_MAJOR_G_UP=1 -defsym REFRESH_EVENT_VALUE_MODE15_POLL=1
```

Current patcher flag:

```sh
--playmode-refresh-event-value-mode15-poll-probe
```

Current verifier flag:

```sh
--playmode-refresh-event-value-mode15-poll-probe --d-major-g-up
```

The mode-15 event-value poll uses the root refresh hook:

```text
0x01a0dafa -> CALL 0x02031e40
0x02031e40 -> tail jump 0x02032f80
0x02032f80 -> poll 0x018c1880 if [0xff907d58] == 15
```

The type refresh hook currently just replays stock:

```text
0x01a0db46 -> CALL 0x02031ec0
0x02031ec0 -> R1 = 0x80; RTS
```

The poll wrapper stamps:

```text
scale_root = 3   # D
scale_type = 1   # minor
```

It is intentionally diagnostic. It does not try to compute final scale/type
from knob position.

## How To Interpret The Next Hardware Result

If `refresh_event_value_mode15_poll_gbundle` boots and stamps D/minor:

- Good news: edit mode `15` was the right gate, and `0x018c1880` changes in the
  target context.
- Next step: decode how `0x018c1880` changes and whether it corresponds to
  knob 1, knob 2, or a shared transient.
- Then try stepping scale/type from deltas or mapping specific events to lanes.
- Still expect visual values to need separate work.

If it boots and remains inert:

- The `0x018c1880` word is probably not a useful live knob signal for shifted
  `[2]`, even with the better mode-15 gate.
- The specific words `0x018c187c`, `0x018c1880`, and `0x018c1884` have likely
  been ruled out for this probe method, but the broader `0x018c1870..0x018c1894`
  area is not fully exhausted because the broad scan crashed for calling-shape
  reasons, not necessarily because all reads were bad.
- Next polling build should keep the safe tail-return/mode-15-gated shape and
  advance to a deliberate new pair of watched words, not repeat the same
  `0x018c187c..0x018c1884` test.
- Concrete next build if this happens: make a mode-15-gated pair poll watching
  `0x018c1870` and `0x018c1874`, stamping two different diagnostic states so
  the user can tell which, if either, changed.

If it crashes:

- Mark the edit-mode gated `0x018c1880` tail-return wrapper as unsafe.
- Preserve the previous result that the shift-byte-gated version was boot-safe.
- Next polling build should not combine edit-mode gating with `0x018c1880`.
- If continuing in this area, fall back to the known-safe shift-byte-gated
  wrapper shape or build a tiny edit-mode-gate-only fixed stamp before polling
  additional RAM words.

## Proposed Next Direction: Runtime Visibility

Runtime visibility is now available. The confirmed method is documented in:

- `notes/op1-aif-console-logging.md`

The next shifted `[2]` probe direction is documented in:

- `notes/shift2-aif-logging-probe-plan.md`

Confirmed logging facts:

- The safe export hook is `0x0199d8b4 -> 0x019d16bc`.
- The safe wrapper uses `LINK`, calls the original target, returns via
  `[FP + 4]` / `UNLINK` / `JUMP (P0)`.
- The exported AIF keeps the high 16 bits of each stamped 32-bit source sample
  word.
- No new recording is required. Disk/filesync mode can stamp an existing
  exported AIF.
- The OP1LOG05 confirmation build wrote literal `OP1LOG05` into exactly one
  copied AIF at `ssnd_sample_delta=0x0`.

Current proposed candidate:

```text
firmware/op1_246_scale_shift2_aif_flight_recorder_gbundle.op1
```

Probe idea:

- Keep the working scale engine and shifted `[2]` SCALE/TYPE labels.
- Add a tiny RAM ring buffer in the payload gap.
- From the proven-live shifted `[2]` refresh hook at `0x01a0dafa`, gate on edit
  mode `15` and record old/new values for a small watched RAM window.
- Flush the collected entries into one exported AIF with marker `OP1KLG01` when
  disk mode exports samples.

This replaces the old one-word side-effect polling campaign with a structured
flight recorder.

## Resumption Checklist

When resuming from this checkpoint:

1. Ask for the hardware result of
   `firmware/op1_246_scale_shift2_refresh_event_value_mode15_poll_gbundle.op1`.
2. Update `notes/crash-and-no-touch-ledger.md`.
3. Update `notes/recovery-and-scale-mode-plan.md`.
4. If it stamped D/minor, build a mode-15-gated delta/root-step variant on
   `0x018c1880`: keep the same tail-return hook, record the baseline, and on
   each changed value increment `scale_root` through `C..B` with `scale_type`
   held at minor. Ask which physical knob caused the stamp/change.
5. If it booted but stayed inert, build the next safe pair-poll candidate:
   same tail-return hook, same edit-mode-15 gate, but watch `0x018c1870` and
   `0x018c1874`. Stamp distinguishable states for each word, such as D/minor
   for the first and G/mixolydian for the second.
6. If that pair is inert, continue with deliberate adjacent pair windows rather
   than repeating tested words. Suggested order: `0x018c1878`/`0x018c1888`,
   then `0x018c1890`/`0x018c1894` under the same mode-15-gated tail-return
   shape. Record each result before moving on.
7. If the current build crashes, mark the edit-mode-gated `0x018c1880` wrapper
   unsafe and back out to a previously boot-safe wrapper shape before polling
   more words.
8. Keep all installable candidates verifying stock `te-boot.ldr`.
9. Keep the working audio remap and `playmode-scale-type-gbundle.svg` asset
   intact while experimenting with visibility.

## Current State In One Sentence

We have successfully made the OP-1 run our scale-remapping code and display
SCALE/TYPE labels on shifted `[2]`, but we are still searching for the live
control-binding path that lets physical knob turns change the hidden scale/type
values; the next pending test checks whether the stock event-value word changes
under edit mode `15`, and if not, the polling-campaign resume path is to test
the next deliberate pair window under the same safe tail-return/mode-15-gated
shape.
