# OP-1 Crash And No-Touch Ledger

This file is the running danger map for the OP-1 original #246 scale/type
firmware experiment. Keep it updated whenever hardware tests identify a crash,
freeze, corrupted screen, failed install, or boot-sensitive patch area.

Current install candidate:
`firmware/op1_246_scale_shift2_bulk_rebaseline_gbundle.op1`.

Verifier result: passed. Staged and repacked `te-boot.ldr` match stock
byte-for-byte with SHA256
`f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`.

Diagnostic intent: keep the known-good no-`default` C-major scale/type behavior
in synth mode, gate all scale/type behavior out of drum mode, and make
SCALE/TYPE truly global across instruments. The build uses the firmware's core
play-mode word at `0xff801038`: observed stock code asserts `1` as
`shared::PmDrum`, and the synth path checks as `0`. It also leaves the older
mode-15 knob-3/4 jump-table hooks and playmode control/event hooks stock, so the
post-refresh source-array relative driver is the only runtime writer to
`scale_root` / `scale_type`. It also tracks the current playmode refresh object,
source-array object, and slot-base pointer in payload RAM. When that context
changes, it clears the relative slot-6/7 baselines before processing the new
source-array values. As a second guard, if both slot6 and slot7 raw values
change in the same post-refresh pass after both baselines are already valid, it
treats that as a bulk per-instrument source-array reload: it stores the new raw
values as baselines and skips the scale/type step for that pass.

Expected hardware signal: in synth mode, shifted `[2]` should still show
SCALE/TYPE, knob 3/white should change root, knob 4/orange should change type,
SCALE should list `c, c#, d, ... b` with no `default`, and TYPE should still
list major/minor/mixolydian/etc. Changing scale/type on one synth should be
reflected when opening shifted `[2]` on another synth, rather than each synth
showing an unrelated per-instrument setting. In exactly `C major`, black keys
should behave normally. In `C minor`, `D major`, or any other adjusted scale,
black keys should be silent and the OP-1 white keys should use the
full-keyboard range-fit mapping. In drum mode, keys should play samples
normally, scale/type should not remap or mute any physical keys, and shifted
`[2]` should not expose the SCALE/TYPE lower rows. Future experiments should
continue from this rootlower-derived candidate and should not define
`SCALE_C_ANCHOR_DRIVER` unless deliberately revisiting the abandoned C-anchor
experiment.

Candidate archive details:

- `.op1` size: `13056391` bytes;
- archive SHA256:
  `4db905abbf22290bb3a242fdc0f7801626768d8a3760c833ea0a617e45e43b73`;
- payload SHA256:
  `77bc5fa7523242b4df05e7908aafeabf694ef4bbb10b6a64e43f35df5e3eacf7`;
- packaged `OP1_vdk.ldr` SHA256:
  `7ae12c246d8e56acb889980d9c0b99bc84b7e25dea03a60ead00c61ae0c7d1a0`.

Runtime logging note:
`firmware/op1_246_sample_raw_marker_probe.op1` should not be reinstalled unless
deliberately reproducing the failure. Its `0x01a34326` `SampleBuffer::save`
open-call hook did not produce a visible `OP1LOG01` marker and later sampler
interaction entered a frozen looped-sample playback state. Avoid mutating the
live `SampleBuffer` as a logging channel; prefer later filesync/export hooks.

Runtime logging note:
`firmware/op1_246_filesync_aif_marker_probe.op1` should not be reinstalled
unless deliberately reproducing the failure. Recording/playback seemed okay,
but entering disk mode froze the OP-1. After reinstalling stock #246, the
sample appeared/saved properly and no `OP1LOG02` / `L1PO20GO` marker was
observed, so the recording/save path itself is healthy and the failure belongs
to the filesync/export hook. The `0x0199d8b4` filesync `AIFF_WriteSamples` hook
is confirmed to be in the disk/export path, but the unguarded repeated marker
write is unsafe. Use the guarded one-shot candidate instead if continuing this
branch.

Runtime logging note:
`firmware/op1_246_filesync_aif_marker_once_guarded_probe.op1` should not be
reinstalled unless deliberately reproducing the failure. It still crashed when
trying to mount as a disk, so even a validity-checked one-shot buffer mutation
at `0x0199d8b4` is unsafe. The next diagnostic is the no-write passthrough
wrapper `firmware/op1_246_filesync_aif_passthrough_probe.op1`, which should be
used only to determine whether the call-site wrapper itself is safe.

Runtime logging note:
`firmware/op1_246_filesync_aif_passthrough_probe.op1` should not be reinstalled
unless deliberately reproducing the failure. It froze when starting disk mode.
Important nuance: this build used a leaf wrapper ending `CALL (P0); RTS`, which
likely loses the caller return address when the nested call overwrites the
return register. Treat that wrapper shape as unsafe for call-site hooks. The
next diagnostic is `firmware/op1_246_filesync_aif_passthrough_link_probe.op1`,
which uses `LINK`, calls the original target, then returns via `[FP + 4]` /
`UNLINK` / `JUMP (P0)`.

Runtime logging note:
`firmware/op1_246_filesync_aif_passthrough_link_probe.op1` mounted cleanly.
This confirms that `0x0199d8b4` can be hooked safely when the wrapper preserves
the return frame. Treat the old leaf-wrapper shape `CALL (P0); RTS` as unsafe
for nested call-site hooks.

Runtime logging note:
`firmware/op1_246_filesync_aif_marker_once_guarded_link_probe.op1` booted and
mounted cleanly. It did write an observable marker into exported AIF sample
data: `_logs/20110913_0734.aif` contains bytes
`31 4c 30 34 00 a0 00 00` at file offset `0x1ee`, the first byte of `SSND`
sample data. That AIF was already present on the OP-1 rather than newly
recorded, which confirms this hook is in the USB/export conversion path. The
full literal `OP1LOG04` did not appear because this AIF path converts internal
32-bit sample words to 16-bit little-endian `sowt` samples and preserves only
each source word's high 16 bits. Keep this hook shape; encode future log bytes
into high 16-bit halves rather than moving to a lower write helper unless a new
reason appears.

Runtime logging confirmation candidate:
`firmware/op1_246_filesync_aif_highhalf_confirm_probe.op1` uses the same safe
`0x0199d8b4` frame-preserving hook and one-shot validity checks, but stamps low
halves as `LO05LO05` and high halves as `OP1LOG05`. Expected result after
mounting disk mode and copying visible AIF/AIFC files: exactly one exported AIF
contains literal `OP1LOG05` at or near the first `SSND` sample byte. If it
contains `LO05LO05`, revise the halfword interpretation. Verified archive
member delta is still exactly `OP1_vdk.ldr`; staged and repacked `te-boot.ldr`
both match stock SHA256
`f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`.

Hardware result for that confirmation candidate: success. The OP-1 booted and
entered disk mode. Local inspection found exactly one marker among 5 copied AIF
files: `_logs/20110913_0734.aif` contains literal `OP1LOG05` at file offset
`0x1ee`, `ssnd_sample_delta=0x0`. `LO05LO05` was not present. This confirms the
high-half model and the one-shot export logging path.

Current runtime-visibility docs:

- `notes/op1-aif-console-logging.md`
- `notes/shift2-aif-logging-probe-plan.md`

Next intended knob-probe direction: build an AIF-backed shifted `[2]` flight
recorder. It should keep live hooks tiny, avoid nested calls from refresh
probes, log changed values from a small mode-15-gated RAM window into a payload
ring buffer, and flush that buffer through the confirmed AIF export hook. This
should replace one-word audio/visual side-effect polling.

Current install candidate:
`firmware/op1_246_scale_shift2_aif_flight_recorder_gbundle.op1`.
It is the first combined SCALE/TYPE UI plus AIF flight-recorder build. It keeps
initial `scale_root` at default/chromatic, includes the SCALE/TYPE
`playmode.svg`, logs up to 32 mode-15 RAM-window changes from the proven-live
refresh hook, and flushes marker `OP1KLG01` plus binary entries into one
exported AIF during disk mode. Verified staged and repacked `te-boot.ldr` match
stock SHA256
`f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`.

Hardware result: AIF export flushing worked, but no runtime entries were
recorded. `_logs/20110913_0734.aif` contained `OP1KLG01` at
`ssnd_sample_delta=0x0`, with decoded `count=0`, `overflow=0`, `active=0`.
Next build should log unconditional refresh-hook proof-of-life plus raw edit
mode/shift values before gating on mode 15.

Updated install candidate:
`firmware/op1_246_scale_shift2_aif_flight_recorder_proof_gbundle.op1`.
This keeps the same AIF flush and SCALE/TYPE packaging, but records a
proof-of-life entry before any mode-15 gate. Expected entries include
`index=0xfffffff0` for first refresh-hook execution and `index=0xfffffff1` for
raw edit-mode/shift context changes. Verified staged and repacked
`te-boot.ldr` match stock SHA256
`f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`.

Hardware result for proof logger: AIF export flushing worked and one proof
entry was recorded. `_logs/20110913_0734.aif` contained `OP1KLG01` with
`count=1`, `overflow=0`, `active=0`; the only entry was `index=0xfffffff0`
with edit mode `0` and shift byte `0`. This confirms the root refresh hook can
execute, but not during the shifted `[2]` interaction as currently logged. Next
diagnostic should separately instrument both refresh replacement sites
`0x01a0dafa` and `0x01a0db46`.

Updated install candidate:
`firmware/op1_246_scale_shift2_aif_dual_refresh_proof_gbundle.op1`.
This adds separate proof entries for both refresh replacement sites:
`0xfffffff0/0xfffffff1` for the root/playmode site and
`0xffffffe0/0xffffffe1` for the type/portamento site. Verified staged and
repacked `te-boot.ldr` match stock SHA256
`f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`.

Candidate archive details:

- `.op1` size: `13055578` bytes;
- archive SHA256:
  `18791c045491a56f08e810715d996bd100a614fced0237be3f759ce8d8fd555d`;
- payload SHA256:
  `efd48d94bf3ffb06cd3ac304cfbe3306b856a8efa0cdb8b6ffc7648ca3951ebd`;
- packaged `OP1_vdk.ldr` SHA256:
  `064c6328706e0e0bb8a272454cae42550ffd18dcb18f52a9b8aa40802d9af689`.

Hardware result:
`firmware/op1_246_scale_shift2_aif_dual_refresh_proof_gbundle.op1` froze when
holding shift and turning knob 2 / green. Do not install it again unless
deliberately reproducing the failure. The safe follow-up log from knobs 1, 3,
and 4 decoded as `OP1KLG01`, `count=2`, with root proof at edit `0`/shift `0`
and root context change from edit `0` to `0x0b` while shift still read `0`.
No type proof entries appeared in that safe log. Treat the type/portamento
refresh proof hook shape `0x01a0db46 -> 0x02033900` as unsafe around knob 2;
future AIF refresh probes should leave `0x01a0db46` stock unless there is a
new reason and a narrower wrapper.

Updated install candidate:
`firmware/op1_246_scale_shift2_aif_root_mode11_gbundle.op1`.
This root-only AIF recorder hooks `0x01a0dafa`, leaves
`0x01a0db46` stock, gates watched-word logging on edit context `0x0b`, and
keeps the proven filesync AIF export hook. Static verification passed,
including staged and repacked stock `te-boot.ldr` SHA256
`f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`.

Candidate archive details:

- `.op1` size: `13055581` bytes;
- archive SHA256:
  `57032c6c62796809ce999d6df4502cd348ab370000e929875c5971cf032eeded`;
- payload SHA256:
  `6d355df15fa43efdfca9960cc97127125785ba14c9bc3df42e8c92ace203acd3`;
- packaged `OP1_vdk.ldr` SHA256:
  `2cb7e3f8bb98a83c9bba0af257ff1bfd2b69976247bd64de08663eaf7be6f972`;
- packaged `playmode.svg` SHA256:
  `e4cf255e94a8e6f4fe34f9c8b32879aea18e40749c1ba234def34c19ef6378bd`.

Hardware result for root-only mode-`0x0b` recorder:
`firmware/op1_246_scale_shift2_aif_root_mode11_gbundle.op1` did not crash, but
it recorded only the initial root proof entry at edit `0`/shift `0`. No
context changes or watched-word entries appeared. While reviewing this result,
the AIF refresh loggers were found to restore `P0` without saving it first,
which unbalanced the caller stack. Treat the root-only build as superseded:
it avoided the green-knob freeze by leaving `0x01a0db46` stock, but its logger
frame was still not correct.

Updated install candidate:
`firmware/op1_246_scale_shift2_aif_dual_stackfix_mode11_gbundle.op1`.
This re-enables both refresh loggers after fixing the save/restore frame by
saving `P0` first. It keeps the edit-context `0x0b` watched-word gate and the
same AIF export channel. Static verification passed, including staged and
repacked stock `te-boot.ldr` SHA256
`f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`.

Candidate archive details:

- `.op1` size: `13055135` bytes;
- archive SHA256:
  `d97dd57d39a4f60b7a1dc8a84e16677e2c7e1be9031443418b4ea04145d9efe0`;
- payload SHA256:
  `86aafee8993af5db3a32a20977706f00cccc39960a3db970171fa316a912474a`;
- packaged `OP1_vdk.ldr` SHA256:
  `589a786f537841812e3dd95fae379bf82eb7db7be88c60d96d63d400ff83b5a1`;
- packaged `playmode.svg` SHA256:
  `e4cf255e94a8e6f4fe34f9c8b32879aea18e40749c1ba234def34c19ef6378bd`.

Hardware result for dual stackfix mode-`0x0b` recorder:
`firmware/op1_246_scale_shift2_aif_dual_stackfix_mode11_gbundle.op1` did not
crash, including when the green knob was turned. The exported AIF decoded as
`count=2`, `overflow=0`, `active=0`, with root and type proof entries both at
edit `0`/shift `0`. This confirms the fixed `P0` save/restore frame makes the
two refresh wrappers hardware-safe again. Treat the older dual-refresh proof
freeze as caused by the unbalanced wrapper, not by the mere presence of the
type/portamento hook.

Updated install candidate:
`firmware/op1_246_scale_shift2_aif_dual_inr0_mode11_gbundle.op1`.
This keeps the safe dual wrappers and adds incoming-`R0` change logging after
the proof/context gate: `0xffffffd0` for the root/playmode site and
`0xffffffd1` for the type/portamento site. Static verification passed,
including staged and repacked stock `te-boot.ldr` SHA256
`f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`.

Candidate archive details:

- `.op1` size: `13055267` bytes;
- archive SHA256:
  `e318e1593eacb5871c7579c87571d5b004935dec96637d2a03f3ee8acce6713a`;
- payload SHA256:
  `531a0557ea0494e271b66478f07370e204ed969275e2db5d005134248ebf9605`;
- packaged `OP1_vdk.ldr` SHA256:
  `b0ff13eeb8a147d0de6935aad5cf85c1518efe13819e75e6013b40cef955ea97`;
- packaged `playmode.svg` SHA256:
  `e4cf255e94a8e6f4fe34f9c8b32879aea18e40749c1ba234def34c19ef6378bd`.

Hardware result for incoming-`R0` mode-`0x0b` recorder:
`firmware/op1_246_scale_shift2_aif_dual_inr0_mode11_gbundle.op1` did not
crash and recorded a useful live value trace. Root/playmode incoming `R0`
changed through `0,1,2,3,2,1,0...`, and type/portamento incoming `R0` changed
through `2..9..1`. Treat the root refresh value as `[P5 + 0x1c]` and the type
refresh value as `[P5 + 0x20]`. This confirms knobs 1 and 2 have live values
in the refresh object.

Updated install candidate:
`firmware/op1_246_scale_shift2_aif_p5field_mode11_gbundle.op1`.
This scans neighboring fields in the same `P5` refresh object:
`[P5 + 0x1c]`, `+0x20`, `+0x24`, `+0x28`, `+0x2c`, and `+0x30`, logging
changes as `0xffffffc0..0xffffffc5`. Static verification passed, including
staged and repacked stock `te-boot.ldr` SHA256
`f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`.

Candidate archive details:

- `.op1` size: `13055208` bytes;
- archive SHA256:
  `75b2b9c595af6e11654b844bcbc974f321b78944fa7ac8b963e0dc1ed17b58b5`;
