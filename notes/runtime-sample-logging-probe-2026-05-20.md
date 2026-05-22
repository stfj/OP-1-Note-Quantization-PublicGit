# Runtime Sample Logging Probe - 2026-05-20

## Purpose

Create the simplest possible runtime logging foothold that writes something
observable to the OP-1 user disk without touching `te-boot.ldr`.

This branch is deliberately separate from the scale/shift-[2] knob work. It
does not attempt to modify keyboard remapping, playmode graphics, mode-15
handlers, or knob dispatch.

## Chosen Hook

Current first candidate: `SampleBuffer::save`, the raw sample save path used
for synth/drum sampler data.

The relevant function appears to start near `0x01a34310`:

- `R0` enters as the `SampleBuffer` object.
- `R1` enters as the raw save path.
- It opens the path with a call at `0x01a34326`.
- It later writes data from `[sample_buffer + 0x10]` in `0x800` byte chunks.

The experimental hook replaces only the call at `0x01a34326`:

- Original bytes: `03 e3 67 2a`
- Original target: likely `0x01a997f4` (`open`-like filesystem call)
- New target: payload at `0x02030000`

The payload stamps the first 16 bytes of the raw sample data:

```text
OP1LOG01 00 60 00 a0 00 60 00 00
```

Then it calls the original `open` target and returns to stock code.

## Test Expectation

If the firmware boots and the hook is correct:

1. Record or save a disposable synth or drum sample.
2. Mount the OP-1 as a disk.
3. Inspect the saved raw file under the synth/drum user audio folders.
4. The beginning of the `.raw` file should contain the `OP1LOG01` marker.

The saved sample may have a tiny click/alteration at the beginning because the
probe intentionally overwrites the first 16 bytes.

## Safety Notes

- `te-boot.ldr` must remain byte-for-byte stock in both the staged firmware
  directory and the repacked `.op1` archive.
- Payload still uses the known free LDR gap `0x02025800..0x02040000`, with
  the payload base at `0x02030000`.
- This hook touches a narrow sampler save path, not generic filesystem writes
  and not tape playback/record internals.
- Use a disposable sample slot. This build intentionally mutates saved sample
  audio data.

## If This Fails

- If the OP-1 freezes on boot, treat this call-site or payload as unsafe and do
  not expand it.
- If boot succeeds but saving a sample crashes, the safer next candidate is to
  move the stamp closer to the chunk write call inside `SampleBuffer::save`
  rather than touching the buffer before the open call completes.
- If boot and sample save both succeed but no marker appears, verify whether
  the tested action uses `SampleBuffer::save`; the mic/sampler path may have a
  parallel save routine.

## Build Artifacts

Expected filenames for this branch:

- `scratch/op1_sample_log_patch.S`
- `scratch/op1_sample_log_patch.bin`
- `scratch/OP1_vdk_sample_raw_marker_probe.ldr`
- `firmware/op1_246_sample_raw_marker_probe/`
- `firmware/op1_246_sample_raw_marker_probe.op1`

## First Candidate

First candidate that was tested on hardware:

- `firmware/op1_246_sample_raw_marker_probe.op1`
- Size: `13051999` bytes
- Archive CRC: `0xf671bf3a`
- Patched `OP1_vdk.ldr` SHA256:
  `14488dbf4c885e84a01478657bed98f6da82e5ce799181536471e4cd26c4ff71`
- Stock `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`

Verification completed:

- LDR headers recompute.
- Payload bytes at `0x02030000` match `scratch/op1_sample_log_patch.bin`.
- Hook at `0x01a34326` is retargeted to `0x02030000`.
- Payload fits `0x02030000..0x0203003c` inside the known free
  `0x02025800..0x02040000` gap.
- Staged firmware directory has stock `te-boot.ldr`.
- Repacked archive has stock `te-boot.ldr`.
- Repacked archive member delta versus vanilla #246 is exactly one changed
  file: `OP1_vdk.ldr`.

