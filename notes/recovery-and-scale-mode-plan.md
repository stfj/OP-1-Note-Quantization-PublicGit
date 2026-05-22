# OP-1 Original Firmware Scale Mode Plan

## Baseline

- Official original-hardware firmware target: OP-1 `#246`, downloaded from Teenage Engineering as `firmware/op1_246.op1`.
- Rechecked on 2026-05-19: Teenage Engineering's OP-1 original downloads page still lists `#246` as the newest original-hardware OS. The user confirmed the earlier `#247` mention was mistaken, so keep `#246` as the fixed baseline for this project.
- Local checksum: `c5315218f825f143b415ca554516541898abee843d3a236df0b54c04e1fb13a9`.
- Unpacked firmware directory: `firmware/op1_246`.
- Main application image: `firmware/op1_246/OP1_vdk.ldr`.
- Bootloader image: `firmware/op1_246/te-boot.ldr`.

Do not patch or replace `te-boot.ldr` for this feature. Keep the stock firmware file available as the recovery image.

Crash/no-touch ledger: `notes/crash-and-no-touch-ledger.md`. Update that file whenever hardware testing proves a patch area is crashy, boot-sensitive, or visually destructive.

## Recovery

Use the OP-1 original te-boot menu:

1. Turn the OP-1 off.
2. Hold `COM` while powering on.
3. Keep holding until the `te-boot` menu appears.
4. Choose `1. Upload firmware`.
5. When the OP-1 mounts as a USB disk, copy the known-good stock `.op1` firmware onto it.
6. Eject/unmount cleanly.
7. Press `COM` to install.

If the main app firmware is bad but te-boot still works, this should allow rollback to stock. If te-boot itself is damaged or the device does not reach te-boot, recovery becomes a hardware problem: JTAG/UART/pro repair territory. That is the main reason the custom patch should only touch `OP1_vdk.ldr`.

## Tooling

- `tools/op1repacker`: unpack/repack official `.op1` archives and regenerate the archive CRC.
- `tools/bfin-toolchain/bin/bfin-elf-objdump`: disassembly for Blackfin code.
- `tools/bfin-toolchain-gas/bin/bfin-elf-as`: assembler for reproducible Blackfin patch stubs.
- `tools/parse_bfin_ldr.py`: maps Blackfin LDR blocks and file offsets.
- `tools/extract_bfin_ldr_region.py`: extracts flat memory ranges from the LDR for analysis.
- `tools/find_bfin_immediates.py`: finds immediate-pair xrefs to strings and data addresses.
- `tools/analyze_shift_tune_ui.py`: summarizes the stock shifted-tune vtables, jump table, and strings that are being used as the template for a named scale/type UI.
- `tools/patch_op1_scale_mode.py`: creates an experimental LDR with a hidden scale-remap payload.
- `tools/verify_op1_scale_patch.py`: statically verifies that the experimental LDR contains the expected hook bytes, payload, mode-15 knob/vtable patches, labels, checksummed LDR headers, staged/package display assets, and stock `te-boot.ldr`.
- `tools/repack_op1_preserve_stock.py`: repacks the staged tree while preserving the stock tar member order, raw metadata, and stock LZMA property byte.

## Current Reverse-Engineering Findings

- The OP-1 original firmware uses ADSP-BF524/Blackfin code in `OP1_vdk.ldr`.
- `shared::Keys::note_key_to_sound_note` is very likely at `0x019c3322`.
  - It maps physical note keys to semitone note numbers through a table at `0x018e0c0c`.
  - This is a shared helper, so patching it globally is riskier than patching the synth note-on/note-off path.
- The synth physical-key note-on path calls the key mapper at:
  - `0x019ac542`, then calls `0x019ac0b0` for note-on.
  - `0x019aca0a`, then calls `0x019ac0b0` for a shifted/special note-on variant.
- The note-off path calls the key mapper at:
  - `0x019acdb2`, then calls `0x019ac2f8`.
- The current edit mode getter/setter are:
  - `0x019e9534`: read current edit mode from `0xff907d58`.
  - `0x019e9738`: set current edit mode.
- The core synth/drum play-mode word is at `0xff801038`.
  - Stock `VoiceCtl` drum paths assert `core_playMode == shared::PmDrum` after
    checking this word equals `1`.
  - Stock synth paths assert `core_playMode == shared::PmSynth` after checking
    this word equals `0`.
  - The current synth-only scale build uses this as the drum-mode guard for the
    keyboard remap, shifted-setting-2 source-array driver, lower-value refresh,
    and lower-row hide-call wrappers.
- The current global-scale build leaves the older mode-15 knob-3/4 jump-table
  hooks and playmode control/event hooks stock. The only runtime writer to
  `scale_root` / `scale_type` is the shifted-setting-2 post-refresh source-array
  relative driver, so per-instrument stored knob positions are treated only as
  baselines when the panel opens.
- The follow-up context-rebaseline build also stores the current source-array
  object and slot-base pointer in payload RAM. If either changes, it clears the
  relative slot-6/7 baseline flags before processing the new raw values. This is
  intended to prevent an instrument switch from being mistaken for a knob turn.
- The bulk-rebaseline build adds the playmode refresh object (`P5`) to that
  context and adds a simultaneous-change guard: if both slot6 and slot7 raw
  values change during the same post-refresh pass after both baselines are valid,
  it updates both baselines and skips the scale/type step. This is intended to
  catch a per-instrument source-array reload even when the array object pointers
  stay stable.
- The standard instrument setting screens appear to be edit modes `0`, `1`, `2`, and `3`.
- The existing shifted tune page is edit mode `15`.
  - Its constructor is at `0x019adb68`.
  - It uses the strings `notestune`, `centstune`, `detune notes`, `detune cents`, and `tune.svg`.
  - Its knob handler is at `0x019ada60`.
  - Its mode vtable is at `0x01910184`.
  - It creates a separate SVG/helper singleton at `0x01d0866c`; that helper uses vtable `0x019101cc` and the `tune.svg` asset name at `0x018de248`.
  - Value display is refreshed through helper methods around `0x019add9c` and `0x019ade10`, which bind `tune.svg` group/text ids such as `pmval`, `portval`, `dt`, `dtval`, `g`, and `gval`.
  - The mode-15 knob jump table is at `0x018de1e0`. Entries `0` and `1` are stock playmode/portamento behavior; entries `2` and `3` are unused/return paths in stock `#246`, making them the cleanest current target for scale/type on shifted setting-2.
- The generic shift overlay is edit mode `9`.
  - Its constructor is at `0x019b63d0`.
  - Pressing the physical `SHIFT` key sets edit mode `9` and sets the shift-held byte at `0xff9077f4`.
  - Mode `9` tracks shifted page/button state in the RAM range beginning at `0x01aad4f0`.
  - Its selection/update function around `0x019b65fc` computes shifted target modes.
- The shifted setting-1 path is the mode-9 bitmask table entry at `0x018dea54`, index `0`.
  - Stock `#246` points this entry at `0x019b67a8`.
  - That branch selects mode `0` normally and, when the shift-overlay alternate byte is set, uses the mode/state word captured at `0x01aad4f0` as the target.
  - Mode `8` is stock behavior and appears to be related to the preset browser/controller path, not empty space, so the patch should avoid blanket replacement of the stock dynamic target.
  - The current shifted-setting-2 candidate leaves this table entry stock. Earlier shifted-setting-1 candidates either booted with no visible page or were rejected because shifted setting-1 is needed for normal synth shift controls.
- The stock knob-state table is in `content/op1.db`, not `content/op1_factory.db`.
  - The current generic control IDs `scale` and `type` do not collide with any existing `knobs.id` rows in the stock `#246` `op1.db`.

## Experimental Hidden Remap Payload

Hardware test result on 2026-05-19: failed at boot. Do not install `firmware/op1_246_scale_experimental-repacked.op1` again.

Observed device error:

```text
..\src\db2\Clips.cpp:95 !has_loaded
0x1919b08
0x195cf94
0x19f02f2
0x19f0f08
0x1a9c290
0xffa09d3e
Rev. 00246; 2022/11/09 16:17:00:8.1.1.1.1
```

Most likely cause: the payload was placed in the stock LDR zero-fill block at `0x01aa7078-0x01dfff34`. That block is BSS/global state that must boot as zero, not free space. Stock code has direct xrefs to `0x01aa7360` and `0x01aa7364`, which are inside the payload range. The failure expression `!has_loaded` is consistent with a startup boolean/global being nonzero before the DB/clip loader expects it.

Resolved in the next candidate by moving the payload to `0x02030000`, inside the LDR gap `0x02025800..0x02040000`, and by preserving the original `0x01aa7078` zero-fill/BSS block.

Hardware test result on 2026-05-19: `firmware/op1_246_scale_gap_experimental.op1` installed with the expected duration but failed during boot. Do not install it again.

Observed device error:

```text
SEQSTAT 0x24 : RETX 0x1a3bac8
ADDR 0XC - STATUS Ox28000
0xffa00424
0xffa035a8
0x2030958
0x20308d4
0x2030338
0x203024e
0x19670be
0x19f05f6
0x19f0f08
0x1a9c290
0xffa09d3e
Rev. 00246 2022/11/09 1617:00; 8.1.11.1
```

Mapped stack:

- `0x0203024e`: returned from the experimental mode-23 constructor in the mode-registration wrapper.
- `0x02030338`: returned from the constructor-time `scale_update_helper_values` call.
- `0x020308d4`: returned from `scale_helper_constructor`.
- `0x02030958`: returned from the stock SVG/helper asset loader call.
- `RETX 0x01a3bac8` with `ADDR 0xC`: stock helper code was writing through a null object/base pointer during boot-time mode registration.

Hardware test result on 2026-05-19: `firmware/op1_246_scale_gap_no_boot_helper.op1` booted successfully, but shifted setting-1 showed no visible page. Do not install it again unless deliberately reproducing that blank-page behavior.

Most likely cause: the no-boot-helper candidate avoided the previous boot crash by deferring helper construction, but that also left the experimental edit mode without a registered display helper. A second concrete bug was found in the helper constructor: stock code passes the helper object pointer in `R0` before calling the SVG asset loader at `0x01a3bab0`; the experimental constructor accidentally left `R0 = 1`, explaining the earlier `ADDR 0xC` trap.

Resolved in the helper-fix candidate by:

- restoring constructor-time `scale_update_helper_values`;
- setting `R0 = scale_helper_object` before the stock SVG loader call;
- adding stock-style lifecycle registration nodes for the scale mode and helper;
- replacing the copied stock mode-15 lifecycle with a custom scale lifecycle so the stock tune lifecycle cannot overwrite the custom scale vtable.

Hardware test result on 2026-05-19: `firmware/op1_246_scale_ui_helper_fix.op1` crashed in the scale helper bind/refresh path. Do not install it again.

Observed device error:

```text
SEQSTAT 0x24 : RETX 0x1dfb7c4
ADDR 0x7fffffff : STATUS 0x1ba33f0
0xffa00424
0xffa035a8
0x2030a4c
0x2030b82
0x1a3ba88
0x19f07d6
0x19f0f08
0x1a9c290
0xffa09d3e
```

Mapped stack:

- `0x02030b82`: returned from `scale_helper_refresh_text` inside the scale helper bind method.
- `0x02030a4c`: returned from the stock global display redraw call at the end of `scale_helper_refresh_text`.
- `0x01a3ba88`: inside the stock SVG/display object traversal.

Most likely cause: the value-text refresh path reentered the stock global redraw traversal while the helper bind traversal was already running. The refresh routine also reused `R5` for the root value, while the stock shifted-tune refresh keeps the helper object pointer there for the redraw call.

Resolved in the later shifted-setting-2 candidate by abandoning the separate mode-23/helper route and extending stock mode `15` instead.

Current built artifacts:

- Source: `scratch/op1_scale_patch.S`
- Binary payload: `scratch/op1_scale_patch_vtable3c_probe_gbundle.bin`
- Experimental LDR only:
  `scratch/OP1_vdk_scale_shift2_vtable3c_probe_gbundle.ldr`
- Staged unpacked firmware tree:
  `firmware/op1_246_scale_shift2_vtable3c_probe_gbundle`
- Repacked experimental firmware archive:
  `firmware/op1_246_scale_shift2_vtable3c_probe_gbundle.op1`
- Archive SHA256:
  `d1e6512744979972380374c05ead97c9bb8e8886bb5a20674d6fa4d94223b4ec`

Current candidate notes:

- `firmware/op1_246_scale_shift2_activation_remap_gbundle.op1` booted, but
  while holding shift on `[2]`, the first two knobs still controlled stock
  playmode/portamento. Treat the direct active-lane selector wrapper as
  boot-safe but inert for live shifted `[2]` knob turns.
- `firmware/op1_246_scale_shift2_top_vtable_probe_gbundle.op1` patches the top
  playmode/portamento vtable action slots at `0x019110f0`, `0x019110f8`,
  `0x0190fdb0`, and `0x0190fdb8`. While shifted or in edit mode `15`, the
  wrappers fixed-stamp hidden scale root to `C` and type to `minor`, then
  tail-jump to stock. This is a diagnostic to test whether live shifted `[2]`
  knob turns reach the top control objects; visible values may remain stock.
- Hardware result: `firmware/op1_246_scale_shift2_top_vtable_probe_gbundle.op1`
  booted, but the first two shifted `[2]` knobs continued to control only
  stock playmode/portamento and did not stamp hidden scale/type state. Treat
  those top-vtable slots as boot-safe but inert for this route.
- `firmware/op1_246_scale_shift2_mode15_commit_gbundle.op1` patches the stock
  mode-15 playmode/portamento generic-value commit calls at `0x019ada8a` and
  `0x019adafe`. The wrappers call stock commit first, then fixed-stamp hidden
  scale state.
- Hardware result: `firmware/op1_246_scale_shift2_mode15_commit_gbundle.op1`
  booted, but behaved no differently than the previous attempt and did not
  stamp hidden scale/type state. Treat the mode-15 generic-commit route as
  boot-safe but inert for the visible shifted `[2]` knobs.
- `firmware/op1_246_scale_shift2_getter_probe_gbundle.op1` patches the
  playmode-page value getter return points at `0x01a0d0c4` and `0x01a0d0f4`,
  inside the `0x01a0d050` case dispatcher.
- Hardware result: `firmware/op1_246_scale_shift2_getter_probe_gbundle.op1`
  booted, but behaved no differently than the previous attempt and did not
  stamp hidden scale/type state. Treat the playmode getter-return route as
  boot-safe but inert for shifted `[2]`.
- `firmware/op1_246_scale_shift2_vtable3c_probe_gbundle.op1` patched the
  playmode control vtable word at `0x01911208` from stock `0x01a0ef9c` to
  payload `0x02032900`. Hardware result: boot-safe but inert.
- `firmware/op1_246_scale_shift2_indirect_unfiltered_probe_gbundle.op1`
  patched the six later playmode event-loop indirect-call setup sites to the
  broad D/minor stamp wrapper at `0x02032a00`. Hardware result: boot-safe but
  inert.
- `firmware/op1_246_scale_shift2_indirect_all_unfiltered_probe_gbundle.op1`
  patches all eight matching playmode event-loop indirect-call setup sites,
  adding the earlier `0x01a0d42a` and `0x01a0d44a` sites to the six-site probe.
  Hardware result: boot-safe but inert for observable shifted `[2]` knob turns.
- `firmware/op1_246_scale_shift2_refresh_global_poll_gbundle.op1` uses the
  proven-live shifted `[2]` refresh hook at `0x01a0dafa`/`0x01a0db46` and
  payload `0x02032b00` to poll global input-state words
  `0x018c1870..0x018c1894`. Hardware result: booted, then crashed with
  corrupted screen colors, a high-pitched tone, and a freeze as soon as shift
  was pressed on `[2]`. Do not install it again.
- `firmware/op1_246_scale_shift2_refresh_counter_poll_gbundle.op1` replaces
  that unsafe helper-call shape with a tail-return wrapper at `0x02032d80` that
  watches only `0x018c188c` and `0x018c1890`. Hardware result: boot-safe but
  inert; no visible or audio changes from knobs 1-4.
- `firmware/op1_246_scale_shift2_refresh_loop_counter_poll_gbundle.op1` keeps
  the same tail-return refresh-hook shape, but watches the two event-loop
  counters that stock code increments directly, `0x018c187c` and `0x018c1884`.
  Hardware result: boot-safe but inert; no visible or audio changes from
  knobs 1-4.
- `firmware/op1_246_scale_shift2_refresh_event_value_poll_gbundle.op1` keeps
  the same tail-return refresh-hook shape, but watches only the stock
  event-value word `0x018c1880` behind the generic shift-held byte. Hardware
  result: boot-safe but inert; no visible or audio changes from knobs 1-4.
- `firmware/op1_246_scale_shift2_refresh_event_value_mode15_poll_gbundle.op1`
  keeps the same one-word event-value poll, but gates it on current edit mode
  `15` instead of the generic shift-held byte. This is the current pending
  hardware-test candidate.

Hardware test result on 2026-05-19: `firmware/op1_246_scale_shift2_tune_ext.op1` hung on the loading screen with no error code. Do not install it again. Most likely cause: patching the stock tune helper bind/refresh vtable made code run during boot/display registration and stall before the crash reporter showed a code.

Hardware test result on 2026-05-19: `firmware/op1_246_scale_shift2_knob_only.op1` booted, and shifted setting-2 still showed only playmode and portamento. That build is boot-safe but incomplete visually.

Hardware test result on 2026-05-19: `firmware/op1_246_scale_shift2_visible.op1` froze on boot with no error message. Do not install it again. Most likely cause: calling custom payload code from the stock tune bind path is unsafe during boot/display setup.

Hardware test result on 2026-05-19: `firmware/op1_246_scale_shift2_unhide_only.op1` booted, but shifted setting-2 still showed only playmode and portamento. This confirms that no-oping the stock lower-slot delete calls is boot-safe, but not enough to make the lower slots visible.

Hardware test result on 2026-05-19: `firmware/op1_246_scale_shift2_static_svg.op1` booted enough to inspect shifted setting-2, but still showed only playmode and portamento. This strongly suggests the visible shifted-setting-2 asset is `playmode.svg`, not `tune.svg`.

Hardware test result on 2026-05-19: `firmware/op1_246_scale_shift2_playmode_static_svg.op1` booted, but the normal setting-2 page was visually broken and holding shift no longer brought up the playmode/portamento overlay. Do not install it again. Most likely cause: restructuring `playmode.svg` broke assumptions in the stock renderer/bind path, even though the XML was parseable.

Hardware test result on 2026-05-19: `firmware/op1_246_scale_shift2_event_classifier_safe_gbundle.op1` froze on boot with no error message. Do not install it again. Most likely cause: the shifted playmode event classifier call at `0x01a0d338` is too early or convention-sensitive to wrap safely. Leave that call stock for now.

The previous archives `firmware/op1_246_scale_experimental-repacked.op1`, `firmware/op1_246_scale_gap_experimental.op1`, `firmware/op1_246_scale_gap_no_boot_helper.op1`, `firmware/op1_246_scale_ui_helper_fix.op1`, `firmware/op1_246_scale_ui_refresh_fix.op1`, `firmware/op1_246_scale_shift1_route_fix.op1`, `firmware/op1_246_scale_shift2_tune_ext.op1`, `firmware/op1_246_scale_shift2_knob_only.op1`, `firmware/op1_246_scale_shift2_visible.op1`, `firmware/op1_246_scale_shift2_unhide_only.op1`, `firmware/op1_246_scale_shift2_static_svg.op1`, `firmware/op1_246_scale_shift2_playmode_static_svg.op1`, `firmware/op1_246_scale_shift2_playmode_bind_refresh.op1`, `firmware/op1_246_scale_shift2_playmode_bind_only.op1`, `firmware/op1_246_scale_shift2_dispatch_probe.op1`, `firmware/op1_246_scale_shift2_handler_probe_gbundle.op1`, `firmware/op1_246_scale_shift2_playmode_call_probe_gbundle.op1`, `firmware/op1_246_scale_shift2_indirect_event_probe_gbundle.op1`, `firmware/op1_246_scale_shift2_refresh_value_probe_gbundle.op1`, `firmware/op1_246_scale_shift2_refresh_fixed_probe_gbundle.op1`, `firmware/op1_246_scale_shift2_refresh_nogate_value_probe_gbundle.op1`, `firmware/op1_246_scale_shift2_lower_dispatch_probe_gbundle.op1`, `firmware/op1_246_scale_shift2_event_classifier_probe_gbundle.op1`, `firmware/op1_246_scale_shift2_event_classifier_safe_gbundle.op1`, `firmware/op1_246_scale_shift2_vtable_adjusted_probe_gbundle.op1`, `firmware/op1_246_scale_shift2_refresh_delta_proxy_gbundle.op1`, `firmware/op1_246_scale_shift2_top_vtable_probe_gbundle.op1`, `firmware/op1_246_scale_shift2_mode15_commit_gbundle.op1`, `firmware/op1_246_scale_shift2_getter_probe_gbundle.op1`, `firmware/op1_246_scale_shift2_vtable3c_probe_gbundle.op1`, `firmware/op1_246_scale_shift2_indirect_unfiltered_probe_gbundle.op1`, `firmware/op1_246_scale_shift2_indirect_all_unfiltered_probe_gbundle.op1`, `firmware/op1_246_scale_shift2_refresh_global_poll_gbundle.op1`, `firmware/op1_246_scale_shift2_refresh_counter_poll_gbundle.op1`, `firmware/op1_246_scale_shift2_refresh_loop_counter_poll_gbundle.op1`, and `firmware/op1_246_scale_shift2_refresh_event_value_poll_gbundle.op1` are failed, incomplete, inert, unsafe, or superseded hardware-test artifacts and should not be installed again unless deliberately reproducing that behavior. The current pending hardware-test candidate is `firmware/op1_246_scale_shift2_refresh_event_value_mode15_poll_gbundle.op1`.

Payload layout:

- Payload base: `0x02030000`
- Wrapper entry: `0x02030000`
- White-key index table: `0x02030100`
- Scale interval table: `0x02030110`
- `scale_root` byte: `0x02030180`
- `scale_type` byte: `0x02030181`
- Scale tune value init flag: `0x02030580`
- Scale tune root generic value storage: `0x0203058c`
- Scale tune type generic value storage: `0x020305ac`
- Root name table: `0x02030760`
- Type name table: `0x020307d0`
- Mode-15 knob-3/root branch: `0x02030c70`
- Mode-15 knob-4/type branch: `0x02030cd0`
- Scale tune value initializer: `0x02030d30`
- Stock helper refresh bridge: `0x02030f70`
- Stock helper bind extension: `0x02030e30`
- Scale/type text refresh helper: `0x02030fc0`
- Mode-15 direct handler root probe: `0x02031c00`
- Mode-15 direct handler type probe: `0x02031c30`
- Playmode indirect event probe: `0x02031d80`
- Playmode lower dispatch root/type probes:
  `0x02031f20`, `0x02031f40`, `0x02031f60`, `0x02031f80`
- Playmode event-classifier probe: `0x02032000`
- Playmode adjusted-control diagnostic handler: `0x02032100`
- Playmode refresh delta-proxy root/type handlers: `0x02032200`,
  `0x02032280`
- Playmode refresh delta baselines: `0x02030190`, `0x02030194`
- Playmode active-lane remap diagnostic: `0x02032300`
- Playmode top vtable action diagnostics:
  `0x02032400`, `0x02032480`, `0x02032500`, `0x02032580`
- Mode-15 generic-commit diagnostics:
  `0x02032600`, `0x02032680`
- Playmode getter-return diagnostics:
  `0x02032700`, `0x02032780`
- Playmode vtable `+0x3c` lifecycle/activation diagnostic:
  `0x02032900`
- Playmode refresh counter-poll diagnostic:
  `0x02032d80`
- Playmode refresh loop-counter poll diagnostic:
  `0x02032e80`
- Playmode refresh event-value poll diagnostic:
  `0x02032f80`

The LDR patcher now inserts a new payload block:

- current candidate payload block: `0x02030000..0x02033018`, `0x3018` bytes;
- inserted before the stock `0x02040000` fill block;
- does not overlap any stock LDR load/fill block;
- leaves the old `0x01aa7078` zero-fill/BSS block intact.

It also updates the first ignored stream-length block and verifies every BF52x block-header checksum.

The three original calls to `note_key_to_sound_note` now point at the wrapper in the experimental LDR:

- `0x019ac542`: `CALL 0x02030000`
- `0x019aca0a`: `CALL 0x02030000`
- `0x019acdb2`: `CALL 0x02030000`

The wrapper calls the original mapper at `0x019c3322`. If `scale_root == 0`, it returns the stock note unchanged. If `scale_root` is outside the valid `1..12` root range, it also returns the stock note unchanged as a safety clamp. If `scale_root` is valid and non-zero, white-key notes are remapped through an 8-type scale table. Black-key semitones return a disabled sentinel; the wrapper skips the downstream note-on calls for those keys. Note-off calls pass through with the original stock note to reduce the risk of stuck notes if a scale is changed while a key is held.

The current shifted-setting-2 UI route patches:

- `0x018de1e8`: mode-15 knob-table entry `2` now points to `0x02030c70` and writes `scale_root`.
- `0x018de1ec`: mode-15 knob-table entry `3` now points to `0x02030cd0` and writes `scale_type`.

The superseded playmode getter-return diagnostic patched:

- `0x01a0d0c4`: after stock case-0 getter returns, bridge to `0x02032700`;
- `0x01a0d0f4`: after stock case-1 getter returns, bridge to `0x02032780`.

These wrappers preserve the getter's `R0` return value, update hidden
scale/type state, re-emit the replaced `R1 = [P4]` and `CC = R1 == 0`
instructions, then return to the stock case flow.

The superseded playmode vtable `+0x3c` diagnostic patched:

- `0x01911208`: playmode control vtable `+0x3c`, stock `0x01a0ef9c`,
  now points to `0x02032900`.

That wrapper saved/restored `R0`, `R1`, `R2`, and `P1`; checked edit mode `15`
or shift-held state; fixed-stamped hidden state to D/minor if active; then
tail-jumped to stock `0x01a0ef9c`. The current candidate leaves this vtable
entry stock.

The current candidate deliberately leaves these stock:

- `0x019670ba`: stock mode registration call remains `02 e3 57 35`.
- `0x019b66a6`: stock mode-9 high-mask route remains `0f 30 09 64`.
- `0x018dea54`: shifted-setting-1 mode-9 table entry remains `0x019b67a8`.
- `0x019101e8`: stock tune-helper refresh vtable target remains `0x019add9c`.
- `0x019101f0`: stock tune-helper bind vtable target remains `0x019ade10`.

It also patches only lower-slot hide sequences inside the stock tune and playmode bind routines:

- `0x019ade72`, `0x019ade7e`, `0x019ade8a`, `0x019ade96`: stock lower-slot hide calls are replaced with two `NOP`s each.
- `0x01a0d9a2`: stock `playmode.svg` `dt` hide call remains stock; hardware testing showed no-oping it breaks the setting-2 display route.
- `0x01a0d9ac`, `0x01a0d9b6`, `0x01a0d9c0`: stock `playmode.svg` lower-slot hide calls for `dtval`, `g`, and `gval` are replaced with two `NOP`s each in the current display-label candidates.
- No payload code runs from any stock bind function in the current candidate.

Mode `15` now exposes scale/type as the latter two shifted-setting-2 controls:

- knob/control `2`: writes `scale_root` as `0..12`, where `0` means default and `1..12` mean `C..B`.
- knob/control `3`: writes `scale_type` as `0..7`, using the current scale table order.
- root display names: `default`, `C`, `C#`, `D`, `D#`, `E`, `F`, `F#`, `G`, `G#`, `A`, `A#`, `B`.
- type display names: `major`, `minor`, `mixolydian`, `dorian`, `phrygian`, `lydian`, `locrian`, `harmonic minor`.

This playmode-code-unhide candidate keeps `content/display/playmode.svg` byte-for-byte stock and avoids the SVG restructuring that broke the normal setting-2 page. The only new behavior versus unhide-only is in `OP1_vdk.ldr`: the actual `playmode.svg` helper bind routine no longer hides three lower groups.

The patcher now refuses to patch if the stock `#246` bytes at the hook points do not match the expected values. This keeps the project pinned to the confirmed original-hardware baseline instead of force-patching unknown offsets.

Verifier command for the older playmode-code-unhide candidate:

```sh
python3 tools/verify_op1_scale_patch.py firmware/op1_246_scale_shift2_playmode_code_unhide/OP1_vdk.ldr --payload scratch/op1_scale_patch.bin --stock-ldr firmware/op1_246/OP1_vdk.ldr --stock-te-boot firmware/op1_246/te-boot.ldr --firmware-dir firmware/op1_246_scale_shift2_playmode_code_unhide --archive firmware/op1_246_scale_shift2_playmode_code_unhide.op1
```

Current verifier result:

- verifies 801 LDR block headers;
- verifies the first stream-length block;
- verifies the payload range `0x02030000..0x02031050` does not overlap stock LDR load/fill blocks;
- verifies the payload bytes at `0x02030000`;
- verifies the old `0x01aa7360` BSS probe remains zero-fill;
- verifies black-key disabled sentinel logic, skipped note-on return addresses, note-off passthrough, and wrapper register restore;
- verifies the three note-mapper call sites;
- verifies the mode-registration call at `0x019670ba` remains stock;
- verifies the mode-9 high-mask route and shifted-setting-1 table entry remain stock;
- verifies mode-15 knob entries `2` and `3` point to the scale root/type branches;
- verifies the mode-15 helper refresh/bind vtable targets remain stock;
- verifies all four mode-15 bind lower-slot hide calls are no-ops and do not call payload code;
- verifies three playmode bind lower-slot hide calls are no-ops and do not call payload code;
- verifies the initial scale tune value flag;
- verifies the invalid-root safety clamp;
- verifies the white-key degree table and scale interval table bytes;
- verifies that the table semantics map stock white-key semitones to consecutive scale degrees while keeping black-key semitones marked disabled;
- verifies the root/type name table bytes and decoded names;
- verifies staged and repacked `scale.svg` includes the helper ids required by the current SVG binding path;
- one-off archive check verifies repacked `playmode.svg` is byte-for-byte stock;
- verifies staged and repacked `te-boot.ldr` bytes match stock exactly;
- notes that shifted-setting-1 and mode registration remain stock.

Repacked archive checks:

- `firmware/op1_246_scale_shift2_playmode_code_unhide.op1` size: `13053771` bytes;
- SHA256: `586ec48d191d21926a430a428f7c0f36936df3e2cfcef84e553224a285cc3798`;
- CRC header matches compressed payload CRC: `0xaecac4e2`;
- LZMA header uses stock properties: `5d00008000ffffffffffffffff`;
- stock tar member order and metadata are preserved except for the added `content/display/scale.svg` and the larger `OP1_vdk.ldr`;
- payload SHA256: `b2696d56d674684efa95738a09e9e9d75f60742f77a681276a7c3d7834058971`;
- packaged `OP1_vdk.ldr` SHA256: `66b96f8c8807332443759fb3cc37f68d5a45cab78a92ed7b5f2c78525cef56aa`, matching `scratch/OP1_vdk_scale_shift2_playmode_code_unhide.ldr`;
- packaged `playmode.svg` SHA256: `0271bdac6bb6e9fda0ea90530788feda885eb6ed5200bb1229dac9a40b86a912`, matching stock `firmware/op1_246/content/display/playmode.svg`;
- packaged `te-boot.ldr` SHA256: `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`, matching stock `firmware/op1_246/te-boot.ldr`.
- staged and packaged `scale.svg` includes the helper ids `dt`, `dtval`, `g`, `gval`, `pm`, `pmval`, `port`, and `portval`.

## Current Candidate: Playmode Bind/Refresh

Hardware test result on 2026-05-19: `firmware/op1_246_scale_shift2_playmode_code_unhide.op1` booted and preserved the normal setting-2 envelope behavior. Holding shift on setting-2 showed `playmode`, `portamento`, stock `g-bend`, and a fourth blank lower line, but the lower values were stock leftovers and did not visibly change.

New install candidate built after that result:

- archive: `firmware/op1_246_scale_shift2_playmode_bind_refresh.op1`
- staged tree: `firmware/op1_246_scale_shift2_playmode_bind_refresh`
- LDR: `scratch/OP1_vdk_scale_shift2_playmode_bind_refresh.ldr`

New behavior versus `playmode_code_unhide`:

- hooks the `playmode.svg` bind routine at `0x01a0d9ac` to bind stock lower groups as `scale`/`type`;
- leaves the remaining lower hide calls at `0x01a0d9b6` and `0x01a0d9c0` as no-ops;
- patches the playmode helper refresh vtable entry at `0x019111b0` from stock `0x01a0dad8` to payload wrapper `0x02031260`;
- the wrapper calls stock refresh first, then updates the lower value objects from the shared `scale_root` and `scale_type` globals;
- keeps `content/display/playmode.svg` byte-for-byte stock.

Verifier command:

```sh
python3 tools/verify_op1_scale_patch.py firmware/op1_246_scale_shift2_playmode_bind_refresh/OP1_vdk.ldr --payload scratch/op1_scale_patch.bin --stock-ldr firmware/op1_246/OP1_vdk.ldr --stock-te-boot firmware/op1_246/te-boot.ldr --firmware-dir firmware/op1_246_scale_shift2_playmode_bind_refresh --archive firmware/op1_246_scale_shift2_playmode_bind_refresh.op1
```

Verifier result:

- verifies payload range `0x02030000..0x02031290` is inside the known free LDR gap and does not overlap stock load/fill blocks;
- verifies the three note-mapper call hooks and the black-key disabled sentinel path;
- verifies mode-15 knob table entries `2` and `3` point to the scale root/type branches;
- verifies mode-15 helper refresh/bind vtable targets remain stock;
- verifies playmode bind lower-slot hook and playmode helper refresh vtable hook;
- verifies archive CRC/decompression and staged/repacked `OP1_vdk.ldr` bytes;
- verifies staged and repacked `te-boot.ldr` match stock exactly;
- one-off archive check verifies repacked `content/display/playmode.svg` matches stock exactly.

Repacked archive checks:

- `firmware/op1_246_scale_shift2_playmode_bind_refresh.op1` size: `13053832` bytes;
- archive SHA256: `97e7fb8eef887848c1ede1323f0a2d5c629331f9d21675b9f6f0d7fdb63ee0e1`;
- CRC header matches compressed payload CRC: `0x82ec1e1a`;
- payload SHA256: `3ca01f2ca890f293166caf24c75d6de0e9037c5106e9c25cba9decfb97d3837a`;
- packaged `OP1_vdk.ldr` SHA256: `7ca4dcff280a54d890b631fda8d33a619c4f6e13b76ad6494eda1b4d1fdc938e`;
- packaged `playmode.svg` SHA256: `0271bdac6bb6e9fda0ea90530788feda885eb6ed5200bb1229dac9a40b86a912`, matching stock;
- packaged `te-boot.ldr` SHA256: `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`, matching stock.

Hardware test result on 2026-05-19: `firmware/op1_246_scale_shift2_top_proxy.op1` booted, but the user reported the same experience as the previous build: no visible screen change and no note/scale/audio change. This makes the mode-15 top-proxy table entries `0x018de1e0 -> 0x02031600` and `0x018de1e4 -> 0x02031620` boot-safe but inert for the visible shifted-setting-2 controls.

Hardware test result on 2026-05-19: `firmware/op1_246_scale_shift2_playmode_bind_refresh.op1` froze on boot with no error. Most likely cause is the playmode helper refresh vtable hook at `0x019111b0`; do not install this build again unless deliberately reproducing that freeze.

## Current Candidate: Playmode Bind Only

New install candidate after the `bind_refresh` boot freeze:

- archive: `firmware/op1_246_scale_shift2_playmode_bind_only.op1`
- staged tree: `firmware/op1_246_scale_shift2_playmode_bind_only`
- LDR: `scratch/OP1_vdk_scale_shift2_playmode_bind_only.ldr`

This candidate keeps the playmode helper refresh vtable stock again:

- stock word at `0x019111b0` remains `0x01a0dad8`;
- the playmode bind hook at `0x01a0d9ac` still binds stock lower groups as `scale`/`type`;
- the remaining lower hide calls at `0x01a0d9b6` and `0x01a0d9c0` remain no-ops;
- mode-15 knob branches still call the playmode value updater directly after changing `scale_root` / `scale_type`;
- `content/display/playmode.svg` remains byte-for-byte stock.

Verifier command:

```sh
python3 tools/verify_op1_scale_patch.py firmware/op1_246_scale_shift2_playmode_bind_only/OP1_vdk.ldr --payload scratch/op1_scale_patch.bin --stock-ldr firmware/op1_246/OP1_vdk.ldr --stock-te-boot firmware/op1_246/te-boot.ldr --firmware-dir firmware/op1_246_scale_shift2_playmode_bind_only --archive firmware/op1_246_scale_shift2_playmode_bind_only.op1
```

Verifier result:

- verifies payload range `0x02030000..0x02031290` is inside the known free LDR gap and does not overlap stock load/fill blocks;
- verifies note hooks, black-key disabled sentinel, skipped note-on return addresses, note-off passthrough, and register restore;
- verifies mode-15 knob table entries `2` and `3` point to the scale root/type branches;
- verifies mode-15 helper refresh/bind vtable targets remain stock;
- verifies playmode helper refresh vtable target remains stock at `0x01a0dad8`;
- verifies the playmode bind lower-slot hook and the remaining lower hide no-ops;
- verifies archive CRC/decompression and staged/repacked `OP1_vdk.ldr` bytes;
- verifies staged and repacked `te-boot.ldr` match stock exactly;
- one-off archive check verifies repacked `content/display/playmode.svg` matches stock exactly.

Repacked archive checks:

- `firmware/op1_246_scale_shift2_playmode_bind_only.op1` size: `13053778` bytes;
- archive SHA256: `1b3cc271727773c638594b0b9150a2a274b5a55e46c2310495913a9a44dbe386`;
- CRC header matches compressed payload CRC: `0xe7380d80`;
- payload SHA256: `3ca01f2ca890f293166caf24c75d6de0e9037c5106e9c25cba9decfb97d3837a`;
- packaged `OP1_vdk.ldr` SHA256: `22d192ed56a726c7dae30d874aee800c67029d43ff715e05f7be80f9cb16440e`;
- packaged `playmode.svg` SHA256: `0271bdac6bb6e9fda0ea90530788feda885eb6ed5200bb1229dac9a40b86a912`, matching stock;
- packaged `te-boot.ldr` SHA256: `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`, matching stock.

Hardware test result on 2026-05-19: `firmware/op1_246_scale_shift2_playmode_bind_only.op1` froze on boot before showing error codes. This strongly suggests that even a single payload call from inside the stock `playmode.svg` bind routine is unsafe during boot/display setup. Do not install this build again unless deliberately reproducing that freeze.

## Current Candidate: No Helper Hooks

New install candidate after the `bind_only` boot freeze:

- archive: `firmware/op1_246_scale_shift2_no_helper_hooks.op1`
- staged tree: `firmware/op1_246_scale_shift2_no_helper_hooks`
- LDR: `scratch/OP1_vdk_scale_shift2_no_helper_hooks.ldr`

This candidate removes all playmode-helper payload calls:

- `0x01a0d9a2`, `0x01a0d9ac`, `0x01a0d9b6`, and `0x01a0d9c0` are all simple `NOP` replacements for the lower-slot hide calls;
- playmode helper refresh vtable target at `0x019111b0` remains stock `0x01a0dad8`;
- mode-15 helper refresh/bind vtable targets remain stock;
- `content/display/playmode.svg` remains byte-for-byte stock;
- `te-boot.ldr` remains byte-for-byte stock.

Verifier command:

```sh
python3 tools/verify_op1_scale_patch.py firmware/op1_246_scale_shift2_no_helper_hooks/OP1_vdk.ldr --payload scratch/op1_scale_patch.bin --stock-ldr firmware/op1_246/OP1_vdk.ldr --stock-te-boot firmware/op1_246/te-boot.ldr --firmware-dir firmware/op1_246_scale_shift2_no_helper_hooks --archive firmware/op1_246_scale_shift2_no_helper_hooks.op1
```

Verifier result:

- verifies payload range `0x02030000..0x02031290` is inside the known free LDR gap and does not overlap stock load/fill blocks;
- verifies note hooks, black-key disabled sentinel, skipped note-on return addresses, note-off passthrough, and register restore;
- verifies mode-15 knob table entries `2` and `3` point to the scale root/type branches;
- verifies mode-15 helper refresh/bind vtable targets remain stock;
- verifies playmode helper refresh vtable target remains stock at `0x01a0dad8`;
- verifies all three playmode bind lower-slot hide calls are NOPs with no payload call;
- verifies staged and repacked `content/display/playmode.svg` match stock exactly;
- verifies staged and repacked `te-boot.ldr` match stock exactly.

Repacked archive checks:

- `firmware/op1_246_scale_shift2_no_helper_hooks.op1` size: `13053718` bytes;
- archive SHA256: `c10be78fbc9dd94d979a8f1348d153b56636172e3580a7e1f17317f4b55d520e`;
- CRC header matches compressed payload CRC: `0x1bf1aa37`;
- LZMA header uses stock properties: `5d00008000ffffffffffffffff`;
- payload SHA256: `3ca01f2ca890f293166caf24c75d6de0e9037c5106e9c25cba9decfb97d3837a`;
- packaged `OP1_vdk.ldr` SHA256: `5d0895faebaf310689d602f822840d33c2153b19d174616dc3a70d5639546457`;
- packaged `playmode.svg` SHA256: `0271bdac6bb6e9fda0ea90530788feda885eb6ed5200bb1229dac9a40b86a912`, matching stock;
- packaged `te-boot.ldr` SHA256: `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`, matching stock.

Hardware test result on 2026-05-19: `firmware/op1_246_scale_shift2_no_helper_hooks.op1` booted and showed the same shifted setting-2 screen shape as `playmode_code_unhide`, but the latter knobs still did not modify the lower values. This confirms the patched mode-15 knob table entries are boot-safe but are not the live knob dispatch path for the visible shifted setting-2 `playmode.svg` overlay.

## Current Candidate: Playmode Control Vtable

New install candidate after the `no_helper_hooks` hardware result:

- archive: `firmware/op1_246_scale_shift2_control_vtable.op1`
- staged tree: `firmware/op1_246_scale_shift2_control_vtable`
- LDR: `scratch/OP1_vdk_scale_shift2_control_vtable.ldr`

New behavior versus `no_helper_hooks`:

- patches the playmode control lower-action vtable entry at `0x019111f8`
  from stock no-op `0x01a1b5ec` to payload `0x02031300`;
- keeps the playmode helper bind routine free of payload calls; the lower-slot
  hide calls are still only NOPs;
- keeps the playmode helper refresh vtable target stock at `0x01a0dad8`;
- keeps mode-15 helper refresh/bind vtable targets stock;
- keeps `content/display/playmode.svg` byte-for-byte stock;
- keeps `te-boot.ldr` byte-for-byte stock.

The new payload handler treats lower playmode control objects as the scale/type
controls:

- playmode control objects at `0xffb000c0` and `0xffb00180` update
  `scale_root`;
- playmode control objects at `0xffb00120` and `0xffb001e0` update
  `scale_type`;
- values are derived from the stock knob counter modulo 13 for scale and modulo
  8 for type;
- after a knob event, the payload lazily finds the stock `playmode.svg` lower
  text groups and updates the visible labels/values. This avoids calling
  payload code from the fragile helper bind path.

Verifier command:

```sh
python3 tools/verify_op1_scale_patch.py firmware/op1_246_scale_shift2_control_vtable/OP1_vdk.ldr --payload scratch/op1_scale_patch.bin --stock-ldr firmware/op1_246/OP1_vdk.ldr --stock-te-boot firmware/op1_246/te-boot.ldr --firmware-dir firmware/op1_246_scale_shift2_control_vtable --archive firmware/op1_246_scale_shift2_control_vtable.op1
```

Verifier result:

- verifies payload range `0x02030000..0x020313e4` is inside the known free LDR
  gap and does not overlap stock load/fill blocks;
- verifies note hooks, black-key disabled sentinel, skipped note-on return
  addresses, note-off passthrough, and register restore;
- verifies mode-15 knob table entries `2` and `3` still point to the scale
  root/type branches;
- verifies mode-15 helper refresh/bind vtable targets remain stock;
- verifies playmode helper refresh vtable target remains stock at `0x01a0dad8`;
- verifies all playmode bind lower-slot hide calls are NOPs with no payload
  call;
- verifies playmode control lower-action vtable entry points to `0x02031300`;
- verifies staged and repacked `content/display/playmode.svg` match stock
  exactly;
- verifies staged and repacked `te-boot.ldr` match stock exactly.

Repacked archive checks:

- `firmware/op1_246_scale_shift2_control_vtable.op1` size: `13053372` bytes;
- archive SHA256: `f30b77310efb198f205197039e3b4ff66f79f65a4fc80ee81f65213f602e8df0`;
- CRC header matches compressed payload CRC: `0x6f941a83`;
- LZMA header uses stock properties: `5d00008000ffffffffffffffff`;
- payload SHA256: `6c6bfcb126bd0afe8fd6df13053978d4275088b837e28b9a63a2d84bf4580a23`;
- packaged `OP1_vdk.ldr` SHA256: `f1a5fefd1c360c8383bd37e6bf94d29df4079b10a3e55c7a0b8c5a4545d09d64`;
- packaged `playmode.svg` SHA256: `0271bdac6bb6e9fda0ea90530788feda885eb6ed5200bb1229dac9a40b86a912`, matching stock;
- packaged `te-boot.ldr` SHA256: `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`, matching stock.

Hardware test result on 2026-05-19: `firmware/op1_246_scale_shift2_control_vtable.op1` booted without crashing, but the latter shifted setting-2 knobs still produced no visible change and no note/scale change. This makes `0x019111f8 -> 0x02031300` boot-safe but inert so far; the next step is to trace the event loop/activation guard that decides whether lower playmode controls receive knob actions.

### Candidate: `op1_246_scale_shift2_event_commit.op1`

Build date: 2026-05-19.

This candidate keeps the boot-safe `control_vtable` changes and adds three
event-loop commit hooks, because hardware testing showed the playmode control
lower-action vtable entry is not the live route for the latter knobs:

- `0x01a0d544 -> 0x02031440`: source-3 counter commit, store scale root, then
  jump back to stock `0x01a0d488`.
- `0x01a0d616 -> 0x020314c0`: source-4 counter commit path A, store scale
  type, then jump back to stock `0x01a0d62a`.
- `0x01a0d6ee -> 0x02031540`: source-4 counter commit path B, store scale
  type, then jump back to stock `0x01a0d702`.

These hooks run after stock value-counter updates, preserve the live loop
registers, avoid helper bind/refresh vtable hooks, and leave
`content/display/playmode.svg` byte-for-byte stock.

Verifier command:

```sh
python3 tools/verify_op1_scale_patch.py firmware/op1_246_scale_shift2_event_commit/OP1_vdk.ldr --payload scratch/op1_scale_patch.bin --stock-ldr firmware/op1_246/OP1_vdk.ldr --stock-te-boot firmware/op1_246/te-boot.ldr --firmware-dir firmware/op1_246_scale_shift2_event_commit --archive firmware/op1_246_scale_shift2_event_commit.op1
```

Verifier result:

- verifies payload range `0x02030000..0x020315c0` is inside the known free LDR
  gap and does not overlap stock load/fill blocks;
- verifies note hooks, black-key disabled sentinel, skipped note-on return
  addresses, note-off passthrough, and register restore;
- verifies mode-15 helper refresh/bind vtable targets remain stock;
- verifies playmode helper refresh vtable target remains stock at
  `0x01a0dad8`;
- verifies playmode lower hide calls are NOP-only with no bind-time payload
  calls;
- verifies playmode control lower-action vtable entry still points to
  `0x02031300`;
- verifies the new event-loop commit hooks point to `0x02031440`,
  `0x020314c0`, and `0x02031540`;
- verifies staged and repacked `content/display/playmode.svg` match stock
  exactly;
- verifies staged and repacked `te-boot.ldr` match stock exactly.

Repacked archive checks:

- `firmware/op1_246_scale_shift2_event_commit.op1` size: `13053413` bytes;
- archive SHA256: `429d1c603369f17305e14b1eb4dfeb2daa822bf921afcd4f5e714313a6247127`;
- CRC header matches compressed payload CRC: `0xb8ada838`;
- LZMA header uses stock properties: `5d00008000ffffffffffffffff`;
- payload SHA256: `8fda36b289be1bfc0dc00273fb7abf36633475c1fb03abbd148e91462863b148`;
- packaged `OP1_vdk.ldr` SHA256: `1301eea4e8bc7f8973015248143be54c1dd0f41ce770ae88f4e03d087dbfe109`;
- packaged `playmode.svg` SHA256: `0271bdac6bb6e9fda0ea90530788feda885eb6ed5200bb1229dac9a40b86a912`, matching stock;
- packaged `te-boot.ldr` SHA256: `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`, matching stock.

Hardware test result on 2026-05-19: `firmware/op1_246_scale_shift2_event_commit.op1` booted, but behaved like the previous build: no visible shifted-setting-2 screen change and no note/scale/audio change. This makes the event-loop commit hooks at `0x01a0d544`, `0x01a0d616`, and `0x01a0d6ee` boot-safe but inert for the target lower knobs.

### Candidate: `op1_246_scale_shift2_top_proxy.op1`

Build date: 2026-05-19.

This is a diagnostic candidate, not the final UX. It tees the two shifted
setting-2 knobs that are known live on hardware into the scale/type globals,
then jumps back to the stock playmode/portamento handlers:

- `0x018de1e0 -> 0x02031600`: update scale root from knob 1, then jump to
  stock playmode handler `0x019ada82`.
- `0x018de1e4 -> 0x02031620`: update scale type from knob 2, then jump to
  stock portamento handler `0x019adaf2`.

The lower knob entries, playmode lower hide NOPs, stock helper vtable rules,
event commit hooks, and stock `playmode.svg` preservation remain as in the
previous candidate. If this changes notes on hardware, the scale globals and
note-remap hook are working and the remaining problem is the lower-control
activation/dispatch route.

Verifier command:

```sh
python3 tools/verify_op1_scale_patch.py firmware/op1_246_scale_shift2_top_proxy/OP1_vdk.ldr --top-proxy --payload scratch/op1_scale_patch.bin --stock-ldr firmware/op1_246/OP1_vdk.ldr --stock-te-boot firmware/op1_246/te-boot.ldr --firmware-dir firmware/op1_246_scale_shift2_top_proxy --archive firmware/op1_246_scale_shift2_top_proxy.op1
```

Verifier result:

- verifies payload range `0x02030000..0x02031764` is inside the known free LDR
  gap and does not overlap stock load/fill blocks;
- verifies the three note hooks and black-key disabled note-on path;
- verifies mode-15 top-proxy entries `0x018de1e0` and `0x018de1e4`;
- verifies lower mode-15 entries `0x018de1e8` and `0x018de1ec` still point to
  scale root/type branches;
- verifies mode-15 and playmode helper refresh/bind vtable targets remain
  stock;
- verifies playmode bind lower-slot changes are NOP-only with no bind-time
  payload calls;
- verifies staged and repacked `content/display/playmode.svg` match stock
  exactly;
- verifies staged and repacked `te-boot.ldr` match stock exactly.

Repacked archive checks:

- `firmware/op1_246_scale_shift2_top_proxy.op1` size: `13053098` bytes;
- archive SHA256: `d7a1202aa56548fa37067bb27e3b4a4db1f1d17ea123d96081486a6b3ee17a5b`;
- CRC header matches compressed payload CRC: `0xde6b15ae`;
- LZMA header uses stock properties: `5d00008000ffffffffffffffff`;
- payload SHA256: `d74d6460013344360e845ea6a13bbfbb0eda8182b81ea7772b4046410f335053`;
- packaged `OP1_vdk.ldr` SHA256: `b819ee61d265ad7aedb1f65925053eb851ee07605cbcaab96d3779839ce7b00d`;
- packaged `playmode.svg` SHA256: `0271bdac6bb6e9fda0ea90530788feda885eb6ed5200bb1229dac9a40b86a912`, matching stock;
- packaged `te-boot.ldr` SHA256: `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`, matching stock.

Hardware test result on 2026-05-19: `firmware/op1_246_scale_shift2_top_proxy.op1` booted, but the user reported the same experience as the previous build: no visible screen change and no note/scale/audio change. The first two shifted setting-2 knobs still modified stock playmode and portamento, so the proxy did not break stock behavior, but it also did not prove that the scale bytes or note-remap path are live.

### Candidate: `op1_246_scale_shift2_audio_probe_d_major.op1`

Build date: 2026-05-19.

This is an audio-only diagnostic candidate, not the final desired default. It
sets the hidden scale root byte to `3` (`D`) and the type byte to `0`
(`major`) directly in the payload at boot. It does not depend on any UI knob
route to enter non-default scale mode.

Expected hardware behavior if the note-remap hook is live:

- white physical keys play consecutive D major scale degrees;
- black physical key note-on events are muted;
- note-off passthrough remains stock for stuck-note safety.

Expected hardware behavior if there is still no audio change: the three
current note mapper call sites are probably not the live synth note-event path.

Verifier command:

```sh
python3 tools/verify_op1_scale_patch.py firmware/op1_246_scale_shift2_audio_probe_d_major/OP1_vdk.ldr --audio-probe-d-major --payload scratch/op1_scale_patch_audio_probe_d_major.bin --stock-ldr firmware/op1_246/OP1_vdk.ldr --stock-te-boot firmware/op1_246/te-boot.ldr --firmware-dir firmware/op1_246_scale_shift2_audio_probe_d_major --archive firmware/op1_246_scale_shift2_audio_probe_d_major.op1
```

Verifier result:

- verifies payload range `0x02030000..0x02031764` is inside the known free LDR
  gap and does not overlap stock load/fill blocks;
- verifies initial scale root is `3` and initial scale type is `0`;
- verifies the three note hooks and black-key disabled note-on path;
- verifies mode-15 top playmode/portamento table entries remain stock;
- verifies lower mode-15 entries still point to scale root/type branches;
- verifies mode-15 and playmode helper refresh/bind vtable targets remain
  stock;
- verifies playmode bind lower-slot changes are NOP-only with no bind-time
  payload calls;
- verifies staged and repacked `content/display/playmode.svg` match stock
  exactly;
- verifies staged and repacked `te-boot.ldr` match stock exactly.

Repacked archive checks:

- `firmware/op1_246_scale_shift2_audio_probe_d_major.op1` size: `13053109` bytes;
- archive SHA256: `c93564da79bbafe132e085e6f15437d56bcc47939b7c19a171d38ac7d53bddf9`;
- CRC header matches compressed payload CRC: `0x3e978abe`;
- LZMA header uses stock properties: `5d00008000ffffffffffffffff`;
- payload SHA256: `2aecdcab4e8d73295c1c3c7f285645cac87de348434a0d1fb0a64a94304fc062`;
- packaged `OP1_vdk.ldr` SHA256: `1e8f0bfa478be70412a8a207bfa746efede0e31b7a6f95cae0700fd5c0112f0a`;
- packaged `playmode.svg` SHA256: `0271bdac6bb6e9fda0ea90530788feda885eb6ed5200bb1229dac9a40b86a912`, matching stock;
- packaged `te-boot.ldr` SHA256: `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`, matching stock.

Hardware test result on 2026-05-19: `firmware/op1_246_scale_shift2_audio_probe_d_major.op1` proved the note hook is live. Some keys changed and all black keys were silent. Two white keys were incorrectly silent: white indices `3` and `10` when counted from the left. White index `13` crashed with:

```text
src/shared/Array.h:43 i < thesize
0x1919b08
0x19ac2bc
0x19ac54c
0x19b6d3c
0x19c2d42
0x1a9c290
0xffa09d3e
```

Interpretation: the old semitone-modulo white-key table was wrong for the
OP-1's physical white-key layout, and D-major remapping of the top white key
could exceed the stock note-on array's 24-note bound.

### Candidate: `op1_246_scale_shift2_audio_probe_d_major_safe_keys.op1`

Build date: 2026-05-19.

This keeps the audio-only D major startup probe, but changes the remapper from
a semitone-modulo white-key table to a 24-entry stock-note-to-physical-degree
table:

- white-degree stock notes:
  `0,2,4,6,7,9,11,12,14,16,18,19,21,23`;
- all other stock-note slots return the disabled sentinel for note-on;
- any remapped note above `23` falls back to the stock note, preventing the
  `Array.h:43 i < thesize` crash on the top white key.

Verifier command:

```sh
python3 tools/verify_op1_scale_patch.py firmware/op1_246_scale_shift2_audio_probe_d_major_safe_keys/OP1_vdk.ldr --audio-probe-d-major --payload scratch/op1_scale_patch_audio_probe_d_major.bin --stock-ldr firmware/op1_246/OP1_vdk.ldr --stock-te-boot firmware/op1_246/te-boot.ldr --firmware-dir firmware/op1_246_scale_shift2_audio_probe_d_major_safe_keys --archive firmware/op1_246_scale_shift2_audio_probe_d_major_safe_keys.op1
```

Verifier result:

- verifies payload range `0x02030000..0x02031764` is inside the known free LDR
  gap and does not overlap stock load/fill blocks;
- verifies initial scale root is `3` and initial scale type is `0`;
- verifies the three note hooks and black-key disabled note-on path;
- verifies the physical white-note degree table and bounded top-overflow
  behavior;
- verifies mode-15 and playmode helper refresh/bind vtable targets remain
  stock;
- verifies playmode bind lower-slot changes are NOP-only with no bind-time
  payload calls;
- verifies staged and repacked `content/display/playmode.svg` match stock
  exactly;
- verifies staged and repacked `te-boot.ldr` match stock exactly.

Repacked archive checks:

- `firmware/op1_246_scale_shift2_audio_probe_d_major_safe_keys.op1` size: `13053108` bytes;
- archive SHA256: `a7dffdf4eadcb2beab4cd7df4e3f0924d8fca5b9ca5ed35a10b6a984d3d8f845`;
- CRC header matches compressed payload CRC: `0x16331bb8`;
- LZMA header uses stock properties: `5d00008000ffffffffffffffff`;
- payload SHA256: `3c7d8115f674f1fff89226c087cd5e2421e9dc25c36d6063018f0d2012fc24d0`;
- packaged `OP1_vdk.ldr` SHA256: `4e041a42af3873bde3ff50400fd978b665c7fea8fa915975775edc28bab3175c`;
- packaged `playmode.svg` SHA256: `0271bdac6bb6e9fda0ea90530788feda885eb6ed5200bb1229dac9a40b86a912`, matching stock;
- packaged `te-boot.ldr` SHA256: `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`, matching stock.

Hardware test result on 2026-05-19: `firmware/op1_246_scale_shift2_audio_probe_d_major_safe_keys.op1` fixed the crash and all keys made noise, but white key `13` duplicated white key `12`. The user also observed the D-major probe felt one key high: a C on the OP-1 matched a D on a normally quantized keyboard. This suggests the final scale mapping should start at the lowest pitch class of the selected scale that fits inside the OP-1's `0..23` note range, rather than always putting the selected root on the physical C key.

### Candidate: `op1_246_scale_shift2_audio_probe_d_major_rangefit.op1`

Build date: 2026-05-19.

This keeps the audio-only D major startup probe, but changes scale remapping to
use sorted pitch rows that fit inside the stock 24-note range. For D major, the
white keys map to:

`C#, D, E, F#, G, A, B, C#, D, E, F#, G, A, B`

That should remove the key-12/key-13 duplicate and address the one-key-high
feel without reintroducing the top-key crash.

Verifier command:

```sh
python3 tools/verify_op1_scale_patch.py firmware/op1_246_scale_shift2_audio_probe_d_major_rangefit/OP1_vdk.ldr --audio-probe-d-major --payload scratch/op1_scale_patch_audio_probe_d_major.bin --stock-ldr firmware/op1_246/OP1_vdk.ldr --stock-te-boot firmware/op1_246/te-boot.ldr --firmware-dir firmware/op1_246_scale_shift2_audio_probe_d_major_rangefit --archive firmware/op1_246_scale_shift2_audio_probe_d_major_rangefit.op1
```

Verifier result:

- verifies payload range `0x02030000..0x02031b00` is inside the known free LDR
  gap and does not overlap stock load/fill blocks;
- verifies initial scale root is `3` and initial scale type is `0`;
- verifies the three note hooks and black-key disabled note-on path;
- verifies the physical white-note degree table;
- verifies the sorted scale pitch rows fit the `0..23` stock note range;
- verifies mode-15 and playmode helper refresh/bind vtable targets remain
  stock;
- verifies playmode bind lower-slot changes are NOP-only with no bind-time
  payload calls;
- verifies staged and repacked `content/display/playmode.svg` match stock
  exactly;
- verifies staged and repacked `te-boot.ldr` match stock exactly.

Repacked archive checks:

- `firmware/op1_246_scale_shift2_audio_probe_d_major_rangefit.op1` size: `13054011` bytes;
- archive SHA256: `59cfe4e7eb06139ef3564cf740eced0aaf45cbb25206d96214063355a7837d88`;
- CRC header matches compressed payload CRC: `0xbd835a63`;
- LZMA header uses stock properties: `5d00008000ffffffffffffffff`;
- payload SHA256: `9da31d2ed00ed30cc8f8ffbb8f350a0bed00a06b755b3d8565c12e985256dd6a`;
- packaged `OP1_vdk.ldr` SHA256: `a80cdbe2bedf16cb05adf1b751db5eb2f682c7d2aefafd0df051ee18a1ce7df3`;
- packaged `playmode.svg` SHA256: `0271bdac6bb6e9fda0ea90530788feda885eb6ed5200bb1229dac9a40b86a912`, matching stock;
- packaged `te-boot.ldr` SHA256: `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`, matching stock.

Hardware test result on 2026-05-19: this build boots and the D-major range-fit
mapping is close, but reported notes `4` and `11` do not match the reference
keyboard.

Follow-up clarification: the user confirmed `0` is the leftmost white key, and
notes `4` and `11` are both slightly low.

### Candidate: `op1_246_scale_shift2_audio_probe_d_major_g_up.op1`

Build date: 2026-05-19.

This is a focused calibration probe based on the stable range-fit build. It
keeps the D-major startup probe and raises only the G pitch-class slot in the
D-major diagnostic row by one semitone. For this diagnostic only, the white
keys map to:

`C#, D, E, F#, G#, A, B, C#, D, E, F#, G#, A, B`

Purpose: verify whether the reported low notes `4` and `11` are a single
pitch-class table calibration issue. If this fixes those two notes, revisit the
final scale-row representation before promoting the change to normal major
behavior.

Hardware test result on 2026-05-19: success. The OP-1 boots, basic key changing
is online, the non-default scale probe keeps black keys silent, and white-key
indices `4` and `11` now match the reference. This confirms the note
hook/remap path is viable on real hardware. The next stage is to replace the
hard-coded D-major startup probe with live scale/type state from shifted
setting-2 controls while preserving the same boot-safe audio path.

Verifier command:

```sh
python3 tools/verify_op1_scale_patch.py firmware/op1_246_scale_shift2_audio_probe_d_major_g_up/OP1_vdk.ldr --audio-probe-d-major-g-up --payload scratch/op1_scale_patch_audio_probe_d_major_g_up.bin --stock-ldr firmware/op1_246/OP1_vdk.ldr --stock-te-boot firmware/op1_246/te-boot.ldr --firmware-dir firmware/op1_246_scale_shift2_audio_probe_d_major_g_up --archive firmware/op1_246_scale_shift2_audio_probe_d_major_g_up.op1
```

Verifier result:

- verifies payload range `0x02030000..0x02031b00` is inside the known free LDR
  gap and does not overlap stock load/fill blocks;
- verifies initial scale root is `3` and initial scale type is `0`;
- verifies the D-major diagnostic row contains the intentional G-up
  calibration slot;
- verifies the physical white-note degree table and black-key disabled note-on
  path;
- verifies staged and repacked `content/display/playmode.svg` match stock
  exactly;
- verifies staged and repacked `te-boot.ldr` match stock exactly.

Repacked archive checks:

- `firmware/op1_246_scale_shift2_audio_probe_d_major_g_up.op1` size: `13054012` bytes;
- archive SHA256: `2bb2f619f65bf38eae27f09fd33ce5ce1b4895ee1c235edf71f4e9c3e90d68c2`;
- CRC header matches compressed payload CRC: `0x217bffdf`;
- LZMA header uses stock properties: `5d00008000ffffffffffffffff`;
- payload SHA256: `d259dde6727a96e9aec9d1d02b9bc511a79d402b211bda5a8bbc4f52709b4586`;
- packaged `OP1_vdk.ldr` SHA256: `5bdbd29430a4e94dd2ba622752973383abbe48f040c7dd6dce29abb75f8ee7ac`;
- packaged `playmode.svg` SHA256: `0271bdac6bb6e9fda0ea90530788feda885eb6ed5200bb1229dac9a40b86a912`, matching stock;
- packaged `te-boot.ldr` SHA256: `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`, matching stock.

### Candidate: `op1_246_scale_shift2_lower_direct_default.op1`

Build date: 2026-05-19.

This is the first post-audio-success shifted-setting-2 knob-route probe. It
starts with `scale = default` again, so boot should behave like normal piano
keys until the scale knob changes state. The lower shifted-setting-2 branches
now write `scale_root` and `scale_type` directly from the signed encoder delta,
bypassing the stock generic value object/commit helper used by the earlier
inert attempts.

The D-major G-up calibration row from the successful audio probe is retained,
but it no longer forces D major at boot.

Verifier command:

```sh
python3 tools/verify_op1_scale_patch.py firmware/op1_246_scale_shift2_lower_direct_default/OP1_vdk.ldr --d-major-g-up --payload scratch/op1_scale_patch_lower_direct_default.bin --stock-ldr firmware/op1_246/OP1_vdk.ldr --stock-te-boot firmware/op1_246/te-boot.ldr --firmware-dir firmware/op1_246_scale_shift2_lower_direct_default --archive firmware/op1_246_scale_shift2_lower_direct_default.op1
```

Verifier result:

- verifies payload range `0x02030000..0x02031b00` is inside the known free LDR
  gap and does not overlap stock load/fill blocks;
- verifies initial scale root is `0` (`default`) and initial scale type is `0`;
- verifies the D-major G-up calibration row is present;
- verifies the physical white-note degree table and black-key disabled note-on
  path;
- verifies shifted-setting-2 lower knob-table entries still point to the
  payload branches;
- verifies staged and repacked `content/display/playmode.svg` match stock
  exactly;
- verifies staged and repacked `te-boot.ldr` match stock exactly.

Repacked archive checks:

- `firmware/op1_246_scale_shift2_lower_direct_default.op1` size: `13054014` bytes;
- archive SHA256: `28d6fa261069b1590269294d836915fe38be3c072f14b519880eb97feb8eddb0`;
- CRC header matches compressed payload CRC: `0x40f34fe0`;
- LZMA header uses stock properties: `5d00008000ffffffffffffffff`;
- payload SHA256: `badec14a4421b4c97fbd5dabeb7f67485da0dc70d1c20890de5dbff8ae480889`;
- packaged `OP1_vdk.ldr` SHA256: `61a2e257fdc34905a51e15a7b9dbfe6b5e513beeec8ec8ea80dbb7e1d20262bf`;
- packaged `playmode.svg` SHA256: `0271bdac6bb6e9fda0ea90530788feda885eb6ed5200bb1229dac9a40b86a912`, matching stock;
- packaged `te-boot.ldr` SHA256: `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`, matching stock.

Hardware test result on 2026-05-19: `firmware/op1_246_scale_shift2_lower_direct_default.op1` booted, but the latter shifted setting-2 knobs still did nothing: no visible value change and no note/remap change. This confirms the lower mode-15 entries `0x018de1e8`/`0x018de1ec` are not the live input path for the visible shifted setting-2 overlay, even when their payload branches write `scale_root` / `scale_type` directly.

### Candidate: `op1_246_scale_shift2_top_direct_fixed_svg.op1`

Build date: 2026-05-19.

This is the next shifted-setting-2 diagnostic candidate. It keeps
`scale = default` at boot, retains the D-major G-up calibration row, and uses
the known-live shifted setting-2 top knobs as a direct proxy:

- knob 1 writes `scale_root` directly, then jumps back to stock playmode;
- knob 2 writes `scale_type` directly, then jumps back to stock portamento;
- knobs 3/4 still point to the lower scale/type branches for comparison.

This candidate also replaces `content/display/playmode.svg` with
`playmode-scale-type-fixed.svg`. The fixed SVG was generated from
`playmode-og.svg` as the shell and `playmode-withstatic.svg` as the source
art, then normalized back into OP-1-style SVG:

- stock Illustrator header/root attributes are preserved;
- the stock top-level group order is preserved;
- `static`, `playmode`, `portamento`, `gval`, and `dtval` remain stock;
- only the top-level `g` and `dt` label groups are replaced with plain
  direct `path` strokes spelling SCALE and TYPE;
- no `style=`, `transform=`, `clipPath`, Serif namespace, `rgb(...)`, or
  `width="100%"` / `height="100%"` root output remains.

Do not install `firmware/op1_246_scale_shift2_top_direct_custom_svg.op1`; that
was a superseded package built with the wrong whole-file custom SVG export.

Verifier command:

```sh
python3 tools/verify_op1_scale_patch.py firmware/op1_246_scale_shift2_top_direct_fixed_svg/OP1_vdk.ldr --top-proxy --d-major-g-up --payload scratch/op1_scale_patch_top_direct_fixed_svg.bin --stock-ldr firmware/op1_246/OP1_vdk.ldr --stock-te-boot firmware/op1_246/te-boot.ldr --expected-playmode-svg playmode-scale-type-fixed.svg --firmware-dir firmware/op1_246_scale_shift2_top_direct_fixed_svg --archive firmware/op1_246_scale_shift2_top_direct_fixed_svg.op1
```

Verifier result:

- verifies payload range `0x02030000..0x02031b00` is inside the known free LDR
  gap and does not overlap stock load/fill blocks;
- verifies initial scale root is `0` (`default`) and initial scale type is `0`;
- verifies the D-major G-up calibration row is present;
- verifies the physical white-note degree table and black-key disabled note-on
  path;
- verifies shifted-setting-2 knob 1/2 top-proxy entries point to the payload
  and then rejoin the stock playmode/portamento handlers;
- verifies shifted-setting-2 lower knob-table entries still point to the
  payload branches;
- verifies staged and repacked `content/display/playmode.svg` match
  `playmode-scale-type-fixed.svg`;
- verifies staged and repacked `te-boot.ldr` match stock exactly.

Repacked archive checks:

- `firmware/op1_246_scale_shift2_top_direct_fixed_svg.op1` size: `13053985` bytes;
- archive SHA256: `9678beffb6cf2a536f276da9fc6f7cd44bd673d68b5516fb9ad72c12b61745c1`;
- CRC header matches compressed payload CRC: `0xb0fcb158`;
- LZMA header uses stock properties: `5d00008000ffffffffffffffff`;
- payload SHA256: `6d260baabdecba64812cbd7f4e5c83decd6abb7bed92871a01d7fd523622ceb9`;
- packaged `OP1_vdk.ldr` SHA256: `e1f4a88187c354fd838454ea4038d6a04e2878dffe2b27df086eac0932224a4f`;
- packaged `playmode.svg` SHA256: `8a6e07eba73be2b58546d8002de57e111f3c8a48cef98062de75cc0371c14bf1`, matching `playmode-scale-type-fixed.svg`;
- packaged `te-boot.ldr` SHA256: `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`, matching stock.

Hardware test result on 2026-05-19: `firmware/op1_246_scale_shift2_top_direct_fixed_svg.op1` booted. The user saw `scale`, confirming the stock-shell fixed SVG is renderable, but did not see `type`. Root cause found in stock bind code: `0x01a0d9a2` hides the `dt` label itself, while the previous NOP-only set started at `0x01a0d9ac` (`dtval`). The knobs still did not affect scale/type, so both the lower mode-15 table entries and the mode-15 top-proxy entries are inert for the visible shifted setting-2 input path.

### Bad Candidate: `op1_246_scale_shift2_dispatch_probe.op1`

Build date: 2026-05-19.

This candidate fixes the missing TYPE label and probes a different input route:

- `0x01a0d9a2`, `0x01a0d9ac`, `0x01a0d9b6`, and `0x01a0d9c0`
  are all NOP-only replacements for playmode lower hide calls, so `dt`,
  `dtval`, `g`, and `gval` are all allowed to remain visible;
- mode-15 top playmode/portamento table entries are restored to stock, since
  the top-proxy route was inert;
- playmode-control dispatch table entries `0x018f5910`, `0x018f5914`,
  `0x018f59ac`, and `0x018f59b0` point to shift-gated probe wrappers;
- if those dispatch entries are live while holding shift on `[2]`, the first
  probed route stamps `scale_root = D` and the second stamps
  `scale_type = minor`, then both rejoin the original stock handlers.

This is diagnostic, not final UX: it stamps known values rather than computing
proper encoder deltas. A positive hardware result means the next build should
convert the same route into real increment/decrement handling.

Hardware test result on 2026-05-19: this build corrupted the normal `[2]`
display and holding shift no longer brought up the shifted screen. Treat both
the `0x01a0d9a2` hide-call NOP and the playmode-control dispatch-table patches
as no-touch for installable candidates until a future single-variable test
proves otherwise.

Verifier command:

```sh
python3 tools/verify_op1_scale_patch.py firmware/op1_246_scale_shift2_dispatch_probe/OP1_vdk.ldr --control-dispatch-probe --d-major-g-up --payload scratch/op1_scale_patch_dispatch_probe.bin --stock-ldr firmware/op1_246/OP1_vdk.ldr --stock-te-boot firmware/op1_246/te-boot.ldr --expected-playmode-svg playmode-scale-type-fixed.svg --firmware-dir firmware/op1_246_scale_shift2_dispatch_probe --archive firmware/op1_246_scale_shift2_dispatch_probe.op1
```

Verifier result:

- verifies payload range `0x02030000..0x02031ba8` is inside the known free LDR
  gap and does not overlap stock load/fill blocks;
- verifies initial scale root is `0` (`default`) and initial scale type is `0`;
- verifies the D-major G-up calibration row is present;
- verifies the physical white-note degree table and black-key disabled note-on
  path;
- verifies mode-15 top playmode/portamento entries remain stock;
- verifies the four playmode-control dispatch probe entries point to the
  payload wrappers;
- verifies all four playmode lower hide calls are NOP-only;
- verifies staged and repacked `content/display/playmode.svg` match
  `playmode-scale-type-fixed.svg`;
- verifies staged and repacked `te-boot.ldr` match stock exactly.

Repacked archive checks:

- `firmware/op1_246_scale_shift2_dispatch_probe.op1` size: `13053955` bytes;
- archive SHA256: `5c8c4f03229fda4a412e2c23cf474828f96fdb6f3da7548f0e700463663cd343`;
- CRC header matches compressed payload CRC: `0x99404e7a`;
- LZMA header uses stock properties: `5d00008000ffffffffffffffff`;
- payload SHA256: `d2ca10b1fd8b36842231e2fb50e38fea78eae33a827c97aa7e5c1c32ed3e54ef`;
- packaged `OP1_vdk.ldr` SHA256: `5212ca5bc5f24d48502f9bcf60ee6d162ca871ddce502f303c0b78c30f471e89`;
- packaged `playmode.svg` SHA256: `8a6e07eba73be2b58546d8002de57e111f3c8a48cef98062de75cc0371c14bf1`, matching `playmode-scale-type-fixed.svg`;
- packaged `te-boot.ldr` SHA256: `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`, matching stock.

### Candidate: `op1_246_scale_shift2_handler_probe_gbundle.op1`

Build date: 2026-05-19.

This candidate backs out the display-breaking pieces from `dispatch_probe` and
keeps the probe focused:

- `0x01a0d9a2` remains stock, and the verifier explicitly checks the stock
  bytes `01 e3 17 6f`;
- playmode-control dispatch table entries `0x018f5910`, `0x018f5914`,
  `0x018f59ac`, and `0x018f59b0` remain stock;
- `playmode-scale-type-gbundle.svg` bundles both SCALE and TYPE label paths
  under the already-visible `g` group and leaves `dt` present but empty;
- mode-15 playmode/portamento table entries remain stock, but the first
  instructions of the stock handlers are patched as direct probes:
  `0x019ada82 == CALL 0x02031c00` and
  `0x019adaf2 == CALL 0x02031c30`.

This is diagnostic, not final UX. Expected hardware result if the handler
entry path is live: holding shift on `[2]` still brings up the shifted screen;
turning the first shifted knob stamps `scale_root = D`, and turning the second
stamps `scale_type = minor`, then stock playmode/portamento behavior continues.

Hardware test result on 2026-05-19: this build booted and showed both `scale`
and `type`, confirming `playmode-scale-type-gbundle.svg` is a usable display
asset. The knobs still did not affect visible values or audio mapping, so the
mode-15 handler entry probe is not the live shifted-setting-2 knob route.

Verifier command:

```sh
python3 tools/verify_op1_scale_patch.py firmware/op1_246_scale_shift2_handler_probe_gbundle/OP1_vdk.ldr --mode15-handler-probe --d-major-g-up --payload scratch/op1_scale_patch_handler_probe_gbundle.bin --stock-ldr firmware/op1_246/OP1_vdk.ldr --stock-te-boot firmware/op1_246/te-boot.ldr --expected-playmode-svg playmode-scale-type-gbundle.svg --firmware-dir firmware/op1_246_scale_shift2_handler_probe_gbundle --archive firmware/op1_246_scale_shift2_handler_probe_gbundle.op1
```

Verifier result:

- verifies payload range `0x02030000..0x02031c44` is inside the known free LDR
  gap and does not overlap stock load/fill blocks;
- verifies initial scale root is `0` (`default`) and initial scale type is `0`;
- verifies the D-major G-up calibration row is present;
- verifies physical white-note mapping and black-key disabled note-on path;
- verifies `0x01a0d9a2` remains stock;
- verifies all four playmode-control dispatch-table entries remain stock;
- verifies staged and repacked `content/display/playmode.svg` match
  `playmode-scale-type-gbundle.svg`;
- verifies staged and repacked `te-boot.ldr` match stock exactly.

Repacked archive checks:

- `firmware/op1_246_scale_shift2_handler_probe_gbundle.op1` size: `13054319` bytes;
- archive SHA256: `dfc45709f831ea4bddcf74df334f5729301c87356d55a7ba79de00fcddf89eb2`;
- CRC header matches compressed payload CRC: `0x146316e1`;
- LZMA header uses stock properties: `5d00008000ffffffffffffffff`;
- payload SHA256: `1668bb84d4fadd322f0e2c999741067e0b32b9a1e6e8666501469b705a1f554f`;
- packaged `OP1_vdk.ldr` SHA256: `b78a1a231de7d3d1da7903279dbb1c375c0bb8cb4337f52bd82cddf6bea04a9d`;
- packaged `playmode.svg` SHA256: `e4cf255e94a8e6f4fe34f9c8b32879aea18e40749c1ba234def34c19ef6378bd`, matching `playmode-scale-type-gbundle.svg`;
- packaged `te-boot.ldr` SHA256: `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`, matching stock.

### Candidate: `op1_246_scale_shift2_playmode_call_probe_gbundle.op1`

Build date: 2026-05-19.

Hardware test result on 2026-05-19: froze on boot with no error. Do not
install this build again. The likely bad surface is wrapping the stock internal
calls at `0x01a1b638`, `0x01a1b64e`, `0x01a1b73c`, and `0x01a1b752`; keep
those calls stock in future installable candidates.

This candidate keeps the confirmed display asset and moves the knob diagnostic
one layer deeper:

- `0x01a0d9a2` remains stock;
- mode-15 playmode/portamento handler entries remain stock:
  `0x019ada82` and `0x019adaf2`;
- playmode-control dispatch table entries remain stock:
  `0x018f5910`, `0x018f5914`, `0x018f59ac`, and `0x018f59b0`;