- payload SHA256:
  `f64beef59035b57eaa12a7e3490b48398df2432aa5eebdb796d079cd307039a3`;
- packaged `OP1_vdk.ldr` SHA256:
  `d711c5c0e9d96f2e419f49d307795bc32b5612a090f3832cf87380c9d7f9f3db`;
- packaged `playmode.svg` SHA256:
  `e4cf255e94a8e6f4fe34f9c8b32879aea18e40749c1ba234def34c19ef6378bd`.

Hardware result for shifted `[2]` P5 field-scan recorder:
`firmware/op1_246_scale_shift2_aif_p5field_mode11_gbundle.op1` did not crash
and produced a decisive AIF trace. The initial field values were
`[P5+0x1c]=0`, `[P5+0x20]=0`, `[P5+0x24]=0x20000000`, `[P5+0x28]=5`,
`[P5+0x2c]=0`, and `[P5+0x30]=0x00a3d700`. Only `[P5+0x1c]` and
`[P5+0x20]` changed during knob motion, matching playmode/knob 1 and
portamento/knob 2. Treat shifted `[2]` lower neighboring fields as boot-safe
to read but inert for knobs 3/4. Next direction is to log known-good unshifted
four-knob pages, starting with unshifted `[2]` ADSR and unshifted `[4]` LFO, to
learn the stock representation of lower knob lanes.

Previous hardware result:
`firmware/op1_246_scale_shift2_refresh_event_value_poll_gbundle.op1` booted
with no crashes, but turning knobs 1-4 produced no visible or audio change.
Treat `0x018c1880` as safe to read through the shift-byte-gated tail-return
refresh wrapper but inert for observable shifted `[2]` knob motion.

Previous hardware result:
`firmware/op1_246_scale_shift2_refresh_loop_counter_poll_gbundle.op1` booted
with no crashes, but turning knobs 1-4 produced no visible or audio change.
Treat `0x018c187c` and `0x018c1884` as safe to read through the tail-return
refresh wrapper but inert for observable shifted `[2]` knob motion.

Previous hardware result:
`firmware/op1_246_scale_shift2_refresh_counter_poll_gbundle.op1` booted,
holding shift on `[2]` did not crash, and turning knobs 1-4 produced no visible
or audio change. Treat `0x018c188c` and `0x018c1890` as safe to read through the
tail-return refresh wrapper but inert for observable shifted `[2]` knob motion.

Previous hardware result:
`firmware/op1_246_scale_shift2_refresh_global_poll_gbundle.op1` booted, but
pressing shift on `[2]` produced corrupted colors across the screen, a
high-pitched tone, and a freeze. Do not install it again. Most likely cause:
the tiny refresh probe made a nested `CALL` to a helper without a frame/return
preservation. The replacement counter-poll candidate uses a tail-return shape
and avoids the ten-word global read loop.

Previous hardware result:
`firmware/op1_246_scale_shift2_indirect_all_unfiltered_probe_gbundle.op1`
booted cleanly, but none of knobs 1-4 changed hidden scale audio state or
visible lower values. Treat all eight matching playmode event-loop indirect-call
setup sites as boot-safe but inert for observable shifted `[2]` knob turns.

Previous hardware result:
`firmware/op1_246_scale_shift2_indirect_unfiltered_probe_gbundle.op1` booted
cleanly and normal behavior stayed intact. No hidden D/minor stamp occurred,
and knobs 3/4 still produced no visual or audio change. Treat the six later
pre-offset event-loop sites as boot-safe but inert for the observable shifted
`[2]` knob-turn path, even without the active-object filter.

Earlier diagnostic intent: hook the same boot-safe shifted `[2]` event-loop pre-offset
sites as the old indirect-event probe, but remove the active-object filter. If
that path fires while shifted, hidden scale/type should stamp to D/minor and
black keys should go silent. It is still expected that knobs 1 and 2 perform
stock playmode/portamento behavior; knobs 3 and 4 may remain visually inert.

Previous hardware result: `firmware/op1_246_scale_shift2_vtable3c_probe_gbundle.op1`
booted cleanly, knobs 1 and 2 continued to perform stock playmode/portamento
behavior, and knobs 3 and 4 did nothing. Treat playmode control vtable slot
`+0x3c` (`0x01911208 -> 0x01a0ef9c`) as boot-safe but inert for shifted `[2]`
lower-knob activation.

## Hard No-Touch Rules

- Do not modify `te-boot.ldr`.
  - Recovery worked because stock `te-boot.ldr` stayed intact.
  - Every verifier run for an installable candidate must prove staged and
    repacked `te-boot.ldr` match stock byte-for-byte.

- Do not place payload in stock zero-fill or BSS regions.
  - Known-bad pattern: payload placement around `0x01aa7078`.
  - Symptom: early firmware installed fast and later crashed in stock app code.
  - Current rule: payload lives in the verified LDR gap
    `0x02025800..0x02040000`, currently based at `0x02030000`.

- Do not call custom payload code from stock helper bind routines.
  - Stock tune bind path: `0x019ade10`, with lower hide calls at
    `0x019ade72`, `0x019ade7e`, `0x019ade8a`, `0x019ade96`.
  - Stock playmode bind path: `0x01a0d968`, with lower hide calls at
    `0x01a0d9a2`, `0x01a0d9ac`, `0x01a0d9b6`, `0x01a0d9c0`.
  - Safe-ish patch shape so far: replace only `0x01a0d9ac`,
    `0x01a0d9b6`, and `0x01a0d9c0` with `NOP`s.
  - Keep `0x01a0d9a2` stock. Hardware testing showed the display route breaks
    when this `dt` hide call is also no-oped.
  - Unsafe patch shape: replacing those calls with calls into payload.

- Do not patch helper refresh vtables until we understand their boot timing.
  - Stock mode-15/tune helper refresh vtable word:
    `0x019101e8 -> 0x019add9c`.
  - Stock mode-15/tune helper bind vtable word:
    `0x019101f0 -> 0x019ade10`.
  - Stock playmode helper refresh vtable word:
    `0x019111b0 -> 0x01a0dad8`.
  - Keep these stock in installable candidates.

- Do not make nested `CALL`s from frameless instruction-replacement probes.
  - Hardware result: `op1_246_scale_shift2_refresh_global_poll_gbundle.op1`
    booted, then crashed with corrupted screen colors, a high-pitched tone, and
    a freeze as soon as shift was pressed on `[2]`.
  - Most likely cause: `0x01a0dafa` called the probe, the probe made another
    `CALL` to a helper without saving the original return state, and the final
    `RTS` returned through the wrong path.
  - Safer shape: tail-jump to a leaf wrapper that restores any clobbered
    registers and executes the stock replacement instruction before `RTS`.

- Do not run broad multi-word global polling from the shifted `[2]` refresh path
  until the tail-return shape is proven on hardware.
  - The unsafe build sampled ten words from `0x018c1870..0x018c1894`.
  - The first tail-return candidate reduced this to only `0x018c188c` and
    `0x018c1890`; it was boot-safe but inert.
  - The second tail-return candidate watched only `0x018c187c` and
    `0x018c1884`; it was also boot-safe but inert.
  - The current candidate watches only `0x018c1880`, the stock event-value
    word used repeatedly in the same loop, but gates on edit mode `15` instead
    of the generic shift-held byte.

- Do not restructure `content/display/playmode.svg`.
  - Safe asset-shape rule for the current label experiment: keep the stock
    Illustrator header/root attributes and the stock top-level group order.
    Only the contents of existing label groups `g` and `dt` may change.
  - Do not package flattened whole-file SVG exports, `width="100%"` roots,
    CSS `style=` drawing attributes, nested transform-only label art,
    `clipPath`, or Serif namespace output in an install candidate.
  - `playmode-scale-type-gbundle.svg` is the current expected display asset:
    it preserves the stock shell, places both SCALE and TYPE label paths under
    the already-visible `g` group, and leaves `dt` present but empty so
    `0x01a0d9a2` can remain stock.

- Do not reenter the global redraw/display traversal from inside helper bind.
  - The custom scale helper bind/refresh path crashed after calling text/update
    code during bind.
  - Treat bind-time text refresh as boot-sensitive unless proven otherwise.

- Do not wrap the stock playmode-control constructor/handler calls at:
  `0x01a1b638`, `0x01a1b64e`, `0x01a1b73c`, and `0x01a1b752`.
  - Hardware result: `op1_246_scale_shift2_playmode_call_probe_gbundle.op1`
    froze on boot with no error.
  - Keep these calls stock in installable candidates; they appear to run on a
    boot-sensitive construction/control setup path rather than a safe live knob
    path.

## Known Bad Builds

- `firmware/op1_246_scale_experimental-repacked.op1`
  - Symptom: froze at loading screen with `..\src\db2\Clips.cpp:95 !has_loaded`.
  - Lesson: first repack/payload approach was not install-safe.

- `firmware/op1_246_scale_gap_experimental.op1`
  - Symptom: `SEQSTAT 0x24 : RETX 0x1a3bac8`, `ADDR 0xC`.
  - Lesson: helper construction path dereferenced an invalid/null object.

- `firmware/op1_246_scale_ui_helper_fix.op1`
  - Symptom: crash in custom scale helper bind/refresh path.
  - Stack included payload return near `0x02030b82`.
  - Lesson: custom helper text refresh during bind is unsafe.

- `firmware/op1_246_scale_ui_refresh_fix.op1`
  - Symptom: superseded by later shifted-setting-2 route; do not use.
  - Lesson: separate custom mode/helper route stayed too fragile.

- `firmware/op1_246_scale_shift2_tune_ext.op1`
  - Symptom: loading screen hang with no error.
  - Cause suspected: patched stock tune helper bind/refresh vtable.
  - No-touch area: `0x019101e8`, `0x019101f0`.

- `firmware/op1_246_scale_shift2_visible.op1`
  - Symptom: boot freeze with no error.
  - Cause suspected: calling custom payload from stock tune bind path.
  - No-touch area: bind-time payload calls from `0x019ade10`.

- `firmware/op1_246_scale_shift2_playmode_static_svg.op1`
  - Symptom: booted, but normal setting-2 envelope page was visually broken;
    holding shift no longer showed playmode/portamento.
  - Cause suspected: restructuring `playmode.svg` broke renderer assumptions.
  - No-touch area: structural changes to stock `playmode.svg`.

- `firmware/op1_246_scale_shift2_playmode_bind_refresh.op1`
  - Symptom: boot freeze with no error.
  - Cause suspected: patched playmode helper refresh vtable
    `0x019111b0 -> 0x02031260`.
  - No-touch area: playmode refresh vtable hook.

- `firmware/op1_246_scale_shift2_playmode_bind_only.op1`
  - Symptom: boot freeze before error codes.
  - Cause suspected: single payload call from playmode bind hide slot
    `0x01a0d9ac`.
  - No-touch area: payload calls from stock playmode bind routine.

- `firmware/op1_246_scale_shift2_top_direct_custom_svg.op1`
  - Do not install. This was built with a direct custom `playmode.svg` export
    before the asset issue was caught.
  - Cause: the packaged SVG did not preserve the OP-1/Illustrator-style shell
    and included renderer-risky whole-file structure changes.
  - Superseded by `firmware/op1_246_scale_shift2_top_direct_fixed_svg.op1`,
    which uses `playmode-scale-type-fixed.svg`.

- `firmware/op1_246_scale_shift2_dispatch_probe.op1`
  - Symptom: booted to a corrupted normal `[2]` screen, and holding shift no
    longer showed the shifted playmode/portamento screen.
  - Cause suspected: the build crossed two risky boundaries at once: it no-oped
    playmode bind call `0x01a0d9a2` and patched playmode-control dispatch table
    entries `0x018f5910`, `0x018f5914`, `0x018f59ac`, and `0x018f59b0`.
  - No-touch rule for installable candidates: leave `0x01a0d9a2` stock and
    leave those dispatch table entries stock unless a future single-variable
    diagnostic proves one of them safe.

- `firmware/op1_246_scale_shift2_playmode_call_probe_gbundle.op1`
  - Symptom: froze on boot with no error.
  - Cause suspected: the wrapped calls at `0x01a1b638`, `0x01a1b64e`,
    `0x01a1b73c`, and `0x01a1b752` are on a constructor/control setup path
    that is not safe to interpose during boot.
  - No-touch rule for installable candidates: keep those four internal calls
    byte-for-byte stock.

- Do not hook the shifted playmode event classifier at `0x01a0d338` for now.
  - Hardware result: both event-classifier wrapper builds froze before reaching
    a usable boot.
  - The "safe" wrapper restored scratch state and `P0`, but still froze, so the
    issue is broader than the first wrapper's return-side convention.
  - Keep `0x01a0d338` stock until we have a less invasive trace strategy.

- `firmware/op1_246_scale_shift2_event_classifier_probe_gbundle.op1`
  - Symptom: froze on startup before issuing any error message.
  - Cause suspected: the wrapper around `0x01a0d338` did not preserve the stock
    classifier call's return-side convention. In particular, the stock direct
    call leaves `P0 = 0x01a0d33c`, while the first wrapper returned with `P0`
    pointing inside the payload.
  - No-touch rule: do not install this unpreserved-wrapper build again. If this
    hook is used, preserve/restore the stock-visible scratch state and restore
    `P0` to the original caller resume address before `RTS`.

- `firmware/op1_246_scale_shift2_event_classifier_safe_gbundle.op1`
  - Symptom: froze on boot with no error message.
  - Cause suspected: the shifted playmode event classifier call at
    `0x01a0d338` is too early, too timing-sensitive, or has a caller/callee
    convention we still have not fully reproduced.
  - No-touch rule: leave `0x01a0d338` byte-for-byte stock in the next
    installable candidates.

## Boot-Safe But Incomplete Builds

- `firmware/op1_246_scale_gap_no_boot_helper.op1`
  - Booted, but shifted setting-1 showed no visible page.
  - Lesson: avoiding helper construction prevents crashes but can leave no UI.

- `firmware/op1_246_scale_shift2_knob_only.op1`
  - Booted, shifted setting-2 still showed only playmode and portamento.
  - Lesson: mode-15 knob table patch alone is not enough for visible UI.

- `firmware/op1_246_scale_shift2_unhide_only.op1`
  - Booted, shifted setting-2 still showed only playmode and portamento.
  - Lesson: tune helper lower hide no-ops alone do not affect visible screen.

- `firmware/op1_246_scale_shift2_static_svg.op1`
  - Booted, shifted setting-2 still showed only playmode and portamento.
  - Lesson: visible shifted-setting-2 screen is `playmode.svg`, not `tune.svg`.

- `firmware/op1_246_scale_shift2_playmode_code_unhide.op1`
  - Booted and preserved normal setting-2 envelope behavior.
  - Shifted setting-2 showed playmode, portamento, stock `g-bend`, and one
    blank lower row, but lower values did not visibly change.
  - Lesson: no-oping playmode lower hide calls is boot-safe; binding/updating
    those rows still needs a safer non-bind hook.

- `firmware/op1_246_scale_shift2_no_helper_hooks.op1`
  - Booted and showed the same shifted setting-2 screen shape as
    `playmode_code_unhide`.
  - The lower rows remained visible but the latter knobs still did not modify
    their values.
  - Lesson: the boot-safe mode-15 knob table patch is not the live input route
    for the visible shifted setting-2 `playmode.svg` overlay.

- `firmware/op1_246_scale_shift2_control_vtable.op1`
  - Booted without crashing.
  - The latter shifted setting-2 knobs still produced no visible change and no
    note/scale change.
  - Lesson: patching the playmode control lower-action vtable entry at
    `0x019111f8` is boot-safe but not sufficient; either the visible lower
    controls are not routed through this method, or the stock event loop never
    activates those control objects.

- `firmware/op1_246_scale_shift2_event_commit.op1`
  - Booted without crashing, but behaved like the previous build: no visible
    screen change and no note/scale/audio change.
  - Approach tested: hooks event-loop commit paths after stock value-counter
    updates for the source-3/source-4 lanes:
    `0x01a0d544 -> 0x02031440`, `0x01a0d616 -> 0x020314c0`, and
    `0x01a0d6ee -> 0x02031540`.
  - Lesson: these hooks are boot-safe but inert for the shifted setting-2
    lower knobs. Do not keep pursuing them as the live lower-knob route unless
    a later trace proves a missing activation guard.

## Currently Allowed Patch Areas