## Hardware Result: Guarded One-Shot AIF Export Marker

User hardware result:

- Still crashed when trying to mount as a disk.

Interpretation:

- Do not install
  `firmware/op1_246_filesync_aif_marker_once_guarded_probe.op1` again unless
  deliberately reproducing the failure.
- Even a validity-checked one-shot marker write is unsafe at this filesync AIF
  call site.
- Next diagnostic should not write any marker. It should test whether a pure
  wrapper around the same call site can mount successfully.

## Fourth Candidate: Filesync AIF Passthrough Diagnostic

New diagnostic candidate ready for hardware test:

- `firmware/op1_246_filesync_aif_passthrough_probe.op1`
- Size: `13052397` bytes
- Archive CRC: `0x081f5dcb`
- Firmware archive SHA256:
  `f3e0f8ca42384d1c6d0bc81ff4c8aa96828753ba23289fe1aafa75782cb30eca`
- Patched `OP1_vdk.ldr` SHA256:
  `dcae79866af9fe829c19baf20ca2d0bca52ebcde8ce9c8a82eb310cdf496f6a8`
- Stock `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`

Hook:

- Same call site: `0x0199d8b4`
- Original bytes: `01 e3 04 9f`
- New target: payload at `0x02030000`

Payload behavior:

- Performs no marker write.
- Loads the original `AIFF_WriteSamples` target `0x019d16bc`.
- Calls it with the original `R0/R1/R2` arguments unchanged.
- Returns to stock caller.

Expected hardware signal:

- This build should not create any marker.
- Test only whether the OP-1 can enter disk mode and expose files normally.
- If it still freezes, avoid this call site entirely for logging.
- If it mounts cleanly, the wrapper shape is safe and the previous crashes were
  caused by mutating the AIF sample buffer.

Verification completed:

- LDR headers recompute.
- Payload bytes at `0x02030000` match
  `scratch/op1_filesync_aif_passthrough_patch.bin`.
- Hook at `0x0199d8b4` is retargeted to `0x02030000`.
- Payload fits `0x02030000..0x0203000c` inside the known free
  `0x02025800..0x02040000` gap.
- Staged firmware directory has stock `te-boot.ldr`.
- Repacked archive has stock `te-boot.ldr`.
- Repacked archive member delta versus vanilla #246 is exactly one changed
  file: `OP1_vdk.ldr`.

## Hardware Result: Leaf Passthrough Diagnostic

User hardware result:

- `firmware/op1_246_filesync_aif_passthrough_probe.op1` froze when starting
  disk mode.

Interpretation:

- Do not install `firmware/op1_246_filesync_aif_passthrough_probe.op1` again
  unless deliberately reproducing the failure.
- This result does not necessarily condemn the call site, because the leaf
  passthrough wrapper used `CALL (P0); RTS`.
- On this firmware, non-leaf functions usually use `LINK`, then return by
  loading `P0 = [FP + 4]`, `UNLINK`, and `JUMP (P0)`.
- The leaf wrapper likely lost the caller return address when the nested
  `CALL (P0)` overwrote the return address register.
- The same risk applies to the earlier raw sample marker and AIF marker
  wrappers that ended with `CALL (P0); RTS`.

## Fifth Candidate: Frame-Preserving AIF Passthrough Diagnostic

New diagnostic candidate ready for hardware test:

- `firmware/op1_246_filesync_aif_passthrough_link_probe.op1`
- Size: `13052520` bytes
- Archive CRC: `0xb46cb1d3`
- Firmware archive SHA256:
  `a5597267eb8a4b91852564f81c4bf3041a80882bebd7339bcdb94023249401a9`
- Patched `OP1_vdk.ldr` SHA256:
  `27b0a5cd58e9f116e51abd4913a854afe3fc8cb6fe6f14108b746c21be1d2301`
- Stock `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`

Hook:

- Same call site: `0x0199d8b4`
- Original bytes: `01 e3 04 9f`
- New target: payload at `0x02030000`

Payload behavior:

- Performs no marker write.
- Uses the firmware's normal non-leaf frame/return pattern:
  `LINK 0`, call original `0x019d16bc`, load `P0 = [FP + 4]`,
  `UNLINK`, `JUMP (P0)`.
- Leaves the original `AIFF_WriteSamples` `R0/R1/R2` arguments unchanged.

Expected hardware signal:

- This build should not create any marker.
- Test only whether the OP-1 can enter disk mode and expose files normally.
- If it freezes, avoid `0x0199d8b4` entirely.
- If it mounts cleanly, the previous disk freezes were probably caused by the
  bad leaf-wrapper return shape, and future logging wrappers should use
  `LINK`/`UNLINK` or tail-jump patterns.

Verification completed:

- LDR headers recompute.
- Payload bytes at `0x02030000` match
  `scratch/op1_filesync_aif_passthrough_link_patch.bin`.
- Hook at `0x0199d8b4` is retargeted to `0x02030000`.
- Payload fits `0x02030000..0x02030018` inside the known free
  `0x02025800..0x02040000` gap.
- Staged firmware directory has stock `te-boot.ldr`.
- Repacked archive has stock `te-boot.ldr`.
- Repacked archive member delta versus vanilla #246 is exactly one changed
  file: `OP1_vdk.ldr`.

## Hardware Result: Frame-Preserving AIF Passthrough

User hardware result:

- Mounted cleanly.

Interpretation:

- The `0x0199d8b4` filesync AIF call site can be hooked safely.
- The earlier disk-mode freezes were most likely caused by the bad leaf wrapper
  return shape (`CALL (P0); RTS`), not by the call site itself.
- Future call-site wrappers should use a real frame (`LINK` / `UNLINK`) or a
  carefully verified tail-jump pattern.

## Sixth Candidate: Frame-Preserving Guarded AIF Marker

New logging candidate ready for hardware test:

- `firmware/op1_246_filesync_aif_marker_once_guarded_link_probe.op1`
- Size: `13051741` bytes
- Archive CRC: `0xd1314485`
- Firmware archive SHA256:
  `b149b2d5f5bd823b8d3c31b39fe09c619b46269ff5a4c5097c9deee33096443f`
- Patched `OP1_vdk.ldr` SHA256:
  `574cc8b9f966d11a75d6f33e93a93a71c2584b82cab91914b5bd7452e4486780`
- Stock `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`

Hook:

- Same call site: `0x0199d8b4`
- Original bytes: `01 e3 04 9f`
- New target: payload at `0x02030000`

Payload behavior:

- Uses the verified-safe frame-preserving wrapper shape.
- Maintains a one-shot flag at `0x02030080`, initialized to zero in the
  payload block.
- Before stamping, checks the same AIF reference/buffer conditions as the
  guarded candidate.
- Stamps only the first valid export buffer per boot with marker words
  corresponding to `OP1LOG04`.
- Calls the original `AIFF_WriteSamples` function and returns via
  `[FP + 4]` / `UNLINK` / `JUMP (P0)`.

Search terms after mounting disk:

- `OP1LOG04`
- `L1PO40GO`

Verification completed:

- LDR headers recompute.
- Payload bytes at `0x02030000` match
  `scratch/op1_filesync_aif_marker_once_guarded_link_patch.bin`.
- Hook at `0x0199d8b4` is retargeted to `0x02030000`.
- Payload fits `0x02030000..0x02030084` inside the known free
  `0x02025800..0x02040000` gap.
- Staged firmware directory has stock `te-boot.ldr`.
- Repacked archive has stock `te-boot.ldr`.
- Repacked archive member delta versus vanilla #246 is exactly one changed
  file: `OP1_vdk.ldr`.

## Hardware Result: Frame-Preserving Guarded AIF Marker

User hardware result:

- Booted cleanly.
- Mounted cleanly as a disk.
- No new file named `OP1LOG04` or `L1PO40GO` appeared, which is expected in
  hindsight because the probe writes bytes inside exported AIF sample data, not
  a filesystem entry.