- instead of patching dispatch-table data, it wraps the stock calls inside the
  playmode-control dispatch handlers:
  `0x01a1b638 == CALL 0x02031c80`,
  `0x01a1b64e == CALL 0x02031cb0`,
  `0x01a1b73c == CALL 0x02031ce0`, and
  `0x01a1b752 == CALL 0x02031d10`.

This is diagnostic, not final UX. Expected hardware result if the wrapped
calls are on the live shifted input route: holding shift on `[2]` still shows
SCALE and TYPE; turning the corresponding shifted controls stamps
`scale_root = D` and `scale_type = minor`, then returns to stock behavior.

Verifier command:

```sh
python3 tools/verify_op1_scale_patch.py firmware/op1_246_scale_shift2_playmode_call_probe_gbundle/OP1_vdk.ldr --playmode-handler-call-probe --d-major-g-up --payload scratch/op1_scale_patch_playmode_call_probe_gbundle.bin --stock-ldr firmware/op1_246/OP1_vdk.ldr --stock-te-boot firmware/op1_246/te-boot.ldr --expected-playmode-svg playmode-scale-type-gbundle.svg --firmware-dir firmware/op1_246_scale_shift2_playmode_call_probe_gbundle --archive firmware/op1_246_scale_shift2_playmode_call_probe_gbundle.op1
```

Verifier result:

- verifies payload range `0x02030000..0x02031d58` is inside the known free LDR
  gap and does not overlap stock load/fill blocks;
- verifies initial scale root is `0` (`default`) and initial scale type is `0`;
- verifies the D-major G-up calibration row is present;
- verifies physical white-note mapping and black-key disabled note-on path;
- verifies `0x01a0d9a2` remains stock;
- verifies mode-15 playmode/portamento handler entries remain stock;
- verifies all four playmode-control dispatch-table entries remain stock;
- verifies the four internal playmode handler calls point to the diagnostic
  wrappers;
- verifies staged and repacked `content/display/playmode.svg` match
  `playmode-scale-type-gbundle.svg`;
- verifies staged and repacked `te-boot.ldr` match stock exactly.

Repacked archive checks:

- `firmware/op1_246_scale_shift2_playmode_call_probe_gbundle.op1` size:
  `13054423` bytes;
- archive SHA256:
  `2adc3a09a999e15a44599e2e3144eb6251b1b1aac27d46cc4a2b6b1bfa9dbb5b`;
- CRC header matches compressed payload CRC: `0xb3cae558`;
- LZMA header uses stock properties: `5d00008000ffffffffffffffff`;
- payload SHA256:
  `2e1588f3d00972442e8ce5222628a34f46c21e549128c284a60bf47234222b89`;
- packaged `OP1_vdk.ldr` SHA256:
  `08345d56956ea57d7153f546db04780b0c7b934eb76b18db5907574bada691da`;
- packaged `playmode.svg` SHA256:
  `e4cf255e94a8e6f4fe34f9c8b32879aea18e40749c1ba234def34c19ef6378bd`,
  matching `playmode-scale-type-gbundle.svg`;
- packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`,
  matching stock.

### Candidate: `op1_246_scale_shift2_indirect_event_probe_gbundle.op1`

Build date: 2026-05-19.

This candidate backs out the boot-freezing playmode handler-call wrappers and
keeps those internal calls stock. It keeps the confirmed
`playmode-scale-type-gbundle.svg` asset and instead probes the playmode event
loop immediately before stock code performs its indirect control call:

- `0x01a0d4ce -> 0x02031d80`
- `0x01a0d4ee -> 0x02031d80`
- `0x01a0d67e -> 0x02031d80`
- `0x01a0d69c -> 0x02031d80`
- `0x01a0d74a -> 0x02031d80`
- `0x01a0d76a -> 0x02031d80`

The probe is shift-gated and compares the pre-offset object pointer against
the known six playmode-control object slots. For matching root/type slots it
writes the hidden `scale_root`/`scale_type` byte from the event value modulo
`13`/`8`, then executes the original `R2 = W[P1 + 0x28] (X)` instruction and
returns to stock code.

This is still diagnostic, not final UX. Expected hardware result if this is on
the live shifted input route: holding shift on `[2]` still shows SCALE and TYPE;
turning shifted setting-2 knobs changes the hidden scale/type state and the
keyboard audio remap. Visible numeric values may still not update in this
candidate.

Verifier command:

```sh
python3 tools/verify_op1_scale_patch.py firmware/op1_246_scale_shift2_indirect_event_probe_gbundle/OP1_vdk.ldr --playmode-indirect-event-probe --d-major-g-up --payload scratch/op1_scale_patch_indirect_event_probe_gbundle.bin --stock-ldr firmware/op1_246/OP1_vdk.ldr --stock-te-boot firmware/op1_246/te-boot.ldr --expected-playmode-svg playmode-scale-type-gbundle.svg --firmware-dir firmware/op1_246_scale_shift2_indirect_event_probe_gbundle --archive firmware/op1_246_scale_shift2_indirect_event_probe_gbundle.op1
```

Verifier result:

- verifies payload range `0x02030000..0x02031e34` is inside the known free LDR
  gap and does not overlap stock load/fill blocks;
- verifies initial scale root is `0` (`default`) and initial scale type is `0`;
- verifies the D-major G-up calibration row is present;
- verifies physical white-note mapping and black-key disabled note-on path;
- verifies `0x01a0d9a2` remains stock;
- verifies mode-15 playmode/portamento handler entries remain stock;
- verifies all four playmode-control dispatch-table entries remain stock;
- verifies the known-bad internal playmode handler calls remain stock;
- verifies the six indirect event-loop probe call sites point to `0x02031d80`;
- verifies staged and repacked `content/display/playmode.svg` match
  `playmode-scale-type-gbundle.svg`;
- verifies staged and repacked `te-boot.ldr` match stock exactly.

Repacked archive checks:

- `firmware/op1_246_scale_shift2_indirect_event_probe_gbundle.op1` size:
  `13054643` bytes;
- archive SHA256:
  `fbabc23d593022f75842182b65195dca5a2f8c4a6993f4600fc2b6ed02087607`;
- CRC header matches compressed payload CRC: `0xf09b2afb`;
- LZMA header uses stock properties: `5d00008000ffffffffffffffff`;
- payload SHA256:
  `364a28080b48f966c77872eef889a31419cf69a2c641c3fe208c7cf7062028da`;
- packaged `OP1_vdk.ldr` SHA256:
  `f1f0ff632bf3b1a69db9da0de6208668c905a3c4840139d8f312b92f00080ef6`;
- packaged `playmode.svg` SHA256:
  `e4cf255e94a8e6f4fe34f9c8b32879aea18e40749c1ba234def34c19ef6378bd`,
  matching `playmode-scale-type-gbundle.svg`;
- packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`,
  matching stock.

Hardware test result on 2026-05-19: booted, showed the expected shifted `[2]`
screen, but the knobs did not change visible values or the audio mapping. This
route is boot-safe but inert and is superseded by the refresh-value probe.

### Candidate: `op1_246_scale_shift2_refresh_value_probe_gbundle.op1`

Build date: 2026-05-19.

This candidate keeps the confirmed `playmode-scale-type-gbundle.svg` asset and
backs out the inert indirect-event probe. It leaves the known-bad construction
and dispatch areas stock, then probes two narrow instructions inside the stock
playmode refresh routine:

- `0x01a0dafa -> 0x02031e40`, replacing and re-emitting stock
  `R7.L = 0x2fac`;
- `0x01a0db46 -> 0x02031ec0`, replacing and re-emitting stock `R1 = 0x80`.

The probes are shift-gated. They do not call display/text functions; they only
write hidden `scale_root` and `scale_type` from the stock playmode/portamento
refresh values modulo `13` and `8`, then continue stock code.

Expected hardware result if this is on a live shifted route: holding shift on
`[2]` still shows SCALE and TYPE. Turning the first two shifted knobs may leave
visible values unchanged, but the keyboard audio mapping should change.

Verifier command:

```sh
python3 tools/verify_op1_scale_patch.py firmware/op1_246_scale_shift2_refresh_value_probe_gbundle/OP1_vdk.ldr --playmode-refresh-value-probe --d-major-g-up --payload scratch/op1_scale_patch_refresh_value_probe_gbundle.bin --stock-ldr firmware/op1_246/OP1_vdk.ldr --stock-te-boot firmware/op1_246/te-boot.ldr --expected-playmode-svg playmode-scale-type-gbundle.svg --firmware-dir firmware/op1_246_scale_shift2_refresh_value_probe_gbundle --archive firmware/op1_246_scale_shift2_refresh_value_probe_gbundle.op1
```

Verifier result:

- verifies payload range `0x02030000..0x02031f00` is inside the known free LDR
  gap and does not overlap stock load/fill blocks;
- verifies initial scale root is `0` (`default`) and initial scale type is `0`;
- verifies the D-major G-up calibration row is present;
- verifies physical white-note mapping and black-key disabled note-on path;
- verifies `0x01a0d9a2` remains stock;
- verifies mode-15 playmode/portamento handler entries remain stock;
- verifies all four playmode-control dispatch-table entries remain stock;
- verifies the known-bad internal playmode handler calls remain stock;
- verifies the six indirect event-loop setup sites remain stock;
- verifies the two playmode refresh probe call sites point to `0x02031e40`
  and `0x02031ec0`;
- verifies staged and repacked `content/display/playmode.svg` match
  `playmode-scale-type-gbundle.svg`;
- verifies staged and repacked `te-boot.ldr` match stock exactly.

Repacked archive checks:

- `firmware/op1_246_scale_shift2_refresh_value_probe_gbundle.op1` size:
  `13054194` bytes;
- archive SHA256:
  `f7e96277ccd4d3d83e45fe181484d3b3b2cefdface979758223807bfbcd6413f`;
- CRC header matches compressed payload CRC: `0x3c410ba4`;
- LZMA header uses stock properties: `5d00008000ffffffffffffffff`;
- payload SHA256:
  `71697270e8470257f312e5606cd5974159e632365459b0482926095d5641122b`;
- packaged `OP1_vdk.ldr` SHA256:
  `731b7561913c5ffce2d3e1ff7a69b15feb2b4327497cc8b440128ba3dee342ef`;
- packaged `playmode.svg` SHA256:
  `e4cf255e94a8e6f4fe34f9c8b32879aea18e40749c1ba234def34c19ef6378bd`,
  matching `playmode-scale-type-gbundle.svg`;
- packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`,
  matching stock.

Hardware test result on 2026-05-19: booted, but no visuals and no audio
changed. This route is boot-safe but inert, or the shift gate/value extraction
filtered it before it could prove execution. It is superseded by the
fixed-stamp refresh probe.

### Candidate: `op1_246_scale_shift2_refresh_fixed_probe_gbundle.op1`

Build date: 2026-05-19.

This candidate uses the same two stock playmode refresh hook sites as the
refresh-value probe, but the payload is built with `REFRESH_FIXED_STAMP=1`:

- `0x01a0dafa -> 0x02031e40`, replacing and re-emitting stock
  `R7.L = 0x2fac`;
- `0x01a0db46 -> 0x02031ec0`, replacing and re-emitting stock `R1 = 0x80`.

The probe does not read shift state and does not decode stock values. If either
hook path runs at all, it stamps `scale_root = D` and
`scale_type = minor`, then returns to stock code. It does not call display/text
functions.

Expected hardware result: boot and test the keyboard before and after opening
shifted `[2]`. If the refresh path is live at all, audio should switch to the
D/minor remap and black keys should go silent. Visual values may still remain
unchanged.

Verifier command:

```sh
python3 tools/verify_op1_scale_patch.py firmware/op1_246_scale_shift2_refresh_fixed_probe_gbundle/OP1_vdk.ldr --playmode-refresh-fixed-probe --d-major-g-up --payload scratch/op1_scale_patch_refresh_fixed_probe_gbundle.bin --stock-ldr firmware/op1_246/OP1_vdk.ldr --stock-te-boot firmware/op1_246/te-boot.ldr --expected-playmode-svg playmode-scale-type-gbundle.svg --firmware-dir firmware/op1_246_scale_shift2_refresh_fixed_probe_gbundle --archive firmware/op1_246_scale_shift2_refresh_fixed_probe_gbundle.op1
```

Verifier result:

- verifies payload range `0x02030000..0x02031edc` is inside the known free LDR
  gap and does not overlap stock load/fill blocks;
- verifies initial scale root is `0` (`default`) and initial scale type is `0`;
- verifies the D-major G-up calibration row is present;
- verifies physical white-note mapping and black-key disabled note-on path;
- verifies `0x01a0d9a2` remains stock;
- verifies mode-15 playmode/portamento handler entries remain stock;
- verifies all four playmode-control dispatch-table entries remain stock;
- verifies the known-bad internal playmode handler calls remain stock;
- verifies the six indirect event-loop setup sites remain stock;
- verifies the two playmode refresh probe call sites point to `0x02031e40`
  and `0x02031ec0`;
- verifies staged and repacked `content/display/playmode.svg` match
  `playmode-scale-type-gbundle.svg`;
- verifies staged and repacked `te-boot.ldr` match stock exactly.

Repacked archive checks:

- `firmware/op1_246_scale_shift2_refresh_fixed_probe_gbundle.op1` size:
  `13054616` bytes;
- archive SHA256:
  `02867fba0b399c016929cf6bd2db3ea77145362fc689cef68860151dc6c01c35`;
- CRC header matches compressed payload CRC: `0xebedb911`;
- LZMA header uses stock properties: `5d00008000ffffffffffffffff`;
- payload SHA256:
  `21fe7061d09fdd3c95811a365319fd05385de8731b3beff754c471f984eef7c6`;
- packaged `OP1_vdk.ldr` SHA256:
  `172dbc216e6a710f2035092091478aa6009cf6b462993de2ba64ed50a952088d`;
- packaged `playmode.svg` SHA256:
  `e4cf255e94a8e6f4fe34f9c8b32879aea18e40749c1ba234def34c19ef6378bd`,
  matching `playmode-scale-type-gbundle.svg`;
- packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`,
  matching stock.

Hardware test result on 2026-05-19: booted. Holding shift on `[2]` stamped
the hidden scale/type state to D/minor. This proves the playmode refresh hook
sites execute on the shifted `[2]` page. The knobs still did not change
scale/type values; note tuning issues are deferred until after the knob route.

### Candidate: `op1_246_scale_shift2_refresh_nogate_value_probe_gbundle.op1`

Build date: 2026-05-19.

This candidate uses the proven-live refresh hook sites from the fixed-stamp
build but returns to value decoding:

- `0x01a0dafa -> 0x02031e40`, replacing and re-emitting stock
  `R7.L = 0x2fac`;
- `0x01a0db46 -> 0x02031ec0`, replacing and re-emitting stock `R1 = 0x80`.

It removes only the refresh-time shift-state gate from the earlier value
probe. The root probe takes the stock playmode refreshed value modulo `13` and
writes hidden `scale_root`; the type probe takes the stock portamento
refreshed value modulo `8` and writes hidden `scale_type`. It does not call
display/text functions.

This is still diagnostic. It likely uses the top playmode/portamento knobs
rather than the final lower SCALE/TYPE knobs, but it should tell us whether
the live refresh values can drive scale/type now that the gate is known to be
wrong in this context.

Verifier command:

```sh
python3 tools/verify_op1_scale_patch.py firmware/op1_246_scale_shift2_refresh_nogate_value_probe_gbundle/OP1_vdk.ldr --playmode-refresh-nogate-value-probe --d-major-g-up --payload scratch/op1_scale_patch_refresh_nogate_value_probe_gbundle.bin --stock-ldr firmware/op1_246/OP1_vdk.ldr --stock-te-boot firmware/op1_246/te-boot.ldr --expected-playmode-svg playmode-scale-type-gbundle.svg --firmware-dir firmware/op1_246_scale_shift2_refresh_nogate_value_probe_gbundle --archive firmware/op1_246_scale_shift2_refresh_nogate_value_probe_gbundle.op1
```

Verifier result:

- verifies payload range `0x02030000..0x02031ef4` is inside the known free LDR
  gap and does not overlap stock load/fill blocks;
- verifies initial scale root is `0` (`default`) and initial scale type is `0`;
- verifies the D-major G-up calibration row is present;
- verifies physical white-note mapping and black-key disabled note-on path;
- verifies `0x01a0d9a2` remains stock;
- verifies mode-15 playmode/portamento handler entries remain stock;
- verifies all four playmode-control dispatch-table entries remain stock;
- verifies the known-bad internal playmode handler calls remain stock;
- verifies the six indirect event-loop setup sites remain stock;
- verifies the two playmode refresh probe call sites point to `0x02031e40`
  and `0x02031ec0`;
- verifies staged and repacked `content/display/playmode.svg` match
  `playmode-scale-type-gbundle.svg`;
- verifies staged and repacked `te-boot.ldr` match stock exactly.

Repacked archive checks:

- `firmware/op1_246_scale_shift2_refresh_nogate_value_probe_gbundle.op1`
  size: `13054645` bytes;
- archive SHA256:
  `fee3d7adcb4e0d596ee77dadb22302d3adc893d409898778250758e1b5c28503`;
- CRC header matches compressed payload CRC: `0xffba08f0`;
- LZMA header uses stock properties: `5d00008000ffffffffffffffff`;
- payload SHA256:
  `6a3f8aa7d0747c378025152baadd66da629353bbf612261b39660f364869951c`;
- packaged `OP1_vdk.ldr` SHA256:
  `e8934c156b67abc3e0e45a081b6a9201a787a258bf156c74a4a9348442be8f1f`;
- packaged `playmode.svg` SHA256:
  `e4cf255e94a8e6f4fe34f9c8b32879aea18e40749c1ba234def34c19ef6378bd`,
  matching `playmode-scale-type-gbundle.svg`;
- packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`,
  matching stock.

Hardware test result on 2026-05-19: booted, but the knobs still did not
change visible values or audio scale/type state. The user later triggered a
note-bookkeeping assertion while changing stock playmode from mono to legato
and back to mono:

```text
..\src\main\ctls\global_controller.cpp:240 !s_note_ons_at(physical_key)
0x1919b08
0x19ac2b4
0x19aca14
0x19b6d1e
0x19c2d42
0x1a9c290
0xffa09d3e
```

This makes `firmware/op1_246_scale_shift2_refresh_nogate_value_probe_gbundle.op1`
incomplete and crash-prone rather than an install candidate. The crash stack
lands in the stock physical-key note-on tracking path after one of our note
mapper call sites; it is most likely a mono/legato interaction with the
remapper/black-key mute state, not evidence that the scale/type knob route is
working.

### Candidate: `op1_246_scale_shift2_lower_dispatch_probe_gbundle.op1`

Build date: 2026-05-19.

This build is superseded by the event-classifier probe candidate. It keeps the proven
`playmode-scale-type-gbundle.svg` display asset and preserves the stock
`playmode.svg` `dt` hide call at `0x01a0d9a2`. It also leaves the known-bad
top playmode-control dispatch entries stock:

- `0x018f5910 == 0x01a1b638`
- `0x018f5914 == 0x01a1b64c`
- `0x018f59ac == 0x01a1b73c`
- `0x018f59b0 == 0x01a1b750`

The new probe patches only the lower playmode-control dispatch entries:

- `0x018f5918 -> 0x02031f20`, then rejoins stock `0x01a1b662`
- `0x018f591c -> 0x02031f40`, then rejoins stock `0x01a1b672`
- `0x018f59b4 -> 0x02031f60`, then rejoins stock `0x01a1b766`
- `0x018f59b8 -> 0x02031f80`, then rejoins stock `0x01a1b776`

The root probes fixed-stamp `scale_root = D`; the type probes fixed-stamp
`scale_type = minor`. This is intentionally diagnostic: if these lower
dispatch entries are live, turning the lower controls while holding shift on
`[2]` should switch the audio remap on and silence black keys, even if visible
numeric values do not yet update.

Verifier command:

```sh
python3 tools/verify_op1_scale_patch.py firmware/op1_246_scale_shift2_lower_dispatch_probe_gbundle/OP1_vdk.ldr --control-dispatch-lower-probe --d-major-g-up --payload scratch/op1_scale_patch_lower_dispatch_probe.bin --stock-ldr firmware/op1_246/OP1_vdk.ldr --stock-te-boot firmware/op1_246/te-boot.ldr --expected-playmode-svg playmode-scale-type-gbundle.svg --firmware-dir firmware/op1_246_scale_shift2_lower_dispatch_probe_gbundle --archive firmware/op1_246_scale_shift2_lower_dispatch_probe_gbundle.op1
```

Verifier result:

- verifies 801 LDR block headers and the first stream-length block;
- verifies payload range `0x02030000..0x02031fbc` is inside the known free LDR
  gap and does not overlap stock load/fill blocks;
- verifies the old `0x01aa7078` BSS/zero-fill probe area remains zero-filled;
- verifies initial scale root is `0` (`default`) and initial scale type is `0`;
- verifies the D-major G-up calibration row is present;
- verifies physical white-note mapping and black-key disabled note-on path;
- verifies mode registration, shifted-setting-1 routing, helper bind/refresh
  vtables, top dispatch entries, mode-15 playmode/portamento handler entries,
  handler-call probes, indirect event probes, and refresh-value probes remain
  stock;
- verifies the lower playmode-control dispatch table entries point to the four
  new lower probe payloads;
- verifies staged and repacked `content/display/playmode.svg` match
  `playmode-scale-type-gbundle.svg`;
- verifies staged and repacked `te-boot.ldr` match stock exactly.

Repacked archive checks:

- `firmware/op1_246_scale_shift2_lower_dispatch_probe_gbundle.op1` size:
  `13054741` bytes;
- archive SHA256:
  `26baed0eaa583bd74f8de8213499d9b91cb4f7ed02b42bc0e478a597b6aeaedf`;
- CRC header matches compressed payload CRC: `0x5ae0038c`;
- LZMA header uses stock properties: `5d00008000ffffffffffffffff`;
- payload SHA256:
  `5aac99e7fd9f43b8f61c430ec6298c74649cfd9a5b123d4a08295bf7966ce8a3`;
- packaged `OP1_vdk.ldr` SHA256:
  `c87bfd5b8c356d38adf7725a76c3c53ffd82f36600ab07b78d825cd36461d681`;
- packaged `playmode.svg` SHA256:
  `e4cf255e94a8e6f4fe34f9c8b32879aea18e40749c1ba234def34c19ef6378bd`,
  matching `playmode-scale-type-gbundle.svg`;
- packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`,
  matching stock.

Hardware test result on 2026-05-19: this build booted and fixed the previous
crash, but knobs 3/4 produced no visible change and no audio/remap change.
Lesson: the lower playmode-control dispatch entries are boot-safe but inert for
the visible shifted setting-2 controls. Keep them out of the active route unless
a later trace proves a missing activation step.

### Candidate: `op1_246_scale_shift2_event_classifier_probe_gbundle.op1`

Build date: 2026-05-19.

This build is bad; do not install it again. It leaves the top and lower
playmode-control dispatch tables stock and instead wraps the shifted playmode
event classifier call at `0x01a0d338`. The wrapper calls the stock classifier at
`0x01a5e860`, preserves the classifier return value, and stamps scale state only
when the returned event code is in the small live-control range:

- `scale_root = returned event code`
- `scale_type = minor`

This is intentionally diagnostic. If knobs 3/4 reach the shifted `[2]` event
loop at all, turning them while holding shift should switch the keyboard out of
default mode and silence black keys. The screen may still not update yet.

Verifier command:

```sh
python3 tools/verify_op1_scale_patch.py firmware/op1_246_scale_shift2_event_classifier_probe_gbundle/OP1_vdk.ldr --playmode-event-classifier-probe --d-major-g-up --payload scratch/op1_scale_patch_event_classifier_probe_gbundle.bin --stock-ldr firmware/op1_246/OP1_vdk.ldr --stock-te-boot firmware/op1_246/te-boot.ldr --expected-playmode-svg playmode-scale-type-gbundle.svg --firmware-dir firmware/op1_246_scale_shift2_event_classifier_probe_gbundle --archive firmware/op1_246_scale_shift2_event_classifier_probe_gbundle.op1
```

Verifier result:

- verifies 801 LDR block headers and the first stream-length block;
- verifies payload range `0x02030000..0x02032038` is inside the known free LDR
  gap and does not overlap stock load/fill blocks;
- verifies the old `0x01aa7078` BSS/zero-fill probe area remains zero-filled;
- verifies initial scale root is `0` (`default`) and initial scale type is `0`;
- verifies the D-major G-up calibration row is present;
- verifies physical white-note mapping and black-key disabled note-on path;
- verifies mode registration, shifted-setting-1 routing, helper bind/refresh
  vtables, top/lower playmode-control dispatch tables, and known-bad
  playmode helper routes remain stock;
- verifies the earlier boot-safe lower-action vtable and event-commit
  diagnostic hooks still point at payload handlers;
- verifies `0x01a0d338` calls `0x02032000`;
- verifies staged and repacked `content/display/playmode.svg` match
  `playmode-scale-type-gbundle.svg`;
- verifies staged and repacked `te-boot.ldr` match stock exactly.

Repacked archive checks:

- `firmware/op1_246_scale_shift2_event_classifier_probe_gbundle.op1` size:
  `13054193` bytes;
- archive SHA256:
  `57838a09d3af48d6fc4e3ea9989f9e1e8c41f1ca697338ecad47893ba3ea6c65`;
- CRC header matches compressed payload CRC: `0x04a83d56`;
- LZMA header uses stock properties: `5d00008000ffffffffffffffff`;
- payload SHA256:
  `181c7a0341680bdb3e50fc6e6008dc6875bbe60cf17b70dfeefdc660784135d9`;
- packaged `OP1_vdk.ldr` SHA256:
  `ab39a14f37bc9a4d368aa59bb42c843c526892090bfb66cbab6daa252e315db0`;
- packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`,
  matching stock.

Hardware test result on 2026-05-19: this build froze on startup before issuing
any error messages. Most likely cause: the first wrapper did not preserve the
stock direct-call return-side convention. In stock, `CALL 0x01a5e860` returns
with `P0 = 0x01a0d33c`; this wrapper returned with `P0` pointing inside the
payload.

### Candidate: `op1_246_scale_shift2_event_classifier_safe_gbundle.op1`

Build date: 2026-05-19.

This build kept the same diagnostic hook at
`0x01a0d338 -> 0x02032000`, but the payload is more transparent:

- calls stock classifier `0x01a5e860`;
- saves/restores the classifier result and scratch state around the diagnostic
  stamp: `R0`, `R1`, `R2`, and `P1`;
- sets `P0 = 0x01a0d33c` before `RTS`, matching the stock direct call's
  visible return-side convention.

The expected diagnostic behavior is unchanged. If knobs reach this event loop,
turning them while holding shift on `[2]` should switch the hidden scale state
out of `default` and silence black keys. Visible values may still remain
unchanged.

Verifier command:

```sh
python3 tools/verify_op1_scale_patch.py firmware/op1_246_scale_shift2_event_classifier_safe_gbundle/OP1_vdk.ldr --playmode-event-classifier-probe --d-major-g-up --payload scratch/op1_scale_patch_event_classifier_safe_gbundle.bin --stock-ldr firmware/op1_246/OP1_vdk.ldr --stock-te-boot firmware/op1_246/te-boot.ldr --expected-playmode-svg playmode-scale-type-gbundle.svg --firmware-dir firmware/op1_246_scale_shift2_event_classifier_safe_gbundle --archive firmware/op1_246_scale_shift2_event_classifier_safe_gbundle.op1
```

Verifier result:

- verifies 801 LDR block headers and the first stream-length block;
- verifies payload range `0x02030000..0x0203204c` is inside the known free LDR
  gap and does not overlap stock load/fill blocks;
- verifies the old `0x01aa7078` BSS/zero-fill probe area remains zero-filled;
- verifies initial scale root is `0` (`default`) and initial scale type is `0`;
- verifies the D-major G-up calibration row is present;
- verifies physical white-note mapping and black-key disabled note-on path;
- verifies mode registration, shifted-setting-1 routing, helper bind/refresh
  vtables, top/lower playmode-control dispatch tables, and known-bad
  playmode helper routes remain stock;
- verifies the earlier boot-safe lower-action vtable and event-commit
  diagnostic hooks still point at payload handlers;
- verifies `0x01a0d338` calls `0x02032000`;
- verifies staged and repacked `content/display/playmode.svg` match
  `playmode-scale-type-gbundle.svg`;
- verifies staged and repacked `te-boot.ldr` match stock exactly.

Repacked archive checks:

- `firmware/op1_246_scale_shift2_event_classifier_safe_gbundle.op1` size:
  `13054540` bytes;
- archive SHA256:
  `267d3b7317847b6b537c312d96dcfd0562d9219d10ca2d2efe69bf536e591e21`;
- CRC header matches compressed payload CRC: `0x8b692dc4`;
- LZMA header uses stock properties: `5d00008000ffffffffffffffff`;
- payload SHA256:
  `a4fc41c4f827e4dac8ec89b1fac67168ad339a341c3d73ada20a644bce04181b`;
- packaged `OP1_vdk.ldr` SHA256:
  `e089ff580a0ebfcfc2ed9ae19eb89b063fbde08f350d0a410658c115e9147ac1`;
- packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`,
  matching stock.

Hardware test result on 2026-05-19: this build froze on boot with no error
message. That rules out the classifier-hook route for now, even with scratch
state and `P0` restored. Keep `0x01a0d338` stock.

### Candidate: `op1_246_scale_shift2_vtable_adjusted_probe_gbundle.op1`

Build date: 2026-05-19.

This candidate backed out the event-classifier hook entirely and keeps
`0x01a0d338` stock. The only new behavior is in the payload
behind the previously boot-safe playmode lower-action vtable hook:

- the entry at `0x02031300` now jumps to an expanded diagnostic handler at
  `0x02032100`;
- the handler accepts both raw playmode-control object addresses and adjusted
  addresses produced by the stock vtable call convention;
- if edit mode 15 is active and the vtable is reached through an unexpected
  pointer, it stamps the hidden scale state to D#/mixolydian as a visible/audio
  diagnostic fallback;
- the D-major G-up calibration row is present, but initial root/type remain
  `default`/`major`.

Verifier command:

```sh
python3 tools/verify_op1_scale_patch.py scratch/OP1_vdk_scale_shift2_vtable_adjusted_probe_gbundle.ldr --payload scratch/op1_scale_patch_vtable_adjusted_probe_gbundle.bin --expected-playmode-svg playmode-scale-type-gbundle.svg --firmware-dir firmware/op1_246_scale_shift2_vtable_adjusted_probe_gbundle --archive firmware/op1_246_scale_shift2_vtable_adjusted_probe_gbundle.op1 --d-major-g-up
```

Verifier result:

- verifies 801 LDR block headers and the first stream-length block;
- verifies payload range `0x02030000..0x020321e4` is inside the known free LDR
  gap and does not overlap stock load/fill blocks;
- verifies the old `0x01aa7078` BSS/zero-fill probe area remains zero-filled;
- verifies `0x01a0d338` remains stock;
- verifies mode registration, shifted-setting-1 routing, helper bind/refresh
  vtables, dispatch tables, handler calls, indirect-event setup, and refresh
  instructions remain stock except for the known boot-safe lower hide no-ops;
- verifies staged and repacked `content/display/playmode.svg` match
  `playmode-scale-type-gbundle.svg`;
- verifies staged and repacked `te-boot.ldr` match stock exactly.

Repacked archive checks:

- `firmware/op1_246_scale_shift2_vtable_adjusted_probe_gbundle.op1` size:
  `13054708` bytes;
- archive SHA256:
  `63ca6b066b4d5eecb7bd3ad99c0d1634bfcdea8e3e08646ff853e305e7a24ab7`;
- CRC header matches compressed payload CRC: `0x8ec60b44`;
- LZMA header uses stock properties: `5d00008000ffffffffffffffff`;
- payload SHA256:
  `9a3547d182483beb275ce724d2e41cef9fcf885f854bc56a0b061932848d56ed`;
- packaged `OP1_vdk.ldr` SHA256:
  `53f7bdbe9567e84909c30d3c7dac57288f204f02a53367ed8589a22c3106b4ba`;
- packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`,
  matching stock.

Hardware test result on 2026-05-19: booted, but knobs still did not change
visible values or audio scale/type state. Treat the adjusted lower-action
vtable route as boot-safe but inert unless later activation tracing proves
otherwise.

### Candidate: `op1_246_scale_shift2_refresh_delta_proxy_gbundle.op1`

Build date: 2026-05-19.

This candidate kept the event-classifier hook backed out and left
`0x01a0d338` stock. It uses the proven-live playmode refresh
instruction hooks:

- `0x01a0dafa -> 0x02031e40`, replacing and re-emitting stock
  `R7.L = 0x2fac`;
- `0x01a0db46 -> 0x02031ec0`, replacing and re-emitting stock `R1 = 0x80`.

The new payload variant is built with `REFRESH_DELTA_PROXY=1`. The first
refresh at each site records a baseline in `0x02030190` and `0x02030194`.
Later changed refresh values step hidden `scale_root` / `scale_type`
cyclically. This avoids the old assumption that the stock refresh value would
be a small `0..127` integer.

This is still diagnostic, not the final UI. It should test the known-live top
playmode/portamento refresh path first. If that path sees knob deltas, audio
scale remapping should change and black keys should go silent once the scale
leaves `default`; visible lower values may still remain unchanged.

Verifier command:

```sh
python3 tools/verify_op1_scale_patch.py scratch/OP1_vdk_scale_shift2_refresh_delta_proxy_gbundle.ldr --playmode-refresh-delta-probe --d-major-g-up --payload scratch/op1_scale_patch_refresh_delta_proxy_gbundle.bin --stock-ldr firmware/op1_246/OP1_vdk.ldr --stock-te-boot firmware/op1_246/te-boot.ldr --expected-playmode-svg playmode-scale-type-gbundle.svg --firmware-dir firmware/op1_246_scale_shift2_refresh_delta_proxy_gbundle --archive firmware/op1_246_scale_shift2_refresh_delta_proxy_gbundle.op1
```

Verifier result:

- verifies 801 LDR block headers and the first stream-length block;
- verifies payload range `0x02030000..0x020322e0` is inside the known free LDR
  gap and does not overlap stock load/fill blocks;
- verifies the old `0x01aa7078` BSS/zero-fill probe area remains zero-filled;
- verifies initial refresh baselines are `0xffffffff` at `0x02030190` and
  `0x02030194`;
- verifies `0x01a0d338` remains stock;
- verifies mode registration, shifted-setting-1 routing, helper bind/refresh
  vtables, dispatch tables, handler calls, and indirect-event setup remain
  stock except for the known boot-safe lower hide no-ops;
- verifies the refresh hook sites point to `0x02031e40` and `0x02031ec0`;
- verifies staged and repacked `content/display/playmode.svg` match
  `playmode-scale-type-gbundle.svg`;
- verifies staged and repacked `te-boot.ldr` match stock exactly.

Repacked archive checks:

- `firmware/op1_246_scale_shift2_refresh_delta_proxy_gbundle.op1` size:
  `13054755` bytes;
- archive SHA256:
  `428294ae6bc000a00a4355db5b3af62a83161fbf33307d2004e0fb9f33369db9`;
- CRC header matches compressed payload CRC: `0xde9cc233`;
- LZMA header uses stock properties: `5d00008000ffffffffffffffff`;
- payload SHA256:
  `66dc46dacc9d5e951f33b807263ea90c5a6234a1c1edfb0527d050b6e379f08f`;
- packaged `OP1_vdk.ldr` SHA256:
  `c77a99db93a9968033728b05ffecbfa80c6be831329b85c643a37aabf4aad414`;
- packaged `playmode.svg` SHA256:
  `e4cf255e94a8e6f4fe34f9c8b32879aea18e40749c1ba234def34c19ef6378bd`,
  matching `playmode-scale-type-gbundle.svg`;
- packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`,
  matching stock.

Hardware test result on 2026-05-19: booted, but knobs did not change graphics
or audio scale/type state. Messing with stock playmode/legato reproduced the
previous note-on bookkeeping crash pattern. Treat this as failed and do not
install again unless deliberately reproducing the refresh-derived failure.

### Candidate: `op1_246_scale_shift2_mode15_commit_gbundle.op1`

Build date: 2026-05-19.

This candidate keeps the display-label work from the g-bundle builds and adds a
new hook at the stock mode-15 playmode/portamento generic-value commit calls:

- `0x019ada8a -> 0x02032600`;
- `0x019adafe -> 0x02032680`.

The wrappers call stock `0x019695be` first. After that, the playmode path
unconditionally stamps hidden scale root to `C`; the portamento path stamps
root to `C` and type to `minor`. This removes return-code ambiguity and tests
whether the known-live top two shifted `[2]` knob branches can drive the scale
state from the commit layer.

Verifier command:

```sh
PYTHONPATH=tools python3 tools/verify_op1_scale_patch.py scratch/OP1_vdk_scale_shift2_mode15_commit_gbundle.ldr --payload scratch/op1_scale_patch_mode15_commit_gbundle.bin --stock-ldr firmware/op1_246/OP1_vdk.ldr --stock-te-boot firmware/op1_246/te-boot.ldr --expected-playmode-svg playmode-scale-type-gbundle.svg --firmware-dir firmware/op1_246_scale_shift2_mode15_commit_gbundle --archive firmware/op1_246_scale_shift2_mode15_commit_gbundle.op1 --mode15-commit-probe --d-major-g-up
```

Verifier result:

- verifies 801 LDR block headers and the first stream-length block;
- verifies payload range `0x02030000..0x020326b0` is inside the known free LDR
  gap and does not overlap stock load/fill blocks;
- verifies the old `0x01aa7078` BSS/zero-fill probe area remains zero-filled;
- verifies note-wrapper black-key disable behavior and D-major G-up calibrated
  scale table semantics;
- verifies `0x019ada8a` and `0x019adafe` point to the new commit probes;
- verifies top vtable slots, active-lane selector calls, refresh hooks, event
  classifier, playmode dispatch tables, and known-bad internal handler-call
  sites remain stock;
- verifies staged and repacked `content/display/playmode.svg` match
  `playmode-scale-type-gbundle.svg`;
- verifies staged and repacked `te-boot.ldr` match stock exactly.

Repacked archive checks:

- `firmware/op1_246_scale_shift2_mode15_commit_gbundle.op1` size:
  `13054806` bytes;
- archive SHA256:
  `861ee0bc0d8058199487f00ad0ffa341311ca20f457a6ee2b4a6139dc0f67347`;
- CRC header matches compressed payload CRC: `0x84e62f1a`;
- LZMA header uses stock properties: `5d00008000ffffffffffffffff`;
- payload SHA256:
  `a9689cdc61513773387bfb6f5ad0d803f7f85b3e84aac2c7b93f0b2342e4dd88`;
- packaged `OP1_vdk.ldr` SHA256:
  `5eca7232faeaaf7fb677a180591e5d67c5803a7e82177ab3583da8300a4b8b0b`;
- packaged `playmode.svg` SHA256:
  `e4cf255e94a8e6f4fe34f9c8b32879aea18e40749c1ba234def34c19ef6378bd`,
  matching `playmode-scale-type-gbundle.svg`;
- packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`,
  matching stock.

Expected hardware test:

- Hold shift on `[2]`; the screen should still show the g-bundle SCALE/TYPE
  label experiment.
- Turning knob 1 should still change stock playmode, but should also stamp
  hidden root to `C`; because C major matches stock white-key pitches, the main
  audible clue is black keys going silent.
- Turning knob 2 should still change stock portamento, but should also stamp
  `C minor`; white-key pitches should audibly change and black keys should be
  silent.

Hardware test result on 2026-05-19: booted, but behaved no differently than
the previous attempt. It did not stamp hidden scale/type state. Treat this
mode-15 generic-commit route as inert for the visible shifted `[2]`
playmode/portamento knobs.

### Candidate: `op1_246_scale_shift2_getter_probe_gbundle.op1`

Build date: 2026-05-19.

This candidate keeps the g-bundle display asset and moves the new probe to the
playmode page getter dispatcher at `0x01a0d050`. It patches the two return
points immediately after stock case-0 and case-1 getter calls:

- `0x01a0d0c4 -> 0x02032700`;
- `0x01a0d0f4 -> 0x02032780`.

The case-0 wrapper maps the returned playmode value in `R0` into non-default
`scale_root`. The case-1 wrapper maps the returned portamento value in `R0`
into non-major `scale_type` and forces root to `C`, so the type has audible
effect. Both wrappers preserve `R0`, then re-emit `R1 = [P4]` and
`CC = R1 == 0` before returning to stock flow.

Verifier command:

```sh
PYTHONPATH=tools python3 tools/verify_op1_scale_patch.py scratch/OP1_vdk_scale_shift2_getter_probe_gbundle.ldr --payload scratch/op1_scale_patch_getter_probe_gbundle.bin --stock-ldr firmware/op1_246/OP1_vdk.ldr --stock-te-boot firmware/op1_246/te-boot.ldr --expected-playmode-svg playmode-scale-type-gbundle.svg --firmware-dir firmware/op1_246_scale_shift2_getter_probe_gbundle --archive firmware/op1_246_scale_shift2_getter_probe_gbundle.op1 --playmode-getter-probe --d-major-g-up
```

Verifier result:

- verifies 801 LDR block headers and the first stream-length block;
- verifies payload range `0x02030000..0x020327cc` is inside the known free LDR
  gap and does not overlap stock load/fill blocks;
- verifies the old `0x01aa7078` BSS/zero-fill probe area remains zero-filled;
- verifies `0x01a0d0c4` and `0x01a0d0f4` point to the new getter probes;
- verifies mode-15 handler entries and commit calls, top vtable slots,
  active-lane selector calls, refresh hooks, event classifier, playmode
  dispatch tables, and known-bad internal handler-call sites remain stock;
- verifies staged and repacked `content/display/playmode.svg` match
  `playmode-scale-type-gbundle.svg`;
- verifies staged and repacked `te-boot.ldr` match stock exactly.

Repacked archive checks:

- `firmware/op1_246_scale_shift2_getter_probe_gbundle.op1` size:
  `13054977` bytes;
- archive SHA256:
  `2e090d0db7d7b5bb6849c60ab5c8b4ec03b258d1f95af3a006b83148b35b1c22`;
- CRC header matches compressed payload CRC: `0xa848f7f6`;
- LZMA header uses stock properties: `5d00008000ffffffffffffffff`;
- payload SHA256:
  `055e55ec24170520a34ad4e22190010d1d286efca284b9e17dc94737c72d4720`;
- packaged `OP1_vdk.ldr` SHA256:
  `200257c34578277bfd9940eb7a91a4231df72e1d43400da8382bf0aaea1d1590`;
- packaged `playmode.svg` SHA256:
  `e4cf255e94a8e6f4fe34f9c8b32879aea18e40749c1ba234def34c19ef6378bd`,
  matching `playmode-scale-type-gbundle.svg`;
- packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`,
  matching stock.

Expected hardware test:

- Hold shift on `[2]`; the screen should still show the g-bundle SCALE/TYPE
  label experiment.
- If the visible playmode/portamento values come from this getter dispatcher,
  opening or turning shift `[2]` should move hidden scale state. Black keys
  should go silent once root leaves `default`, and turning the second knob
  should push the keyboard into a non-major scale type.

Hardware test result on 2026-05-19: booted, but behaved no differently than
the previous attempt and did not stamp hidden scale/type state. Treat the
playmode getter-return route at `0x01a0d0c4`/`0x01a0d0f4` as boot-safe but
inert for shifted `[2]`.

### Candidate: `op1_246_scale_shift2_vtable3c_probe_gbundle.op1`

Build date: 2026-05-19.

This candidate keeps the g-bundle display asset and moves the new probe to an
untested playmode control vtable slot. It patches:

- `0x01911208`: stock `0x01a0ef9c` -> `0x02032900`.

The wrapper saves/restores `R0`, `R1`, `R2`, and `P1`; checks edit mode `15`
or shift-held state; fixed-stamps hidden scale state to D/minor if active; and
then tail-jumps to stock `0x01a0ef9c`. This is diagnostic, not final UX.

Verifier command:

```sh
PYTHONPATH=tools python3 tools/verify_op1_scale_patch.py scratch/OP1_vdk_scale_shift2_vtable3c_probe_gbundle.ldr --payload scratch/op1_scale_patch_vtable3c_probe_gbundle.bin --stock-ldr firmware/op1_246/OP1_vdk.ldr --stock-te-boot firmware/op1_246/te-boot.ldr --expected-playmode-svg playmode-scale-type-gbundle.svg --firmware-dir firmware/op1_246_scale_shift2_vtable3c_probe_gbundle --archive firmware/op1_246_scale_shift2_vtable3c_probe_gbundle.op1 --playmode-vtable3c-probe --d-major-g-up
```

Verifier result:

- verifies 801 LDR block headers and the first stream-length block;
- verifies payload range `0x02030000..0x02032950` is inside the known free LDR
  gap and does not overlap stock load/fill blocks;
- verifies the old `0x01aa7078` BSS/zero-fill probe area remains zero-filled;
- verifies `0x01911208` points to `0x02032900`;
- verifies the failed getter-return route, mode-15 handler entries and commit
  calls, top vtable slots, active-lane selector calls, refresh hooks, event
  classifier, playmode dispatch tables, and known-bad internal handler-call
  sites remain stock;
- verifies staged and repacked `content/display/playmode.svg` match
  `playmode-scale-type-gbundle.svg`;
- verifies staged and repacked `te-boot.ldr` match stock exactly.

Repacked archive checks:

- `firmware/op1_246_scale_shift2_vtable3c_probe_gbundle.op1` size:
  `13054831` bytes;
- archive SHA256:
  `d1e6512744979972380374c05ead97c9bb8e8886bb5a20674d6fa4d94223b4ec`;
- CRC header matches compressed payload CRC: `0xf9225730`;
- LZMA header uses stock properties: `5d00008000ffffffffffffffff`;
- payload SHA256:
  `4dbf33b3390fe1f28a4b908f3542c51fe5498cee058d97998c8ce272ba7229d7`;
- packaged `OP1_vdk.ldr` SHA256:
  `5a6cac4b9405875550d8f5139d291327915ded6bed6aa9c3d37155319972d3b0`;
- packaged `playmode.svg` SHA256:
  `e4cf255e94a8e6f4fe34f9c8b32879aea18e40749c1ba234def34c19ef6378bd`,
  matching `playmode-scale-type-gbundle.svg`;
- packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`,
  matching stock.

Expected hardware test:

- Boot should start with normal piano behavior because initial `scale_root` is
  still `default`.
- Hold shift on `[2]` and/or turn shifted `[2]` knobs. If vtable slot `+0x3c`
  participates in the shifted page lifecycle/activation path, the keyboard
  should switch to the D/minor diagnostic remap and black keys should go
  silent. Visual numeric values may still not change.

Hardware test result on 2026-05-19: it booted cleanly. Knobs 1 and 2 still
performed stock playmode/portamento changes; knobs 3 and 4 did nothing, with
no visible value change and no audio/remap change. Treat playmode control
vtable slot `+0x3c` as boot-safe but inert for the shifted `[2]` lower-knob
path. The next investigation should focus on the activation/count path that
allows only two controls to receive knob events, not on adjacent vtable slots.

## Install Candidate: `op1_246_scale_shift2_indirect_unfiltered_probe_gbundle.op1`

Built on 2026-05-19 after the vtable `+0x3c` diagnostic proved boot-safe but
inert.

What changed from the previous candidate:

- Keeps the working note remap payload, the D-major G-up calibration, and the
  g-bundle `playmode.svg` that shows `SCALE` and `TYPE`.
- Keeps stock playmode/portamento behavior for shifted `[2]` knobs 1 and 2.
- Keeps the lower playmode-control visibility and lower-action vtable route.
- Hooks the six shifted playmode event-loop pre-offset sites:
  `0x01a0d4ce`, `0x01a0d4ee`, `0x01a0d67e`, `0x01a0d69c`, `0x01a0d74a`,
  and `0x01a0d76a`.
- Uses the new unfiltered diagnostic wrapper at `0x02032a00`, which stamps
  hidden scale/type to D/minor if edit mode is 15 or shift-held state is set,
  then executes the original `R2 = W[P1 + 0x28] (X)` behavior and returns.
- Leaves the event classifier, refresh hooks, active-lane selector calls,
  top-vtable slots, mode-15 handler calls, mode-15 commit calls, getter-return
  paths, playmode dispatch tables, and vtable `+0x3c` stock.

Verifier checks passed:

- payload range `0x02030000..0x02032a44` remains inside the verified free LDR
  gap and does not overlap stock load/fill blocks;
- old `0x01aa7078` BSS/zero-fill probe area remains zero-filled;
- black keys are silent for non-default scales while note-off passthrough is
  preserved;
- staged and repacked `content/display/playmode.svg` match
  `playmode-scale-type-gbundle.svg`;
- staged and repacked `te-boot.ldr` match stock exactly.

Repacked archive checks:

- `firmware/op1_246_scale_shift2_indirect_unfiltered_probe_gbundle.op1` size:
  `13054935` bytes;
- archive SHA256:
  `266868d08d203e0ddd49adf39167f380841cc75dfa2e53b9748c14d71ed796e9`;
- CRC header matches compressed payload CRC: `0xf06ddacb`;
- LZMA header uses stock properties: `5d00008000ffffffffffffffff`;
- payload SHA256:
  `0e343b1c106f36d0749214bbfeb667ce5e6a9a71394d18dce49ecad2dd18a749`;
- packaged `OP1_vdk.ldr` SHA256:
  `0e343b1c106f36d0749214bbfeb667ce5e6a9a71394d18dce49ecad2dd18a749`;
- packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`,
  matching stock.

Expected hardware test:

- Boot should start with normal piano behavior because initial `scale_root` is
  still `default`.
- Hold shift on `[2]` and turn shifted `[2]` knobs. If these pre-offset sites
  are in the live shifted event path, the keyboard should switch to the
  D/minor diagnostic remap and black keys should go silent.
- The shifted `[2]` screen may still show no numeric change for the lower rows;
  this candidate is only proving whether the broad event-loop hook fires.

Hardware test result on 2026-05-20: it booted cleanly, stock behavior stayed
normal, no D/minor stamp occurred, and knobs 3/4 still produced no visual or
audio change. Treat the pre-offset event-loop sites as boot-safe but inert for
observable shifted `[2]` knob turns, even without the active-object filter.

## Install Candidate: `op1_246_scale_shift2_indirect_all_unfiltered_probe_gbundle.op1`

Built on 2026-05-20 after inspecting the playmode event loop and finding two
earlier matching indirect-call setup sites that the previous six-site probe did
not cover.

What changed from the previous candidate:

- Keeps the working note remap payload, the D-major G-up calibration, and the
  g-bundle `playmode.svg` that shows `SCALE` and `TYPE`.
- Keeps the same unfiltered D/minor stamp wrapper at `0x02032a00`.
- Hooks all eight matching playmode event-loop pre-offset sites:
  `0x01a0d42a`, `0x01a0d44a`, `0x01a0d4ce`, `0x01a0d4ee`,
  `0x01a0d67e`, `0x01a0d69c`, `0x01a0d74a`, and `0x01a0d76a`.
- Leaves the event classifier, refresh hooks, active-lane selector calls,
  top-vtable slots, mode-15 handler calls, mode-15 commit calls, getter-return
  paths, playmode dispatch tables, and vtable `+0x3c` stock.

Verifier checks passed:

- payload range `0x02030000..0x02032a44` remains inside the verified free LDR
  gap and does not overlap stock load/fill blocks;
- old `0x01aa7078` BSS/zero-fill probe area remains zero-filled;
- black keys are silent for non-default scales while note-off passthrough is
  preserved;
- staged and repacked `content/display/playmode.svg` match
  `playmode-scale-type-gbundle.svg`;
- staged and repacked `te-boot.ldr` match stock exactly.

Repacked archive checks:

- `firmware/op1_246_scale_shift2_indirect_all_unfiltered_probe_gbundle.op1`
  size: `13055014` bytes;
- archive SHA256:
  `fbc76099a1d8662f34e1828c594c3c9f0a77ef7c35a3cb7e1213263b0ea72f39`;
- CRC header matches compressed payload CRC: `0xc6465643`;
- LZMA header uses stock properties: `5d00008000ffffffffffffffff`;
- payload SHA256:
  `50a4f90097b52f5ae574d8b59bfed4c67905510f213753d5efec744bb468a6e3`;
- packaged `OP1_vdk.ldr` SHA256:
  `12b15924b217cebba7ed8a270a25adb7a076982c013bb5c58bc5a2229191f957`;
- packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`,
  matching stock.

Expected hardware test:

- Boot should start with normal piano behavior because initial `scale_root` is
  still `default`.
- Hold shift on `[2]` and turn the shifted knobs. If the two earlier sites are
  on the live stock playmode/portamento knob path, the keyboard should switch
  to the D/minor diagnostic remap and black keys should go silent.
- The shifted `[2]` screen may still show no numeric change for the lower rows;
  this candidate is only proving whether any of the eight indirect-call setup
  sites are live.

Hardware test result on 2026-05-20: it booted cleanly, but none of knobs 1-4
changed hidden scale audio state or visible lower values. Treat all eight
matching playmode event-loop indirect-call setup sites as boot-safe but inert
for observable shifted `[2]` knob turns.

## Install Candidate: `op1_246_scale_shift2_refresh_global_poll_gbundle.op1`

Built on 2026-05-20 after the all-site indirect event-loop probe booted but did
not react to knobs 1-4.

What changed from the previous candidate:

- Keeps the working note remap payload, the D-major G-up calibration, and the
  g-bundle `playmode.svg` that shows `SCALE` and `TYPE`.
- Leaves all eight playmode event-loop indirect-call setup sites stock again.
- Uses only the proven-live shifted `[2]` refresh hook:
  `0x01a0dafa == CALL 0x02031e40` and
  `0x01a0db46 == CALL 0x02031ec0`.
- Adds payload `0x02032b00`, which baselines and polls ten 32-bit global
  input-state words from `0x018c1870..0x018c1894`.
- If any watched word changes while shift is held, stamps hidden `scale_root`
  and `scale_type` to a non-default diagnostic value so the audio remap should
  become obvious even if lower-row display values stay unchanged.

Verifier checks passed:

- payload range `0x02030000..0x02032d6c` remains inside the verified free LDR
  gap and does not overlap stock load/fill blocks;
- old `0x01aa7078` BSS/zero-fill probe area remains zero-filled;
- black keys are silent for non-default scales while note-off passthrough is
  preserved;
- staged and repacked `content/display/playmode.svg` match
  `playmode-scale-type-gbundle.svg`;
- staged and repacked `te-boot.ldr` match stock exactly.

Repacked archive checks:

- `firmware/op1_246_scale_shift2_refresh_global_poll_gbundle.op1`
  size: `13055355` bytes;
- archive SHA256:
  `f7319e3746c080b730e1aeb79fe153f416379a0684fa878b9522c5142694b4b3`;
- CRC header matches compressed payload CRC: `0xd842a4a8`;
- LZMA header uses stock properties: `5d00008000ffffffffffffffff`;
- payload SHA256:
  `444f32409e28a01809cb20a9b649d085543444a220f6c92239b1ddb7c38ead38`;
- packaged `OP1_vdk.ldr` SHA256:
  `1f73e2fe75d3665d8e0a0ccb11c545f6bde12f27e5a213bcd62712aa25a18ea3`;
- packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`,
  matching stock.

Expected hardware test:

- Boot should start with normal piano behavior because initial `scale_root` is
  still `default`.
- Hold shift on `[2]`, wait a beat for the baseline, then turn knobs 1-4. If
  any watched global input word changes, hidden scale/type should stamp to a
  non-default diagnostic scale and black keys should go silent.
- The shifted `[2]` screen may still show no numeric change for the lower rows;
  this candidate is only proving whether this global input-state cluster sees
  knob motion from the proven-live refresh path.

Hardware test result on 2026-05-20: it booted, but pressing shift on `[2]`
produced corrupted colors across the screen, a high-pitched tone, and a freeze.
Do not install it again. Most likely cause: the root refresh probe made a
nested `CALL` into helper code without preserving the original return path.

## Install Candidate: `op1_246_scale_shift2_refresh_counter_poll_gbundle.op1`

Built on 2026-05-20 after the refresh/global-poll build crashed as soon as
shift was pressed on `[2]`.

What changed from the previous candidate:

- Keeps the working note remap payload, the D-major G-up calibration, and the
  g-bundle `playmode.svg` that shows `SCALE` and `TYPE`.
- Keeps the same proven-live shifted `[2]` refresh hook:
  `0x01a0dafa == CALL 0x02031e40` and
  `0x01a0db46 == CALL 0x02031ec0`.
- Changes the root refresh probe at `0x02031e40` to preserve original `P0`,
  then tail-jump to `0x02032d80` instead of making a nested `CALL`.
- The `0x02032d80` leaf wrapper watches only `0x018c188c` and `0x018c1890`,
  restores `P0`, replays stock `R7.L = 0x2fac`, and returns directly to stock.
- Leaves the broad ten-word global-poll payload unused.

Verifier checks passed:

- payload range `0x02030000..0x02032e48` remains inside the verified free LDR
  gap and does not overlap stock load/fill blocks;
- old `0x01aa7078` BSS/zero-fill probe area remains zero-filled;
- black keys are silent for non-default scales while note-off passthrough is
  preserved;
- staged and repacked `content/display/playmode.svg` match
  `playmode-scale-type-gbundle.svg`;
- staged and repacked `te-boot.ldr` match stock exactly.

Repacked archive checks:

- `firmware/op1_246_scale_shift2_refresh_counter_poll_gbundle.op1`
  size: `13055398` bytes;
- archive SHA256:
  `c1890aa0dae14c09b05aac498b275a23fb2e02aa1aedfdd03b187517ace25bb2`;
- CRC header matches compressed payload CRC: `0xe3c84fd8`;
- LZMA header uses stock properties: `5d00008000ffffffffffffffff`;
- payload SHA256:
  `e9b8f9446de782f57c79cf1cb7f9434eef5e4e6105d9ea9b8270dfed3fdb7dd6`;
- packaged `OP1_vdk.ldr` SHA256:
  `e2e52e3674ad2dc195050abea5ee880fcd0ca2ad36a1b8323315ad53fe745b32`;
- packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`,
  matching stock.

Expected hardware test:

- Boot should start with normal piano behavior because initial `scale_root` is
  still `default`.
- First, from `[2]`, press and hold shift without turning knobs. This should no
  longer crash.
- If it stays stable, turn knobs 1-4 while holding shift. If either watched
  input counter changes, hidden scale/type should stamp to a non-default
  diagnostic scale and black keys should go silent.
- The shifted `[2]` screen may still show no numeric change for the lower rows;
  this candidate is only proving whether these two counter words see knob
  motion safely.

## Install Candidate: `op1_246_scale_shift2_refresh_loop_counter_poll_gbundle.op1`

Created after hardware proved the previous `0x018c188c`/`0x018c1890`
counter-poll candidate was boot-safe but inert.

Patch shape:

- Keeps the proven-live shifted `[2]` refresh hook at
  `0x01a0dafa == CALL 0x02031e40` and
  `0x01a0db46 == CALL 0x02031ec0`.
- The root refresh probe at `0x02031e40` preserves original `P0`, then
  tail-jumps to `0x02032e80`.
- The `0x02032e80` leaf wrapper watches only `0x018c187c` and `0x018c1884`,
  restores `P0`, replays stock `R7.L = 0x2fac`, and returns directly to stock.
- `0x018c187c` stamps hidden state to D/minor on change.
- `0x018c1884` stamps hidden state to G/mixolydian on change.

Verifier checks passed:

- payload range `0x02030000..0x02032f48` remains inside the verified free LDR
  gap and does not overlap stock load/fill blocks;
- old `0x01aa7078` BSS/zero-fill probe area remains zero-filled;
- black keys are silent for non-default scales while note-off passthrough is
  preserved;
- staged and repacked `content/display/playmode.svg` match
  `playmode-scale-type-gbundle.svg`;
- staged and repacked `te-boot.ldr` match stock exactly.

Repacked archive checks:

- `firmware/op1_246_scale_shift2_refresh_loop_counter_poll_gbundle.op1`
  size: `13055401` bytes;
- archive SHA256:
  `174ccdac4f16a921901ea205cdb926dca3c9a993cc0fcbc0b627e2d6f92af6e1`;
- CRC header matches compressed payload CRC: `0x9f103d16`;
- LZMA header uses stock properties: `5d00008000ffffffffffffffff`;
- payload SHA256:
  `a3ff7f51a5990fea85f23184e0d4dc073f296b6fce8934043b71b10d0702d167`;
- packaged `OP1_vdk.ldr` SHA256:
  `c6842a697ea01ef9e2d48d84b1cd9a694fc5d656257932829d1aeb1e0a981554`;
- packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`,
  matching stock.

Expected hardware test:

- Boot should start with normal piano behavior because initial `scale_root` is
  still `default`.
- From `[2]`, press and hold shift without turning knobs. This should be stable.
- If stable, turn knobs 1-4 while holding shift. If either watched event-loop
  counter changes, hidden scale/type should stamp to a non-default diagnostic
  scale and black keys should go silent.
- Visual values may still remain unchanged; this build is only testing whether
  these two event-loop counters see the live knob motion safely.

Hardware test result on 2026-05-20: it booted with no crashes, but knobs 1-4
produced no visible or audio change. Treat `0x018c187c` and `0x018c1884` as
safe to read through the tail-return refresh wrapper but inert for observable
shifted `[2]` knob motion.

## Install Candidate: `op1_246_scale_shift2_refresh_event_value_poll_gbundle.op1`

Created after hardware proved the previous `0x018c187c`/`0x018c1884`
loop-counter candidate was boot-safe but inert.

Patch shape:

- Keeps the proven-live shifted `[2]` refresh hook at
  `0x01a0dafa == CALL 0x02031e40` and
  `0x01a0db46 == CALL 0x02031ec0`.
- The root refresh probe at `0x02031e40` preserves original `P0`, then
  tail-jumps to `0x02032f80`.
- The `0x02032f80` leaf wrapper watches only `0x018c1880`, restores `P0`,
  replays stock `R7.L = 0x2fac`, and returns directly to stock.
- Any observed change in `0x018c1880` stamps hidden state to D/minor.

Verifier checks passed:

- payload range `0x02030000..0x02033014` remains inside the verified free LDR
  gap and does not overlap stock load/fill blocks;
- old `0x01aa7078` BSS/zero-fill probe area remains zero-filled;
- black keys are silent for non-default scales while note-off passthrough is
  preserved;
- staged and repacked `content/display/playmode.svg` match
  `playmode-scale-type-gbundle.svg`;
- staged and repacked `te-boot.ldr` match stock exactly.

Repacked archive checks:

- `firmware/op1_246_scale_shift2_refresh_event_value_poll_gbundle.op1`
  size: `13055162` bytes;
- archive SHA256:
  `9e8865517b25fd9dd2e2c2f0e3f1eebff2f415f591fee37809ad366c3b512e22`;
- CRC header matches compressed payload CRC: `0xd0b16702`;
- LZMA header uses stock properties: `5d00008000ffffffffffffffff`;
- payload SHA256:
  `11a9283c024b52ac1b238f40121e37b8962fa4317666bdde04d945884f4bb831`;
- packaged `OP1_vdk.ldr` SHA256:
  `18ab7ed7d6429aa54e1334e7de8f6c77167431c9419e057edf3cdd58bcb31e8d`;
- packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`,
  matching stock.

Expected hardware test:

- Boot should start with normal piano behavior because initial `scale_root` is
  still `default`.
- From `[2]`, press and hold shift without turning knobs. This should be stable.
- If stable, turn knobs 1-4 while holding shift. If the watched event-value
  word changes, hidden scale/type should stamp to D/minor and black keys should
  go silent.
- Visual values may still remain unchanged; this build is only testing whether
  the event-value word sees live shifted `[2]` knob motion safely.

Hardware test result on 2026-05-20: it booted with no crashes, but knobs 1-4
produced no visible or audio change. Treat `0x018c1880` as safe to read through
the shift-byte-gated tail-return refresh wrapper but inert for observable
shifted `[2]` knob motion.

## Install Candidate: `op1_246_scale_shift2_refresh_event_value_mode15_poll_gbundle.op1`

Created after hardware proved the previous shift-byte-gated `0x018c1880`
event-value poll candidate was boot-safe but inert.

Patch shape:

- Keeps the proven-live shifted `[2]` refresh hook at
  `0x01a0dafa == CALL 0x02031e40` and
  `0x01a0db46 == CALL 0x02031ec0`.
- The root refresh probe at `0x02031e40` preserves original `P0`, then
  tail-jumps to `0x02032f80`.
- The `0x02032f80` leaf wrapper watches only `0x018c1880` while current edit
  mode at `0xff907d58` is `15`.
- The wrapper restores `P0`, replays stock `R7.L = 0x2fac`, and returns
  directly to stock.
- Any observed change in `0x018c1880` while edit mode `15` is active stamps
  hidden state to D/minor.

Verifier checks passed:

- payload range `0x02030000..0x02033018` remains inside the verified free LDR
  gap and does not overlap stock load/fill blocks;
- old `0x01aa7078` BSS/zero-fill probe area remains zero-filled;
- black keys are silent for non-default scales while note-off passthrough is
  preserved;
- staged and repacked `content/display/playmode.svg` match
  `playmode-scale-type-gbundle.svg`;
- staged and repacked `te-boot.ldr` match stock exactly.

Repacked archive checks:

- `firmware/op1_246_scale_shift2_refresh_event_value_mode15_poll_gbundle.op1`
  size: `13055020` bytes;
- archive SHA256:
  `9bc6909b319557a17b221e5b6d13f2fed8fa88e280aed4352ca0907524d66d6e`;
- CRC header matches compressed payload CRC: `0x5c482fb7`;
- LZMA header uses stock properties: `5d00008000ffffffffffffffff`;
- payload SHA256:
  `a576bc7b506091b823b54416bb465b72ebbc1086746abbdb61deca5231d4c9d8`;
- packaged `OP1_vdk.ldr` SHA256:
  `6e2c0b7fccf48b62dc63cff22a6faddd1b57661c36e7c9530fa7609595a495f0`;
- packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`,
  matching stock.

Expected hardware test:

- Boot should start with normal piano behavior because initial `scale_root` is
  still `default`.
- From `[2]`, press and hold shift without turning knobs. This should be stable.
- If stable, turn knobs 1-4 while holding shift. If the watched event-value
  word changes while edit mode `15` is active, hidden scale/type should stamp
  to D/minor and black keys should go silent.
- Visual values may still remain unchanged; this build is testing whether edit
  mode `15` is the right gate for the event-value poll.

## Install Candidate: `op1_246_scale_unshifted_2_4_aif_probe_gbundle.op1`

Created after the shifted `[2]` P5 field scan proved that only the two stock
top-control fields move in the shifted refresh object. This candidate switches
from trying to make shifted `[2]` work directly to logging known four-knob pages
for comparison.

Patch shape:

- Keeps the working scale remap, black-key mute behavior, and D-major
  calibration row.
- Leaves shifted `[2]` refresh instructions stock:
  - `0x01a0dafa` stock;
  - `0x01a0db46` stock.
- Hooks unshifted `[2]` ADSR at `0x01913ac2 -> 0x02033a00`.
- Hooks unshifted `[4]` LFO at `0x01a48ffe -> 0x02033d00`.
- Hooks AIF export at `0x0199d8b4 -> 0x02033800`.
- ADSR wrapper logs `P5+0x5c..P5+0x78`, replays stock `R0.L = 0x10b0`, and
  returns.
- LFO wrapper logs `P4+0x5c..P4+0x90`, replays stock `R0.L = 0x60fc`, and
  returns.

Verifier checks passed:

- Payload range `0x02030000..0x02033df0` remains inside the verified free LDR
  gap and does not overlap stock load/fill blocks;
- old `0x01aa7078` BSS/zero-fill probe area remains zero-filled;
- shifted `[2]` refresh hooks remain stock for this diagnostic;
- staged and repacked `content/display/playmode.svg` match
  `playmode-scale-type-gbundle.svg`;
- staged and repacked `te-boot.ldr` match stock exactly.

Repacked archive checks:

- `firmware/op1_246_scale_unshifted_2_4_aif_probe_gbundle.op1` size:
  `13055471` bytes;
- archive SHA256:
  `9ae1f3e95c223d22f175581de873d5d3d036452da88a4d61b2b5a5cec3ba3f27`;
- CRC header matches compressed payload CRC: `0x10acb024`;
- LZMA header uses stock properties: `5d00008000ffffffffffffffff`;
- payload SHA256:
  `56565bc1a26316a3cdac1a22fb4b99ed21618383aff3395f246f5b2f9d4da677`;
- packaged `OP1_vdk.ldr` SHA256:
  `54332058dc908ef1d4bb77f17483c3703a2d1f5a5cc7008f512b81987d248f98`;
- packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`,
  matching stock.

Expected hardware test:

- Boot should start with normal piano behavior because initial `scale_root` is
  still `default`.
- In unshifted `[2]`, turn all four knobs in order.
- In unshifted `[4]`, turn all four knobs in order.
- Enter disk mode, copy exported AIF files into `_logs`, and decode with:

```sh
python3 tools/inspect_op1_aif_markers.py _logs
```

Expected useful result:

- ADSR entries use `0xffffffbf` for proof and `0xffffffb0..0xffffffb7` for
  fields `+0x5c..+0x78`.
- LFO entries use `0xffffffaf` for proof and `0xffffffa0..0xffffffad` for
  fields `+0x5c..+0x90`.

Hardware result:

- AIF log decoded with `count=32`, `overflow=1`, `active=2`.
- The unshifted `[2]` ADSR hook worked and logged repeated changes.
- Observed ADSR fields before overflow:
  - `+0x6c`
  - `+0x70`
- No useful `[4]` LFO data was captured because ADSR repeated ticks filled the
  ring.

## Install Candidate: `op1_246_scale_unshifted_2_4_aif_firstchange_gbundle.op1`

Created to reduce the unshifted `[2]`/`[4]` probe noise after the previous
candidate overflowed.

Patch shape:

- Same hook sites as the previous unshifted probe:
  - `0x01913ac2 -> 0x02033a00`
  - `0x01a48ffe -> 0x02033d00`
  - `0x0199d8b4 -> 0x02033800`
- Adds changed-field masks at `0x020333c8` and `0x020333cc`.
- Logs only the first observed change for each ADSR/LFO watched field.
- Keeps shifted `[2]` refresh hooks stock.

Verifier checks passed:

- Payload range `0x02030000..0x02033e30` remains inside the verified free LDR
  gap and does not overlap stock load/fill blocks;
- old `0x01aa7078` BSS/zero-fill probe area remains zero-filled;
- staged and repacked `te-boot.ldr` match stock exactly.

Repacked archive checks:

- `firmware/op1_246_scale_unshifted_2_4_aif_firstchange_gbundle.op1` size:
  `13055219` bytes;
- archive SHA256:
  `eef24419e4fa628d8eb0e14fa835081662debe542ebaa5a1a0d15bc2cecaae78`;
- CRC header matches compressed payload CRC: `0x5511978f`;
- LZMA header uses stock properties: `5d00008000ffffffffffffffff`;
- payload SHA256:
  `bed92200a293dbe61fe8e4d538846cfcccf0c8e8cc2b1d43fe07b14dd4b051a5`;
- packaged `OP1_vdk.ldr` SHA256:
  `c7e66d274a8a90b2c757c97c02719447c06dd284a93eb38bdb1739771068868a`;
- packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`,
  matching stock.

Hardware result:

- AIF log decoded with `count=5`, `overflow=0`, `active=2`.
- Observed unshifted `[2]` ADSR fields:
  - `+0x6c`
  - `+0x70`
  - `+0x74`
  - `+0x78`
- No unshifted `[4]` LFO entries were captured in this run.

## Install Candidate: `op1_246_scale_shift2_p5wide_firstchange_gbundle.op1`

Created after the unshifted `[2]` ADSR first-change probe found the likely
four-knob field band at object offsets `+0x6c..+0x78`. This candidate tests
whether shifted `[2]` has analogous live lower-lane storage farther down the
same `P5` object than the earlier scan checked.

Patch shape:

- Keeps the working scale remap, black-key mute behavior, D-major calibration
  row, and SCALE/TYPE `playmode.svg`.
- Hooks shifted `[2]` refresh wrappers:
  - `0x01a0dafa -> 0x02031e40`;
  - `0x01a0db46 -> 0x02031ec0`.
- The refresh logger scans `P5+0x5c..P5+0x78` and logs only the first observed
  change for each field.
- Hooks AIF export at `0x0199d8b4 -> 0x02033800`.

Verifier checks passed:

- Payload range `0x02030000..0x02033e30` remains inside the verified free LDR
  gap and does not overlap stock load/fill blocks;
- old `0x01aa7078` BSS/zero-fill probe area remains zero-filled;
- known-bad playmode dispatch handler calls and event classifier remain stock;
- staged and repacked `content/display/playmode.svg` match
  `playmode-scale-type-gbundle.svg`;
- staged and repacked `te-boot.ldr` match stock exactly.

Repacked archive checks:

- `firmware/op1_246_scale_shift2_p5wide_firstchange_gbundle.op1` size:
  `13055300` bytes;
- archive SHA256:
  `6d6d074b82bff8a3c642731f315e97cdd629f1d50b25cbc4f430aa2585af134e`;
- CRC header matches compressed payload CRC: `0x15ff7169`;
- LZMA header uses stock properties: `5d00008000ffffffffffffffff`;
- payload SHA256:
  `038a1d1610c98d1848febdceadb83447872e4632b34ed5b5e8ee2bb7e6a87df8`;
- packaged `OP1_vdk.ldr` SHA256:
  `6c45108d39eea824862fd9077dc8639022bf1d4281d7dd95396ac7b3d481ba7d`;
- packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`,
  matching stock.

Hardware result:

- AIF log decoded with `count=2`, `overflow=0`, `active=0`.
- Only root/type proof entries appeared.
- No fields in `P5+0x5c..P5+0x78` changed.

## Install Candidate: `op1_246_scale_shift2_global_slots_firstchange_gbundle.op1`

Created after the shifted `[2]` P5-wide probe showed no movement in the
ADSR-like field band. This candidate switches from "current refresh object"
to fixed global playmode/control slots.

Patch shape:

- Keeps the working scale remap, black-key mute behavior, D-major calibration
  row, and SCALE/TYPE `playmode.svg`.
- Hooks shifted `[2]` refresh wrappers:
  - `0x01a0dafa -> 0x02031e40`;
  - `0x01a0db46 -> 0x02031ec0`.
- The root refresh logger scans fields `+0x1c` and `+0x20` for six fixed
  slots at `0xffb00000 + lane*0x60`.
- Hooks AIF export at `0x0199d8b4 -> 0x02033800`.

Verifier checks passed:

- Payload range `0x02030000..0x02033e78` remains inside the verified free LDR
  gap and does not overlap stock load/fill blocks;
- old `0x01aa7078` BSS/zero-fill probe area remains zero-filled;
- known-bad playmode dispatch handler calls and event classifier remain stock;
- staged and repacked `content/display/playmode.svg` match
  `playmode-scale-type-gbundle.svg`;
- staged and repacked `te-boot.ldr` match stock exactly.

Repacked archive checks:

- `firmware/op1_246_scale_shift2_global_slots_firstchange_gbundle.op1` size:
  `13055862` bytes;
- archive SHA256:
  `64f1bee3d5e93f108d61431a4b7b68c8f918e431033a7ba39c119e9a44bca66f`;
- CRC header matches compressed payload CRC: `0x523ac5af`;
- LZMA header uses stock properties: `5d00008000ffffffffffffffff`;
- payload SHA256:
  `faa1e8c1671a23e40f839cd6f513579a613b6c269b27e685e0a7a0328ef254a0`;
- packaged `OP1_vdk.ldr` SHA256:
  `509d1ba0f83b1d2e00996cf52b916e9789de2e57b3b549b8b16e5ea953781038`;
- packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`,
  matching stock.

Hardware result:

- AIF log decoded with `count=2`, `overflow=0`, `active=0`.
- Only root/type proof entries appeared.
- No fixed global control-slot fields changed.

## Install Candidate: `op1_246_scale_shift2_p5ptr_mid_firstchange_gbundle.op1`

Created after the fixed global-slot probe also came back proof-only. This
candidate logs the actual shifted `[2]` refresh object pointer, then scans the
remaining untested middle field band in that live object.

Patch shape:

- Keeps the working scale remap, black-key mute behavior, D-major calibration
  row, and SCALE/TYPE `playmode.svg`.
- Hooks shifted `[2]` refresh wrappers:
  - `0x01a0dafa -> 0x02031e40`;
  - `0x01a0db46 -> 0x02031ec0`.
- The root refresh logger logs the live `P5` pointer and scans
  `P5+0x34..P5+0x58`.
- Hooks AIF export at `0x0199d8b4 -> 0x02033800`.

Verifier checks passed:

- Payload range `0x02030000..0x02033eb4` remains inside the verified free LDR
  gap and does not overlap stock load/fill blocks;
- old `0x01aa7078` BSS/zero-fill probe area remains zero-filled;
- known-bad playmode dispatch handler calls and event classifier remain stock;
- staged and repacked `content/display/playmode.svg` match
  `playmode-scale-type-gbundle.svg`;
- staged and repacked `te-boot.ldr` match stock exactly.

Repacked archive checks:

- `firmware/op1_246_scale_shift2_p5ptr_mid_firstchange_gbundle.op1` size:
  `13055913` bytes;
- archive SHA256:
  `9c619e11952348209637ec42845f05f7fb544c0e5ebe8af42dff7ae427d8c639`;
- CRC header matches compressed payload CRC: `0xfcace916`;
- LZMA header uses stock properties: `5d00008000ffffffffffffffff`;
- payload SHA256:
  `ac8e4e7471bd863121fcc04ab5e5ab366f0fc60b7593f4ca2ff9a8b62563d462`;
- packaged `OP1_vdk.ldr` SHA256:
  `6040d094d5067f7c2efd569dc58ef1409c3aa3b649938fe3888b6acab01114d5`;
- packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`,
  matching stock.

Hardware result:

- AIF log decoded with `count=3`, `overflow=0`, `active=0`.
- The live shifted `[2]` helper object pointer was `0x01de4c88`.
- No fields in `P5+0x34..P5+0x58` changed.

## Install Candidate: `op1_246_scale_shift2_source_array_snapshot_gbundle.op1`

Created after the live helper object proved to have only the two stock moving
fields. This candidate inspects the source array resolved inside the shifted
`[2]` refresh helper before the helper computes playmode/portamento values.

Patch shape:

- Keeps the working scale remap, black-key mute behavior, D-major calibration
  row, and SCALE/TYPE `playmode.svg`.
- Hooks the shifted `[2]` source-array resolver call:
  - `0x01a0da54 -> 0x02033f20`;
  - the wrapper calls original `0x01a2843c` and returns its `R0` unchanged.
- Snapshots the resolved object pointer, array start/end/count, and slots 0-7.
- Leaves shifted refresh value instructions stock:
  - `0x01a0dafa` stock;
  - `0x01a0db46` stock.
- Hooks AIF export at `0x0199d8b4 -> 0x02033800`.

Verifier checks passed:

- Payload range `0x02030000..0x02034364` remains inside the verified free LDR
  gap and does not overlap stock load/fill blocks;
- old `0x01aa7078` BSS/zero-fill probe area remains zero-filled;
- known-bad playmode dispatch handler calls and event classifier remain stock;
- staged and repacked `content/display/playmode.svg` match
  `playmode-scale-type-gbundle.svg`;
- staged and repacked `te-boot.ldr` match stock exactly.

Repacked archive checks:

- `firmware/op1_246_scale_shift2_source_array_snapshot_gbundle.op1` size:
  `13055975` bytes;
- archive SHA256:
  `54cc2cb021e16645c3b04e3943726759b50bf6e6f4ddb33ce10f61ecf3418fc6`;
- CRC header matches compressed payload CRC: `0xf6e2c070`;
- LZMA header uses stock properties: `5d00008000ffffffffffffffff`;
- payload SHA256:
  `e260b9d097eba5a58c97022124e59882392f3a121aaa1bf62449dc900a472806`;
- packaged `OP1_vdk.ldr` SHA256:
  `2433d7d2b72d4844861ac8eb1bcfeb80f1ee482ff864dac9829b07b097ee883f`;
- packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`,
  matching stock.