- Note remap wrapper call sites:
  - `0x019ac542`
  - `0x019aca0a`
  - `0x019acdb2`
  - Current behavior: wrapper calls stock mapper first, then conditionally
    remaps white keys and skips black-key note-on for non-default scales.

- Payload block:
  - Base: `0x02030000`
  - Verified free LDR gap: `0x02025800..0x02040000`
  - Verifier must prove no overlap with stock load/fill blocks.

- Mode-15 knob table entries:
  - `0x018de1e8` can point to scale root branch.
  - `0x018de1ec` can point to scale type branch.
  - This has not caused a boot crash, but it may not be the visible playmode
    control path; hardware testing now confirms it is incomplete rather than
    solved for shifted setting-2.
  - Diagnostic-only top-proxy build:
    - `0x018de1e0` points to `0x02031600`, which tees the live playmode knob
      delta into scale root before jumping to stock `0x019ada82`.
    - `0x018de1e4` points to `0x02031620`, which tees the live portamento knob
      delta into scale type before jumping to stock `0x019adaf2`.
    - This is intended to prove or disprove the scale globals/note remapper
      using controls that are known live on hardware.

- Hide-call NOPs only:
  - Mode-15 lower hide calls: `0x019ade72`, `0x019ade7e`,
    `0x019ade8a`, `0x019ade96`.
  - Playmode lower hide calls currently allowed: `0x01a0d9ac`,
    `0x01a0d9b6`, `0x01a0d9c0`.
  - Playmode `dt` hide call `0x01a0d9a2` must remain stock.
  - Do not replace these with payload calls in installable builds.

- Playmode control lower-action vtable entry:
  - `0x019111f8` stock target `0x01a1b5ec` is a tiny no-op/`RTS`.
  - Current experimental candidate points it to payload `0x02031300`.
  - This is intentionally different from the unsafe helper bind/refresh hooks:
    it should run from the knob/control action path rather than during display
    bind or helper refresh.
  - Hardware testing says this patch is boot-safe but inert so far. Do not treat
    it as the live knob route unless later tracing proves a missing activation
    guard rather than a wrong method slot.

- Playmode event-loop commit hooks:
  - `0x01a0d544` replaces the source-3 stock counter commit with an event-time
    root update and jumps back to `0x01a0d488`.
  - `0x01a0d616` and `0x01a0d6ee` replace source-4 stock counter commits with
    event-time type updates and jump back to `0x01a0d62a`/`0x01a0d702`.
  - These hooks run after the boot-sensitive display setup phase and preserve
    the live loop registers before rejoining stock code.
  - Hardware testing says they are boot-safe but inert for this feature.

- Playmode active-lane selector diagnostic:
  - Former candidate:
    `firmware/op1_246_scale_shift2_activation_remap_gbundle.op1`.
  - Wraps direct calls to stock active-lane selector `0x01a0d050` at:
    `0x01a42b00`, `0x01a42cc2`, and `0x01a42dbe`.
  - Payload entry: `0x02032300`.
  - Diagnostic behavior: if edit mode `15` or shift-held state is active, a
    stock request for lane `0` is converted to lane `2`, and lane `1` is
    converted to lane `3`, before tail-jumping to stock `0x01a0d050`.
  - Purpose: test the hypothesis that the lower visible playmode controls are
    present but never become the active knob targets.
  - Hardware result: booted, but first two shifted `[2]` knobs continued to
    control stock playmode/portamento exactly as before. This means the three
    direct active-lane selector calls are not the live knob-turn route, or they
    only run during setup before the live controls are already selected.

- Mode-15 top-proxy diagnostic:
  - `firmware/op1_246_scale_shift2_top_proxy.op1` booted, but the user
    reported the same experience as the previous build: no screen change and
    no audio/note change.
  - Additional user observation: the first two shifted setting-2 knobs still
    modify stock playmode and portamento, so the proxy did not break stock
    behavior. The generic-value tee likely failed to update the scale bytes,
    or the note-remap hook is not live.
  - `0x018de1e0 -> 0x02031600` and `0x018de1e4 -> 0x02031620` should be
    treated as boot-safe but inert for the visible shifted setting-2 route.

- Audio-only D major probe:
  - `firmware/op1_246_scale_shift2_audio_probe_d_major.op1` initializes the
    hidden scale root byte to `3` (`D`) and type byte to `0` (`major`) at boot.
  - This is diagnostic-only and intentionally violates the final desired
    default of `scale = default`.
  - Hardware result: the note hook is live. Some keys changed and all black
    keys were silent.
  - Failure result: white key indices `3` and `10` were silent, and white key
    index `13` crashed with `src/shared/Array.h:43 i < thesize`.
  - Crash stack included `0x019ac2bc`, `0x019ac54c`, `0x019b6d3c`, and
    `0x019c2d42`.
  - Lesson: the old semitone-modulo white-key table was wrong for the OP-1's
    physical white-key layout, and top remaps can exceed the stock 24-note
    array bound.

- Audio-only D major safe-key probe:
  - `firmware/op1_246_scale_shift2_audio_probe_d_major_safe_keys.op1` keeps the
    same audio-only D major startup probe but changes the remapper to a
    24-entry stock-note-to-physical-white-degree table.
  - It maps stock notes `0,2,4,6,7,9,11,12,14,16,18,19,21,23` to white-key
    degrees `0..13`, so the user-reported silent white indices `3` and `10`
    are now treated as white degrees.
  - Non-white stock-note slots return the disabled sentinel for note-on.
  - Any remap result above stock note `23` falls back to the stock note instead
    of entering the stock note-on array out of bounds.
  - Hardware result: no crashes and all keys made sound, but white key `13`
    was the same note as white key `12`. User also observed the D-major mapping
    felt one key high: a C on the OP-1 matched a D on a normal keyboard using
    comparable white-key scale quantization.

- Audio-only D major range-fit probe:
  - `firmware/op1_246_scale_shift2_audio_probe_d_major_rangefit.op1` keeps the
    D-major startup probe but uses sorted scale pitch rows that fit inside the
    OP-1's stock `0..23` note range.
  - For D major, white keys map to:
    `C#, D, E, F#, G, A, B, C#, D, E, F#, G, A, B`.
  - This should remove the key-12/key-13 duplicate while also addressing the
    observed one-key-high feel.
  - Hardware result: boots and is close, but reported notes `4` and `11` do
    not match the reference keyboard.
  - Follow-up clarification: the user confirmed `0` is the leftmost key, and
    notes `4` and `11` are both slightly low.

- Audio-only D major G-up calibration probe:
  - `firmware/op1_246_scale_shift2_audio_probe_d_major_g_up.op1`.
  - It keeps the same boot-safe range-fit probe but raises only the G pitch
    slot in the D-major diagnostic row by one semitone.
  - For this diagnostic only, white keys map to:
    `C#, D, E, F#, G#, A, B, C#, D, E, F#, G#, A, B`.
  - Purpose: test whether the two low notes are a single pitch-class table
    calibration issue. If this fixes notes `4` and `11`, revisit the final
    scale-row representation before treating this as normal major behavior.
  - Hardware result: works. The OP-1 boots, basic key changing is online, the
    black keys stay silent in the non-default scale probe, and the previously
    low white-key indices `4` and `11` now match the user's reference.
  - Lesson: the note hook/remap path is viable on hardware. Next work should
    preserve this boot-safe audio path while replacing the hard-coded D-major
    probe with real scale/type state and revisiting the final scale-row pitch
    representation.

- Shifted setting-2 lower direct knob probe:
  - `firmware/op1_246_scale_shift2_lower_direct_default.op1`.
  - Initial `scale_root` is back to `default`, so the OP-1 should boot with
    normal piano key behavior.
  - Mode-15 lower knob-table entries `2` and `3` still point to payload
    branches, but those branches now bypass the generic value object/commit
    helper and write `scale_root` / `scale_type` directly from the signed
    encoder delta.
  - The D-major G-up diagnostic row is retained as a calibration row, but it no
    longer forces D major at boot.
  - Purpose: determine whether the lower shifted-setting-2 knob route was live
    but blocked by the generic value helper. Expected hardware result if live:
    turning knob 3 while holding shift on `[2]` takes scale out of `default`
    and changes the keyboard mapping; turning knob 4 changes the type byte once
    scale is non-default.
  - Hardware result: booted, but knobs 3/4 still produced no visible value
    change and no audio/key remap change. This confirms lower mode-15 entries
    `0x018de1e8`/`0x018de1ec` are not the live input route for the visible
    shifted setting-2 page.

- Shifted setting-2 top-direct fixed-SVG probe:
  - `firmware/op1_246_scale_shift2_top_direct_fixed_svg.op1`.
  - It keeps `scale_root = default` at boot and retains the D-major G-up
    calibration row.
  - It uses the known-live shifted setting-2 knobs 1/2 as a diagnostic proxy:
    knob 1 writes `scale_root` before continuing to stock playmode, and knob 2
    writes `scale_type` before continuing to stock portamento.
  - It packages `playmode-scale-type-fixed.svg`, which keeps the original
    OP-1/Illustrator shell and swaps only the lower labels to SCALE and TYPE.
  - Expected result: while holding shift on `[2]`, labels should show SCALE and
    TYPE in the lower rows. Turning knob 1 should move scale out of `default`
    and enable the white-key scale remap/black-key silence; turning knob 2
    should change the type byte.
  - Hardware result: booted and showed `scale`, confirming the fixed SVG shell
    is usable. `type` did not show because stock also hides the `dt` label at
    `0x01a0d9a2`; the previous no-op set started at `dtval`. Knobs still did
    not modify scale/type, so the mode-15 top-proxy table route is inert too.

- Shifted setting-2 playmode dispatch probe:
  - `firmware/op1_246_scale_shift2_dispatch_probe.op1` is bad; do not install.
  - It adds the missing NOP for the playmode `dt` hide call at `0x01a0d9a2`,
    so both SCALE and TYPE labels should be visible.
  - It leaves the old mode-15 top playmode/portamento table entries stock
    again and instead probes playmode-control dispatch tables:
    `0x018f5910`, `0x018f5914`, `0x018f59ac`, and `0x018f59b0`.
  - The probe is shift-gated. If this is the live shifted knob route, turning
    the first probed control while holding shift on `[2]` should stamp
    `scale_root = D`; turning the second should stamp `scale_type = minor`.
    The stamp still returns to the original stock handler afterward.
  - Hardware result: normal `[2]` display was corrupted and holding shift no
    longer brought up the shifted screen. Treat both `0x01a0d9a2` and the
    dispatch-table entries as no-touch in installable candidates.

- Shifted setting-2 handler-probe g-bundle candidate:
  - `firmware/op1_246_scale_shift2_handler_probe_gbundle.op1` is superseded by
    `firmware/op1_246_scale_shift2_indirect_event_probe_gbundle.op1`.
  - It keeps `0x01a0d9a2` stock and moves both SCALE and TYPE label paths into
    the visible `g` SVG group, leaving the `dt` group present but empty.
  - It leaves playmode-control dispatch table entries stock and instead hooks
    the first instructions of the stock mode-15 playmode/portamento handlers:
    `0x019ada82 -> 0x02031c00` and `0x019adaf2 -> 0x02031c30`.
  - Expected diagnostic behavior: holding shift on `[2]` should still show the
    shifted screen. Turning the first two shifted knobs should stamp
    `scale_root = D` and `scale_type = minor` before stock playmode/portamento
    behavior resumes.
  - Hardware result: booted and showed both `scale` and `type`, but the knobs
    still did not change visible values or the audio mapping. This confirms the
    g-bundle SVG asset is good and the mode-15 handler entry probe is not the
    live shifted-setting-2 knob route.
  - Verification proves staged and archived `te-boot.ldr` match stock exactly,
    `0x01a0d9a2` remains stock, and all four dispatch-table entries remain
    stock.

- Shifted setting-2 playmode handler-call probe candidate:
  - `firmware/op1_246_scale_shift2_playmode_call_probe_gbundle.op1` is bad; do
    not install.
  - It keeps the proven `playmode-scale-type-gbundle.svg` asset.
  - It leaves `0x01a0d9a2`, mode-15 playmode/portamento handler entries, and
    all four playmode-control dispatch-table entries stock.
  - Instead of changing dispatch table data, it wraps the stock calls inside
    the dispatch handlers:
    `0x01a1b638 -> 0x02031c80`, `0x01a1b64e -> 0x02031cb0`,
    `0x01a1b73c -> 0x02031ce0`, and `0x01a1b752 -> 0x02031d10`.
  - Expected diagnostic behavior: holding shift on `[2]` still shows SCALE and
    TYPE. If these calls are on the live shifted input route, turning the
    corresponding shifted controls stamps `scale_root = D` and
    `scale_type = minor`, then returns to the stock handler.
  - Verification proves staged and archived `te-boot.ldr` match stock exactly:
    SHA256 `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`.
  - Hardware result: froze on boot with no error. Treat the four wrapped
    internal calls as no-touch in installable candidates.

- Shifted setting-2 indirect event probe candidate:
  - `firmware/op1_246_scale_shift2_indirect_event_probe_gbundle.op1` is
    superseded by
    `firmware/op1_246_scale_shift2_refresh_value_probe_gbundle.op1`.
  - It keeps the proven `playmode-scale-type-gbundle.svg` asset and leaves the
    failed handler-call probe sites stock.
  - It probes six repeated playmode event-loop indirect-call setup sites:
    `0x01a0d4ce`, `0x01a0d4ee`, `0x01a0d67e`, `0x01a0d69c`,
    `0x01a0d74a`, and `0x01a0d76a`.
  - The probe is shift-gated, compares the pre-offset object pointer against
    the six known playmode control object slots, writes the hidden
    `scale_root`/`scale_type` bytes from the event value modulo `13`/`8`, then
    executes the original `R2 = W[P1 + 0x28] (X)` instruction and returns.
  - It does not refresh visible value text; first hardware test should focus on
    whether turning shifted setting-2 knobs changes the audio scale state.
  - Hardware result: booted, but the knobs did not change visible values or the
    audio mapping. Treat this route as boot-safe but inert.
  - Verification proves staged and archived `te-boot.ldr` match stock exactly:
    SHA256 `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`.

- Shifted setting-2 refresh-value probe candidate:
  - `firmware/op1_246_scale_shift2_refresh_value_probe_gbundle.op1` is
    superseded by
    `firmware/op1_246_scale_shift2_refresh_fixed_probe_gbundle.op1`.
  - It keeps the proven `playmode-scale-type-gbundle.svg` asset.
  - It leaves `0x01a0d9a2`, mode-15 playmode/portamento handler entries, all
    four playmode-control dispatch-table entries, the six indirect event-loop
    setup sites, and the known-bad internal handler calls stock.
  - It probes two narrow instructions in the stock playmode refresh path:
    `0x01a0dafa -> 0x02031e40` and `0x01a0db46 -> 0x02031ec0`.
  - The probes are shift-gated, write only hidden `scale_root`/`scale_type`
    bytes from the stock refreshed playmode/portamento values modulo `13`/`8`,
    execute the replaced stock instruction, and return. They do not call
    display/text functions.
  - Expected diagnostic behavior: hold shift on `[2]` and turn the first two
    knobs. Visible values may remain stock, but the keyboard audio mapping
    should change if this refresh path sees the live shifted values.
  - Hardware result: booted, but no visuals and no audio changed. Treat this
    route as boot-safe but inert, or possibly gated/value-filtered before it
    can prove execution.
  - Verification proves staged and archived `te-boot.ldr` match stock exactly:
    SHA256 `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`.

- Shifted setting-2 refresh fixed-stamp probe candidate:
  - `firmware/op1_246_scale_shift2_refresh_fixed_probe_gbundle.op1` is
    superseded by
    `firmware/op1_246_scale_shift2_refresh_nogate_value_probe_gbundle.op1`.
  - It keeps the proven `playmode-scale-type-gbundle.svg` asset.
  - It uses the same two playmode refresh hook sites as the refresh-value
    probe, `0x01a0dafa -> 0x02031e40` and `0x01a0db46 -> 0x02031ec0`, but the
    payload is built with `REFRESH_FIXED_STAMP=1`.
  - It does not read shift state and does not decode stock values. If either
    hook path runs, it directly stamps `scale_root = D` and
    `scale_type = minor`, then executes the replaced stock instruction and
    returns.
  - It does not call display/text functions and keeps the known-bad
    construction/dispatch/handler-call areas stock.
  - Expected diagnostic behavior: boot and test the keyboard before and after
    opening shifted `[2]`. If the refresh path is live at all, the audio should
    switch to the D/minor remap and black keys should go silent. Visual values
    still may not change.
  - Hardware result: booted. Holding shift on `[2]` stamped the hidden
    scale/type state to D/minor. This proves the playmode refresh hook sites
    execute on the shifted `[2]` page. The knobs still did not change values;
    note tuning issues are deferred.
  - Verification proves staged and archived `te-boot.ldr` match stock exactly:
    SHA256 `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`.