- The exported AIF files were copied into `_logs/` for inspection.
- Important nuance from the user: `_logs/20110913_0734.aif` was not newly
  recorded during this test; it was already present on the OP-1.

Local inspection result:

- `rg -a "OP1LOG04|L1PO40GO|OP1LOG|L1PO" _logs` found no literal full marker.
- `_logs/20110913_0734.aif` contains the transformed marker at file offset
  `0x1ee`, the first byte of `SSND` sample data:

```text
31 4c 30 34 00 a0 00 00 ...
```

- Those bytes decode as `1L04` followed by the two audio sentinel halfwords.
- The file is AIFC, mono, 16-bit, compression `sowt`.

Interpretation:

- The safe frame-preserving `0x0199d8b4` hook successfully logged data into a
  USB-visible exported AIF.
- The hook is in the USB/export conversion path, not specifically in the live
  recording path. It can stamp an existing sample when that sample is converted
  into the disk-visible AIF representation during disk/filesync mode.
- The AIF writer is converting OP-1 internal 32-bit sample words down to
  16-bit little-endian output samples. For each stamped 32-bit word, only the
  high 16 bits survived into the exported file.
- This explains why the full `OP1LOG04` string did not appear literally:
  current stamped words were `OP1L`, `OG04`, `0x6000a000`, and `0x60000000`;
  after high-half extraction the exported bytes became `1L`, `04`, `00 a0`,
  and `00 00`.
- Do not move to the lower write-helper probe yet. The current safe hook is a
  confirmed logging foothold. Future logging builds should encode desired log
  bytes into the high 16 bits of each 32-bit source sample word.

Next build direction:

- Keep using `firmware/op1_246_filesync_aif_marker_once_guarded_link_probe.op1`
  as the proven-safe shape.
- Change the stamp encoding so the exported 16-bit `sowt` bytes spell the
  intended marker exactly. For example, to emit `OP1LOG05`, write four 32-bit
  words whose high 16-bit halves are `0x504f`, `0x4c31`, `0x474f`, and
  `0x3530`.

## Seventh Candidate: High-Half Confirmation Marker

New confirmation candidate ready for hardware test:

- `firmware/op1_246_filesync_aif_highhalf_confirm_probe.op1`
- Size: `13051723` bytes
- Archive CRC: `0x29d1769c`
- Firmware archive SHA256:
  `6046765c23d14e92be8a0cd0368a0a525d4af63e6809c0495c648acdb13c398a`
- Patched `OP1_vdk.ldr` SHA256:
  `aa77adde77d94129b0a6bfe599a8b8efa88eead84657caf072b385d5ed596fce`
- Payload SHA256:
  `b36188844138720a59ac8a2b6705a273de15d09251a49f12e1c987f7e941b93d`
- Stock `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`

Hook:

- Same safe call site as OP1LOG04: `0x0199d8b4`
- Original bytes: `01 e3 04 9f`
- New target: payload at `0x02030000`

Payload behavior:

- Uses the verified-safe frame-preserving wrapper shape:
  `LINK 0`, call original `0x019d16bc`, load `P0 = [FP + 4]`,
  `UNLINK`, `JUMP (P0)`.
- Maintains a one-shot flag at `0x02030080`, initialized to zero.
- Uses the same AIF reference/buffer validity checks as OP1LOG04.
- Stamps four 32-bit source sample words with deliberately different low and
  high halves:
  - low halves spell `LO05LO05`;
  - high halves spell `OP1LOG05`.

Expected hardware signal:

- No recording should be required.
- Install this build, boot, enter disk mode, copy the visible AIF/AIFC files to
  a fresh local folder, and inspect them.
- If the current model is correct, exactly one exported AIF should contain
  literal `OP1LOG05`, preferably at `SSND` sample delta `0x0`.
- If the exported file contains `LO05LO05` instead, the low half is what
  survives, contradicting the OP1LOG04 interpretation.