## Patch Direction

Current user preference: use shifted setting-2, keeping the existing playmode and portamento controls as the first two knobs and adding scale/type as the latter two knobs:

- `scale`: `default`, `C`, `C#`, `D`, ..., `B`
- `type`: `major`, `minor`, `mixolydian`, etc.

Initial behavior:

- `scale = default`: preserve stock OP-1 chromatic keyboard behavior.
- `type = major`: default type value, but ignored while scale is `default`.
- When scale is not `default`, remap white physical keys to consecutive degrees of the selected scale.
- When scale is not `default`, disable black physical keys for note-on while still allowing note-off passthrough for safety.

Implementation sketch:

1. Add a small remap payload in the `0x02025800..0x02040000` LDR gap. Completed experimentally after the failed BSS placement.
2. Call it instead of `note_key_to_sound_note` in the three synth note paths; the wrapper still calls the original mapper. Completed experimentally.
3. Gate it on two global bytes: scale root and scale type. Completed experimentally.
4. Expose those bytes on the existing shifted setting-2 mode-15 page by patching the unused knob-table entries `2` and `3`. Completed in the knob-only build.
5. Make the lower two shifted-setting-2 slots visible while leaving the stock helper vtable untouched and avoiding custom bind-time code. Completed in the `playmode_code_unhide` and `no_helper_hooks` builds.
6. Route the live shifted-setting-2 event path for the latter controls. The playmode control vtable entry `0x019111f8 -> 0x02031300`, event-loop commit hooks at `0x01a0d544`, `0x01a0d616`, and `0x01a0d6ee`, mode-15 top-proxy hooks at `0x018de1e0`/`0x018de1e4`, mode-15 handler-entry probes at `0x019ada82`/`0x019adaf2`, filtered and unfiltered event-loop pre-offset probes at `0x01a0d42a`, `0x01a0d44a`, `0x01a0d4ce`, `0x01a0d4ee`, `0x01a0d67e`, `0x01a0d69c`, `0x01a0d74a`, and `0x01a0d76a`, lower playmode-control dispatch entries `0x018f5918`, `0x018f591c`, `0x018f59b4`, and `0x018f59b8`, adjusted lower-action vtable handling, refresh-derived value handling, active-lane selector remapping, top-vtable action slots, mode-15 generic-value commit hooks, playmode getter-return hooks, and vtable `+0x3c` all booted but were inert or crash-prone. Wrapping stock calls inside the playmode-control dispatch handlers froze on boot, so those calls are now no-touch. The fixed-stamp refresh probe proved `0x01a0dafa`/`0x01a0db46` execute on shifted `[2]`, but decoding those refresh values without the shift gate was also inert and exposed a mono/legato note-bookkeeping crash. A broad refresh/global-poll build crashed on shift, likely due a nested `CALL` from a frameless probe, so that shape is no-touch. Both event-classifier wrapper builds at `0x01a0d338` froze on boot, so that call is now no-touch. Current direction: use AIF logging from the balanced shifted `[2]` refresh wrappers to test the wider `P5+0x5c..+0x78` field band discovered from unshifted `[2]` ADSR.
7. Repack with stock-preserved tar metadata and stock LZMA properties, then test only after confirming stock te-boot rollback works.

## Open Questions

- How to route the final lower SCALE/TYPE controls once the live value bridge
  is proven.
- How the stock shifted-setting-2 page wires its two active value controls, and
  whether two additional controls can be cloned/activated without touching the
  boot-sensitive constructor calls.
- Whether black keys should remain muted long term or eventually access accidentals outside the selected scale through a separate option.
- Whether the scale/type values should persist across reboot. A RAM-only first patch is simpler and safer; DB-backed persistence is a later step.

## Current Resume Point: Source-Array Routing

Latest confirmed log:

```text
_logs/20110913_0734.aif
```

Decoded shifted `[2]` source-array snapshot:

```text
object=0x01ab3238
start=0x014c3104
end=0x014c3124
count=8
slot0=0x00000000
slot1=0x3f202851
slot2=0x3f5fffc0
slot3=0x3f274e9d
slot4=0x00000000
slot5=0x00000000
slot6=0x00000000
slot7=0x00000000
```

Working interpretation:

- Each OP-1 mode/page appears to have bespoke control objects rather than a
  single global knob input path.
- Shifted `[2]` likely receives or derives only the stock playmode/portamento
  control lanes.
- The object creation/population path is now more important than additional
  blind polling of value fields.

Current firmware to test:

```text
firmware/op1_246_scale_shift2_source_array_post_refresh_direct_gbundle.op1
```

Previous log result:

- `firmware/op1_246_scale_shift2_source_array_change_gbundle.op1` proved
  shifted `[2]` source-array slots 4, 5, 6, and 7 all move.
- Stock refresh consumes slot4 and slot5 for playmode/portamento.
- New working hypothesis: slot6 and slot7 are the lower knob source lanes and
  can directly drive SCALE/TYPE.

What the current driver does:

- Hooks the same resolver call at `0x01a0da54`.
- Reads source-array slot6, converts it to root `0..12`, and writes
  `0x02030180`.
- Reads source-array slot7, converts it to type `0..7`, and writes
  `0x02030181`.
- Does not hook AIF export; this is a behavior build rather than a log build.

Previous behavior result:

- `firmware/op1_246_scale_shift2_source_array_driver_gbundle.op1` froze when
  shift was pressed on `[2]` and produced a high-pitched noise.
- The source-array logger had been safe, so the no-touch part is the driver
  variant that called stock float/math helpers from inside the resolver wrapper.

Current raw driver change:

- Still reads source-array slots 6/7.
- Uses local raw IEEE threshold comparisons instead of stock helper calls.
- Still writes only the hidden scale root/type bytes.

Raw driver hardware result:

- `firmware/op1_246_scale_shift2_source_array_rawdriver_gbundle.op1` still
  froze when shift was pressed on `[2]`.
- Crash stack included `0x02034484` and `0x01a0da58`, proving the resolver-time
  driver path was still involved.
- New no-touch rule: do not write hidden scale globals from the source-array
  resolver wrapper.

Current post-refresh change:

- Leaves resolver call `0x01a0da54` stock.
- Hooks `0x01a0dab4`, after stock refresh has already received and used the
  source-array object in `P4`.
- Caches slots 6/7 to scratch words.
- Applies cached values from the note path before remapping notes.

Post-refresh hardware result:

- `firmware/op1_246_scale_shift2_source_array_post_refresh_cache_gbundle.op1`
  crashed as soon as a note was played, even before pressing `[2]`.
- That means the note-path application must ignore unpopulated cache values.

Current valid-gated change:

- Adds cache-valid flag at `0x020301cc`.
- Note path applies cached slot6/slot7 values only if the valid flag is set.
- Post-refresh hook sets the valid flag after slot7 is cached.

Valid-gated hardware result:

- Pressing a key while holding shift on `[2]` froze the OP-1.
- After shift `[2]` plus knob movement, pressing a key froze with
  `SEQSTAT 0x21 : RETX 0x2`.
- New no-touch rule: do not apply cached source-array values from the note
  path. The note path should only read the existing scale root/type globals.

Current direct post-refresh change:

- Leaves resolver call `0x01a0da54` stock.
- Hooks `0x01a0dab4`, after stock refresh has assigned and used `P4`.
- Reads slots 6/7 from `P4`, converts them to root/type, and writes the
  existing scale root/type globals from that post-refresh context.
- Removes the note-path cache application entirely.

Verification summary:

- Archive SHA256:
  `698ea3d2d91acefee42fd6678b8d5b2b9f64efffa9363afb4d3c51ae60e54bf8`
- `OP1_vdk.ldr` SHA256:
  `e9f831974cf943f1927d4ab1e760fbf748fdf924040aa1fabb80c83167d86329`
- Payload SHA256:
  `aa5e5fb165dcc1c195da76f664e65fe4f2d256a52b9202b041229346a6c0981f`
- `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and verified byte-for-byte stock in staged and repacked firmware.

Resume checklist:

1. First hardware check: play notes before touching `[2]`; they should behave
   normally because there is no note-path cache application.
2. Hold shift on `[2]`. If this freezes, the direct post-refresh write context
   is unsafe and should become no-touch.
3. If shift `[2]` is safe, turn knobs 3/4 and then play notes. Ask whether
   audio scale/type changes.
4. If audio changes but visual values do not, add a conservative label/value
   refresh path.
5. If audio does not change, build a logging variant that records the direct
   post-refresh computed root/type bytes.
6. If the build crashes, add the exact symptom to
   `notes/crash-and-no-touch-ledger.md` before trying another hook.

Update:

- The direct post-refresh driver froze as soon as shift was pressed on `[2]`.
- Crash:

```text
SEQSTAT 0x21 : RETX 0x1a0d350
ADDR 0x1 : STATUS 0
0xffa00424
0xffa035a8
0x1a431ae
0x1a9c290
0xffa09d3e
```

Current no-touch rule:

- Do not write `scale_root` / `scale_type` from shifted `[2]` source-array
  resolver or post-refresh UI hooks.
- Do not apply shifted `[2]` source-array cache values from the note path.
- The shifted `[2]` source-array hooks are currently for logging only.

Current firmware to test:

```text
firmware/op1_246_scale_shift2_post_refresh_aif_p4_probe_gbundle.op1
```

What it does:

- Leaves resolver call `0x01a0da54` stock.
- Hooks post-refresh `0x01a0dab4` only to log the `P4` source-array object and
  slot6/slot7 values through AIF export.
- Does not write hidden scale globals, does not cache to the note path, and
  does not compute root/type in the UI refresh context.

Verification summary:

- Archive SHA256:
  `94297b2bea65750abd493cda68e9460cb2b7bc69c40c5d658c2274a1f99bfb1e`
- `OP1_vdk.ldr` SHA256:
  `6687381273b2b42c67c8b90d7868014614e67eb1a39150e444f7c1a27e293178`
- Payload SHA256:
  `f090ea2a5f2d2a540ebde463671bb3b069bb3f484f5bc165ea5d38a004446e45`
- `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and verified byte-for-byte stock in staged and repacked firmware.

Resume checklist:

1. Ask whether `firmware/op1_246_scale_shift2_post_refresh_aif_p4_probe_gbundle.op1`
   boots and whether holding shift on `[2]` is stable.
2. If it freezes on shift, retire `0x01a0dab4` as a live hook site for anything
   beyond stock epilogue replacement.
3. If it boots, ask for exported AIF files in `_logs` after turning knobs 1-4
   while holding shift on `[2]`.
4. Decode with `python3 tools/inspect_op1_aif_markers.py _logs`.
5. If labels 66/67 move for knobs 3/4, use those raw values from a safer
   commit context, not from the post-refresh UI hook.

Update:

- `firmware/op1_246_scale_shift2_post_refresh_aif_p4_probe_gbundle.op1`
  froze when shift was held on `[2]`.
- Crash top:

```text
SEQSTAT 0x24 : RETX 0x1a54d84
ADDR 0x7fff7ffc : STATUS 0x20000
```

Revised interpretation:

- Do not retire `0x01a0dab4` yet. The crash likely came from nested logging
  `CALL`s clobbering the return register before an `RTS` return to the stock
  epilogue.
- New test: same read-only P4 logger, but the hook owns the complete stock
  epilogue and exits with `JUMP (P0)`.

Current firmware to test:

```text
firmware/op1_246_scale_shift2_post_refresh_aif_p4_tail_probe_gbundle.op1
```

Verification summary:

- Archive SHA256:
  `b5fcf21442759289217baa08ac0f9f896aaa432b717fe7583684f862125a5833`
- `OP1_vdk.ldr` SHA256:
  `f1fc45c5af27e39049c01b1607ca892689cf387fa5ff0c7a60aab409fe145c21`
- Payload SHA256:
  `7b70e28964787cdcd9535791e55c3b92469e63520112ea0023be2ba4049e1719`
- `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and verified byte-for-byte stock in staged and repacked firmware.

Resume checklist:

1. Ask whether `firmware/op1_246_scale_shift2_post_refresh_aif_p4_tail_probe_gbundle.op1`
   boots and whether holding shift on `[2]` is stable.
2. If it freezes, get the crash top; only ask for the full trace if the top
   differs from prior failures.
3. If stable, ask for exported AIF files in `_logs` after turning knobs 1-4
   while holding shift on `[2]`.
4. Decode with `python3 tools/inspect_op1_aif_markers.py _logs`.

Update:

- The tail-exit P4 AIF logger was stable.
- Decoded log:

```text
object=0x01ab3238
start=0x014b0ccc
end=0x014b0cec
count=8
slot6 current=0x3f800000
slot7 current=0x3d7fe200
slot6-change previous=0x3f77fff0 current=0x3f800000
slot7-change previous=0x3dfff200 current=0x3d7fe200
```

Current firmware to test:

```text
firmware/op1_246_scale_shift2_source_array_post_refresh_direct_tail_gbundle.op1
```

What it does:

- Uses the now-stable `0x01a0dab4` post-refresh `P4` hook.
- Reads source-array slots 6/7, converts them to root/type, writes
  `scale_root` / `scale_type`, and exits with the corrected stock-epilogue
  tail path.
- Leaves AIF export stock.

Verification summary:

- Archive SHA256:
  `bc278775deb63067a9abbdec5dd5c1f74cd45b116adc59c70854b289640e389d`
- `OP1_vdk.ldr` SHA256:
  `e0d496010e825e29805fcd999e3eea0149cc93bbf8736c38e32fc93e381ff29b`
- Payload SHA256:
  `7cbd22b01572f4134235f2c2a996e89986da80f7627e6a0e5513628f4b9d748e`
- `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and verified byte-for-byte stock in staged and repacked firmware.

Resume checklist:

1. Ask whether `firmware/op1_246_scale_shift2_source_array_post_refresh_direct_tail_gbundle.op1`
   boots and holding shift on `[2]` remains stable.
2. Ask whether knobs 3/4 change audio scale root/type.
3. Ask whether screen values move; visuals may still lag because this build
   writes hidden globals only.
4. If stable but values feel quantized incorrectly, tune the raw slot-to-root
   and slot-to-type thresholds using another AIF probe.
5. If it crashes, record the crash top and re-evaluate whether writing globals
   from the UI context is unsafe despite the fixed return path.

Hardware result:

- `firmware/op1_246_scale_shift2_source_array_post_refresh_direct_tail_gbundle.op1`
  was stable.
- Holding shift on `[2]` and turning knobs 3/4 changed note audio.
- Screen values did not update.
- On boot, black keys were already disabled because this candidate was built
  with the old D-major audio probe macro, which initialized `scale_root` to a
  non-default value.

Current corrected behavior build:

```text
firmware/op1_246_scale_shift2_direct_tail_default_gbundle.op1
```

What it changes from the previous behavior build:

- Keeps the working post-refresh direct-tail audio path.
- Keeps the D-major G-up calibration row in the sorted scale table.
- Removes the D-major audio-probe initial root, so boot starts at
  `scale_root=0` / default and black keys should behave normally until a
  non-default scale is selected.

Verification summary:

- Archive SHA256:
  `689ce59fbdf4e9034cc206551f006f922d4ce0fb6b2c5e040a351e09fd269244`
- `OP1_vdk.ldr` SHA256:
  `c85712ee44f0c13c4e9d55e4b0a96f948dff28f0d92d504aea6969266468c3b8`
- Payload SHA256:
  `30201e7ab3394ad783a8d41c04f2ed018fb79cba252a7e48630670006912dcc0`
- `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and verified byte-for-byte stock in staged and repacked firmware.

Resume checklist:

1. Ask whether `firmware/op1_246_scale_shift2_direct_tail_default_gbundle.op1`
   boots with stock/default piano behavior and black keys working.
2. Ask whether holding shift on `[2]` and turning knobs 3/4 still changes
   audio scale/type.
3. Confirm black keys go silent only after selecting a non-default scale.
4. Screen values are expected not to update yet; next work should connect the
   visible shifted `[2]` values to the same slot6/slot7 state.

Hardware result:

- Confirmed: the corrected default-tail build works.
- Boot/default behavior is stock enough that black keys work until a
  non-default scale is selected.
- Holding shift on `[2]` and turning knobs 3/4 changes audio.
- Screen values still do not change.

Current UI-refresh experiment:

```text
firmware/op1_246_scale_shift2_direct_tail_ui_refresh_gbundle.op1
```

What it changes:

- Starts from the working default-tail behavior build.
- After the post-refresh P4 hook writes hidden `scale_root` / `scale_type`, it
  calls the existing `playmode_refresh_scale_labels_from_singleton` helper.
- That helper binds `gval` / `dtval` from the known shifted `[2]` helper object
  `0x01de4c88` if needed, then writes the current root/type display strings.
- This is a safety probe for whether SVG text updates are safe from the same
  fixed-tail hook.

Verification summary:

- Archive SHA256:
  `6cfbf63e5c740bbef7cb7cdd6ed9925a5b0866bec9e02e461a5df36a198b10f6`
- `OP1_vdk.ldr` SHA256:
  `c51e8cc88fe6775de1cacb688257450b579ed6073f09b913b741caa485551589`
- Payload SHA256:
  `dde9cb8b1b1ee8935e27e8ad1a2b2dceb6fa95b638621d9ca34ebde41255a448`
- `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and verified byte-for-byte stock in staged and repacked firmware.

Resume checklist:

1. Ask whether `firmware/op1_246_scale_shift2_direct_tail_ui_refresh_gbundle.op1`
   boots and holding shift on `[2]` is stable.
2. Ask whether knobs 3/4 still change audio.
3. Ask whether the visible lower values change to root/type names.
4. If it crashes on shift, avoid calling SVG text update helpers from
   `0x01a0dab4`.
5. If stable but values still do not move, the hardcoded helper object or
   `gval`/`dtval` lookup path is wrong; build an AIF probe to log whether
   `playmode_bind_scale_groups` finds nonzero text objects.

Hardware result:

- `firmware/op1_246_scale_shift2_direct_tail_ui_refresh_gbundle.op1` freezes
  immediately when `[2]` is selected and shift is pressed.
- No error trace was reported.
- Updated no-touch rule: do not call the SVG/text helper path
  (`playmode_refresh_scale_labels_from_singleton`,
  `playmode_bind_scale_groups`, `playmode_update_scale_texts`, `SVG_FIND`,
  or `SVG_TEXT_SET`) from the `0x01a0dab4` post-refresh tail hook.

Current diagnostic candidate:

```text
firmware/op1_246_scale_shift2_direct_tail_ui_snapshot_aif_gbundle.op1
```

What it changes:

- Keeps the known-good default-tail audio behavior.
- Adds the AIF export hook back.
- From the same post-refresh hook, logs a one-shot snapshot instead of calling
  any SVG/text helper:
  - `P5` and `P4`;
  - saved caller `R0..R3` and `P0..P2`;
  - `playmode_scale_value_obj` and `playmode_type_value_obj`;
  - current hidden scale root/type;
  - source-array slot6 and slot7 raw values.

Verification summary:

- Archive SHA256:
  `2e0453819a509f11433c87f30b56c975e97277a2f57fa05228f93a116b391459`
- `OP1_vdk.ldr` SHA256:
  `bcd45b2c60adce76c8e00ab47d8f46bb04379e942a4313c4440e4946e9f6b6a4`
- Payload SHA256:
  `8c2dbae85e8cb02795b5b0a3aca072c2a08ae3a536fb238c99b4e29f6263c693`
- `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and verified byte-for-byte stock in staged and repacked firmware.

Resume checklist:

1. Ask whether `firmware/op1_246_scale_shift2_direct_tail_ui_snapshot_aif_gbundle.op1`
   boots and shift `[2]` is stable.
2. Ask the user to open `[2]`, hold shift once, turn knobs 3/4 a little, then
   enter disk mode and copy exported AIF files into `_logs`.
3. Run `python3 tools/inspect_op1_aif_markers.py _logs` and inspect labels
   `68..81`.
4. If `P5` differs from the previously observed `0x01de4c88`, try the next UI
   bind/update experiment using the live `P5` object instead of the hardcoded
   singleton, but not from `0x01a0dab4` unless a safer call site is found.
5. If `playmode_scale_value_obj` and `playmode_type_value_obj` are still zero,
   the visible values were never bound; search for a safe bind-time context
   rather than trying to update text from the post-refresh hook.

Hardware result:

- Stable, no crash.
- Pressing shift on `[2]` immediately disabled black keys before knob turns.
- Knobs 3/4 still appeared to change audio.
- Screen values did not change.
- Exported AIF log decoded as:

```text
P5 current=0x01de4c88
P4 current=0x01ab3238
saved R0=0x00000000 R1=0x00000000 R2=0xffffffe8 R3=0x00800000
saved P0=0x014c3104 P1=0x014c3104 P2=0x01a3bbe4
playmode_scale_value_obj=0x00000000
playmode_type_value_obj=0x00000000
scale globals root=6 type=5
slot6=0x3f080110
slot7=0x3f280150
```

Interpretation:

- The hardcoded `P5` helper object was correct for this context.
- The visible value text objects were not bound; both cached object globals
  were zero.
- The immediate black-key disable happened because the direct-tail hook wrote
  non-default hidden scale/type from already-live slot6/slot7 values as soon
  as shifted `[2]` opened.

Current behavior candidate:

```text
firmware/op1_246_scale_shift2_direct_tail_change_gated_gbundle.op1
```

What it changes:

- Keeps the same post-refresh direct-tail audio path.
- On first observation of slot6 and slot7, records their raw values and does
  not write hidden scale globals.
- On later slot changes, updates `scale_root` / `scale_type`.
- No AIF export hook in this build.
- Screen values are still expected not to move.

Verification summary:

- Archive SHA256:
  `941fd7182a0c3b04fa77a6441751286fe47f9025c8a9d7ea0ef2c475e7f9c628`
- `OP1_vdk.ldr` SHA256:
  `fb1979d7fa243a0a966fe64012720af9d323c23a2827c84dcd71d27562cb9233`
- Payload SHA256:
  `f573f3c6825567cf25b6d6ccd8ae533753a1d0d58524da7aae9780b41360af5c`
- `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and verified byte-for-byte stock in staged and repacked firmware.

Resume checklist:

1. Ask whether `firmware/op1_246_scale_shift2_direct_tail_change_gated_gbundle.op1`
   boots.
2. On an instrument, press `[2]`, hold shift, and test black keys before
   turning knobs. They should still work if the initial gate succeeded.
3. Turn knob 3 or 4 while holding shift. Audio should change, and black keys
   should go silent only after the scale root becomes non-default.
4. Screen values are expected to remain static; the next UI task is finding a
   safe bind-time context because value object pointers were zero in the log.

Hardware result:

- The first-observation gate fixed the important behavior: black keys did not
  disable until the user changed to a new scale.
- The orange knob no longer appeared to affect scale type.
- After many orange-knob turns and repeated checking, the OP-1 eventually
  froze.

Interpretation:

- Root gating is useful and should stay.
- The type-side gate is suspect. Either it suppresses slot7 changes or it
  introduces a stability problem after repeated orange-knob movement.

Current behavior candidate:

```text
firmware/op1_246_scale_shift2_root_gated_type_direct_gbundle.op1
```

What it changes:

- Keeps first-observation gating only for slot6 / scale root, so pressing
  shift on `[2]` should not disable black keys.
- Sends slot7 / scale type through the simpler direct path that worked in the
  earlier default-tail build.
- Leaves screen values unchanged.
- Leaves AIF export stock.

Verification summary:

- Archive SHA256:
  `1fdd469f3d9606c8708438ac638c2f882afe6c319457d91372de342736f051ce`
- `OP1_vdk.ldr` SHA256:
  `8c6a28828d305a895141ee7a3a5a641b6e2b5abefd9d7cb1aaed6782a73e030d`
- Payload SHA256:
  `6f3deeda0fd03b42ac4afa35761c5134d0746fdf6cd20127bcde84379a76240d`
- `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and verified byte-for-byte stock in staged and repacked firmware.

Resume checklist:

1. Ask whether `firmware/op1_246_scale_shift2_root_gated_type_direct_gbundle.op1`
   boots.
2. Press `[2]`, hold shift, and test black keys before turning knobs. They
   should still work.
3. Turn knob 3 to enter a non-default root; black keys should then go silent.
4. Turn knob 4 and check whether scale type changes audibly again.
5. Watch for any freeze during extended orange-knob turning.

Hardware result:

- Same behavior as the two-sided gated build.
- Orange / knob 4 did not audibly change type.
- After turning orange far in one direction, then back, the OP-1 eventually
  froze.

Interpretation:

- The type-side first-observation gate was not the only problem.
- The remaining suspect cluster is the older lower-action/event hooks that are
  still present in the behavior builds and can call the label-refresh helper
  during orange/type paths.
- Since post-refresh slot6/slot7 is the working audio source, those older
  hooks should be removed from the next behavior attempt.

Current behavior candidate:

```text
firmware/op1_246_scale_shift2_no_legacy_ui_root_gated_type_direct_gbundle.op1
```

What it changes:

- Keeps root first-observation gating.
- Keeps post-refresh direct type writes from slot7.
- Leaves legacy playmode lower-action vtable stock.
- Leaves playmode source-3/source-4 event commit hooks stock.
- Keeps lower-slot hide no-ops and the SCALE/TYPE asset.
- Leaves AIF export stock.

Verification summary:

- Archive SHA256:
  `6ed9955c1a0ee76653b2f1668d815151887ba76cd0c0d97f53ffa525b2b64b1f`
- `OP1_vdk.ldr` SHA256:
  `eca954d3440d43d42f6b112572a33878b49fb43fd2814b4e41c58de8c1f373e1`
- Payload SHA256:
  `6f3deeda0fd03b42ac4afa35761c5134d0746fdf6cd20127bcde84379a76240d`
- `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and verified byte-for-byte stock in staged and repacked firmware.

Resume checklist:

1. Ask whether `firmware/op1_246_scale_shift2_no_legacy_ui_root_gated_type_direct_gbundle.op1`
   boots.
2. Confirm shift `[2]` alone does not disable black keys.
3. Check knob 3/root still changes audio and disables black keys only after a
   non-default root.
4. Turn knob 4 both directions; report whether type changes audibly and
   whether the previous far-turn/back-turn freeze still occurs.
5. If orange still does nothing or crashes, build an AIF-only slot7 logger with
   type writes disabled and the legacy hooks stock, then inspect slot7 values.