- Shifted setting-2 refresh no-gate value probe candidate:
  - `firmware/op1_246_scale_shift2_refresh_nogate_value_probe_gbundle.op1` is
    incomplete and should not be treated as the current install candidate.
  - It keeps the proven `playmode-scale-type-gbundle.svg` asset.
  - It uses the same live refresh hook sites as the fixed-stamp probe:
    `0x01a0dafa -> 0x02031e40` and `0x01a0db46 -> 0x02031ec0`.
  - It removes only the refresh-time shift-state gate from the earlier value
    probe. It decodes the stock playmode value into hidden `scale_root` modulo
    `13` and the stock portamento value into hidden `scale_type` modulo `8`,
    then executes the replaced stock instruction and returns.
  - This is still diagnostic and likely uses the top playmode/portamento knobs,
    not the final lower SCALE/TYPE knobs. It tests whether the live refresh
    values can bridge knob motion into audio state now that the gate is known
    to be wrong in this context.
  - Hardware result: booted, but the knobs did not change visible values or
    audio scale/type state. While changing stock playmode from mono to legato
    and back to mono, the OP-1 asserted at
    `..\src\main\ctls\global_controller.cpp:240 !s_note_ons_at(physical_key)`.
    Stack included `0x019ac2b4`, `0x019aca14`, `0x019b6d1e`, and
    `0x019c2d42`.
  - Lesson: the no-gate refresh value bridge is not a useful knob path, and
    stock mono/legato playmode transitions can expose note-on bookkeeping
    inconsistencies while the remapper/black-key mute is active. Do not use
    playmode/portamento value decoding as the next main route; inspect how the
    stock playmode page constructs/activates value controls instead.
  - Verification proves staged and archived `te-boot.ldr` match stock exactly:
    SHA256 `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`.

- Shifted setting-2 lower dispatch probe candidate:
  - `firmware/op1_246_scale_shift2_lower_dispatch_probe_gbundle.op1` is
    superseded by
    `firmware/op1_246_scale_shift2_event_classifier_probe_gbundle.op1`.
  - It keeps the proven `playmode-scale-type-gbundle.svg` asset, leaves
    `0x01a0d9a2` stock, and leaves the known-bad top dispatch entries stock:
    `0x018f5910`, `0x018f5914`, `0x018f59ac`, and `0x018f59b0`.
  - It probes only the lower playmode-control dispatch entries:
    `0x018f5918 -> 0x02031f20`, `0x018f591c -> 0x02031f40`,
    `0x018f59b4 -> 0x02031f60`, and `0x018f59b8 -> 0x02031f80`.
  - Each probe fixed-stamps hidden scale state, then jumps to the original
    stock lower handler: root probes write `scale_root = D`; type probes write
    `scale_type = minor`.
  - Expected diagnostic behavior: boot with default piano behavior. Hold shift
    on `[2]`, then turn the lower SCALE/TYPE knobs. If these lower dispatch
    entries are live, the audio should switch into the scale remap and black
    keys should go silent. Visible numeric values may still remain unchanged.
  - Hardware result: booted and fixed the previous crash, but knobs still did
    not change visible values or audio scale/type state. Treat the lower
    playmode-control dispatch entries as boot-safe but inert: the lower
    controls are not active event targets.
  - Verification proves staged and archived `te-boot.ldr` match stock exactly:
    SHA256 `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`.
  - Archive SHA256:
    `26baed0eaa583bd74f8de8213499d9b91cb4f7ed02b42bc0e478a597b6aeaedf`.

- Shifted setting-2 event-classifier probe candidate:
  - `firmware/op1_246_scale_shift2_event_classifier_probe_gbundle.op1` is bad;
    do not install.
  - It keeps the proven `playmode-scale-type-gbundle.svg` asset and leaves the
    top and lower playmode-control dispatch tables stock.
  - Its new diagnostic patch point is the event classifier call in the shifted
    playmode event loop: `0x01a0d338 -> 0x02032000`. Earlier boot-safe but inert
    lower-action/event-commit hooks remain present and verified.
  - The payload calls the stock classifier at `0x01a5e860`, then if the
    returned event code is `1..12`, writes that code directly to `scale_root`
    and writes `scale_type = minor`. It then returns the original classifier
    result unchanged.
  - Expected diagnostic behavior: boot with default piano behavior. Hold shift
    on `[2]` and turn knobs. If knobs 3/4 reach this event loop at all, the
    audio should switch into a non-default scale and black keys should go
    silent. Visible values may remain unchanged.
  - Verification proves staged and archived `te-boot.ldr` match stock exactly:
    SHA256 `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`.
  - Archive SHA256:
    `57838a09d3af48d6fc4e3ea9989f9e1e8c41f1ca697338ecad47893ba3ea6c65`.
  - Hardware result: froze on startup before issuing any error message. Treat
    the unpreserved wrapper shape as unsafe.

- Shifted setting-2 event-classifier safe-wrapper candidate:
  - `firmware/op1_246_scale_shift2_event_classifier_safe_gbundle.op1` is bad;
    do not install.
  - It patches the same classifier call, `0x01a0d338 -> 0x02032000`, but after
    calling stock `0x01a5e860` it saves/restores `R0`, `R1`, `R2`, and `P1`
    around the diagnostic scale stamp.
  - Before returning, it sets `P0 = 0x01a0d33c`, matching the stock direct
    classifier call's visible return-side convention.
  - Expected diagnostic behavior is the same: if knobs reach this event loop,
    hidden scale state should leave `default` and black keys should go silent.
  - Verification proves staged and archived `te-boot.ldr` match stock exactly:
    SHA256 `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`.
  - Archive SHA256:
    `267d3b7317847b6b537c312d96dcfd0562d9219d10ca2d2efe69bf536e591e21`.
  - Hardware result: froze on boot with no error. Treat the classifier call at
    `0x01a0d338` as no-touch for now.

- Shifted setting-2 adjusted lower-action vtable probe:
  - `firmware/op1_246_scale_shift2_vtable_adjusted_probe_gbundle.op1` is
    superseded by
    `firmware/op1_246_scale_shift2_refresh_delta_proxy_gbundle.op1`.
  - It kept `0x01a0d338` stock and changed only the payload behind the already
    boot-safe playmode lower-action vtable hook `0x019111f8 -> 0x02031300`.
    The handler recognized raw and adjusted playmode-control object pointers
    and had a fallback D#/mixolydian diagnostic stamp for unexpected adjusted
    pointers while edit mode 15 was active.
  - Hardware result: booted, but knobs still did not change visible values or
    audio scale/type state. Treat the adjusted lower-action vtable route as
    boot-safe but inert unless a later activation trace says otherwise.
  - Verification proved staged and archived `te-boot.ldr` match stock exactly:
    SHA256 `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`.

- Shifted setting-2 refresh delta-proxy candidate:
  - `firmware/op1_246_scale_shift2_refresh_delta_proxy_gbundle.op1` is failed;
    do not install.
  - It uses the known-live playmode refresh hook sites:
    `0x01a0dafa -> 0x02031e40` and `0x01a0db46 -> 0x02031ec0`.
  - The first refresh at each site stores a baseline in payload scratch
    `0x02030190` / `0x02030194`; later changed values step hidden
    `scale_root` / `scale_type` cyclically. This avoids the previous raw-value
    range assumption that likely made the no-gate value probe inert.
  - It leaves the event classifier, playmode dispatch tables, handler-call
    sites, and helper refresh/bind vtables stock. The proven g-bundle
    `playmode.svg` asset remains packaged.
  - Expected hardware result: holding shift on `[2]` should still show SCALE
    and TYPE. Turning the top playmode/portamento knobs is the main test; if
    their refresh values change, the keyboard audio remap should step and black
    keys should go silent once scale leaves `default`. Lower knob visuals may
    still remain unchanged in this diagnostic build.
  - Hardware result: booted, but knobs did not change visible values or audio
    scale/type state. Messing with stock playmode/legato reproduced the
    previous note-on bookkeeping crash pattern. Treat refresh-derived scale/type
    control as a dead end for now.
  - Verification proves staged and archived `te-boot.ldr` match stock exactly:
    SHA256 `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`.
  - Archive SHA256:
    `428294ae6bc000a00a4355db5b3af62a83161fbf33307d2004e0fb9f33369db9`.

- Shifted setting-2 top-vtable diagnostic:
  - `firmware/op1_246_scale_shift2_top_vtable_probe_gbundle.op1` booted, but
    the first two shifted `[2]` knobs continued to control only stock
    playmode/portamento and did not stamp hidden scale/type state.
  - It patched top playmode/portamento vtable action slots:
    `0x019110f0`, `0x019110f8`, `0x0190fdb0`, and `0x0190fdb8`.
  - Treat those top-control vtable slots as boot-safe but inert for the live
    shifted `[2]` knob path unless a later trace proves a different activation
    path reaches them.
  - User note, corrected: the drum `[2]` envelope page looking different is
    stock #246 behavior, not evidence that this candidate broke the drum UI.

- Shifted setting-2 mode-15 generic-commit diagnostic:
  - `firmware/op1_246_scale_shift2_mode15_commit_gbundle.op1` failed its
    hardware test and is superseded by
    `firmware/op1_246_scale_shift2_getter_probe_gbundle.op1`.
  - It patches the known-live stock mode-15 playmode/portamento commit calls at
    `0x019ada8a -> 0x02032600` and `0x019adafe -> 0x02032680`.
  - The wrappers call stock commit first, then unconditionally stamp hidden
    scale state. Knob 1 stamps `C` major behavior, which mostly shows up as
    black-key silence; knob 2 stamps `C minor`, which should audibly change
    white-key pitches and silence black keys.
  - Hardware result: booted, but behaved no differently than the previous
    attempt. It did not stamp hidden scale/type state. Treat the mode-15
    generic commit calls as boot-safe but inert for the visible shifted `[2]`
    playmode/portamento knobs.
  - Archive SHA256:
    `861ee0bc0d8058199487f00ad0ffa341311ca20f457a6ee2b4a6139dc0f67347`.
  - Verification proves staged and archived `te-boot.ldr` match stock exactly:
    SHA256 `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`.

- Shifted setting-2 playmode getter-return diagnostic:
  - `firmware/op1_246_scale_shift2_getter_probe_gbundle.op1` is superseded by
    `firmware/op1_246_scale_shift2_vtable3c_probe_gbundle.op1`.
  - It patches the playmode page value getter return points at
    `0x01a0d0c4 -> 0x02032700` and `0x01a0d0f4 -> 0x02032780`.
  - These are inside the `0x01a0d050` dispatch path, after stock case-0 and
    case-1 getter calls return with the visible playmode/portamento values in
    `R0`. The wrappers preserve `R0`, re-emit `R1 = [P4]` and `CC = R1 == 0`,
    and return to the stock control flow.
  - Expected result: if these getters are the visible shifted `[2]` value
    source, opening/turning shift `[2]` should map playmode to `scale_root`
    and portamento to non-major `scale_type`, with black keys silent once root
    leaves `default`.
  - Hardware result: booted, but behaved no differently than the previous
    attempt and did not stamp hidden scale/type state. Treat the getter-return
    route at `0x01a0d0c4`/`0x01a0d0f4` as boot-safe but inert for shifted
    `[2]`.
  - Archive SHA256:
    `2e090d0db7d7b5bb6849c60ab5c8b4ec03b258d1f95af3a006b83148b35b1c22`.
  - Verification proves staged and archived `te-boot.ldr` match stock exactly:
    SHA256 `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`.

- Shifted setting-2 playmode vtable `+0x3c` lifecycle/activation diagnostic:
  - `firmware/op1_246_scale_shift2_vtable3c_probe_gbundle.op1` is the current
    install candidate.
  - It patches vtable word `0x01911208`, stock target `0x01a0ef9c`, to payload
    `0x02032900`.
  - The wrapper saves/restores `R0`, `R1`, `R2`, and `P1`, checks edit mode
    `15` or shift-held state, fixed-stamps `scale_root = D` and
    `scale_type = minor` if active, then tail-jumps to stock `0x01a0ef9c`.
  - It deliberately leaves the failed getter-return route, mode-15 handler
    entries and commit calls, top vtable slots, active-lane selector calls,
    refresh hooks, event classifier, playmode dispatch tables, and known-bad
    internal handler-call sites stock.
  - Expected result: boot with default piano behavior. Hold shift on `[2]` or
    open the shifted `[2]` page; if this vtable slot is active for the visible
    shifted page, the keyboard should switch to the known D/minor diagnostic
    remap and black keys should go silent. Visual numeric values may still
    stay unchanged.
  - Archive SHA256:
    `d1e6512744979972380374c05ead97c9bb8e8886bb5a20674d6fa4d94223b4ec`.
  - Verification proves staged and archived `te-boot.ldr` match stock exactly:
    SHA256 `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`.

## Verification Requirements Before Install