- If neither appears but the OP-1 mounts cleanly, the export order or one-shot
  target may differ between mounts; inspect all visible AIF files before
  changing the hook.

Inspection helper:

```sh
python3 tools/inspect_op1_aif_markers.py <folder-with-exported-aifs>
```

Verification completed:

- LDR headers recompute.
- Payload bytes at `0x02030000` match
  `scratch/op1_filesync_aif_highhalf_confirm_patch.bin`.
- Hook at `0x0199d8b4` is retargeted to `0x02030000`.
- Payload fits `0x02030000..0x02030084` inside the known free
  `0x02025800..0x02040000` gap.
- Staged firmware directory has stock `te-boot.ldr`.
- Repacked archive has stock `te-boot.ldr`.
- Repacked archive member delta versus vanilla #246 is exactly one changed
  file: `OP1_vdk.ldr`.

## Hardware Result: High-Half Confirmation Marker

User hardware result:

- Installed and booted successfully.
- Entered disk mode successfully.
- User copied the visible AIF files into `_logs/`.

Local inspection result:

- `python3 tools/inspect_op1_aif_markers.py _logs` scanned 5 AIF/AIFC files
  and found exactly one match.
- `_logs/20110913_0734.aif` contains literal `OP1LOG05` at file offset
  `0x1ee`, with `ssnd_sample_delta=0x0`.
- First `SSND` sample bytes:

```text
4f 50 31 4c 4f 47 30 35 13 00 19 00 1f 00 26 00 ...
```

- `LO05LO05` was not present.

Interpretation:

- Confirmed: at the `0x0199d8b4` AIF export hook, the exported AIF preserves
  the high 16-bit half of each stamped internal 32-bit source sample word.
- Confirmed: no new recording is required for this logging channel. Entering
  disk mode can stamp an existing sample during USB/export conversion.
- Confirmed: the one-shot flag caused exactly one exported AIF to be stamped.
- For future runtime logging through this path, encode each pair of desired
  output bytes into the high 16 bits of a 32-bit source sample word.

## Hardware Result: Raw Save Marker Probe

User hardware result:

- Booted far enough to use the sampler.
- No `OP1LOG01` marker was found after recording/saving a mic sample.
- The user could not find the recorded sample as a simple mounted raw file.
- While recording another sample and turning knobs while holding keys, the OP-1
  entered a frozen looped-sample playback state.

Interpretation:

- Do not install `firmware/op1_246_sample_raw_marker_probe.op1` again unless
  deliberately reproducing the failure.
- The first hook should be treated as unsafe or at least unsuitable: it mutates
  the live `SampleBuffer` before save, and the later freeze happened in sampler
  use.
- The missing file is plausibly explained by path layering: internal raw files
  are under `/yaffs2/user/audio/...`, while the USB-visible disk appears to use
  exported `.aif` files under folders like `/synth` and `/drum`.
- The next probe should avoid touching live sampler memory and should target
  the filesync/export path that writes USB-visible AIF data.

## Second Candidate: USB-Visible AIF Export Marker

New candidate ready for hardware test:

- `firmware/op1_246_filesync_aif_marker_probe.op1`
- Size: `13052042` bytes
- Archive CRC: `0xc81a0874`
- Firmware archive SHA256:
  `bc2e8e563e42eff0c2fbc01e897ef5cf17224c7396c73cfd8b93d23dab3aeb29`
- Patched `OP1_vdk.ldr` SHA256:
  `824dd80dde975faa15660775e6d09a9ec86543ffdf211d0f7dfeba4e405bfdbe`
- Stock `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`

Hook:

- Call site: `0x0199d8b4`
- Original bytes: `01 e3 04 9f`
- Original target: likely `0x019d16bc`, an `AIFF_WriteSamples`-like call in
  `filesync_common.cpp` while converting raw synth/drum samples to AIF.
- New target: payload at `0x02030000`

Payload behavior:

- Stamps the beginning of each exported AIF sample buffer chunk with marker
  words corresponding to `OP1LOG02` in little-endian memory.