Older-build comparison reported after this candidate was built:

- The user re-tested
  `firmware/op1_246_scale_shift2_direct_tail_default_gbundle.op1`.
- It did not freeze in the same way as the newer orange-knob attempts.
- After turning the orange/type dial a lot, turning it back, and then playing a
  specific key, it crashed with:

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

- This looks like the same `s_note_ons` bookkeeping family as the earlier
  legato/playmode crash.
- The most plausible mechanism is that the note-on path stores or starts a
  remapped note, then after scale/type churn the note-off or later note event
  recomputes a different note and the global controller's per-physical-key
  note-on array no longer matches.
- The next candidate should preserve the currently working post-refresh direct
  slot6/slot7 driver and add per-physical-key note tracking so note-off reuses
  the exact remapped note produced by note-on.

Current hardware-test candidate:

```text
firmware/op1_246_scale_shift2_no_legacy_note_track_gbundle.op1
```

What it changes:

- Keeps the no-legacy UI/control-hook stance from
  `op1_246_scale_shift2_no_legacy_ui_root_gated_type_direct_gbundle`.
- Keeps direct post-refresh P4 source-array slot6/slot7 writes into hidden
  scale/type.
- Adds a 24-key note table in the payload:
  - note-on stores the final remapped note by physical key;
  - note-off loads and clears the stored remapped note instead of recomputing
    through the current scale/type state.
- Leaves playmode screen value updating unsolved; this is a crash-stability
  candidate, not a visual candidate.

Verification summary:

- Archive SHA256:
  `d73d8064933d5cd18cf57be53762fe3e77e6cad24054403259051bc4200cd0e2`
- `OP1_vdk.ldr` SHA256:
  `8c9e9abd88af22db6a71d55508e541085542bb23c5dac284a2e6c56507786678`
- Payload SHA256:
  `91c9218d4fe7ad0cec8fd6394179da124d68e108299b052b92ef9a6588d46832`
- `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and verified byte-for-byte stock in staged and repacked firmware.

Resume checklist:

1. Install `firmware/op1_246_scale_shift2_no_legacy_note_track_gbundle.op1`.
2. Confirm boot and normal black-key behavior before touching scale/type.
3. On an instrument, go to `[2]`, hold shift, and turn knob 3 just enough to
   enter a non-default root. Black keys should then go silent.
4. Turn knob 4/orange far in both directions and back, then play the key that
   reproduced the `s_note_ons` crash in
   `op1_246_scale_shift2_direct_tail_default_gbundle`.
5. If this does not crash but orange/type still does not audibly change, resume
   with an AIF-only slot7 logger that disables type writes and records the raw
   slot7 value while turning orange.

Hardware result:

- Booted.
- Knobs 3 and 4 did nothing. This felt like a regression from
  `op1_246_scale_shift2_direct_tail_default_gbundle`.

Interpretation:

- The "no legacy hooks" stance was too aggressive. It likely removed one of
  the playmode control/event paths that actually made knobs 3/4 reach the
  hidden scale/type state.
- Also do not use the root first-observation gate as the baseline for knob
  recovery; it may suppress the first useful root movement.
- Return to the known-good `direct_tail_default` routing and add only
  note-off tracking.

Replacement hardware-test candidate:

```text
firmware/op1_246_scale_shift2_direct_tail_note_track_gbundle.op1
```

What it changes:

- Starts from the working `direct_tail_default` behavior:
  - mode 15 knobs 3/4 routed into the payload;
  - legacy playmode control lower-action hook active;
  - playmode source-3/source-4 event commit hooks active;
  - post-refresh direct slot6/slot7 writes active;
  - lower hide calls still no-oped.
- Adds the per-physical-key note table mitigation:
  - note-on stores the final remapped note by physical key;
  - note-off loads and clears that stored note instead of recomputing through
    whatever scale/type state exists later.
- Keeps `scale_root=0` / default on boot and keeps the D-major G-up calibrated
  row for when D major is selected.
- Leaves screen value updating unsolved.

Verification summary:

- Archive SHA256:
  `da3f02a84f436884d43c6e1b12153c4b1ea00047426bfa713f8f48ea2d204c81`
- `OP1_vdk.ldr` SHA256:
  `ca24812a0007055836e36319cc7ac6e9157327019f27795fb600693cc5250710`
- Payload SHA256:
  `6e10c66507472470353beb6e9185fb81ebf57ee6255774edc5af41b6cf93ede7`
- `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and verified byte-for-byte stock in staged and repacked firmware.

Resume checklist:

1. Install `firmware/op1_246_scale_shift2_direct_tail_note_track_gbundle.op1`.
2. Confirm boot and stock/default black-key behavior before touching shifted
   `[2]`.
3. Hold shift on `[2]` and turn knobs 3 and 4. They should behave like the
   older `direct_tail_default` build and change audio, even though screen
   values likely still do not move.
4. Stress orange/knob 4 by turning far in both directions and back.
5. Then play the key that reproduced the old `s_note_ons` crash. If it still
   crashes, the per-key note table is not sufficient and the next build should
   add AIF logging around the note-on/note-off wrapper rather than changing UI
   hooks again.

Hardware result:

- No crashes.
- Knobs 3 and 4 both worked.
- Remaining bug: simply pressing shift on `[2]` shifted the scale away from
  default before any knob value was changed.

Interpretation:

- The legacy hook route plus note tracking is the current best behavior
  baseline.
- The shift-open bug is the known direct-tail eagerness: post-refresh slot6 is
  already non-default when the shifted page opens, and the direct driver writes
  it immediately.
- The next candidate should keep the working/crash-free route and gate only
  the root/slot6 first observation. Keep type/slot7 direct so orange remains
  as close as possible to the working build.

Current hardware-test candidate:

```text
firmware/op1_246_scale_shift2_direct_tail_rootgate_note_track_gbundle.op1
```

What it changes:

- Starts from `op1_246_scale_shift2_direct_tail_note_track_gbundle`.
- Keeps the legacy playmode control/event hook route that restored knobs 3/4.
- Keeps per-physical-key note tracking.
- Adds first-observation gating only for source-array slot6 / scale root:
  pressing shift on `[2]` should not leave `default`;
  turning knob 3 should still update root once the raw slot value changes.
- Leaves source-array slot7 / scale type direct, so knob 4 should remain closer
  to the working build.
- Screen value updating is still unsolved.

Verification summary:

- Archive SHA256:
  `b08443bed6cf196e019991836485fbe0afea7e2334e21e437c824f108b6fedbb`
- `OP1_vdk.ldr` SHA256:
  `62adb1454689d9f5e1f0d51bcf01bd04fa492472a659ef00601d976007f30d5a`
- Payload SHA256:
  `91c9218d4fe7ad0cec8fd6394179da124d68e108299b052b92ef9a6588d46832`
- `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and verified byte-for-byte stock in staged and repacked firmware.

Resume checklist:

1. Install
   `firmware/op1_246_scale_shift2_direct_tail_rootgate_note_track_gbundle.op1`.
2. Boot, open an instrument, press `[2]`, then hold shift without turning any
   knobs. The scale should stay default and black keys should keep working.
3. Turn knob 3 while holding shift. Root should change and black keys should go
   silent only after the root becomes non-default.
4. With a non-default root selected, turn knob 4 and check whether type changes
   audibly.
5. Stress orange/knob 4 far both directions and back; report any crash or
   freeze.

Hardware result:

- Good: pressing shift on `[2]` no longer automatically changed scale away
  from default.
- Bad: turning the white/root knob made the shifted screen stay up even after
  shift was released. Keys still played, but the rest of the OP-1 was
  effectively frozen.
- Bad: orange/type appeared to do nothing and eventually fully froze the OP-1.

Interpretation:

- Root first-observation gating fixed the stale shift-open root stamp, but it
  interacts badly with the shifted screen lifecycle once knob 3 changes.
- The post-refresh direct writer remains suspect. It caused the stale
  shift-open write in direct-tail builds, and the gated version can wedge the
  screen.
- Next candidate should remove the post-refresh writer entirely while keeping
  the legacy knob/event route and note tracking. This is intentionally
  diagnostic: if knobs still work, the direct writer is unnecessary and should
  stay out; if knobs stop working, the writer is necessary but must be gated
  by a different signal than first observed slot6.

Current hardware-test candidate:

```text
firmware/op1_246_scale_shift2_legacy_note_track_gbundle.op1
```

What it changes:

- Starts from the same legacy knob/event route that made knobs 3/4 work.
- Keeps per-physical-key note tracking.
- Removes the post-refresh P4 source-array direct writer entirely; verifier
  confirms the `0x01a0dab4` post-refresh epilogue is stock.
- Keeps the lower-slot hide no-ops and SCALE/TYPE display asset.
- Screen value updating is still unsolved.

Verification summary:

- Archive SHA256:
  `27a2fae2c946adcf2c33359dab7dedee7d3eb5c334b95f7a95af33d7a429f454`
- `OP1_vdk.ldr` SHA256:
  `d947697adba73ffb694bb3a9838fb21c430086ae325b06ae26bc8f7e7c687ff0`
- Payload SHA256:
  `183301e5e6c449713aa8b8913e65c29105fc915ab5ff7ba1773a27ce89f4c282`
- `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and verified byte-for-byte stock in staged and repacked firmware.

Resume checklist:

1. Install `firmware/op1_246_scale_shift2_legacy_note_track_gbundle.op1`.
2. Press `[2]`, hold shift, and do not turn knobs. It should stay default and
   black keys should keep working.
3. Turn knob 3 and check whether scale/root changes audibly.
4. Turn knob 4 and check whether type changes audibly.
5. If knobs do not work, resume by building a direct-writer AIF logger that
   records a stronger "actual knob changed" signal before writes. If knobs do
   work, keep post-refresh direct writes removed permanently.

Relative-baseline candidate:

```text
firmware/op1_246_scale_shift2_relative_note_track_gbundle.op1
```

Reason for this candidate:

- `direct_tail_note_track` was the last candidate where both knobs changed the
  audio and did not crash, but simply opening shifted `[2]` could stamp a
  non-default scale before the user moved a knob.
- `rootgate_note_track` prevented that first stale root stamp, but changing the
  white/root knob could wedge the shifted-screen lifecycle, and orange/type
  still did not behave safely.
- This build treats the first raw value seen for shifted `[2]` source slots 6
  and 7 as the current neutral position. It stores that raw value and does not
  change root/type until a later raw value moves above or below that baseline.
- Movement is relative only: raw slot6 steps root up/down through
  `default, C, C#, D, ... B`; raw slot7 steps type up/down through the current
  type list.
- A shifted `[2]` bind/open path clears only the relative "seen" flags. The next
  post-refresh observation becomes the fresh neutral position, which should
  avoid jumps after using the same knob elsewhere.

What it keeps:

- The working direct-tail route for knobs 3/4.
- Per-physical-key remapped-note tracking for safe note-off behavior.
- The SCALE/TYPE display asset in `content/display/playmode.svg`.
- Stock playmode/portamento behavior for knobs 1/2.

What it changes:

- Source-array post-refresh writes no longer convert the raw slot value into an
  absolute scale/type. They compare each new raw value to the last seen raw
  value and step by one.
- First observation after shifted `[2]` opens only establishes the baseline.
- Both root and type get the same relative-baseline treatment.

Risk/caveat to remember:

- If the bind/open reset helper runs continuously rather than once per shifted
  screen open, knobs 3/4 may appear inert because every refresh would become a
  new baseline. If that happens, do not discard the relative-step idea; move the
  baseline reset to a rarer lifecycle point or remove the reset and keep a
  session-level first-observation baseline.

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

## Current Install Candidate: No-Default C-Major Mapping

```text
firmware/op1_246_scale_shift2_no_default_cmajor_gbundle.op1
```

This branches from the working `rootlower` full-keyboard build and removes the
old `default` root concept.

Current behavior:

- Initial SCALE/TYPE is `c` + `major`.
- The SCALE list is now `c, c#, d, d#, e, f, f#, g, g#, a, a#, b`; there is no
  `default` entry.
- Exactly `c major` behaves like stock piano keys, including black keys.
- Any other selected root/type, including `c minor`, disables black keys and
  remaps the OP-1 white keys with the existing full-keyboard range-fit mapper.
- Shifted `[2]` labels, visible values, relative knob behavior, D-major
  calibration, and note-off tracking are preserved from `rootlower`.

Verification:

- Payload range `0x02030000..0x020356c0` remains inside the verified free LDR
  gap.
- Verifier result: passed, including the C-major pass-through guard.
- Repacked archive SHA256:
  `64def1b84f500dcc5bf72667b8bc992edf030688a6aa5c5a377d0bb1e29802ef`
- Packaged `OP1_vdk.ldr` SHA256:
  `48df298aff0998fb10cd4172738d837eb7021086d7d639fb822be8d0e5794756`
- Payload SHA256:
  `8524db22b35e9a508f95e3e61f4ba6ae119eb8c4e5bb4f4e553fdc14a205006a`
- Packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and verified byte-for-byte stock in staged and repacked firmware.

Test checklist:

1. Install
   `firmware/op1_246_scale_shift2_no_default_cmajor_gbundle.op1`.
2. Boot, open an instrument, press `[2]`, and hold shift. Confirm SCALE shows
   `c` and TYPE shows `major`; there should be no `default` value.
3. In `c major`, play white and black keys. They should behave like stock.
4. Turn orange/knob 4 to `minor`. Without changing root, black keys should go
   silent and white keys should remap to `c minor`.
5. Turn white/knob 3 to another root such as `d` or `e`. Black keys should stay
   silent and the white keys should remap to that selected scale.
6. Release shift and confirm the shifted screen disappears normally.

## Previous Basis: Rootlower Full-Keyboard Mapping

```text
firmware/op1_246_scale_shift2_relative_visible_values_rootlower_gbundle.op1
```

User decision on 2026-05-22: abandon the C-anchor/range-adjustment branch and
return to the whole-keyboard behavior. Future changes should branch from this
`rootlower` build and should not define `SCALE_C_ANCHOR_DRIVER` unless we are
deliberately revisiting the abandoned C-anchor experiment.

Behavior at that point:

- Default still behaves like stock.
- Shifted `[2]` shows SCALE/TYPE labels and visible values.
- Knobs 3/4 control root/type through the relative knob baseline strategy.
- Black keys are disabled for non-default scales.
- The scale mapper uses the OP-1's whole white-key range rather than anchoring
  scale degree 0 to physical C.

Verification:

- Verifier result: passed.
- Repacked archive SHA256:
  `80d0638b53dd561e5e665e0f81d888c123831a57b3eca685d2de1fc4f687e1d2`
- Packaged `OP1_vdk.ldr` SHA256:
  `af2b920f8012458673007f2de2de385a7134fcfcb8418bdf458f0e8ea1e6dad6`
- Packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and verified byte-for-byte stock in staged and repacked firmware.

## Abandoned Branch: C-Anchor Mute OOB

```text
firmware/op1_246_scale_shift2_relative_visible_values_canchor_mute_oob_gbundle.op1
```

This branch changed the scale quantizer anchor from the OP-1's lowest white
key, F, to physical C, then muted high notes that would exceed the stock
`0..23` note-state range. It booted as a candidate, but the user decided the
lost top-key behavior is not worth it. Treat this as historical only.

C-anchor quantization candidate:

```text
firmware/op1_246_scale_shift2_relative_visible_values_canchor_gbundle.op1
```

Reason for this candidate:

- User confirmed the lowercase-root display build works, then observed that
  the scale degree sequence was anchored to the OP-1's lowest white key, F.
- This candidate changes the note remapper so physical C is scale degree 0.
  For example, in D major, physical C now maps to D instead of the old
  range-fit note.
- The working shifted `[2]` knob route, lowercase SCALE display values, TYPE
  display values, black-key mute behavior, note-off tracking, and stock-refresh
  value update path are preserved.

Implementation:

- Adds `SCALE_C_ANCHOR_DRIVER`.
- Keeps the existing white-key detector table, but changes how its white-key
  index is interpreted:
  - white keys below physical C use the previous scale degrees;
  - physical C starts degree 0;
  - keys above C continue through the scale by octave.
- Uses the ordered `scale_table` intervals for degree order instead of the
  sorted range-fit table when the C-anchor driver is enabled.
- If a high mapped note would exceed the stock `0..23` note range, the remapper
  falls back to the original stock note rather than emitting an out-of-range
  note.

Verification:

- Payload range `0x02030000..0x020356d0` remains inside the verified free LDR
  gap.
- Verifier now has a `--c-anchor` semantic check:
  - C major preserves stock white notes;
  - D major starts on the physical C key.
- Repacked archive SHA256:
  `4f1d9195ba2816032188e47144fc4cc2d3ecadd647a54b792b1cbb5d36fa1037`
- Packaged `OP1_vdk.ldr` SHA256:
  `25de30fc84ec05b15e6dfe24a65a63d7f07d8bdc7b131f0f72d0ae75cc670c1d`
- Payload SHA256:
  `661de3d6b1c722665018ccdc03f909afe1c8da2270c14df4837f4450de7542cd`
- Packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and verified byte-for-byte stock in staged and repacked firmware.

Test checklist:

1. Install
   `firmware/op1_246_scale_shift2_relative_visible_values_canchor_gbundle.op1`.
2. Confirm shifted `[2]` still shows SCALE/TYPE and both values update.
3. Confirm default still behaves like stock.
4. Select C major and confirm the white keys behave like normal white keys.
5. Select D major and compare against the reference scale keyboard: physical C
   should now be the start of the D-major layout.
6. Check the top two white keys in D major. The second-to-top key should play;
   the top key should be silent rather than duplicating or crashing.
7. Also test one or two higher roots/types where the top key may exceed the
   legal range. Those out-of-bounds keys should behave like black keys.

Resume checklist:

1. Install
   `firmware/op1_246_scale_shift2_relative_note_track_gbundle.op1`.
2. Boot, open an instrument, press `[2]`, then hold shift without turning any
   knobs. The scale should remain default and black keys should still work.
3. While still holding shift, turn the white knob one or two clicks. Root should
   step audibly; once root is non-default, black keys should go silent.
4. Release shift. The shifted screen should disappear normally and the rest of
   the OP-1 should remain responsive.
5. Use the white knob somewhere else, return to shifted `[2]`, and hold shift
   without turning knobs. The scale should not jump on open.
6. Turn the orange knob slowly in both directions and check whether type changes
   audibly without freezing.
7. Stress both knobs only after the above passes. Report whether visuals change,
   whether audio changes, and whether either knob eventually freezes.

Hardware result:

- Confirmed good by user: "everything works as expected / hoped."
- This is the first behavior-complete baseline for shifted `[2]` scale/type
  control:
  - opening shifted `[2]` does not unexpectedly leave default;
  - knobs 3/4 control scale root/type;
  - non-default scales disable black keys;
  - no crash or shifted-screen wedge was observed in the reported test.

Current stable baseline:

```text
firmware/op1_246_scale_shift2_relative_note_track_gbundle.op1
```

Next likely work:

- Preserve this exact behavior path as the known-good baseline before any
  cleanup.
- Improve/update visible shifted `[2]` values so the screen reflects scale and
  type changes.
- Consider persistence only after display behavior is solved and this baseline
  remains recoverable.

Visible-value candidate:

```text
firmware/op1_246_scale_shift2_relative_visible_values_gbundle.op1
```

Reason for this candidate:

- Starts from the confirmed-good relative-baseline behavior build.
- Keeps the audio/key-remap path display-free inside the `0x01a0dab4`
  post-refresh source-array hook, because calling SVG/text helpers there froze
  earlier builds.
- Adds one new hook at the later stock playmode helper refresh/redraw call
  `0x01a0db7c`. This is after stock playmode/portamento text has already been
  formatted, so it is a more natural place to update visible text.

What it changes:

- The shifted `[2]` bind reset still clears the relative encoder baselines, and
  now also clears cached `gval`/`dtval` text-object pointers.
- The new stock-refresh wrapper lazily finds `gval` and `dtval` from the live
  playmode SVG object, writes the current `scale_root` / `scale_type` names,
  then calls the original stock redraw helper.
- It does not call SVG/text helpers from the source-array relative step.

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

Resume checklist:

1. Install
   `firmware/op1_246_scale_shift2_relative_visible_values_gbundle.op1`.
2. Boot, open an instrument, press `[2]`, then hold shift without turning
   knobs. It should not crash or leave default unexpectedly.
3. Confirm the screen still shows SCALE and TYPE.
4. Turn white/knob 3. Audio/root should change as in the confirmed-good
   baseline, and the SCALE value should visibly change to the root name.
5. Turn orange/knob 4. Audio/type should change, and the TYPE value should
   visibly change to the type name.
6. Release shift and confirm the shifted screen disappears normally.
7. If it freezes on shifted `[2]`, revert to the confirmed-good
   `relative_note_track` baseline and avoid the stock-refresh text wrapper.

Hardware result for visible-value candidate:

- User confirmed the visible values change.
- TYPE/orange display path works: knob 4 shows names like major/minor/etc.
- SCALE/root display path moves, but shows symbols instead of the expected
  root letters.
- Interpretation: the later stock-refresh display hook and text-object binding
  are alive. The likely bug is formatting/slot width for the root name table:
  TYPE entries were already 16-byte padded, while root entries were still
  effectively 8-byte slots.

Root-name slot-width fix candidate:

```text
firmware/op1_246_scale_shift2_relative_visible_values_root16_gbundle.op1
```

What changed versus `relative_visible_values_gbundle`:

- `scale_root_name` now points at a new 16-byte padded root display table at
  `0x02035600`.
- The old 8-byte root table at `0x02030760` is left as inert legacy bytes, but
  the live display path no longer uses it.
- TYPE display handling is unchanged.
- The known-good relative audio/key-remap path is unchanged.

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

Root16 test checklist:

1. Install
   `firmware/op1_246_scale_shift2_relative_visible_values_root16_gbundle.op1`.
2. Boot, open an instrument, press `[2]`, and hold shift without turning
   knobs. It should not crash or leave default unexpectedly.
3. Confirm SCALE and TYPE labels are visible.
4. Turn white/knob 3. Audio/root should change and SCALE should show
   `default`, `C`, `C#`, `D`, etc. instead of symbols.
5. Turn orange/knob 4. Audio/type should still change and TYPE should still
   show major/minor/mixolydian/etc.
6. Release shift and confirm the shifted screen disappears normally.

Hardware result for root16 candidate:

- User reported the result looked the same: SCALE still showed symbols. The
  photo showed TYPE rendering correctly as `MAJOR` while SCALE looked like a
  non-letter glyph plus `#`.
- New interpretation: the OP-1 text setter/display font likely expects
  lowercase ASCII strings and maps uppercase bytes to alternate glyphs. This
  matches TYPE, because the table stores lowercase `major`/`minor` and the
  screen renders uppercase.

Lowercase-root display candidate:

```text
firmware/op1_246_scale_shift2_relative_visible_values_rootlower_gbundle.op1
```

What changed versus `root16`:

- The 16-byte padded root display table remains at `0x02035600`.
- Root strings are now lowercase ASCII: `default`, `c`, `c#`, `d`, etc.
- The display is still expected to render them in the OP-1 uppercase visual
  style, as TYPE already does for lowercase type names.
- Audio/key-remap behavior and TYPE display are unchanged.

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

## 2026-05-22 Current Resume Point: Root-Pending Anti-Drift

Current candidate:

```text
firmware/op1_246_scale_shift2_root_pending_gbundle.op1
```

Use this as the next test build after
`op1_246_scale_shift2_bulk_rebaseline_gbundle.op1`.

What led here:

- `op1_246_scale_shift2_synth_only_no_default_cmajor_gbundle.op1` is the
  current known-good baseline for synth-only behavior. Drum mode is not remapped
  and shifted `[2]` scale/type rows do not appear in drum mode.
- The first global-state candidates did not stop per-instrument raw source
  values from affecting the shared scale/type state.
- `op1_246_scale_shift2_bulk_rebaseline_gbundle.op1` almost worked, but root
  slowly drifted upward across repeated instrument changes while type stayed
  stable.

Current hypothesis:

- The source-array post-refresh relative driver is the right live knob path.
- The drift is not normal knob movement. It looks like an isolated slot-6/root
  raw-value change emitted while the OP-1 swaps or settles instrument contexts.
- The existing bulk guard catches paired slot-6 and slot-7 jumps, but root can
  move alone while type stays unchanged.

Current implementation:

- Adds `PLAYMODE_SOURCE_ROOT_PENDING_ADDR` at `0x020301ec`.
- When slot 6/root changes but slot 7/type is unchanged:
  - first isolated root-only change updates the root raw baseline and does not
    step the global root;
  - a later continued root movement is allowed through as intentional knob 3
    movement.
- The pending flag is cleared when root is stable, when both slots change, on
  shifted `[2]` bind/reset, and on source context changes.
- Keeps these previous safety choices:
  - `te-boot.ldr` stock and verified;
  - no old playmode control/event hooks;
  - no mode15 knob-3/4 jump-table hooks;
  - synth-only guard based on `[0xff801038]`;
  - source-array post-refresh relative driver as the only scale/type writer.

Verification:

- Payload range: `0x02030000..0x02035858`.
- Archive:
  `firmware/op1_246_scale_shift2_root_pending_gbundle.op1`
- Archive SHA256:
  `b00e1025cf521175d2a3d1bcb9850a04c9c5d0a25c378ace5a1f3a809b29a836`
- Archive size:
  `13056419` bytes.
- Packaged `OP1_vdk.ldr` SHA256:
  `3f609f635a56462b5a68aa5e3f0cc2bb670fe0deb4796d63c5a7ddacecb104b8`
- Payload SHA256:
  `5ba93bf10ebe13af2d16afb38b8a2600a675ab2a37daa6635c025236b6638b96`
- Packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and verified byte-for-byte stock in both staged and repacked firmware.

Test checklist:

1. Flash `firmware/op1_246_scale_shift2_root_pending_gbundle.op1`.
2. Boot and confirm a synth instrument opens normally.
3. On a synth, press `[2]`, hold shift, and set a memorable non-C-major
   scale/type.
4. Switch to other synth instruments and inspect shifted `[2]` repeatedly.
   Root should no longer walk C, C#, D, D#, etc.
5. Confirm type remains stable.
6. Confirm knob 3 still changes root and knob 4 still changes type. Knob 3 may
   need slightly more movement than before because the first isolated root-only
   tick is intentionally ignored.
7. Confirm scale remap still affects synth keys as before.
8. Confirm drum mode still has no shifted `[2]` scale/type screen and no
   keyboard remap.

If this build still drifts:

- Ask whether the root drift happens only when opening shifted `[2]`, only when
  changing instruments, or while staying on one instrument with no knob turns.
- Next likely probe: log slot 6/7 raw values and the pending flag on every
  shifted `[2]` refresh while switching instruments. The AIF logging route is
  confirmed viable for exporting that data.