- Confirm staged and archived `te-boot.ldr` match stock SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`.

- Confirm archived `content/display/playmode.svg` matches the expected asset
  for the candidate:
  - stock SHA256 for stock-asset candidates:
    `0271bdac6bb6e9fda0ea90530788feda885eb6ed5200bb1229dac9a40b86a912`;
  - fixed SCALE/TYPE label asset SHA256 for the current candidate:
    `e4cf255e94a8e6f4fe34f9c8b32879aea18e40749c1ba234def34c19ef6378bd`.

- Confirm helper vtable words remain stock:
  - `0x019101e8 == 0x019add9c`
  - `0x019101f0 == 0x019ade10`
  - `0x019111b0 == 0x01a0dad8`

- For candidates that deliberately keep the lower-action vtable experiment,
  confirm the playmode control lower-action vtable target remains exactly the
  boot-safe experimental payload handler:
  - `0x019111f8 == 0x02031300`

- Confirm playmode event-loop commit hooks point to the event-time payloads:
  - `0x01a0d544 == CALL 0x02031440`
  - `0x01a0d616 == CALL 0x020314c0`
  - `0x01a0d6ee == CALL 0x02031540`

- For the superseded mode-15 generic-commit diagnostic, confirm:
  - `0x019ada8a == CALL 0x02032600`
  - `0x019adafe == CALL 0x02032680`
  - Top vtable slots, active-lane selector calls, refresh hooks, event
    classifier, playmode dispatch tables, and known-bad internal handler-call
    sites remain stock.

- For the superseded playmode getter-return diagnostic, confirm:
  - `0x01a0d0c4 == CALL 0x02032700`
  - `0x01a0d0f4 == CALL 0x02032780`
  - Mode-15 handler entries and commit calls, top vtable slots, active-lane
    selector calls, refresh hooks, event classifier, playmode dispatch tables,
    and known-bad internal handler-call sites remain stock.

- For the superseded playmode vtable `+0x3c` diagnostic, confirm:
  - `0x01911208 == 0x02032900`
  - `0x01a0d0c4` and `0x01a0d0f4` remain stock getter-return instructions.
  - Mode-15 handler entries and commit calls, top vtable slots, active-lane
    selector calls, refresh hooks, event classifier, playmode dispatch tables,
    and known-bad internal handler-call sites remain stock.

- For the top-proxy diagnostic only, confirm the first two mode-15 table
  entries point to the top-proxy payloads and those payloads rejoin the stock
  playmode/portamento handlers:
  - `0x018de1e0 == 0x02031600`
  - `0x018de1e4 == 0x02031620`

- For the known-bad playmode handler-call probe, keep this as a no-touch check:
  - `0x018f5910 == 0x01a1b638`
  - `0x018f5914 == 0x01a1b64c`
  - `0x018f59ac == 0x01a1b73c`
  - `0x018f59b0 == 0x01a1b750`
  - `0x01a1b638`, `0x01a1b64e`, `0x01a1b73c`, and `0x01a1b752` remain stock.

- For the superseded lower dispatch probe, confirm:
  - `0x018f5918 == 0x02031f20`
  - `0x018f591c == 0x02031f40`
  - `0x018f59b4 == 0x02031f60`
  - `0x018f59b8 == 0x02031f80`
  - The top dispatch entries listed above remain stock.

- For event-classifier probes only, confirm:
  - `0x01a0d338 == CALL 0x02032000`
  - All playmode-control dispatch table entries remain stock.

- For filtered indirect event probes only, confirm:
  - `0x01a0d4ce`, `0x01a0d4ee`, `0x01a0d67e`, `0x01a0d69c`,
    `0x01a0d74a`, and `0x01a0d76a` point to `0x02031d80`.
  - The known-bad internal handler-call sites remain stock.

- For unfiltered indirect event probes only, confirm:
  - `0x01a0d4ce`, `0x01a0d4ee`, `0x01a0d67e`, `0x01a0d69c`,
    `0x01a0d74a`, and `0x01a0d76a` point to `0x02032a00`.
  - The known-bad internal handler-call sites, event classifier, refresh hooks,
    active-lane selector calls, top-vtable slots, and vtable `+0x3c` remain
    stock.

- For all-site unfiltered indirect event probes only, confirm:
  - `0x01a0d42a`, `0x01a0d44a`, `0x01a0d4ce`, `0x01a0d4ee`,
    `0x01a0d67e`, `0x01a0d69c`, `0x01a0d74a`, and `0x01a0d76a`
    point to `0x02032a00`.
  - The known-bad internal handler-call sites, event classifier, refresh hooks,
    active-lane selector calls, top-vtable slots, and vtable `+0x3c` remain
    stock.

- For refresh delta-proxy candidates only, confirm:
  - `0x01a0dafa == CALL 0x02031e40`
  - `0x01a0db46 == CALL 0x02031ec0`
  - Initial refresh baselines are `0xffffffff` at `0x02030190` and
    `0x02030194`.
  - `0x01a0d338` remains stock.

- For the refresh/global-poll diagnostic only, confirm:
  - `0x01a0dafa == CALL 0x02031e40`
  - `0x01a0db46 == CALL 0x02031ec0`
  - The global-poll payload entry remains `0x02032b00`.
  - Initial global-poll scratch at `0x020301a0..0x020301cb` is zero-filled.
  - `0x01a0d338`, active-lane selector calls, top-vtable slots, dispatch
    tables, mode-15 handler calls, mode-15 commit calls, getter-return paths,
    vtable `+0x3c`, and all eight indirect event-loop sites remain stock.

- For the refresh/counter-poll diagnostic only, confirm:
  - `0x01a0dafa == CALL 0x02031e40`
  - `0x01a0db46 == CALL 0x02031ec0`
  - `0x02031e40` preserves original `P0`, then tail-jumps to `0x02032d80`.
  - The counter-poll payload restores `P0`, replays `R7.L = 0x2fac`, and
    returns with `RTS`.
  - The broad global-poll entry `0x02032b00` is not referenced by the refresh
    hook.
  - The same stock-path checks from the refresh/global-poll diagnostic still
    apply.

- For active-lane remap candidates only, confirm:
  - `0x01a42b00 == CALL 0x02032300`
  - `0x01a42cc2 == CALL 0x02032300`
  - `0x01a42dbe == CALL 0x02032300`
  - `0x01a0d338`, the playmode dispatch tables, and the known-bad internal
    handler-call sites remain stock.

- For top-vtable diagnostic candidates only, confirm:
  - `0x019110f0 == 0x02032400`
  - `0x019110f8 == 0x02032480`
  - `0x0190fdb0 == 0x02032500`
  - `0x0190fdb8 == 0x02032580`
  - `0x01a42b00`, `0x01a42cc2`, `0x01a42dbe`, `0x01a0d338`, the playmode
    dispatch tables, and the known-bad internal handler-call sites remain stock.

- Confirm all stock bind lower-slot patches are NOP-only and do not encode
  calls into payload.

- Confirm payload range remains inside the verified gap and old BSS/zero-fill
  probe remains zero-filled.

## Next Investigation Direction

The audio remap path works, and the g-bundle display asset works. The lower
playmode-control dispatch entries, the adjusted lower-action vtable route,
refresh-derived control, direct active-lane selector remapping, top-vtable
action slots, mode-15 commit calls, playmode getter-return route, and vtable
`+0x3c` route are either boot-safe but inert or crash-prone. The current
diagnostic checks whether the two narrow input counter words change during the
proven-live shifted `[2]` refresh path, using a tail-return wrapper instead of
the unsafe nested-call helper shape.

If the refresh/counter-poll diagnostic is inert, focus the next static
investigation around:

- `0x01a0d050`: playmode page value getter dispatcher.
- `0x01a0d0c0` and `0x01a0d0f0`: case-0/case-1 getter branches.
- `0x019ada60..0x019adb80`: mode-15 shifted setting-2 handler and its
  playmode/portamento branches.
- `0x019695be`: generic value commit routine called by those branches.
- `0x01a0df54`: constructs six playmode/control objects.
- `0x01a0e014`: copies initialized control data into global arrays.
- `0x019111cc`: vtable used by those control objects.
- `0x01a1b8b4..0x01a1b8c8`: loop that builds six controls.

Do not patch these in an installable candidate until the exact event flow is
understood and a narrowly verified hook point is identified.

## Pending Diagnostic: Unshifted [2]/[4] AIF Field Probe

Candidate:

```text
firmware/op1_246_scale_unshifted_2_4_aif_probe_gbundle.op1
```

Reason:

- The shifted `[2]` P5 field scan proved that the live shifted refresh object
  moves only the two stock top-control fields:
  - `P5+0x1c`: playmode / knob 1
  - `P5+0x20`: portamento / knob 2
- Adjacent fields `P5+0x24..P5+0x30` initialize but do not move when knobs 3/4
  are turned.
- The next useful comparison is a known four-knob context. This candidate logs
  unshifted `[2]` ADSR and unshifted `[4]` LFO object fields through the AIF
  export channel.

Touched code:

- `0x01913ac2 -> 0x02033a00`: unshifted `[2]` ADSR field logger. Replays stock
  `R0.L = 0x10b0` before returning.
- `0x01a48ffe -> 0x02033d00`: unshifted `[4]` LFO field logger. Replays stock
  `R0.L = 0x60fc` before returning.
- `0x0199d8b4 -> 0x02033800`: AIF export flush hook.

Explicitly left stock in this diagnostic:

- Shifted `[2]` refresh hooks `0x01a0dafa` and `0x01a0db46`.
- Playmode event classifier `0x01a0d338`.
- All playmode indirect event-loop setup sites.
- Known-bad playmode dispatch handler call sites.
- `te-boot.ldr`, verified stock in both staged and repacked firmware.

Verification:

- Payload range `0x02030000..0x02033df0` remains inside the verified free gap.
- Old BSS probe area `0x01aa7078` remains zero-filled.
- Repacked archive SHA256:
  `9ae1f3e95c223d22f175581de873d5d3d036452da88a4d61b2b5a5cec3ba3f27`
- Packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`

Hardware result:

- Booted and exported an AIF marker cleanly.
- The shifted `[2]` source-array object was `0x01ab3238`.
- Array start/end were `0x014c3104..0x014c3124`, count `8`.
- Initial slots:
  - slot0 `0x00000000`
  - slot1 `0x3f202851`
  - slot2 `0x3f5fffc0`
  - slot3 `0x3f274e9d`
  - slots4-7 `0x00000000`

Status:

- The resolver-wrapper shape is safe so far because it calls stock
  `0x01a2843c`, snapshots data, and returns the original `R0` unchanged.
- Do not write into the source-array object until we have a specific target and
  rollback plan; it is refreshed repeatedly and likely belongs to the bespoke
  shifted `[2]` page/control object.

## Current Safe Diagnostic: Source-Array First-Change Logger

Candidate:

```text
firmware/op1_246_scale_shift2_source_array_change_gbundle.op1
```

Purpose:

- Log the first change observed in shifted `[2]` source-array slots 0-7 while
  knobs are turned.
- This tests whether the lower knobs are present upstream but unused, or
  whether this shifted `[2]` object is only being passed the two stock lanes.

Touch pattern:

- `0x01a0da54 -> 0x02033f80`: resolver wrapper.
- `0x0199d8b4 -> 0x02033800`: AIF export flush hook.
- No writes to source-array slots.
- No hooks to the known crash-prone event classifier, dispatch calls, active
  lane selector calls, or shifted refresh value instructions.

Verification:

- Payload range `0x02030000..0x02034864` stays inside the verified free gap.
- Archive SHA256:
  `71e07463949b596a1e817faec93c138715a2db0fa845aacf3dcab74ab7818fc6`
- `OP1_vdk.ldr` SHA256:
  `e8570a59bdd1d3beb7fdb494e47e788728e892a4211acbe4ed1193be5d231cae`
- Payload SHA256:
  `6e03994190f93ab7928cf792ac946ddc4f02eec8bd582152d0df02e6e1ea9ea3`
- `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and verified byte-for-byte stock in both the staged directory and repacked
  archive.

Hardware result:

- Booted and exported cleanly.
- Source-array slots 4, 5, 6, and 7 all produced first-change entries.
- This proves the shifted `[2]` source array receives four live lanes; the
  lower two lanes were not absent, just not consumed by stock refresh code.

## Current Driver Candidate: Source-Array Slots 6/7

Candidate:

```text
firmware/op1_246_scale_shift2_source_array_driver_gbundle.op1
```

Purpose:

- Use the proven-safe resolver wrapper to read source-array slots 6/7 and
  write hidden scale root/type globals.

Touch pattern:

- `0x01a0da54 -> 0x02033f80`: resolver wrapper.
- No AIF export hook in this build.
- No writes into the source-array object itself.
- No hooks to the known crash-prone event classifier, dispatch calls, active
  lane selector calls, shifted refresh value instructions, or helper refresh
  vtable.

Verification:

- Payload range `0x02030000..0x02034864` stays inside the verified free gap.
- Archive SHA256:
  `a39c30466dd8366460982a780b05df94f08e2161d32a0e5d312be26833a8a886`
- `OP1_vdk.ldr` SHA256:
  `2833089dbfab367ec122bb5aa3d857a0e50b590ef5efebb4e8eca525c3ab5672`
- Payload SHA256:
  `d75dba2c3d0bec2abcca46f5bc8015877431c62a6f7f7a2ef77a064a3784859a`
- `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and verified byte-for-byte stock in both the staged directory and repacked
  archive.

Hardware result:

- Booted far enough to reach the instrument page.
- Pressing shift while on `[2]` froze the OP-1 and produced a high-pitched
  noise.

No-touch diagnosis:

- Do not reuse the driver shape that calls stock float/math helpers from inside
  the shifted `[2]` source-array resolver wrapper.
- The safe logger wrapper proved the resolver hook itself can be used, so the
  likely problem is the extra nested stock conversion calls in the page-open
  path, not merely reading the source array.

## Current Safer Driver Candidate: Raw Source-Array Thresholds

Candidate:

```text
firmware/op1_246_scale_shift2_source_array_rawdriver_gbundle.op1
```

Purpose:

- Keep the source-array slots 6/7 idea, but remove calls to stock float/math
  helpers from inside the resolver hook.
- Map slot6 and slot7 by comparing their positive float bit patterns against
  local raw IEEE threshold constants.

Touch pattern:

- `0x01a0da54 -> 0x02033f80`: resolver wrapper.
- No AIF export hook.
- No stock float/math helper calls from the resolver wrapper.
- No writes into the source-array object.
- No hooks to the known crash-prone event classifier, dispatch calls, active
  lane selector calls, shifted refresh value instructions, or helper refresh
  vtable.

Verification:

- Payload range `0x02030000..0x02034864` stays inside the verified free gap.
- Archive SHA256:
  `f4597f690a0babfc92dd3796a3395b3abd705861784446d0450867e54d3278b3`
- `OP1_vdk.ldr` SHA256:
  `ea69bd84ee8673676efe678dbc18e6bb0dda27ab194909d40adc00941170d48a`
- Payload SHA256:
  `183359e60e9d180664a3c0fc3ec05b043a6897e38818dc7529644ebfb439efd4`
- `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and verified byte-for-byte stock in both the staged directory and repacked
  archive.

Hardware result:

- Pressing shift while on `[2]` still froze the OP-1 and produced the same
  high-pitched noise.
- Crash stack:

```text
SEQSTAT 0x24 : RETX 0x193eec0
0xffa00424
0xffa035a8
0xffa00530
0x2034484
0x1a0da58
0x1a0daf8
0x1a3bc30
0x19b2694
0x19ab8b6
0x1a9c290
0xffa09d3e
```

No-touch diagnosis:

- `0x02034484` is inside the raw driver at the type-byte store area.
- `0x01a0da58` confirms the driver was reached from the shifted `[2]`
  source-array resolver call site.
- Therefore the no-touch rule is broader than "do not call stock math helpers
  from the resolver wrapper": do not write scale globals from the resolver
  wrapper at all.

## Current Safer Driver Candidate: Post-Refresh P4 Cache

Candidate:

```text
firmware/op1_246_scale_shift2_source_array_post_refresh_cache_gbundle.op1
```

Purpose:

- Leave the source-array resolver call `0x01a0da54` stock.
- Patch the stock refresh epilogue at `0x01a0dab4`, after stock has assigned
  and used `P4` as the source-array object.
- Cache slots 6/7 from the caller-side `P4` context into scratch globals.
- Apply the cached values later from the note path, away from shift-screen
  construction.

Verification:

- Payload range `0x02030000..0x02034864` stays inside the verified free gap.
- Archive SHA256:
  `71c0774684c94a8b69526eceb709d33cd68518f32d86c8b39de9f20feeedd5f4`
- `OP1_vdk.ldr` SHA256:
  `9251d0c2959351b5f6f005128f42608194fb903c25bd7db97d70f001058770d9`
- Payload SHA256:
  `7c621611a29d7309f7171f079704f3ef295a9cd8626d5f8868ef9bad4fe921c0`
- `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and verified byte-for-byte stock in both the staged directory and repacked
  archive.

Hardware result:

- Crashed as soon as a note was played on an instrument, even before pressing
  `[2]`.
- Crash:

```text
..\src\shared/Array.h:43 i < thesize
0x1919b08
0x19ac2bc
0x19ac54c
0x19b6d3c
0x19c2d42
0x1a9c290
0xffa09d3e
```

Diagnosis:

- This crash happens before shifted `[2]`, so the post-refresh cache hook is
  not the immediate trigger.
- The unsafe part is applying cached values from the note path before the cache
  has ever been populated by shifted `[2]`.
- Add a cache-valid flag and leave the note path in default behavior until
  shifted `[2]` has actually populated slot6/slot7.

## Current Safer Driver Candidate: Post-Refresh P4 Cache With Valid Gate

Candidate:

```text
firmware/op1_246_scale_shift2_source_array_post_refresh_cache_valid_gbundle.op1
```

Purpose:

- Same post-refresh `P4` cache strategy as the previous build.
- Adds a valid flag at `0x020301cc`.
- The note path ignores cached slot values until the valid flag is set.
- The post-refresh hook sets the valid flag only after slot7 has been cached.

Verification:

- Payload range `0x02030000..0x02034864` stays inside the verified free gap.
- Archive SHA256:
  `7354586a122994e6a990792190064dc5a9b8b8521c17177d7b78e155739a3d20`
- `OP1_vdk.ldr` SHA256:
  `1bdc7b3e43e6b6417648960cc0e89eb847b57e44fdb531023d460cbbe614d5a5`
- Payload SHA256:
  `8b534f913ecaa59a25eb1635940a1ae30dd59c1b2e307169088f64d54930ef27`