- Calls the original `AIFF_WriteSamples` function and returns.
- This should affect USB-visible exported AIF data, not the live sample buffer.

Search terms after mounting disk:

- `OP1LOG02`
- `L1PO20GO`

The second string is included because AIF export may byte-swap 32-bit samples,
which reverses each four-byte marker word in the file.

Verification completed:

- LDR headers recompute.
- Payload bytes at `0x02030000` match `scratch/op1_filesync_aif_marker_patch.bin`.
- Hook at `0x0199d8b4` is retargeted to `0x02030000`.
- Payload fits `0x02030000..0x0203003c` inside the known free
  `0x02025800..0x02040000` gap.
- Staged firmware directory has stock `te-boot.ldr`.
- Repacked archive has stock `te-boot.ldr`.
- Repacked archive member delta versus vanilla #246 is exactly one changed
  file: `OP1_vdk.ldr`.

## Hardware Result: AIF Export Marker Probe

User hardware result:

- Recording and playback seemed okay.
- Entering disk mode / mounting as a disk froze the OP-1.
- After reinstalling stock #246, the previously recorded sample appeared/saved
  properly.
- No `OP1LOG02` / `L1PO20GO` marker was observed after returning to stock.

Interpretation:

- Do not install `firmware/op1_246_filesync_aif_marker_probe.op1` again unless
  deliberately reproducing the failure.
- The hook is in the disk/filesync path, which is useful signal, but the
  unguarded marker write is unsafe during mount/export.
- The sample recording/save path itself appears healthy; the freeze is specific
  to our filesync/export hook.
- The unguarded marker likely did not complete a usable AIF export before the
  freeze, or its write was not committed to the mounted/exported artifact.
- The next version should keep the same call site but stamp only once and only
  after matching the AIF writer's own validity checks.

## Third Candidate: Guarded One-Shot AIF Export Marker

New candidate ready for hardware test:

- `firmware/op1_246_filesync_aif_marker_once_guarded_probe.op1`
- Size: `13051720` bytes
- Archive CRC: `0xca60afb2`
- Firmware archive SHA256:
  `b233905c820614c301b2af35cd9c1b70be3e0470fdc2957da1ae8db573182b81`
- Patched `OP1_vdk.ldr` SHA256:
  `6ba24e6e4d741dc14f9276b596fa855cee7ab8b37508f2b4b469bc5733f7a183`
- Stock `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`

Hook:

- Same call site: `0x0199d8b4`
- Original bytes: `01 e3 04 9f`
- New target: payload at `0x02030000`

Payload behavior:

- Maintains a one-shot flag at `0x02030080`, initialized to zero in the
  payload block.
- If the flag is already set, immediately calls the original AIF writer.
- Before stamping, checks:
  - `R0` / AIF reference is non-null.
  - AIF flags include bit 1, matching the writer's first validity check.
  - AIF mode word at `+0x8` is `2`, matching the writer.
  - AIF channel/count word at `+0xc` is non-zero, matching the writer.
  - Sample count `R2` is at least 8.
  - Buffer pointer `R1` is non-null.
- Stamps only the first valid export buffer per boot with marker words
  corresponding to `OP1LOG03`.
- Calls the original `AIFF_WriteSamples` function and returns.

Search terms after mounting disk:

- `OP1LOG03`
- `L1PO30GO`

Verification completed:

- LDR headers recompute.
- Payload bytes at `0x02030000` match
  `scratch/op1_filesync_aif_marker_once_guarded_patch.bin`.
- Hook at `0x0199d8b4` is retargeted to `0x02030000`.
- Payload fits `0x02030000..0x02030084` inside the known free
  `0x02025800..0x02040000` gap.
- Staged firmware directory has stock `te-boot.ldr`.
- Repacked archive has stock `te-boot.ldr`.
- Repacked archive member delta versus vanilla #246 is exactly one changed
  file: `OP1_vdk.ldr`.