- `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and verified byte-for-byte stock in both the staged directory and repacked
  archive.

Hardware result:

- Pressing a key while holding shift on `[2]` froze the OP-1.
- If shift was held on `[2]`, a knob was changed, then a key was pressed, the
  OP-1 froze and reported:

```text
SEQSTAT 0x21 : RETX 0x2
ADDR 0xffa09e74 : STATUS 0x34cfc
0xffa00424
0xffa035a8
```

Diagnosis:

- The valid gate fixed the "play a note before touching `[2]`" crash, but the
  note-path cache application remains unsafe once shifted `[2]` has populated
  the cache.
- No-touch rule: do not add extra cache-conversion/application calls to the
  note path. Let the note path use only the existing scale root/type globals.

## Current Safer Driver Candidate: Post-Refresh Direct Scale/Type

Candidate:

```text
firmware/op1_246_scale_shift2_source_array_post_refresh_direct_gbundle.op1
```

Purpose:

- Leave the source-array resolver call `0x01a0da54` stock.
- Hook the stock refresh epilogue at `0x01a0dab4`, after stock has assigned and
  used `P4`.
- Read source-array slots 6/7 from the post-refresh `P4` context.
- Convert them to root/type there and write only the existing scale root/type
  globals.
- Remove the note-path cache application entirely.

Verification:

- Payload range `0x02030000..0x02034864` stays inside the verified free gap.
- Archive SHA256:
  `698ea3d2d91acefee42fd6678b8d5b2b9f64efffa9363afb4d3c51ae60e54bf8`
- `OP1_vdk.ldr` SHA256:
  `e9f831974cf943f1927d4ab1e760fbf748fdf924040aa1fabb80c83167d86329`
- Payload SHA256:
  `aa5e5fb165dcc1c195da76f664e65fe4f2d256a52b9202b041229346a6c0981f`
- `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and verified byte-for-byte stock in both the staged directory and repacked
  archive.

Hardware result:

- Boot/export completed.
- AIF log had `count=32`, `overflow=1`, `active=2`.
- The ADSR hook produced real data, but repeated ADSR changes filled the ring
  before `[4]` LFO could be observed.
- Observed ADSR fields: `+0x6c` and `+0x70`.
- This candidate is superseded by:

```text
firmware/op1_246_scale_unshifted_2_4_aif_firstchange_gbundle.op1
```

First-change replacement:

- Adds per-field changed bitmasks at `0x020333c8` and `0x020333cc`.
- Logs only the first observed change for each watched ADSR/LFO field.
- Payload range `0x02030000..0x02033e30` remains inside the verified free gap.
- Repacked archive SHA256:
  `eef24419e4fa628d8eb0e14fa835081662debe542ebaa5a1a0d15bc2cecaae78`
- Packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`

Hardware result:

- Boot/export completed.
- AIF log had `count=5`, `overflow=0`, `active=2`.
- Observed unshifted `[2]` ADSR fields: `+0x6c`, `+0x70`, `+0x74`, and
  `+0x78`.
- No unshifted `[4]` LFO entries appeared in this run.

Current diagnostic:

```text
firmware/op1_246_scale_shift2_p5wide_firstchange_gbundle.op1
```

Reason:

- The ADSR probe found four moving fields in the object offset band
  `+0x6c..+0x78`.
- The previous shifted `[2]` P5 scan only watched `P5+0x1c..+0x30` and found
  live stock fields for knobs 1/2 only.
- This candidate watches shifted `[2]` fields `P5+0x5c..+0x78`, using the
  same first-change strategy to keep the log below the 32-entry ring limit.

Touched code:

- `0x01a0dafa -> 0x02031e40`: shifted `[2]` root/playmode AIF refresh logger.
- `0x01a0db46 -> 0x02031ec0`: shifted `[2]` type/portamento AIF refresh
  logger.
- `0x0199d8b4 -> 0x02038800`: AIF export flush hook.

Explicitly left stock:

- `te-boot.ldr`.
- Playmode event classifier `0x01a0d338`.
- Known-bad playmode dispatch handler call sites.
- Active-lane selector calls and top-vtable action slots.

Verification:

- Payload range `0x02030000..0x02033e30` remains inside the verified free gap.
- Repacked archive SHA256:
  `6d6d074b82bff8a3c642731f315e97cdd629f1d50b25cbc4f430aa2585af134e`
- Packaged `OP1_vdk.ldr` SHA256:
  `6c45108d39eea824862fd9077dc8639022bf1d4281d7dd95396ac7b3d481ba7d`
- Packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`

Hardware result:

- Boot/export completed.
- AIF log had `count=2`, `overflow=0`, `active=0`.
- Entries were only root/type refresh proof at edit `0` / shift `0`.
- No shifted `[2]` P5-wide fields changed.

Current diagnostic:

```text
firmware/op1_246_scale_shift2_global_slots_firstchange_gbundle.op1
```

Reason:

- The P5-wide result suggests the hidden lower knobs are not stored in the same
  refresh object.
- The playmode/control constructor indicates six fixed object slots at
  `0xffb00000 + lane*0x60`.
- This candidate watches fields `+0x1c` and `+0x20` for lanes 0-5, logging
  first changes only.

Touched code:

- `0x01a0dafa -> 0x02031e40`: shifted `[2]` root/playmode AIF refresh logger.
- `0x01a0db46 -> 0x02031ec0`: shifted `[2]` type/portamento AIF refresh
  logger.
- `0x0199d8b4 -> 0x02033800`: AIF export flush hook.

Explicitly left stock:

- `te-boot.ldr`.
- Playmode event classifier `0x01a0d338`.
- Known-bad playmode dispatch handler call sites.
- Active-lane selector calls and top-vtable action slots.

Verification:

- Payload range `0x02030000..0x02033e78` remains inside the verified free gap.
- Repacked archive SHA256:
  `64f1bee3d5e93f108d61431a4b7b68c8f918e431033a7ba39c119e9a44bca66f`
- Packaged `OP1_vdk.ldr` SHA256:
  `509d1ba0f83b1d2e00996cf52b916e9789de2e57b3b549b8b16e5ea953781038`
- Packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`

Hardware result:

- Boot/export completed.
- AIF log had `count=2`, `overflow=0`, `active=0`.
- Entries were only root/type refresh proof at edit `0` / shift `0`.
- No fixed global control-slot fields changed.

Current diagnostic:

```text
firmware/op1_246_scale_shift2_p5ptr_mid_firstchange_gbundle.op1
```

Reason:

- The fixed global slots did not move, so log the real shifted refresh `P5`
  object pointer directly.
- This candidate also scans the remaining untested middle field band
  `P5+0x34..P5+0x58`.

Touched code:

- `0x01a0dafa -> 0x02031e40`: shifted `[2]` root/playmode AIF refresh logger.
- `0x01a0db46 -> 0x02031ec0`: shifted `[2]` type/portamento AIF refresh
  logger.
- `0x0199d8b4 -> 0x02033800`: AIF export flush hook.

Explicitly left stock:

- `te-boot.ldr`.
- Playmode event classifier `0x01a0d338`.
- Known-bad playmode dispatch handler call sites.
- Active-lane selector calls and top-vtable action slots.

Verification:

- Payload range `0x02030000..0x02033eb4` remains inside the verified free gap.
- Repacked archive SHA256:
  `9c619e11952348209637ec42845f05f7fb544c0e5ebe8af42dff7ae427d8c639`
- Packaged `OP1_vdk.ldr` SHA256:
  `6040d094d5067f7c2efd569dc58ef1409c3aa3b649938fe3888b6acab01114d5`
- Packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`

Hardware result:

- Boot/export completed.
- AIF log had `count=3`, `overflow=0`, `active=0`.
- The live shifted `[2]` helper object pointer was `0x01de4c88`.
- No mid-field entries changed.

Current diagnostic:

```text
firmware/op1_246_scale_shift2_source_array_snapshot_gbundle.op1
```

Reason:

- The live helper object only shows movement at stock fields `+0x1c` and
  `+0x20`.
- The shifted `[2]` refresh helper resolves a source array through
  `0x01a2843c`; this source array is the likely creation/routing structure to
  inspect before attempting to pass additional knobs.

Touched code:

- `0x01a0da54 -> 0x02033f20`: shifted `[2]` source-array resolver snapshot
  wrapper.
- `0x0199d8b4 -> 0x02033800`: AIF export flush hook.

Explicitly left stock:

- `te-boot.ldr`.
- Shifted `[2]` refresh value instructions `0x01a0dafa` and `0x01a0db46`.
- Playmode event classifier `0x01a0d338`.
- Known-bad playmode dispatch handler call sites.
- Active-lane selector calls and top-vtable action slots.

Verification:

- Payload range `0x02030000..0x02034364` remains inside the verified free gap.
- Repacked archive SHA256:
  `54cc2cb021e16645c3b04e3943726759b50bf6e6f4ddb33ce10f61ecf3418fc6`
- Packaged `OP1_vdk.ldr` SHA256:
  `2433d7d2b72d4844861ac8eb1bcfeb80f1ee482ff864dac9829b07b097ee883f`
- Packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`

## Post-Refresh Direct Write Crash And Read-Only P4 Logger

Failed candidate:

```text
firmware/op1_246_scale_shift2_source_array_post_refresh_direct_gbundle.op1
```

Hardware result:

- Pressing shift on `[2]` froze the OP-1 and reported:

```text
SEQSTAT 0x21 : RETX 0x1a0d350
ADDR 0x1 : STATUS 0
0xffa00424
0xffa035a8
0x1a431ae
0x1a9c290
0xffa09d3e
```

Diagnosis:

- Resolver-time writes were already unsafe.
- Direct writes to `scale_root` / `scale_type` from the post-refresh
  `0x01a0dab4` UI context are also unsafe.
- No-touch rule: do not write hidden scale globals from shifted `[2]` source
  resolver or post-refresh hooks. Use those hooks for read-only logging only
  until a safer commit context is identified.

New diagnostic candidate:

```text
firmware/op1_246_scale_shift2_post_refresh_aif_p4_probe_gbundle.op1
```

Purpose:

- Leave resolver call `0x01a0da54` stock.
- Hook `0x01a0dab4`, after stock refresh has used `P4`.
- Log the post-refresh `P4` source-array object, start/end/count, and slots
  6/7 through AIF export.
- Do not write scale globals, do not cache to the note path, and do not call
  local slot-to-root/type conversion from this UI context.

Verification:

- Payload range `0x02030000..0x02034d64` remains inside the verified free gap.
- Repacked archive SHA256:
  `94297b2bea65750abd493cda68e9460cb2b7bc69c40c5d658c2274a1f99bfb1e`
- Packaged `OP1_vdk.ldr` SHA256:
  `6687381273b2b42c67c8b90d7868014614e67eb1a39150e444f7c1a27e293178`
- Payload SHA256:
  `f090ea2a5f2d2a540ebde463671bb3b069bb3f484f5bc165ea5d38a004446e45`
- Packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and verified byte-for-byte stock in staged and repacked firmware.

## 2026-05-22: Synth-Only And Global Scale State Candidates

Synth-only candidate:

```text
firmware/op1_246_scale_shift2_synth_only_no_default_cmajor_gbundle.op1
```

Hardware result:

- User confirmed this fixed drum mode: scale/type remapping no longer applies
  to drums, and shifted `[2]` scale/type rows no longer show in drum mode.
- This is the current known-good behavioral baseline for synth/drum gating.

Implementation notes:

- Uses the core play-mode word at `[0xff801038]`, where stock code asserts
  `0 == PmSynth` and `1 == PmDrum`.
- Gates note remap, shifted `[2]` lower-row visibility, and scale/type source
  driver behavior to synth mode.
- Keeps `te-boot.ldr` stock.

Archive SHA256:

```text
47e20896cb9e3100506c4656f624bef48029077be3105643884292d2bd1c4f14
```

Follow-up problem:

- Scale/type state was not global in the way the user expected. After setting
  one instrument, switching to another instrument could show a different root
  and/or type.
- Working hypothesis: shifted `[2]` slot 6/7 raw source values are still
  per-instrument, so opening the panel on a different instrument can look like
  knob movement to the relative encoder shim.

Global-state attempts:

```text
firmware/op1_246_scale_shift2_global_synth_only_gbundle.op1
firmware/op1_246_scale_shift2_context_rebaseline_gbundle.op1
firmware/op1_246_scale_shift2_bulk_rebaseline_gbundle.op1
```

Observed behavior:

- `global_synth_only`: unchanged from previous behavior.
- `context_rebaseline`: unchanged from previous behavior.
- `bulk_rebaseline`: almost worked. Scale/type mostly stayed correct, but
  repeated instrument changes caused slow root drift: C, then C#, then D,
  then D#, etc. Type did not noticeably drift.

Interpretation:

- Big paired slot 6/7 changes are being caught by the bulk rebaseline guard.
- The remaining issue is likely an isolated root/slot-6 raw change during
  instrument context changes. Because type/slot-7 often stays stable, the
  paired-change guard does not catch it.

Bulk candidate verification:

- Repacked archive SHA256:
  `4db905abbf22290bb3a242fdc0f7801626768d8a3760c833ea0a617e45e43b73`
- Packaged `OP1_vdk.ldr` SHA256:
  `7ae12c246d8e56acb889980d9c0b99bc84b7e25dea03a60ead00c61ae0c7d1a0`
- Payload SHA256:
  `77bc5fa7523242b4df05e7908aafeabf694ef4bbb10b6a64e43f35df5e3eacf7`
- Packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and verified byte-for-byte stock in staged and repacked firmware.

## 2026-05-22: Root-Pending Anti-Drift Candidate

```text
firmware/op1_246_scale_shift2_root_pending_gbundle.op1
```

What changed versus `bulk_rebaseline`:

- Adds a root-only pending guard at patch RAM `0x020301ec`.
- If shifted `[2]` slot 6/root changes while slot 7/type does not, the first
  isolated root-only raw change is treated as context settling: the raw
  baseline is updated, but the global scale root is not stepped.
- If root keeps moving on a later refresh, the guard lets the relative root
  step run so deliberate white-knob movement can still change scale.
- The pending flag is cleared when root is stable, when both slot 6 and slot 7
  change together, on relative-baseline reset, and on source context changes.
- No legacy mode15 knob-3/4 jump-table hooks or old playmode control/event
  hooks are active. The source-array post-refresh relative driver remains the
  only scale/type writer.

Why this is the next test:

- The user saw slow root-only drift across instrument changes while type stayed
  stable. This candidate specifically absorbs isolated root-only changes that
  look like instrument-switch state settling.

Verification:

- Payload range `0x02030000..0x02035858` remains inside the verified free LDR
  gap.
- Verifier checks the new root-pending RAM word starts at zero.
- Repacked archive SHA256:
  `b00e1025cf521175d2a3d1bcb9850a04c9c5d0a25c378ace5a1f3a809b29a836`
- Repacked archive size:
  `13056419` bytes.
- Packaged `OP1_vdk.ldr` SHA256:
  `3f609f635a56462b5a68aa5e3f0cc2bb670fe0deb4796d63c5a7ddacecb104b8`
- Payload SHA256:
  `5ba93bf10ebe13af2d16afb38b8a2600a675ab2a37daa6635c025236b6638b96`
- Packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and verified byte-for-byte stock in staged and repacked firmware.

Test focus:

1. Flash `firmware/op1_246_scale_shift2_root_pending_gbundle.op1`.
2. In synth mode, set a non-C-major scale/type on one instrument.
3. Switch between instruments repeatedly, opening shifted `[2]` each time.
4. Check whether root stays fixed instead of slowly walking upward.
5. Confirm type still stays fixed.
6. Confirm knob 3 still changes root. It may need a little extra movement
   because the first isolated root-only tick is intentionally swallowed.
7. Confirm knob 4 still changes type.
8. Confirm drum mode still has no shifted `[2]` scale/type UI and no keyboard
   remap.

## 2026-05-21: Historical Candidate - C Anchor

```text
firmware/op1_246_scale_shift2_relative_visible_values_canchor_gbundle.op1
```

Purpose:

- Keep the working lowercase SCALE display, TYPE display, knob route,
  black-key mute, and note-off tracking.
- Move scale degree 0 from the OP-1's lowest white key to physical C.

Expected hardware signal:

- Default remains stock.
- C major preserves the white keys.
- D major starts on physical C, matching common keyboard scale-quantizer
  behavior.

Verification:

- Verifier `--c-anchor` check passes.
- Repacked archive SHA256:
  `4f1d9195ba2816032188e47144fc4cc2d3ecadd647a54b792b1cbb5d36fa1037`
- Packaged `OP1_vdk.ldr` SHA256:
  `25de30fc84ec05b15e6dfe24a65a63d7f07d8bdc7b131f0f72d0ae75cc670c1d`
- Payload SHA256:
  `661de3d6b1c722665018ccdc03f909afe1c8da2270c14df4837f4450de7542cd`
- Packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and verified byte-for-byte stock in staged and repacked firmware.

## 2026-05-22: No-Touch Candidate - C Anchor Top25

Hardware result for previous C-anchor candidate:

- User reported the C-anchor behavior worked almost perfectly.
- Remaining issue: the second-to-top and top OP-1 white keys played the same
  note. The top key should play the next scale note.

Candidate:

```text
firmware/op1_246_scale_shift2_relative_visible_values_canchor_top25_gbundle.op1
```

Implementation:

- Keeps the working C-anchor remapper and UI/display behavior.
- Changes only the C-anchor high-note guard from `< 24` to `< 26`.
- This allows the D-major top white key to emit mapped note `25`, which is the
  expected next note after the second-to-top key.
- The older non-C-anchor remap path still uses the conservative `< 24` guard.

Risk:

- This deliberately tests note `25`, beyond the previous conservative
  `0..23` safety range. If the OP-1 crashes or sticks on the top key, revert to
  `firmware/op1_246_scale_shift2_relative_visible_values_canchor_gbundle.op1`
  and investigate a deeper note-range/transpose path.

Verification:

- Verifier `--c-anchor --c-anchor-top25` check passes.
- Repacked archive SHA256:
  `80f981169a3ab2e6341d36ad449c5817604f6a0fc68794da669c28ce874ec332`
- Packaged `OP1_vdk.ldr` SHA256:
  `f65359a01514b12a315bc57338dd65f57c1c0825d6049e2f6a25390f5597a4fa`
- Payload SHA256:
  `d7e4cb40a4f82cf55daf0424729b84ee9a64c358e8ee296c76e8bfe1451ffd8c`
- Packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and verified byte-for-byte stock in staged and repacked firmware.

Hardware result:

- Crashes when the top key is pressed.
- Reported crash:

```text
..\src\shared/Array.h:43 i < thesize
0x1919b08
0x19ac2bc
...
```

No-touch diagnosis:

- Do not reinstall `canchor_top25` except to deliberately reproduce this
  failure.
- The crash confirms the stock note-on path is hard bounded to 24 note slots.
- The relevant stock code around `0x019ac248..0x019ac2bc` loads the note value
  from the stack, checks it against `24`, then indexes the note-on bitmap at
  `0x01aad488`. Note `25` trips the same `Array.h:43` assertion family seen in
  earlier high-note probes.
- Do not use this as a basis for future work. The active basis has moved back
  to `firmware/op1_246_scale_shift2_relative_visible_values_rootlower_gbundle.op1`.

Math constraint:

- For D major with physical C as scale degree 0, the 14 OP-1 white keys want:
  `G, A, B, C#, D, E, F#, G, A, B, C#, D, E, F#`.
- In stock note indices that is:
  `2, 4, 6, 8, 9, 11, 13, 14, 16, 18, 20, 21, 23, 25`.
- The last note is outside the stock `0..23` note-state range. The previous
  range-fit mapper avoided this by using the in-range D-major row
  `1, 2, 4, 6, 8, 9, 11, 13, 14, 16, 18, 20, 21, 23`, but that necessarily
  moved the scale anchor away from physical C.

## 2026-05-22: Abandoned C-Anchor Mute-OOB Candidate

Original decision:

- Do not try to expand or bypass the stock 24-note note-on array for this
  feature.
- If C-anchored scale math wants a mapped note outside `0..23`, return the
  disabled sentinel, exactly like black-key handling.

Later decision:

- User decided this C-anchor compromise is not worth it because it gives up
  part of the OP-1 keyboard.
- Return to `firmware/op1_246_scale_shift2_relative_visible_values_rootlower_gbundle.op1`
  as the active basis.
- Future builds should not define `SCALE_C_ANCHOR_DRIVER` unless deliberately
  restarting the C-anchor experiment.

Candidate:

```text
firmware/op1_246_scale_shift2_relative_visible_values_canchor_mute_oob_gbundle.op1
```

Implementation:

- Keeps the working C-anchor remapper, shifted `[2]` UI, lowercase SCALE
  values, TYPE values, knob behavior, black-key mute, and note-off tracking.
- Changes only the C-anchor out-of-bounds tail:
  - if mapped note is `< 24`, return it normally;
  - otherwise jump to `remap_disabled`, returning `-1`.
- The wrapper already skips downstream note-on calls for `-1`, so this reuses
  the same path as black-key mute.

Expected hardware signal:

- D major remains C-anchored.
- The second-to-top white key should play normally.
- The top white key should be silent, not duplicated and not crashy.

Verification:

- Verifier `--c-anchor --c-anchor-mute-oob` check passes.
- Repacked archive SHA256:
  `146834beb1c0ba7c1959f1c089642a0174ba83ebab5288017a6ba4500229c794`
- Packaged `OP1_vdk.ldr` SHA256:
  `35e42c07140b5dbdec329d58e25e92e1d2d4cbef94d5f8b0399b5112b2da48ad`
- Payload SHA256:
  `fe81de0d3c21defba20b7ca3a67fa6480136d5cabec59c76eeae127259999f4e`
- Packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and verified byte-for-byte stock in staged and repacked firmware.

## 2026-05-21: C-Anchor Quantization Candidate

Reason:

- User confirmed the lowercase-root display build works, then observed that the
  scale layout is anchored to the OP-1's lowest white key, F.
- Desired behavior is the common keyboard quantizer layout where physical C is
  scale degree 0. For example, in D major, physical C should play D.

Candidate:

```text
firmware/op1_246_scale_shift2_relative_visible_values_canchor_gbundle.op1
```

Implementation:

- Adds `SCALE_C_ANCHOR_DRIVER`.
- Keeps the working shifted `[2]` knob route, lowercase root display values,
  TYPE display values, black-key mute behavior, and note-off tracking.
- Changes the remapper to interpret the white-key index relative to physical C:
  white keys below C use previous scale degrees, C starts degree 0, and keys
  above C continue by octave.
- Uses the ordered `scale_table` intervals for C-anchored degree order instead
  of the sorted range-fit row.
- If a mapped high note would exceed the stock `0..23` range, the remapper
  falls back to the original stock note rather than emitting an out-of-range
  note.

Verification:

- Payload range `0x02030000..0x020356d0` remains inside the verified free LDR
  gap.
- Verifier `--c-anchor` check passes:
  - C major preserves stock white notes;
  - D major starts on physical C.
- Repacked archive SHA256:
  `4f1d9195ba2816032188e47144fc4cc2d3ecadd647a54b792b1cbb5d36fa1037`
- Packaged `OP1_vdk.ldr` SHA256:
  `25de30fc84ec05b15e6dfe24a65a63d7f07d8bdc7b131f0f72d0ae75cc670c1d`
- Payload SHA256:
  `661de3d6b1c722665018ccdc03f909afe1c8da2270c14df4837f4450de7542cd`
- Packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and verified byte-for-byte stock in staged and repacked firmware.

## 2026-05-21: Direct-Tail UI Refresh From Post-Refresh Hook Freezes

Candidate:

```text
firmware/op1_246_scale_shift2_direct_tail_ui_refresh_gbundle.op1
```

Hardware result:

- Booted far enough to enter the instrument page.
- Going to `[2]` and pressing shift immediately froze the OP-1.
- No crash trace was reported for this run.

No-touch diagnosis:

- The working audio path is still the post-refresh direct-tail hook from
  `0x01a0dab4`.
- The unsafe part is calling `playmode_refresh_scale_labels_from_singleton`
  from that hook after writing hidden `scale_root` / `scale_type`.
- Do not call `playmode_refresh_scale_labels_from_singleton`,
  `playmode_bind_scale_groups`, `playmode_update_scale_texts`, `SVG_FIND`, or
  `SVG_TEXT_SET` from the `0x01a0dab4` post-refresh tail hook unless we are
  deliberately reproducing this crash.

Replacement diagnostic candidate:

```text
firmware/op1_246_scale_shift2_direct_tail_ui_snapshot_aif_gbundle.op1
```

Purpose:

- Revert to the stable direct-tail audio behavior.
- Do not call SVG/text helpers.
- Add a one-shot AIF log from the same post-refresh context recording `P5`,
  `P4`, saved caller registers, the `playmode_scale_value_obj` and
  `playmode_type_value_obj` globals, current scale globals, and slot6/slot7.

Verification:

- Payload range `0x02030000..0x02034d64` remains inside the verified free LDR
  gap.
- Repacked archive SHA256:
  `2e0453819a509f11433c87f30b56c975e97277a2f57fa05228f93a116b391459`
- Packaged `OP1_vdk.ldr` SHA256:
  `bcd45b2c60adce76c8e00ab47d8f46bb04379e942a4313c4440e4946e9f6b6a4`
- Payload SHA256:
  `8c2dbae85e8cb02795b5b0a3aca072c2a08ae3a536fb238c99b4e29f6263c693`
- Packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and verified byte-for-byte stock in staged and repacked firmware.

Hardware result:

- Stable; no crash.
- Pressing shift on `[2]` immediately disabled black keys before the user
  turned any knobs.
- Knobs 3/4 still appeared to change audio.
- Screen values did not change.
- AIF log showed:
  - `P5=0x01de4c88`, so the previously observed helper object was correct.
  - `playmode_scale_value_obj=0x00000000` and
    `playmode_type_value_obj=0x00000000`, so no visible value text objects
    were bound.
  - hidden scale globals had already become `root=6`, `type=5`.
  - slot6/slot7 were already non-default at page open:
    `0x3f080110` / `0x3f280150`.

Revised diagnosis:

- The immediate black-key disable is not a crash and not a key-remap bug.
- It is caused by the direct-tail hook eagerly applying the first observed
  slot6/slot7 values as scale root/type when shifted `[2]` opens.
- Next behavior should gate first observation per slot and only write hidden
  scale globals after the raw slot value changes.

Current behavior candidate:

```text
firmware/op1_246_scale_shift2_direct_tail_change_gated_gbundle.op1
```

Verification:

- Payload range `0x02030000..0x02034e7c` remains inside the verified free LDR
  gap.
- Repacked archive SHA256:
  `941fd7182a0c3b04fa77a6441751286fe47f9025c8a9d7ea0ef2c475e7f9c628`
- Packaged `OP1_vdk.ldr` SHA256:
  `fb1979d7fa243a0a966fe64012720af9d323c23a2827c84dcd71d27562cb9233`
- Payload SHA256:
  `f573f3c6825567cf25b6d6ccd8ae533753a1d0d58524da7aae9780b41360af5c`
- Packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and verified byte-for-byte stock in staged and repacked firmware.

Hardware result:

- The gate fixed shift-open behavior: black keys stayed active until a new
  scale/root was selected.
- The orange knob no longer appeared to affect scale type.
- After extended orange-knob turning and repeated testing, the OP-1 froze.

Revised no-touch/suspicion:

- Do not continue with the exact two-sided first-observation gate until slot7
  is understood better.
- Root gating remains useful.
- The type-side gate is suspect because it both suppressed audible type
  changes and may have contributed to the later freeze.

Replacement behavior candidate:

```text
firmware/op1_246_scale_shift2_root_gated_type_direct_gbundle.op1
```

Purpose:

- Keep root first-observation gating.
- Restore type to the simpler direct slot7 path from the earlier working
  default-tail behavior.

Verification:

- Payload range `0x02030000..0x02034e7c` remains inside the verified free LDR
  gap.
- Repacked archive SHA256:
  `1fdd469f3d9606c8708438ac638c2f882afe6c319457d91372de342736f051ce`
- Packaged `OP1_vdk.ldr` SHA256:
  `8c6a28828d305a895141ee7a3a5a641b6e2b5abefd9d7cb1aaed6782a73e030d`
- Payload SHA256:
  `6f3deeda0fd03b42ac4afa35761c5134d0746fdf6cd20127bcde84379a76240d`
- Packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and verified byte-for-byte stock in staged and repacked firmware.

Hardware result:

- Orange / knob 4 still did not audibly affect type.
- After turning orange far and then turning it back, the OP-1 froze.

Revised no-touch/suspicion:

- The type-side first-observation gate was not enough to explain the orange
  freeze.
- The behavior builds still carried legacy playmode lower-action/event commit
  hooks that call `playmode_refresh_scale_labels_from_singleton` from knob/type
  paths.
- Since that helper family is already known unsafe from the post-refresh UI
  test, keep those legacy hooks stock in the next build and rely on the
  post-refresh source-array driver.

Replacement behavior candidate:

```text
firmware/op1_246_scale_shift2_no_legacy_ui_root_gated_type_direct_gbundle.op1
```

Purpose:

- Keep root first-observation gating and post-refresh direct type writes.
- Leave the legacy playmode control lower-action vtable stock.
- Leave playmode source-3/source-4 event commit hooks stock.

Verification:

- Payload range `0x02030000..0x02034e7c` remains inside the verified free LDR
  gap.
- Repacked archive SHA256:
  `6ed9955c1a0ee76653b2f1668d815151887ba76cd0c0d97f53ffa525b2b64b1f`
- Packaged `OP1_vdk.ldr` SHA256:
  `eca954d3440d43d42f6b112572a33878b49fb43fd2814b4e41c58de8c1f373e1`
- Payload SHA256:
  `6f3deeda0fd03b42ac4afa35761c5134d0746fdf6cd20127bcde84379a76240d`
- Packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and verified byte-for-byte stock in staged and repacked firmware.

Hardware result:

- Booted far enough to switch to `[2]`.
- Holding shift on `[2]` froze with:

```text
SEQSTAT 0x24 : RETX 0x1a54d84
ADDR 0x7fff7ffc : STATUS 0x20000
```

Updated diagnosis:

- This does not prove the `0x01a0dab4` observation point is intrinsically
  unusable.
- The read-only logger made nested `CALL`s and then returned with `RTS` to the
  overwritten stock epilogue. On Blackfin this can clobber the return register.
- Next test should keep the same read-only logger but make the hook reproduce
  the stock epilogue itself and `JUMP (P0)` to the original caller, avoiding
  `RTS` after nested logging calls.

Tail-exit diagnostic candidate:

```text
firmware/op1_246_scale_shift2_post_refresh_aif_p4_tail_probe_gbundle.op1
```

Verification:

- Same logging purpose as the previous P4 AIF probe.
- Payload range `0x02030000..0x02034d64` remains inside the verified free gap.
- Repacked archive SHA256:
  `b5fcf21442759289217baa08ac0f9f896aaa432b717fe7583684f862125a5833`
- Packaged `OP1_vdk.ldr` SHA256:
  `f1fc45c5af27e39049c01b1607ca892689cf387fa5ff0c7a60aab409fe145c21`
- Payload SHA256:
  `7b70e28964787cdcd9535791e55c3b92469e63520112ea0023be2ba4049e1719`
- Packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and verified byte-for-byte stock in staged and repacked firmware.

Hardware result:

- Stable.
- AIF log showed post-refresh source-array slots 6 and 7 changing:

```text
slot6-change previous=0x3f77fff0 current=0x3f800000
slot7-change previous=0x3dfff200 current=0x3d7fe200
```

Revised no-touch rule:

- Do not return from an epilogue hook with `RTS` after nested `CALL`s.
- If `0x01a0dab4` is hooked, the hook must reproduce the stock epilogue and
  tail-jump to the caller with `JUMP (P0)`.
- The post-refresh P4 context itself is usable for read-only logging.

New behavior candidate:

```text
firmware/op1_246_scale_shift2_source_array_post_refresh_direct_tail_gbundle.op1
```

Purpose:

- Retry direct hidden scale/type writes from post-refresh `P4` now that the
  return path is fixed.
- No AIF export hook.

Verification:

- Payload range `0x02030000..0x02034d64` remains inside the verified free gap.
- Repacked archive SHA256:
  `bc278775deb63067a9abbdec5dd5c1f74cd45b116adc59c70854b289640e389d`
- Packaged `OP1_vdk.ldr` SHA256:
  `e0d496010e825e29805fcd999e3eea0149cc93bbf8736c38e32fc93e381ff29b`
- Payload SHA256:
  `7cbd22b01572f4134235f2c2a996e89986da80f7627e6a0e5513628f4b9d748e`
- Packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and verified byte-for-byte stock in staged and repacked firmware.

## 2026-05-21: Orange Churn Can Still Produce `s_note_ons`

Older comparison build:

```text
firmware/op1_246_scale_shift2_direct_tail_default_gbundle.op1
```

Hardware result:

- The build did not freeze the same way as the later gated orange/type
  attempts.
- After turning orange/type a lot, turning it back, and then playing a specific
  key, it crashed with:

```text
..\src\main\ctls\global_controller.cpp:240 !s_note_ons.at(physical_key
0x1919b08
0x19ac2b4
0x19aca14
0x19b6d1e
0x19c2d42
0x1a9c290
0xffa09d3e
```

Interpretation:

- Treat this as a note-on/note-off bookkeeping crash until disproven.
- Do not assume changing the scale or type while notes are active is harmless.
- If a build changes scale/type from the note path or from shifted `[2]`, it
  should make note-off use the exact remapped note produced by the note-on
  event for that physical key.

Current mitigation candidate:

```text
firmware/op1_246_scale_shift2_no_legacy_note_track_gbundle.op1
```

What it does:

- Adds payload tables at `0x02034f00` and `0x02034f20` for the last remapped
  note and validity by physical key.
- Note-on from the normal and shifted note paths stores the final remapped note
  by physical key.
- Note-off loads and clears the stored remapped note before returning to stock
  note-off handling.
- Black-key disabled note-on skip paths still jump directly to stock skip
  returns and do not store phantom notes.
- Legacy playmode control/event hooks remain stock; only the lower hide calls
  are no-oped.

Verification:

- Payload range `0x02030000..0x02035288` remains inside the verified free LDR
  gap.
- Repacked archive SHA256:
  `d73d8064933d5cd18cf57be53762fe3e77e6cad24054403259051bc4200cd0e2`
- Packaged `OP1_vdk.ldr` SHA256:
  `8c9e9abd88af22db6a71d55508e541085542bb23c5dac284a2e6c56507786678`
- Payload SHA256:
  `91c9218d4fe7ad0cec8fd6394179da124d68e108299b052b92ef9a6588d46832`
- Packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and verified byte-for-byte stock in staged and repacked firmware.

Hardware result:

- No crashes.
- Knobs 3/4 both worked.
- Shift-open still eagerly changed scale away from default before any knob was
  turned.

Revised rule:

- Keep the legacy hook route and per-key note tracking as the current behavior
  baseline.
- Fix shift-open eagerness by gating root/slot6 first observation only. Avoid
  gating type/slot7 for now because previous type gating made orange behavior
  harder to interpret.

Root-gated mitigation candidate:

```text
firmware/op1_246_scale_shift2_direct_tail_rootgate_note_track_gbundle.op1
```

What it keeps:

- Working knobs 3/4 route from `direct_tail_note_track`.
- Per-physical-key remapped-note tracking.
- Type/slot7 direct path.

What it changes:

- Source-array slot6 / scale root ignores its first observed raw value and
  writes root only after the raw slot changes.

Verification:

- Payload range `0x02030000..0x02035288` remains inside the verified free LDR
  gap.
- Repacked archive SHA256:
  `b08443bed6cf196e019991836485fbe0afea7e2334e21e437c824f108b6fedbb`
- Packaged `OP1_vdk.ldr` SHA256:
  `62adb1454689d9f5e1f0d51bcf01bd04fa492472a659ef00601d976007f30d5a`
- Payload SHA256:
  `91c9218d4fe7ad0cec8fd6394179da124d68e108299b052b92ef9a6588d46832`
- Packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and verified byte-for-byte stock in staged and repacked firmware.

Hardware result:

- Pressing shift on `[2]` no longer auto-changed the scale.
- Turning white/root made the shifted screen stick even after shift was
  released; keys still played, but the rest of the UI was effectively frozen.
- Orange/type appeared to do nothing and eventually fully froze the OP-1.

Revised rule:

- Do not keep the root-gated post-refresh writer as a baseline. It fixed the
  stale open stamp, but it can wedge the shifted screen lifecycle.
- The post-refresh direct writer is now suspect in both forms:
  - ungated: eagerly writes stale slot6 on shift-open;
  - root-gated: can freeze/wedge after root movement.

Diagnostic replacement candidate:

```text
firmware/op1_246_scale_shift2_legacy_note_track_gbundle.op1
```

What it keeps:

- Legacy knob/event hooks.
- Mode 15 knob-3/knob-4 routing to payload handlers.
- Per-physical-key remapped-note tracking.
- Lower hide no-ops.

What it removes:

- Post-refresh P4 source-array direct writer. Verifier confirms the
  `0x01a0dab4` post-refresh epilogue remains stock.

Verification:

- Payload range `0x02030000..0x02035288` remains inside the verified free LDR
  gap.
- Repacked archive SHA256:
  `27a2fae2c946adcf2c33359dab7dedee7d3eb5c334b95f7a95af33d7a429f454`
- Packaged `OP1_vdk.ldr` SHA256:
  `d947697adba73ffb694bb3a9838fb21c430086ae325b06ae26bc8f7e7c687ff0`
- Payload SHA256:
  `183301e5e6c449713aa8b8913e65c29105fc915ab5ff7ba1773a27ce89f4c282`
- Packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and verified byte-for-byte stock in staged and repacked firmware.

No-touch note:

- Do not remove note-off tracking from future orange/type churn tests unless we
  are deliberately bisecting the `s_note_ons` crash. It is now part of the
  safety baseline for scale/type behavior candidates.

Hardware result:

- Booted, but knobs 3/4 did nothing.

Revised rule:

- Do not use `--skip-playmode-control-event-hooks` as the behavior baseline for
  knob recovery. Leaving those legacy hooks stock appears to make the build
  inert for knobs 3/4.
- For now, keep the older `direct_tail_default` knob route active and treat it
  as the last known route that actually changes audio.

Replacement mitigation candidate:

```text
firmware/op1_246_scale_shift2_direct_tail_note_track_gbundle.op1
```

What it keeps from the working older build:

- Mode 15 knob-3 and knob-4 jump table entries route to the payload.
- Playmode control lower-action vtable points to the payload control handler.
- Playmode source-3/source-4 event commit hooks are active.
- Post-refresh P4 source-array direct writes drive hidden scale/type.

What it adds:

- Per-physical-key remapped-note tracking for note-off safety.

Verification:

- Payload range `0x02030000..0x02035288` remains inside the verified free LDR
  gap.
- Repacked archive SHA256:
  `da3f02a84f436884d43c6e1b12153c4b1ea00047426bfa713f8f48ea2d204c81`
- Packaged `OP1_vdk.ldr` SHA256:
  `ca24812a0007055836e36319cc7ac6e9157327019f27795fb600693cc5250710`
- Payload SHA256:
  `6e10c66507472470353beb6e9185fb81ebf57ee6255774edc5af41b6cf93ede7`
- Packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and verified byte-for-byte stock in staged and repacked firmware.

Relative-baseline mitigation candidate:

```text
firmware/op1_246_scale_shift2_relative_note_track_gbundle.op1
```

Purpose:

- Preserve the direct-tail route that made knobs 3/4 affect audio.
- Avoid the bad behavior where merely opening shifted `[2]` stamps a stale
  non-default scale before a knob has moved.
- Avoid float-to-index absolute interpretation for now. Treat raw knob/source
  values only as ordered movement: above last raw means step up, below last raw
  means step down.

Implementation summary:

- Slot6/root relative helper:
  - first observation stores raw and does not write root;
  - later raw changes step root up/down with wrap;
  - root values remain `0..12`.
- Slot7/type relative helper:
  - first observation stores raw and does not write type;
  - later raw changes step type up/down with wrap;
  - type values remain `0..7`.
- A shifted `[2]` bind/open hook clears only the seen flags so the next observed
  raw value becomes the fresh neutral baseline.

No-touch / caution areas:

- Keep `te-boot.ldr` stock. This candidate was verified both staged and
  repacked against SHA256
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`.
- Keep per-physical-key note tracking unless deliberately bisecting the
  `s_note_ons` crash family.
- Do not return to absolute source-array writes without a new reason. Absolute
  source-array writes are the route most associated with stale shift-open scale
  stamps and shifted-screen lifecycle problems.
- If this build is inert, suspect the reset hook is too hot before suspecting
  the relative-step idea. A continuously firing reset would re-baseline every
  refresh and mask knob movement.

Verification:

- Payload range `0x02030000..0x02035420` remains inside the verified free LDR
  gap.
- Repacked archive SHA256:
  `c66d25f130b3fbd0449ad9dce929ace80d6edd134569c2eb56927ac9451c2a64`
- Packaged `OP1_vdk.ldr` SHA256:
  `6d554d305e60189e081ac284a06f9d7907942c2cbc15bf29a8501289b28de64c`
- Payload SHA256:
  `1c1201ba1b0b503ba2e58274cbdf68b617952711bfc29b944c56a9abdde142bb`
- Packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and verified byte-for-byte stock in staged and repacked firmware.

Expected hardware read:

- Best case: opening shifted `[2]` no longer changes the scale, white knob
  steps root, orange knob steps type, black keys disable only after a
  non-default root/type state is selected, and releasing shift restores normal
  UI behavior.
- If knobs do nothing: next build should move or remove the bind/open baseline
  reset because it may be firing every refresh.
- If opening shifted `[2]` still changes scale: first-observation gating is not
  happening on the path that actually writes root/type; instrument with AIF log
  around relative helper entry and source-array post-refresh dispatch.
- If turning a knob wedges the shifted screen: keep note tracking, but back away
  from post-refresh source-array writes and look for the same direct-tail
  movement signal at a safer commit point.

Hardware result:

- Confirmed good by user: "everything works as expected / hoped."
- Promote
  `firmware/op1_246_scale_shift2_relative_note_track_gbundle.op1`
  to the current known-good behavior baseline.

Important no-touch rule from this success:

- Do not simplify away the relative-baseline source-array driver, the
  shifted-`[2]` baseline reset, the direct-tail knob route, or note-off tracking
  unless deliberately bisecting from a copy of this known-good baseline.
- Future experiments should branch from this artifact/source state and change
  one thing at a time, with `te-boot.ldr` verified stock on every repack.

Visible-value follow-up candidate:

```text
firmware/op1_246_scale_shift2_relative_visible_values_gbundle.op1
```

Purpose:

- Keep the confirmed-good relative scale/type behavior intact.
- Try to make the visible lower values track `scale_root` and `scale_type`.

Implementation:

- Does not call `SVG_FIND` or `SVG_TEXT_SET` from the source-array post-refresh
  driver at `0x01a0dab4`.
- Patches only the later stock playmode helper refresh redraw call
  `0x01a0db7c -> 0x02035480`.
- The payload wrapper:
  - lazily binds `gval` and `dtval` from the live playmode SVG object;
  - writes current root/type names into those two value groups;
  - calls the original stock redraw helper at `0x01a3b4c8`.
- The shifted `[2]` relative-baseline reset also clears cached lower value
  object pointers so each page open can rebind cleanly.

Risk:

- This still invokes SVG text setters from inside playmode refresh, but from the
  stock helper refresh context instead of the earlier unsafe source-array
  context. If this freezes when shifted `[2]` is opened or while turning knobs,
  revert to `op1_246_scale_shift2_relative_note_track_gbundle.op1` as the
  stable baseline.

Verification:

- Payload range `0x02030000..0x02035520` remains inside the verified free LDR
  gap.
- Repacked archive SHA256:
  `45ace79ca7af861178abcbf14f818f3d90dd2dec3994bc32d658afee57989f1a`
- Packaged `OP1_vdk.ldr` SHA256:
  `209b6c494490b8ea55df278ccfff950e3f21d8e4bd85e4708c723066298e4cc8`
- Payload SHA256:
  `59aec619cc202587cfdb8a4ced294746bc3003101ba758a0c40ce4f237ff15c7`
- Packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and verified byte-for-byte stock in staged and repacked firmware.

Hardware result:

- User confirmed the values change.
- TYPE/orange shows major/minor/etc. correctly.
- SCALE/root value changes but showed symbols instead of expected letters.

Interpretation:

- The later playmode refresh text hook is viable enough to update the screen.
- The symptom is localized to root name formatting rather than the display hook
  or knob route. The old root table was 8-byte strided while the working TYPE
  table is 16-byte strided.

Root-name slot-width fix candidate:

```text
firmware/op1_246_scale_shift2_relative_visible_values_root16_gbundle.op1
```

Implementation:

- Adds a new 16-byte padded root-name table at `0x02035600`.
- Changes `scale_root_name` to multiply root index by 16 and return a pointer
  into the new table.
- Leaves the old 8-byte root table inert at `0x02030760` for patch-layout
  stability.
- Keeps the relative source-array audio path, note tracking, and TYPE display
  path unchanged.

Verification:

- Payload range `0x02030000..0x020356d0` remains inside the verified free LDR
  gap.
- Repacked archive SHA256:
  `024d9c999b13581d91a1883ffc8b8e2f18dcb72c150cedb6476478126ed3df85`
- Packaged `OP1_vdk.ldr` SHA256:
  `71f268c20fb02c1cc4873956506cd455af4ea8a57194cb29db631171d2f753f0`
- Payload SHA256:
  `84bbb62b8bdd0272926e2c55789063df5cbdbbe956763a150d63a28a4b38261a`
- Packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and verified byte-for-byte stock in staged and repacked firmware.

## 2026-05-21: Lowercase Root Display Candidate

Hardware result for previous root16 candidate:

- User reported the result looked the same: SCALE still showed symbols. The
  photo showed TYPE rendering correctly as `MAJOR` while SCALE looked like a
  non-letter glyph plus `#`.

Interpretation:

- The slot width was not the only problem.
- The OP-1 text renderer likely expects lowercase ASCII input and renders it in
  the uppercase house style. TYPE already follows this pattern because the
  stored strings are lowercase (`major`, `minor`, etc.).

Lowercase-root display candidate:

```text
firmware/op1_246_scale_shift2_relative_visible_values_rootlower_gbundle.op1
```

Implementation:

- Keeps the 16-byte padded root table at `0x02035600`.
- Changes root display strings from uppercase bytes (`C`, `C#`, etc.) to
  lowercase bytes (`c`, `c#`, etc.).
- Keeps the relative source-array audio path, note tracking, TYPE display path,
  and stock-refresh display hook unchanged.

Verification:

- Payload range `0x02030000..0x020356d0` remains inside the verified free LDR
  gap.
- Repacked archive SHA256:
  `80d0638b53dd561e5e665e0f81d888c123831a57b3eca685d2de1fc4f687e1d2`
- Packaged `OP1_vdk.ldr` SHA256:
  `af2b920f8012458673007f2de2de385a7134fcfcb8418bdf458f0e8ea1e6dad6`
- Payload SHA256:
  `a86d7ac8d28ff87e3235b1d63e99794c4001f3aee2110c815d42ffc3faa51fe5`
- Packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and verified byte-for-byte stock in staged and repacked firmware.

## 2026-05-22: No-Default C-Major Candidate

```text
firmware/op1_246_scale_shift2_no_default_cmajor_gbundle.op1
```

What changed versus `rootlower`:

- Removed the displayed and behavioral `default` root state.
- Root values are now 12 positions: `c, c#, d, d#, e, f, f#, g, g#, a, a#, b`.
- Initial root/type is `c` + `major`.
- Exactly `c major` passes through to stock note behavior, so black keys work.
- Any other selected scale, including `c minor`, disables black keys and remaps
  the OP-1 white keys using the existing full-keyboard range-fit mapper.
- Preserves the shifted `[2]` SCALE/TYPE UI, relative knob behavior, visible
  values, D-major calibration row, and note-off tracking from `rootlower`.

Verification:

- Payload range `0x02030000..0x020356c0` remains inside the verified free LDR
  gap.
- Verifier now checks the C-major pass-through guard.
- Repacked archive SHA256:
  `64def1b84f500dcc5bf72667b8bc992edf030688a6aa5c5a377d0bb1e29802ef`
- Packaged `OP1_vdk.ldr` SHA256:
  `48df298aff0998fb10cd4172738d837eb7021086d7d639fb822be8d0e5794756`
- Payload SHA256:
  `8524db22b35e9a508f95e3e61f4ba6ae119eb8c4e5bb4f4e553fdc14a205006a`
- Packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and verified byte-for-byte stock in staged and repacked firmware.
