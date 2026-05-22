# Shifted-[2] AIF Logging Probe Plan

This is the next probe direction now that AIF-backed runtime logging is
confirmed.

## Goal

Find the live path from physical encoder motion to shifted setting-2 controls.
Specifically:

- knobs 1/2 already drive stock playmode and portamento;
- knobs 3/4 currently do not drive hidden `scale_root` / `scale_type`;
- we need to learn whether knobs 3/4 produce any useful runtime signal in the
  shifted `[2]` context, and how knobs 1/2 are represented internally.

Previous probes used coarse side effects: if a watched word changed, stamp
D/minor. That told us only yes/no. The new logging path can record actual
values, counts, and context.

## Proposed Candidate

Candidate name:

```text
firmware/op1_246_scale_shift2_aif_flight_recorder_gbundle.op1
```

Keep:

- working note remap engine;
- black-key disable behavior for non-default scale roots;
- `playmode-scale-type-gbundle.svg`;
- shifted `[2]` lower labels;
- stock `te-boot.ldr`;
- stock playmode/portamento behavior for knobs 1/2.

Add:

- a small RAM ring buffer in the payload gap;
- a no-call, tail-return logger from the proven-live shifted `[2]` refresh
  hook;
- the confirmed AIF export flush hook at `0x0199d8b4`.

## Runtime Logger

Use the proven-live refresh hook:

```text
0x01a0dafa -> payload root refresh probe
```

Required safe shape:

- save any clobbered registers;
- do not make nested helper calls;
- read a small set of RAM words directly;
- append compact log entries only when values change;
- restore registers;
- replay stock `R7.L = 0x2fac`;
- `RTS`.

Gate:

```text
[0xff907d58] == 15
```

This is the shifted setting-2 / playmode page edit mode.

Primary watched window:

```text
0x018c1870
0x018c1874
0x018c1878
0x018c187c
0x018c1880
0x018c1884
0x018c1888
0x018c188c
0x018c1890
0x018c1894
```

This revisits the broad window that previously crashed, but with the important
fix: no nested calls from the refresh hook. The earlier crash is believed to be
from the call shape, not necessarily from reading this memory.

## Log Format

Start the exported AIF payload with:

```text
OP1KLG01
```

Implemented RAM header:

```text
u32 flush_flag
u32 count
u32 overflow
u32 active
```

Implemented 16-byte entry:

```text
u32 index        # 0..9 for watched words, 0xffffffff for mode-15 entry
u32 old_value
u32 new_value
u32 sequence
```

Entry meanings:

- `index == 0xffffffff`: edit mode 15 became active; captures baseline.
- `index == 0..9`: watched word changed while mode 15 was active.

The first build records up to 32 entries. If the buffer fills, it sets
`overflow` and stops appending new entries. The logger records at most one
changed watched word per refresh invocation, which keeps the refresh path
predictable.

## AIF Flush

Use the confirmed filesync hook:

```text
0x0199d8b4 -> stock target 0x019d16bc
```

Flush behavior:

1. Check the same AIF validity conditions as the OP1LOG04/OP1LOG05 builds.
2. Stamp only once per boot.
3. Write marker, count, overflow flag, and log entries into the exported sample
   buffer.
4. Encode every exported byte pair into the high 16 bits of one 32-bit source
   sample word.
5. Call the original AIF writer with the verified frame-preserving wrapper.

The beginning of one exported AIF will be corrupted on purpose. It is the log
carrier.

## Hardware Test Script

No new recording should be needed.

1. Install the candidate.
2. Boot normally.
3. Go to an instrument and press `[2]`.
4. Hold shift and wait about one second.
5. While still holding shift, turn knobs in this deliberate order:
   - knob 1 blue: two clicks right, two clicks left;
   - knob 2 green: two clicks right, two clicks left;
   - knob 3 white: two clicks right, two clicks left;
   - knob 4 orange: two clicks right, two clicks left.
6. Release shift.
7. Enter disk mode.
8. Copy all visible `.aif` files to `_logs`.
9. Decode the stamped AIF locally.

Decoder command:

```sh
python3 tools/inspect_op1_aif_markers.py _logs
```

## Hardware Result: Shifted-[2] P5 Field Scan

User hardware result:

- Flashed `firmware/op1_246_scale_shift2_aif_p5field_mode11_gbundle.op1`.
- No crash.
- Copied the exported AIF into `_logs`.

Local inspection result:

```text
count=28
overflow=0
active=0
KLG[00] root-refresh-proof edit=0x00000000 shift=0x00000000
KLG[01..06] initial P5 fields +0x1c..+0x30
KLG[07..10] P5+0x1c moves 0->1->2->1->0
KLG[11] P5+0x20 moves 0->1
KLG[12] type-refresh-proof edit=0x00000000 shift=0x00000000
KLG[13..27] P5+0x20 moves 1->2->3->4->5->6->7->8->7->6->5->4->3->2->1->0
```

Interpretation:

- In shifted `[2]`, the proven-live refresh object exposes moving fields for
  the two stock top controls only:
  - `P5+0x1c`: playmode / knob 1
  - `P5+0x20`: portamento / knob 2
- Neighbor fields `P5+0x24`, `P5+0x28`, `P5+0x2c`, and `P5+0x30`
  initialize but do not move for knobs 3/4.
- The next diagnostic should compare against unshifted pages that already use
  all four knobs, especially unshifted `[2]` ADSR and unshifted `[4]` LFO.

## Install Candidate: Unshifted [2]/[4] Four-Knob AIF Probe

Installable candidate:

```text
firmware/op1_246_scale_unshifted_2_4_aif_probe_gbundle.op1
```

Patch shape:

- Keeps the working scale audio path, black-key note-on disable for
  non-default scales, and the calibrated D-major row.
- Leaves shifted `[2]` refresh hooks stock in this build:
  - `0x01a0dafa` stock;
  - `0x01a0db46` stock.
- Adds a logging-only hook in unshifted `[2]` ADSR refresh:
  - `0x01913ac2 == CALL 0x02033a00`;
  - wrapper saves/restores scratch registers, scans ADSR object fields
    `P5+0x5c..P5+0x78`, appends changed fields to the AIF ring, replays
    stock `R0.L = 0x10b0`, and returns.
- Adds a logging-only hook in unshifted `[4]` LFO refresh:
  - `0x01a48ffe == CALL 0x02033d00`;
  - wrapper saves/restores scratch registers, scans LFO object fields
    `P4+0x5c..P4+0x90`, appends changed fields to the AIF ring, replays
    stock `R0.L = 0x60fc`, and returns.
- Keeps filesync AIF export hook:
  - `0x0199d8b4 == CALL 0x02033800`.

New decoder labels:

- `0xffffffbf`: unshifted `[2]` ADSR proof.
- `0xffffffb0..0xffffffb7`: ADSR fields `+0x5c..+0x78`.
- `0xffffffaf`: unshifted `[4]` LFO proof.
- `0xffffffa0..0xffffffad`: LFO fields `+0x5c..+0x90`.

Build details:

- Size: `13055471` bytes
- Archive CRC: `0x10acb024`
- Firmware archive SHA256:
  `9ae1f3e95c223d22f175581de873d5d3d036452da88a4d61b2b5a5cec3ba3f27`
- Patched `OP1_vdk.ldr` SHA256:
  `54332058dc908ef1d4bb77f17483c3703a2d1f5a5cc7008f512b81987d248f98`
- Payload SHA256:
  `56565bc1a26316a3cdac1a22fb4b99ed21618383aff3395f246f5b2f9d4da677`
- Stock `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
- Packaged `playmode.svg` matches `playmode-scale-type-gbundle.svg`.

Verification completed:

- Payload fits `0x02030000..0x02033df0` inside the known free
  `0x02025800..0x02040000` gap.
- Old `0x01aa7078` BSS/zero-fill probe area remains zero-filled.
- Shifted `[2]` refresh instructions remain stock for this diagnostic.
- ADSR and LFO probe hooks point only to logging wrappers that replay the
  original overwritten instructions before returning.
- Staged and repacked `te-boot.ldr` both match stock byte-for-byte.
- Staged and repacked `playmode.svg` both match the SCALE/TYPE g-bundle asset.

Hardware test script:

1. Install `firmware/op1_246_scale_unshifted_2_4_aif_probe_gbundle.op1`.
2. Boot normally and open an instrument.
3. Press `[2]` without holding shift. Turn blue, green, white, and orange
   knobs in order, a few clicks each direction.
4. Press `[4]` without holding shift. Turn blue, green, white, and orange
   knobs in order, a few clicks each direction.
5. Enter disk mode, copy the exported `.aif` files into `_logs`, and decode:

```sh
python3 tools/inspect_op1_aif_markers.py _logs
```

Expected useful result:

- We should see which object offsets move for known four-knob pages.
- If unshifted `[2]` or `[4]` shows four clean moving fields, use those object
  field patterns to identify how OP-1 binds lower knob lanes on pages where all
  four knobs are active, then compare that to shifted `[2]`.

## Hardware Result: Unshifted [2]/[4] Four-Knob AIF Probe

User hardware result:

- Flashed `firmware/op1_246_scale_unshifted_2_4_aif_probe_gbundle.op1`.
- Copied the exported AIF into `_logs`.

Local inspection result:

```text
count=32
overflow=1
active=2
KLG[00] unshifted-[2]-adsr-proof old=0x00000000 new=0x00000002
KLG[01..31] unshifted-[2] ADSR field changes
```

Observed moving fields before overflow:

- ADSR object `+0x6c`
- ADSR object `+0x70`

Interpretation:

- The unshifted `[2]` ADSR hook is valid and can log real knob-driven field
  motion without crashing.
- The ring overflowed before useful unshifted `[4]` LFO data landed, likely
  because repeated ADSR knob ticks filled all 32 entries.
- This candidate is superseded by a quieter first-change build.

## Install Candidate: Unshifted [2]/[4] First-Change AIF Probe

Installable candidate:

```text
firmware/op1_246_scale_unshifted_2_4_aif_firstchange_gbundle.op1
```

Change from the previous unshifted probe:

- Adds ADSR/LFO changed-field bitmasks.
- Each watched field logs only the first time it changes after baseline.
- This should cap the useful log at:
  - one ADSR proof + up to eight ADSR fields;
  - one LFO proof + up to fourteen LFO fields;
  - total comfortably below the 32-entry ring.

Build details:

- Size: `13055219` bytes
- Archive CRC: `0x5511978f`
- Firmware archive SHA256:
  `eef24419e4fa628d8eb0e14fa835081662debe542ebaa5a1a0d15bc2cecaae78`
- Patched `OP1_vdk.ldr` SHA256:
  `c7e66d274a8a90b2c757c97c02719447c06dd284a93eb38bdb1739771068868a`
- Payload SHA256:
  `bed92200a293dbe61fe8e4d538846cfcccf0c8e8cc2b1d43fe07b14dd4b051a5`
- Stock `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
- Packaged `playmode.svg` matches `playmode-scale-type-gbundle.svg`.

Verification completed:

- Payload fits `0x02030000..0x02033e30` inside the known free
  `0x02025800..0x02040000` gap.
- Old `0x01aa7078` BSS/zero-fill probe area remains zero-filled.
- Shifted `[2]` refresh instructions remain stock for this diagnostic.
- ADSR and LFO probe hooks point only to logging wrappers that replay the
  original overwritten instructions before returning.
- Staged and repacked `te-boot.ldr` both match stock byte-for-byte.

Hardware test script:

1. Install `firmware/op1_246_scale_unshifted_2_4_aif_firstchange_gbundle.op1`.
2. Boot normally and open an instrument.
3. Press `[2]` without holding shift. Turn blue, green, white, and orange
   knobs in order, a few clicks each direction.
4. Press `[4]` without holding shift. Turn blue, green, white, and orange
   knobs in order, a few clicks each direction.
5. Enter disk mode, copy the exported `.aif` files into `_logs`, and decode:

```sh
python3 tools/inspect_op1_aif_markers.py _logs
```

## Hardware Result: Unshifted [2]/[4] First-Change AIF Probe

User hardware result:

- Flashed `firmware/op1_246_scale_unshifted_2_4_aif_firstchange_gbundle.op1`.
- Copied the exported AIF into `_logs`.

Local inspection result:

```text
count=5
overflow=0
active=2
KLG[00] unshifted-[2]-adsr-proof old=0x00000000 new=0x00000002
KLG[01] unshifted-[2]-adsr-field+0x6c 0x00006c03 -> 0x000075a7
KLG[02] unshifted-[2]-adsr-field+0x70 0x00011481 -> 0x000127c9
KLG[03] unshifted-[2]-adsr-field+0x74 0x00009785 -> 0x00009060
KLG[04] unshifted-[2]-adsr-field+0x78 0x00043c80 -> 0x00044577
```

Interpretation:

- The first-change limiter worked: no overflow.
- Unshifted `[2]` ADSR exposed four moving fields at `+0x6c`, `+0x70`,
  `+0x74`, and `+0x78`.
- No unshifted `[4]` LFO proof/data appeared in this export. That may mean
  `[4]` was not visited in the test, the LFO hook is wrong, or the `[4]`
  refresh path did not run during the copied AIF export.
- The shifted `[2]` P5 scan had only checked `P5+0x1c..+0x30`. The next
  actionable probe should scan shifted `[2]` around `P5+0x5c..+0x78`, matching
  the known four-knob ADSR offset band.

## Eighth Built Candidate: Shifted [2] Wide-P5 First-Change Probe

Installable candidate:

```text
firmware/op1_246_scale_shift2_p5wide_firstchange_gbundle.op1
```

What changed from the previous shifted `[2]` P5 field scan:

- Keeps the safe dual shifted `[2]` refresh hooks:
  - `0x01a0dafa -> root/playmode AIF logger`;
  - `0x01a0db46 -> type/portamento AIF logger`.
- Adds a first-change field scan over `P5+0x5c..P5+0x78`.
- Adds changed-field mask and baseline storage at:
  - `0x020333d0..0x020333ec`: eight field baselines;
  - `0x020333f0`: changed-field mask;
  - `0x020333f4`: init flag.
- Logs shifted wide-P5 entries with indices `0xffffff90..0xffffff97`, decoded
  as fields `+0x5c..+0x78`.
- Keeps the AIF export hook at `0x0199d8b4`.

Build details:

- Size: `13055300` bytes
- Archive CRC: `0x15ff7169`
- Firmware archive SHA256:
  `6d6d074b82bff8a3c642731f315e97cdd629f1d50b25cbc4f430aa2585af134e`
- Patched `OP1_vdk.ldr` SHA256:
  `6c45108d39eea824862fd9077dc8639022bf1d4281d7dd95396ac7b3d481ba7d`
- Payload SHA256:
  `038a1d1610c98d1848febdceadb83447872e4632b34ed5b5e8ee2bb7e6a87df8`
- Stock `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
- Packaged `playmode.svg` matches `playmode-scale-type-gbundle.svg`.

Verification completed:

- Payload fits `0x02030000..0x02033e30` inside the known free
  `0x02025800..0x02040000` gap.
- Old `0x01aa7078` BSS/zero-fill probe area remains zero-filled.
- Known-bad playmode dispatch handler calls, event classifier, top-vtable
  slots, and active-lane selector calls remain stock.
- Staged and repacked `te-boot.ldr` both match stock byte-for-byte.

Hardware test script:

1. Install `firmware/op1_246_scale_shift2_p5wide_firstchange_gbundle.op1`.
2. Boot normally and open an instrument.
3. Press `[2]`.
4. Hold shift and turn all four knobs in order: blue, green, white, orange.
5. Release shift, enter disk mode, copy exported `.aif` files into `_logs`,
   and decode with:

```sh
python3 tools/inspect_op1_aif_markers.py _logs
```

Expected useful result:

- If shifted `[2]` has hidden lower knob storage in the ADSR-like band, the log
  should show `shifted-[2]-p5wide-field+0x6c`, `+0x70`, `+0x74`, and/or
  `+0x78` moving.
- If the log only shows proof entries and no wide fields, shifted `[2]` likely
  does not allocate lower-lane fields in that same object, and the next search
  should move from field offsets to object construction/activation.

## Hardware Result: Shifted [2] Wide-P5 First-Change Probe

User hardware result:

- Flashed `firmware/op1_246_scale_shift2_p5wide_firstchange_gbundle.op1`.
- Copied the exported AIF into `_logs`.

Local inspection result:

```text
count=2
overflow=0
active=0
KLG[00] root-refresh-proof edit=0x00000000 shift=0x00000000
KLG[01] type-refresh-proof edit=0x00000000 shift=0x00000000
```

Interpretation:

- The shifted `[2]` refresh hooks still ran safely.
- No field in `P5+0x5c..P5+0x78` changed.
- The ADSR-style four-knob field band is not live in the shifted `[2]` refresh
  object. The next useful question is whether lower playmode/control objects
  exist elsewhere, especially in the fixed six-slot area beginning at
  `0xffb00000`.

## Ninth Built Candidate: Shifted [2] Global Control-Slot Probe

Installable candidate:

```text
firmware/op1_246_scale_shift2_global_slots_firstchange_gbundle.op1
```

What this tests:

- The playmode/control constructor uses fixed slots shaped like
  `0xffb00000 + lane*0x60`.
- This candidate watches six lanes, fields `+0x1c` and `+0x20` per lane:
  - lane 0: `0xffb0001c`, `0xffb00020`
  - lane 1: `0xffb0007c`, `0xffb00080`
  - lane 2: `0xffb000dc`, `0xffb000e0`
  - lane 3: `0xffb0013c`, `0xffb00140`
  - lane 4: `0xffb0019c`, `0xffb001a0`
  - lane 5: `0xffb001fc`, `0xffb00200`
- Logs only the first observed change per watched field.
- Decoder labels use indices `0xffffff80..0xffffff8b` as
  `shifted-[2]-global-control-laneN-field+0x1c/+0x20`.

Build details:

- Size: `13055862` bytes
- Archive CRC: `0x523ac5af`
- Firmware archive SHA256:
  `64f1bee3d5e93f108d61431a4b7b68c8f918e431033a7ba39c119e9a44bca66f`
- Patched `OP1_vdk.ldr` SHA256:
  `509d1ba0f83b1d2e00996cf52b916e9789de2e57b3b549b8b16e5ea953781038`
- Payload SHA256:
  `faa1e8c1671a23e40f839cd6f513579a613b6c269b27e685e0a7a0328ef254a0`
- Stock `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`

Verification completed:

- Payload fits `0x02030000..0x02033e78` inside the known free
  `0x02025800..0x02040000` gap.
- Known-bad playmode dispatch handler calls, event classifier, active-lane
  selector calls, and top-vtable action slots remain stock.
- Staged and repacked `te-boot.ldr` both match stock byte-for-byte.
- Staged and repacked `playmode.svg` both match the SCALE/TYPE g-bundle asset.

Hardware test script:

1. Install `firmware/op1_246_scale_shift2_global_slots_firstchange_gbundle.op1`.
2. Boot normally and open an instrument.
3. Press `[2]`.
4. Hold shift and turn all four knobs in order: blue, green, white, orange.
5. Enter disk mode, copy exported `.aif` files into `_logs`, and decode with:

```sh
python3 tools/inspect_op1_aif_markers.py _logs
```

Expected useful result:

- If lower playmode/control lanes are real but not being refreshed through the
  current `P5` object, this should show movement in lanes 2-5.
- If only lanes 0/1 move, shifted `[2]` probably builds or activates only the
  stock playmode/portamento controls.

## Hardware Result: Shifted [2] Global Control-Slot Probe

User hardware result:

- Flashed `firmware/op1_246_scale_shift2_global_slots_firstchange_gbundle.op1`.
- Copied the exported AIF into `_logs`.

Local inspection result:

```text
count=2
overflow=0
active=0
KLG[00] root-refresh-proof edit=0x00000000 shift=0x00000000
KLG[01] type-refresh-proof edit=0x00000000 shift=0x00000000
```

Interpretation:

- The fixed `0xffb00000 + lane*0x60` slots did not move.
- This includes the lanes we expected might mirror playmode/portamento, so the
  runtime `P5` object used by the shifted refresh path is probably not one of
  those fixed slots, or the fields we watched there are not the live values.
- The next probe should log the actual `P5` pointer and scan the only
  untested middle field band in that live object.

## Tenth Built Candidate: Shifted [2] P5 Pointer/Mid-Field Probe

Installable candidate:

```text
firmware/op1_246_scale_shift2_p5ptr_mid_firstchange_gbundle.op1
```

What this tests:

- Logs the actual shifted `[2]` refresh `P5` pointer with index `20`.
- Scans `P5+0x34..P5+0x58`, decoded as indices `21..30`.
- This fills the gap between the already-tested `P5+0x24..+0x30` and
  `P5+0x5c..+0x78` ranges.

Build details:

- Size: `13055913` bytes
- Archive CRC: `0xfcace916`
- Firmware archive SHA256:
  `9c619e11952348209637ec42845f05f7fb544c0e5ebe8af42dff7ae427d8c639`
- Patched `OP1_vdk.ldr` SHA256:
  `6040d094d5067f7c2efd569dc58ef1409c3aa3b649938fe3888b6acab01114d5`
- Payload SHA256:
  `ac8e4e7471bd863121fcc04ab5e5ab366f0fc60b7593f4ca2ff9a8b62563d462`
- Stock `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`

Verification completed:

- Payload fits `0x02030000..0x02033eb4` inside the known free
  `0x02025800..0x02040000` gap.
- Known-bad playmode dispatch handler calls, event classifier, active-lane
  selector calls, and top-vtable action slots remain stock.
- Staged and repacked `te-boot.ldr` both match stock byte-for-byte.
- Staged and repacked `playmode.svg` both match the SCALE/TYPE g-bundle asset.

Hardware test script:

1. Install `firmware/op1_246_scale_shift2_p5ptr_mid_firstchange_gbundle.op1`.
2. Boot normally and open an instrument.
3. Press `[2]`.
4. Hold shift and turn all four knobs in order: blue, green, white, orange.
5. Enter disk mode, copy exported `.aif` files into `_logs`, and decode with:

```sh
python3 tools/inspect_op1_aif_markers.py _logs
```

## Hardware Result: Shifted [2] P5 Pointer/Mid-Field Probe

User hardware result:

- Flashed `firmware/op1_246_scale_shift2_p5ptr_mid_firstchange_gbundle.op1`.
- Copied the exported AIF into `_logs`.

Local inspection result:

```text
count=3
overflow=0
active=0
KLG[00] root-refresh-proof edit=0x00000000 shift=0x00000000
KLG[01] shifted-[2]-p5-pointer 0xffffffff -> 0x01de4c88
KLG[02] type-refresh-proof edit=0x00000000 shift=0x00000000
```

Interpretation:

- The live shifted `[2]` helper object is `0x01de4c88`.
- No fields in `P5+0x34..P5+0x58` changed.
- Together with the earlier scans, the live helper object has only proven
  movement at `P5+0x1c` and `P5+0x20`, the stock playmode/portamento lanes.
- The important next target is the source array resolved inside the refresh
  helper before those two values are computed.

## Eleventh Built Candidate: Shifted [2] Source-Array Snapshot Probe

Installable candidate:

```text
firmware/op1_246_scale_shift2_source_array_snapshot_gbundle.op1
```

What this tests:

- Wraps the stock source-array resolver call inside the shifted `[2]` refresh
  helper:
  - `0x01a0da54 -> 0x02033f20`
- Calls the original `0x01a2843c` with a frame-preserving wrapper, returns its
  original `R0` unchanged, and snapshots:
  - source object pointer;
  - array start;
  - array end;
  - computed array count;
  - slots 0-7 when present.
- Leaves the shifted refresh value instructions stock:
  - `0x01a0dafa` stock;
  - `0x01a0db46` stock.

Build details:

- Size: `13055975` bytes
- Archive CRC: `0xf6e2c070`
- Firmware archive SHA256:
  `54cc2cb021e16645c3b04e3943726759b50bf6e6f4ddb33ce10f61ecf3418fc6`
- Patched `OP1_vdk.ldr` SHA256:
  `2433d7d2b72d4844861ac8eb1bcfeb80f1ee482ff864dac9829b07b097ee883f`
- Payload SHA256:
  `e260b9d097eba5a58c97022124e59882392f3a121aaa1bf62449dc900a472806`
- Stock `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`

Verification completed:

- Payload fits `0x02030000..0x02034364` inside the known free
  `0x02025800..0x02040000` gap.
- Known-bad playmode dispatch handler calls, event classifier, active-lane
  selector calls, top-vtable action slots, and shifted refresh value
  instructions remain stock.
- Staged and repacked `te-boot.ldr` both match stock byte-for-byte.
- Staged and repacked `playmode.svg` both match the SCALE/TYPE g-bundle asset.

Hardware test script:

1. Install `firmware/op1_246_scale_shift2_source_array_snapshot_gbundle.op1`.
2. Boot normally and open an instrument.
3. Press `[2]`.
4. Hold shift and turn blue/green/white/orange in order.
5. Enter disk mode, copy exported `.aif` files into `_logs`, and decode with:

```sh
python3 tools/inspect_op1_aif_markers.py _logs
```

## Hardware Result: Dual Refresh Stackfix Mode-0x0b Recorder

User hardware result:

- Flashed `firmware/op1_246_scale_shift2_aif_dual_stackfix_mode11_gbundle.op1`.
- Turning the green knob no longer crashed.
- Copied the exported AIF into `_logs`.

Local inspection result:

- `_logs/20110913_0734.aif` contains marker `OP1KLG01` at file offset
  `0x1ee`, `ssnd_sample_delta=0x0`.
- Decoded header:

```text
count=2
overflow=0
active=0
```

- Decoded entries:

```text
KLG[00] seq=00 root-refresh-proof edit=0x00000000 shift=0x00000000
KLG[01] seq=01 type-refresh-proof edit=0x00000000 shift=0x00000000
```

Interpretation:

- The unbalanced `P0` save/restore was the likely cause of the prior
  green-knob freeze. With `P0` saved first, both refresh hook sites execute
  safely on hardware.
- Proof-only logging is now too quiet: it proves both sites run, but it does
  not tell us whether they keep running while knobs move or whether their
  incoming stock values change. The next candidate logs compact incoming-`R0`
  changes from both hook sites.

## Sixth Built Candidate: Dual Refresh Incoming-R0 Mode-0x0b Recorder

Installable candidate:

```text
firmware/op1_246_scale_shift2_aif_dual_inr0_mode11_gbundle.op1
```

What changed from the stackfix recorder:

- Kept both safe refresh wrappers:
  - root/playmode refresh at `0x01a0dafa -> 0x02033400`;
  - type/portamento refresh at `0x01a0db46 -> 0x02033900`.
- Kept proof/context entries:
  - `0xfffffff0/0xfffffff1` for root/playmode;
  - `0xffffffe0/0xffffffe1` for type/portamento.
- Added two compact incoming-`R0` change records after the proof/context
  gate:
  - `0xffffffd0` records the root/playmode hook's saved incoming `R0`
    changing. At the stock site this is the value loaded from `[P5 + 0x1c]`.
  - `0xffffffd1` records the type/portamento hook's saved incoming `R0`
    changing. At the stock site this is the value loaded from `[P5 + 0x20]`.
- The change record stores `old_value = previous incoming R0` and
  `new_value = current incoming R0`, with the first observed value using
  `0xffffffff` as the sentinel previous value.
- The root wrapper still replays `R7.L = 0x2fac` before returning, and the
  type wrapper still replays `R1 = 0x80` before returning.

Build details:

- Size: `13055267` bytes
- Archive CRC: `0xa8e81c46`
- Firmware archive SHA256:
  `e318e1593eacb5871c7579c87571d5b004935dec96637d2a03f3ee8acce6713a`
- Patched `OP1_vdk.ldr` SHA256:
  `b0ff13eeb8a147d0de6935aad5cf85c1518efe13819e75e6013b40cef955ea97`
- Payload SHA256:
  `531a0557ea0494e271b66478f07370e204ed969275e2db5d005134248ebf9605`
- Stock `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
- Packaged `playmode.svg` SHA256:
  `e4cf255e94a8e6f4fe34f9c8b32879aea18e40749c1ba234def34c19ef6378bd`
  matching `playmode-scale-type-gbundle.svg`.

Verification completed:

- Payload fits `0x02030000..0x020339e8` inside the known free
  `0x02025800..0x02040000` gap.
- `0x01a0dafa` is patched to the root AIF recorder.
- `0x01a0db46` is patched to the type AIF recorder.
- Filesync AIF export call `0x0199d8b4` points to the export flush wrapper.
- Staged and repacked `te-boot.ldr` both match stock byte-for-byte.
- Staged and repacked `playmode.svg` both match the SCALE/TYPE g-bundle asset.

Hardware test script:

1. Install `firmware/op1_246_scale_shift2_aif_dual_inr0_mode11_gbundle.op1`.
2. Boot normally and open an instrument.
3. Press `[2]`, hold shift, and let the shifted screen appear.
4. While still in shifted `[2]`, turn knob 1 through a few playmode values.
5. Turn knob 2 through a few portamento values.
6. Turn knobs 3 and 4 even though they are expected to be inert.
7. Enter disk mode, copy exported `.aif` files into `_logs`, and decode with:

```sh
python3 tools/inspect_op1_aif_markers.py _logs
```

Expected log shape:

- At minimum, proof entries for root and type.
- If the hooks run more than once, first observed incoming-`R0` entries with
  `previous=0xffffffff`.
- If the stock playmode/portamento values at these sites change with knobs 1
  or 2, additional `root-in-r0-change` or `type-in-r0-change` entries.

## Hardware Result: Dual Refresh Incoming-R0 Mode-0x0b Recorder

User hardware result:

- Flashed `firmware/op1_246_scale_shift2_aif_dual_inr0_mode11_gbundle.op1`.
- No crash reported.
- Copied the exported AIF into `_logs`.

Local inspection result:

- `_logs/20110913_0734.aif` contains marker `OP1KLG01` at file offset
  `0x1ee`, `ssnd_sample_delta=0x0`.
- Decoded header:

```text
count=29
overflow=0
active=0
```

- Root/playmode entries showed incoming `R0` changing through:

```text
0 -> 1 -> 2 -> 3 -> 2 -> 1 -> 0 -> 1 -> 2 -> 1 -> 0
```

- Type/portamento entries showed incoming `R0` changing through:

```text
2 -> 3 -> 4 -> 5 -> 6 -> 7 -> 8 -> 9 -> 8 -> 7 -> 6 -> 5 -> 4 -> 3 -> 2 -> 1
```

Interpretation:

- The refresh wrappers are live during shifted `[2]` knob movement.
- The stock root/playmode value at this point is `[P5 + 0x1c]`.
- The stock type/portamento value at this point is `[P5 + 0x20]`.
- This confirms knobs 1 and 2 have a live value path in the refresh object.
  The next probe should scan neighboring fields in that same `P5` object to
  see whether knobs 3 and 4 exist as hidden fields that are not being rendered
  or committed.

## Seventh Built Candidate: P5 Field-Scan Mode-0x0b Recorder

Installable candidate:

```text
firmware/op1_246_scale_shift2_aif_p5field_mode11_gbundle.op1
```

What changed from the incoming-`R0` recorder:

- Kept the safe dual refresh wrappers and the AIF export channel.
- Replaced the incoming-`R0` sample entries with a root-side scan of the
  refresh object's nearby fields:
  - `0xffffffc0`: `[P5 + 0x1c]`;
  - `0xffffffc1`: `[P5 + 0x20]`;
  - `0xffffffc2`: `[P5 + 0x24]`;
  - `0xffffffc3`: `[P5 + 0x28]`;
  - `0xffffffc4`: `[P5 + 0x2c]`;
  - `0xffffffc5`: `[P5 + 0x30]`.
- Each field record stores `old_value = previous field value` and
  `new_value = current field value`, with `0xffffffff` as the first previous
  sentinel.
- The type/portamento wrapper still records proof/context entries but does not
  duplicate the field scan.

Build details:

- Size: `13055208` bytes
- Archive CRC: `0xe08974b8`
- Firmware archive SHA256:
  `75b2b9c595af6e11654b844bcbc974f321b78944fa7ac8b963e0dc1ed17b58b5`
- Patched `OP1_vdk.ldr` SHA256:
  `d711c5c0e9d96f2e419f49d307795bc32b5612a090f3832cf87380c9d7f9f3db`
- Payload SHA256:
  `f64beef59035b57eaa12a7e3490b48398df2432aa5eebdb796d079cd307039a3`
- Stock `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
- Packaged `playmode.svg` SHA256:
  `e4cf255e94a8e6f4fe34f9c8b32879aea18e40749c1ba234def34c19ef6378bd`
  matching `playmode-scale-type-gbundle.svg`.

Verification completed:

- Payload fits `0x02030000..0x020339d0` inside the known free
  `0x02025800..0x02040000` gap.
- `0x01a0dafa` is patched to the root AIF recorder.
- `0x01a0db46` is patched to the type AIF recorder.
- Filesync AIF export call `0x0199d8b4` points to the export flush wrapper.
- Staged and repacked `te-boot.ldr` both match stock byte-for-byte.
- Staged and repacked `playmode.svg` both match the SCALE/TYPE g-bundle asset.

Hardware test script:

1. Install `firmware/op1_246_scale_shift2_aif_p5field_mode11_gbundle.op1`.
2. Boot normally and open an instrument.
3. Press `[2]`, hold shift, and let the shifted screen appear.
4. Turn knob 3 a few clicks right and left first.
5. Turn knob 4 a few clicks right and left second.
6. Then turn knobs 1 and 2 as controls.
7. Enter disk mode, copy exported `.aif` files into `_logs`, and decode with:

```sh
python3 tools/inspect_op1_aif_markers.py _logs
```

Expected log shape:

- `p5-field+0x1c-change` should follow knob 1.
- `p5-field+0x20-change` should follow knob 2.
- If knobs 3/4 have hidden state in the same object, one or more of
  `p5-field+0x24-change`, `+0x28`, `+0x2c`, or `+0x30` should move when those
  knobs are turned first.

## Hardware Result: Shifted-[2] P5 Field Scan

User hardware result:

- Flashed `firmware/op1_246_scale_shift2_aif_p5field_mode11_gbundle.op1`.
- No crash reported.
- Turned knobs 3 and 4 first, then knobs 1 and 2 as controls.
- Copied the exported AIF into `_logs`.

Local inspection result:

- `_logs/20110913_0734.aif` contains marker `OP1KLG01` at file offset
  `0x1ee`, `ssnd_sample_delta=0x0`.
- Decoded header:

```text
count=28
overflow=0
active=0
```

- Initial field values:

```text
[P5 + 0x1c] = 0
[P5 + 0x20] = 0
[P5 + 0x24] = 0x20000000
[P5 + 0x28] = 5
[P5 + 0x2c] = 0
[P5 + 0x30] = 0x00a3d700
```

- Only `[P5 + 0x1c]` and `[P5 + 0x20]` moved after initialization.
  `[P5 + 0x1c]` followed knob 1/playmode; `[P5 + 0x20]` followed knob
  2/portamento.

Interpretation:

- The shifted `[2]` refresh object has a live value path for knobs 1 and 2.
- Nearby fields in the same object do not move when knobs 3 and 4 are turned.
- This makes "hidden lower fields exist but are not rendered" less likely.
  The stronger hypothesis is that shifted `[2]` only creates/binds the first
  two controls, so knobs 3 and 4 never enter this refresh object.
- Next probe should compare known-good four-knob stock pages, especially
  unshifted `[2]` and unshifted `[4]`, to identify where stock pages represent
  knobs 3 and 4 when all lanes are enabled.

Follow-up comparison idea from user:

- Modes `[2]` and `[4]` both use all four knobs in their normal, unshifted
  state.
- If unshifted `[2]` or `[4]` uses the same object/value pattern as the shifted
  `[2]` playmode/portamento refresh path, we can use those known-good four-knob
  screens to identify the stock paths for knobs 3 and 4.
- A useful future probe would log the equivalent refresh object fields for
  unshifted `[2]` and/or `[4]`, then compare their knob-3/4 fields against
  shifted `[2]`.
- The key question this answers: are knobs 3 and 4 missing because shifted
  `[2]` never creates/binds lower controls, or are they created but routed
  through a different value/commit path than knobs 1 and 2?

## How To Interpret Results

If knobs 1/2 produce `CH` entries and knobs 3/4 do not:

- the watched window is probably close to the stock playmode/portamento value
  path, but lower knobs are not being routed into that value layer;
- next probe should log from the mode-15 handler/dispatch sites that are known
  to correspond to the first two controls, then compare lower entries.

If knobs 1/2 and knobs 3/4 all produce distinct `CH` entries:

- we likely have the live encoder signal;
- map watched index/value deltas to physical knob lane;
- the next build can translate the lane-3/4 deltas into `scale_root` and
  `scale_type`.

If entries appear while simply holding shift but not while turning knobs:

- the window is seeing refresh/lifecycle churn, not encoder motion;
- keep the AIF logger but move instrumentation closer to event/handler paths.

If no entries appear:

- either edit-mode gating is wrong for this specific logger shape, or this RAM
  window is not useful;
- next logging target should be stock playmode/portamento handler entry code,
  because knobs 1/2 are known to work and should give us a positive control.

If the OP-1 crashes:

- mark this broad refresh read as unsafe even with tail-return shape;
- fall back to narrower pair logging or handler-entry logging.

## Why This Is Better Than Previous Polls

Previous builds could only answer:

```text
did this one watched value change enough to trigger an audio side effect?
```

This build should answer:

```text
which values changed, when, how often, from what, to what, and under which
shift/edit-mode context?
```

That should reduce several blind firmware flashes into one structured test.

## Built Candidate

Installable candidate:

```text
firmware/op1_246_scale_shift2_aif_flight_recorder_gbundle.op1
```

Build details:

- Size: `13055428` bytes
- Archive CRC: `0x12d8e125`
- Firmware archive SHA256:
  `ef00a45081351da4f9dc9b2504ea6a99a8360969f3745e493410a089bb61dc82`
- Patched `OP1_vdk.ldr` SHA256:
  `dcd7ce5d83cc4859f5fa6ade19d5744b04d7b18c44e110755decbad5f0d9626d`
- Payload SHA256:
  `85bb8f17e9e95260c2d40c91f23b974c60c169475cae411ed9daf373c78443de`
- Stock `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
- Packaged `playmode.svg` SHA256:
  `e4cf255e94a8e6f4fe34f9c8b32879aea18e40749c1ba234def34c19ef6378bd`
  matching `playmode-scale-type-gbundle.svg`.

Verification completed:

- Payload fits `0x02030000..0x020338bc` inside the known free
  `0x02025800..0x02040000` gap.
- Initial `scale_root` is default/chromatic (`0`), not the old D-major
  diagnostic value.
- Shifted `[2]` refresh hooks point to the AIF flight logger.
- Filesync AIF export call `0x0199d8b4` points to the export flush wrapper.
- Staged and repacked `te-boot.ldr` both match stock byte-for-byte.
- Staged and repacked `playmode.svg` both match the SCALE/TYPE g-bundle asset.

## Hardware Result: First Flight Recorder

User hardware result:

- Flashed `firmware/op1_246_scale_shift2_aif_flight_recorder_gbundle.op1`.
- Copied exported AIFs into `_logs`.

Local inspection result:

- `_logs/20110913_0734.aif` contains marker `OP1KLG01` at file offset
  `0x1ee`, `ssnd_sample_delta=0x0`.
- Decoded header:

```text
count=0
overflow=0
active=0
```

Interpretation:

- The AIF export flush hook is working in the combined scale/UI firmware.
- No runtime entries were recorded before disk mode.
- This means the current logger either did not run from the shifted `[2]`
  refresh hook, or it ran but never saw `[0xff907d58] == 15`.
- The next logger should record unconditional proof-of-life from the refresh
  hook, including the raw edit-mode word and shift byte, before applying any
  mode-15 gate.

## Second Built Candidate: Proof Logger

Installable candidate:

```text
firmware/op1_246_scale_shift2_aif_flight_recorder_proof_gbundle.op1
```

What changed from the first flight recorder:

- Before applying any mode-15 gate, the refresh logger records a
  proof-of-life entry the first time it runs.
- It records `index=0xfffffff0` with raw edit-mode and shift-byte values.
- It records `index=0xfffffff1` whenever the packed edit-mode/shift context
  changes.
- If it ever sees edit mode `15`, it still initializes baselines and records
  watched RAM-window changes as before.

Build details:

- Size: `13055461` bytes
- Archive CRC: `0xa43c4832`
- Firmware archive SHA256:
  `5a121b01510bddccb1d9f15f4081736ef56a5cad75d5e10b8557a8e5868ad281`
- Patched `OP1_vdk.ldr` SHA256:
  `b64cd86c8b6d5cb78087f64591e9f649ff7ca1b5fc7dcd251d243c5bbe4d055e`
- Payload SHA256:
  `16a775373d575e3ceaedc64e8a5304cb09a13b754fe3b3d39cfdb9dca91bfbc4`
- Stock `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
- Packaged `playmode.svg` SHA256:
  `e4cf255e94a8e6f4fe34f9c8b32879aea18e40749c1ba234def34c19ef6378bd`
  matching `playmode-scale-type-gbundle.svg`.

Verification completed:

- Same static verifier passed as the first flight recorder.
- Initial `scale_root` is still default/chromatic (`0`).
- Staged and repacked `te-boot.ldr` both match stock byte-for-byte.
- Staged and repacked `playmode.svg` both match the SCALE/TYPE g-bundle asset.
- Decoder support was updated for the new proof/context entry IDs.

## Hardware Result: Proof Logger

User hardware result:

- Flashed `firmware/op1_246_scale_shift2_aif_flight_recorder_proof_gbundle.op1`.
- Ran the shifted `[2]` knob test and copied exported AIFs into `_logs`.

Local inspection result:

- `_logs/20110913_0734.aif` contains marker `OP1KLG01` at file offset
  `0x1ee`, `ssnd_sample_delta=0x0`.
- Decoded header:

```text
count=1
overflow=0
active=0
```

- Decoded entry:

```text
KLG[00] seq=00 refresh-proof edit=0x00000000 shift=0x00000000
```

Interpretation:

- The AIF export flush is still working.
- The root refresh-hook payload at `0x02033400` did execute at least once.
- That execution saw raw edit mode `0` and shift byte `0`.
- No later context-change entries were recorded, so this specific root refresh
  hook did not appear to run while the user was holding shift on `[2]`, or the
  probed edit/shift globals stayed zero from that hook's point of view.

Next diagnostic direction:

- Instrument both shifted `[2]` refresh replacement sites separately:
  `0x01a0dafa` and `0x01a0db46`.
- Give each site a distinct proof entry ID so we know which one fires during
  the actual shifted screen.
- Continue logging raw `[0xff907d58]` and `[0xff9077f4]`, but also consider
  logging adjacent candidate context bytes/words if both remain zero.

## Third Built Candidate: Dual Refresh Proof Logger

Installable candidate:

```text
firmware/op1_246_scale_shift2_aif_dual_refresh_proof_gbundle.op1
```

What changed from the proof logger:

- The root refresh replacement site still records:
  - `index=0xfffffff0` for first root-refresh execution;
  - `index=0xfffffff1` for root-context changes.
- The type/portamento refresh replacement site now records separately:
  - `index=0xffffffe0` for first type-refresh execution;
  - `index=0xffffffe1` for type-context changes.
- The type refresh probe restores the stock replacement behavior by returning
  with `R1 = 0x80`.

Build details:

- Size: `13055578` bytes
- Archive CRC: `0x31a1a0f6`
- Firmware archive SHA256:
  `18791c045491a56f08e810715d996bd100a614fced0237be3f759ce8d8fd555d`
- Patched `OP1_vdk.ldr` SHA256:
  `064c6328706e0e0bb8a272454cae42550ffd18dcb18f52a9b8aa40802d9af689`
- Payload SHA256:
  `efd48d94bf3ffb06cd3ac304cfbe3306b856a8efa0cdb8b6ffc7648ca3951ebd`
- Stock `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
- Packaged `playmode.svg` SHA256:
  `e4cf255e94a8e6f4fe34f9c8b32879aea18e40749c1ba234def34c19ef6378bd`
  matching `playmode-scale-type-gbundle.svg`.

Verification completed:

- Payload fits `0x02030000..0x020339cc` inside the known free
  `0x02025800..0x02040000` gap.
- Initial `scale_root` is default/chromatic (`0`).
- Staged and repacked `te-boot.ldr` both match stock byte-for-byte.
- Staged and repacked `playmode.svg` both match the SCALE/TYPE g-bundle asset.
- Decoder support was updated for the new type proof/context entry IDs.

## Hardware Result: Dual Refresh Proof Logger

User hardware result:

- Flashed `firmware/op1_246_scale_shift2_aif_dual_refresh_proof_gbundle.op1`.
- Holding shift and turning knob 2 / green caused a freeze.
- User then rebooted and copied a clean AIF log from turning knobs 1, 3, and 4
  only, because those did not trigger the freeze.

Local inspection result:

- `_logs/20110913_0734.aif` contains marker `OP1KLG01` at file offset
  `0x1ee`, `ssnd_sample_delta=0x0`.
- Decoded header:

```text
count=2
overflow=0
active=0
```

- Decoded entries:

```text
KLG[00] seq=00 root-refresh-proof edit=0x00000000 shift=0x00000000
KLG[01] seq=01 root-context-change old_edit=0x0000 old_shift=0x00 new_edit=0x000b new_shift=0x00
```

Interpretation:

- The AIF export flush is still working.
- The root refresh logger can now see a nonzero edit context: `0x0b`.
- No type-refresh proof entries appeared in the safe knob-1/3/4 log.
- Because the same build froze specifically when shift+knob 2 was used, treat
  the type/portamento refresh proof hook at `0x01a0db46 -> 0x02033900` as
  unsafe for knob-2 interaction.

Next diagnostic direction:

- Back out the type refresh proof hook completely.
- Build a root-only AIF flight recorder that leaves `0x01a0db46` stock.
- Change the active gate from edit mode `15` to edit mode `0x0b` so the
  already-observed context can initialize baselines and log watched-word
  changes.
- Keep this as a diagnostic inference, not a fact: `0x0b` is the first useful
  context value seen during the safe run, but it may be a surrounding page or
  refresh state rather than the final shifted `[2]` handler.

## Fourth Built Candidate: Root-Only Mode-0x0b Recorder

Installable candidate:

```text
firmware/op1_246_scale_shift2_aif_root_mode11_gbundle.op1
```

What changed from the dual refresh proof logger:

- The type/portamento refresh site `0x01a0db46` is left stock.
- The root/playmode refresh site `0x01a0dafa` still jumps to the AIF flight
  recorder.
- The proof/context entries are still recorded before the watched-word gate.
- The watched-word gate now uses edit context `0x0b` instead of `15`.
- The AIF export hook and SCALE/TYPE playmode asset are unchanged.

Build details:

- Size: `13055581` bytes
- Archive CRC: `0xa7ea03b3`
- Firmware archive SHA256:
  `57032c6c62796809ce999d6df4502cd348ab370000e929875c5971cf032eeded`
- Patched `OP1_vdk.ldr` SHA256:
  `2cb7e3f8bb98a83c9bba0af257ff1bfd2b69976247bd64de08663eaf7be6f972`
- Payload SHA256:
  `6d355df15fa43efdfca9960cc97127125785ba14c9bc3df42e8c92ace203acd3`
- Stock `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
- Packaged `playmode.svg` SHA256:
  `e4cf255e94a8e6f4fe34f9c8b32879aea18e40749c1ba234def34c19ef6378bd`
  matching `playmode-scale-type-gbundle.svg`.

Verification completed:

- Payload fits `0x02030000..0x020339cc` inside the known free
  `0x02025800..0x02040000` gap.
- `0x01a0dafa` is patched to the root AIF recorder.
- `0x01a0db46` remains stock.
- Filesync AIF export call `0x0199d8b4` points to the export flush wrapper.
- Initial `scale_root` is default/chromatic (`0`).
- Staged and repacked `te-boot.ldr` both match stock byte-for-byte.
- Staged and repacked `playmode.svg` both match the SCALE/TYPE g-bundle asset.

Hardware test script:

1. Install `firmware/op1_246_scale_shift2_aif_root_mode11_gbundle.op1`.
2. Boot normally and open an instrument.
3. Press `[2]`, hold shift, and confirm the shifted screen appears.
4. Turn knobs 1, 3, and 4 as before.
5. Carefully try knob 2 once; stop if it freezes again.
6. Enter disk mode, copy exported `.aif` files into `_logs`, and decode with:

```sh
python3 tools/inspect_op1_aif_markers.py _logs
```

## Hardware Result: Root-Only Mode-0x0b Recorder

User hardware result:

- Flashed `firmware/op1_246_scale_shift2_aif_root_mode11_gbundle.op1`.
- No crash.
- Copied the exported AIF into `_logs`.

Local inspection result:

- `_logs/20110913_0734.aif` contains marker `OP1KLG01` at file offset
  `0x1ee`, `ssnd_sample_delta=0x0`.
- Decoded header:

```text
count=1
overflow=0
active=0
```

- Decoded entry:

```text
KLG[00] seq=00 root-refresh-proof edit=0x00000000 shift=0x00000000
```

Interpretation:

- Leaving `0x01a0db46` stock avoided the previous green-knob freeze.
- The root-only logger did not observe the later `0x0b` context in this run,
  so the useful runtime signal is probably closer to the type/portamento
  refresh site or depends on both refresh instructions being wrapped.
- While reviewing the previous dual-refresh freeze, both AIF refresh loggers
  were found to restore `P0` without saving it first. That unbalanced the
  caller stack by one word. This is a strong explanation for why the previous
  dual-refresh build froze when knob 2 exercised the type logger.

## Fifth Built Candidate: Dual Refresh Stackfix Mode-0x0b Recorder

Installable candidate:

```text
firmware/op1_246_scale_shift2_aif_dual_stackfix_mode11_gbundle.op1
```

What changed from the root-only recorder:

- Re-enabled the type/portamento refresh logger at `0x01a0db46`.
- Balanced the save/restore frame for both root and type AIF refresh loggers by
  saving `P0` before clobbering it.
- Kept proof/context entries for both sites:
  - `0xfffffff0/0xfffffff1` for root/playmode;
  - `0xffffffe0/0xffffffe1` for type/portamento.
- Kept the active watched-word gate at edit context `0x0b`.

Build details:

- Size: `13055135` bytes
- Archive CRC: `0xae9a6948`
- Firmware archive SHA256:
  `d97dd57d39a4f60b7a1dc8a84e16677e2c7e1be9031443418b4ea04145d9efe0`
- Patched `OP1_vdk.ldr` SHA256:
  `589a786f537841812e3dd95fae379bf82eb7db7be88c60d96d63d400ff83b5a1`
- Payload SHA256:
  `86aafee8993af5db3a32a20977706f00cccc39960a3db970171fa316a912474a`
- Stock `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
- Packaged `playmode.svg` SHA256:
  `e4cf255e94a8e6f4fe34f9c8b32879aea18e40749c1ba234def34c19ef6378bd`
  matching `playmode-scale-type-gbundle.svg`.

Verification completed:

- Payload fits `0x02030000..0x020339d0` inside the known free
  `0x02025800..0x02040000` gap.
- `0x01a0dafa` is patched to the root AIF recorder.
- `0x01a0db46` is patched to the type AIF recorder.
- Filesync AIF export call `0x0199d8b4` points to the export flush wrapper.
- Staged and repacked `te-boot.ldr` both match stock byte-for-byte.
- Staged and repacked `playmode.svg` both match the SCALE/TYPE g-bundle asset.

Hardware test script:

1. Install `firmware/op1_246_scale_shift2_aif_dual_stackfix_mode11_gbundle.op1`.
2. Boot normally and open an instrument.
3. Press `[2]`, hold shift, and turn knobs 1-4.
4. If it freezes, record which knob caused it.
5. If it survives, enter disk mode, copy exported `.aif` files into `_logs`,
   and decode with:

```sh
python3 tools/inspect_op1_aif_markers.py _logs
```

## Source-Array Snapshot Result

Hardware-tested log file:

```text
_logs/20110913_0734.aif
```

Decoded marker:

```text
KLG count=12 overflow=0 active=0
KLG[00] shifted-[2]-source-array-object current=0x01ab3238
KLG[01] shifted-[2]-source-array-start  current=0x014c3104
KLG[02] shifted-[2]-source-array-end    current=0x014c3124
KLG[03] shifted-[2]-source-array-count  current=8
KLG[04] shifted-[2]-source-array-slot0  current=0x00000000
KLG[05] shifted-[2]-source-array-slot1  current=0x3f202851
KLG[06] shifted-[2]-source-array-slot2  current=0x3f5fffc0
KLG[07] shifted-[2]-source-array-slot3  current=0x3f274e9d
KLG[08] shifted-[2]-source-array-slot4  current=0x00000000
KLG[09] shifted-[2]-source-array-slot5  current=0x00000000
KLG[10] shifted-[2]-source-array-slot6  current=0x00000000
KLG[11] shifted-[2]-source-array-slot7  current=0x00000000
```

Interpretation:

- The shifted `[2]` refresh helper uses a bespoke source-array object resolved
  through the stock call at `0x01a0da54 -> 0x01a2843c`.
- The resolved source array has eight 32-bit slots, so the helper is not
  fundamentally limited to two array entries.
- At the initial snapshot, slots 0-3 contain the only nonzero values and slots
  4-7 are zero. This fits the current hardware symptom: the page renders the
  lower labels after our SVG/unhide work, but only the stock playmode and
  portamento lanes behave as live controls.
- Next diagnostic target: log first changes in source-array slots 0-7 while
  the user turns knobs 1-4 on shifted `[2]`. If only two slots ever move, the
  lower knobs are not being passed into this object. If slots 6/7 or another
  pair move, those slots become the most likely value source for SCALE/TYPE.

## Current Candidate: Source-Array First-Change Logger

Installable candidate:

```text
firmware/op1_246_scale_shift2_source_array_change_gbundle.op1
```

Purpose:

- Keep the source-array resolver wrapper but replace the one-shot slot snapshot
  with a first-change logger for slots 0-7.
- This should tell us which source-array slots move when each physical knob is
  turned while holding shift on `[2]`.
- It is specifically testing the user's object-wiring hypothesis: shifted
  `[2]` may have a page/control object that only receives the two stock lanes,
  and adding SCALE/TYPE may require finding where that object is constructed or
  where its source array is populated.

Touched code:

- `0x01a0da54 -> 0x02033f80`: shifted `[2]` source-array resolver wrapper.
- `0x0199d8b4 -> 0x02033800`: AIF export flush hook.

Explicitly left stock:

- `te-boot.ldr`.
- Shifted refresh value instructions `0x01a0dafa` and `0x01a0db46`.
- Playmode event classifier `0x01a0d338`.
- Known-bad playmode dispatch handler call sites.
- Active-lane selector calls and top-vtable action slots.

Verification:

- Payload range `0x02030000..0x02034864` remains inside the verified free LDR
  gap.
- Repacked archive SHA256:
  `71e07463949b596a1e817faec93c138715a2db0fa845aacf3dcab74ab7818fc6`
- Packaged `OP1_vdk.ldr` SHA256:
  `e8570a59bdd1d3beb7fdb494e47e788728e892a4211acbe4ed1193be5d231cae`
- Payload SHA256:
  `6e03994190f93ab7928cf792ac946ddc4f02eec8bd582152d0df02e6e1ea9ea3`
- Packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and it matches stock byte-for-byte.

Hardware test script:

1. Install `firmware/op1_246_scale_shift2_source_array_change_gbundle.op1`.
2. Boot normally and open an instrument.
3. Press `[2]`, hold shift, and turn knobs 1, 2, 3, and 4 one at a time.
4. It is useful to turn each knob enough to visibly/audibly change the stock
   value if that knob is currently live.
5. Enter disk mode, copy the exported `.aif` file into `_logs`, and decode with:

```sh
python3 tools/inspect_op1_aif_markers.py _logs
```

Hardware result:

```text
_logs/20110913_0734.aif
KLG count=8 overflow=0 active=0
KLG[00] shifted-[2]-source-array-object current=0x01ab3238
KLG[01] shifted-[2]-source-array-start current=0x014c3104
KLG[02] shifted-[2]-source-array-end current=0x014c3124
KLG[03] shifted-[2]-source-array-count current=8
KLG[04] shifted-[2]-source-array-slot4-change previous=0x00000000 current=0x3daaaaab
KLG[05] shifted-[2]-source-array-slot5-change previous=0x00000000 current=0x3c000000
KLG[06] shifted-[2]-source-array-slot6-change previous=0x00000000 current=0x3d000100
KLG[07] shifted-[2]-source-array-slot7-change previous=0x3d000100 current=0x3d800100
```

Interpretation:

- Shifted `[2]` is receiving live source-array lanes 4, 5, 6, and 7.
- Stock refresh consumes only slot4 and slot5, then stores the converted
  values into `P5+0x1c` and `P5+0x20` for playmode/portamento.
- The lower controls appear to already exist as source-array slot6/slot7; the
  missing piece is that no stock code consumes those slots for SCALE/TYPE.

## Current Candidate: Source-Array Scale Driver

Installable candidate:

```text
firmware/op1_246_scale_shift2_source_array_driver_gbundle.op1
```

Purpose:

- Keep the proven-safe source-array resolver hook at `0x01a0da54`.
- After the stock resolver returns, read source-array slot6 and slot7.
- Convert slot6 to scale root `0..12` using the same float conversion helper
  pattern stock uses for playmode.
- Convert slot7 to scale type `0..7`.
- Store those values into the hidden scale globals at `0x02030180` and
  `0x02030181`, which already drive the working keyboard remap.

Touched code:

- `0x01a0da54 -> 0x02033f80`: shifted `[2]` source-array resolver wrapper.

Explicitly left stock:

- `te-boot.ldr`.
- Filesync AIF export hook `0x0199d8b4`.
- Shifted refresh value instructions `0x01a0dafa` and `0x01a0db46`.
- Playmode event classifier `0x01a0d338`.
- Known-bad playmode dispatch handler call sites.
- Active-lane selector calls and top-vtable action slots.

Verification:

- Payload range `0x02030000..0x02034864` remains inside the verified free LDR
  gap.
- Repacked archive SHA256:
  `a39c30466dd8366460982a780b05df94f08e2161d32a0e5d312be26833a8a886`
- Packaged `OP1_vdk.ldr` SHA256:
  `2833089dbfab367ec122bb5aa3d857a0e50b590ef5efebb4e8eca525c3ab5672`
- Payload SHA256:
  `d75dba2c3d0bec2abcca46f5bc8015877431c62a6f7f7a2ef77a064a3784859a`
- Packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and it matches stock byte-for-byte.

Hardware test script:

1. Install `firmware/op1_246_scale_shift2_source_array_driver_gbundle.op1`.
2. Boot normally and open an instrument.
3. Press `[2]`, hold shift, and turn knob 3. Listen for white-key scale-root
   changes and black-key muting once the root leaves default.
4. While still holding shift on `[2]`, turn knob 4. Listen for scale-type
   changes.
5. Visual values may still lag in this candidate; the important first-pass
   result is whether knobs 3/4 change the audio behavior.

Hardware result:

- Pressing shift while on `[2]` froze the OP-1 and produced a high-pitched
  noise.

Interpretation:

- The resolver hook itself remains plausible because the source-array logging
  builds used it safely.
- The suspect piece is calling stock float conversion helpers from inside this
  resolver wrapper, especially while the shifted page is opening.

## Current Candidate: Raw Source-Array Scale Driver

Installable candidate:

```text
firmware/op1_246_scale_shift2_source_array_rawdriver_gbundle.op1
```

Purpose:

- Same slot6/slot7 idea as the previous driver, but with no stock float/math
  helper calls from inside the resolver hook.
- Slot6 and slot7 are compared against local raw IEEE float thresholds, then
  stored into the hidden scale root/type globals.

Verification:

- Payload range `0x02030000..0x02034864` remains inside the verified free LDR
  gap.
- Repacked archive SHA256:
  `f4597f690a0babfc92dd3796a3395b3abd705861784446d0450867e54d3278b3`
- Packaged `OP1_vdk.ldr` SHA256:
  `ea69bd84ee8673676efe678dbc18e6bb0dda27ab194909d40adc00941170d48a`
- Payload SHA256:
  `183359e60e9d180664a3c0fc3ec05b043a6897e38818dc7529644ebfb439efd4`
- Packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and it matches stock byte-for-byte.

Hardware test script:

1. Install `firmware/op1_246_scale_shift2_source_array_rawdriver_gbundle.op1`.
2. Boot normally and open an instrument.
3. Press `[2]`, hold shift.
4. If it freezes immediately, this resolver write path is unsafe and should be
   backed out.
5. If it does not freeze, turn knobs 3 and 4 and listen for SCALE/TYPE audio
   changes. Visual values may still not update in this candidate.

Hardware result:

- Pressing shift while on `[2]` still froze with the same high-pitched noise.
- Crash stack included `0x02034484` and `0x01a0da58`, proving the crash was
  still inside the resolver-time driver path.

## Current Candidate: Post-Refresh P4 Cache Driver

Installable candidate:

```text
firmware/op1_246_scale_shift2_source_array_post_refresh_cache_gbundle.op1
```

Purpose:

- Implement the user's suggested direction: stop trying to read/write from the
  resolver wrapper and instead use the caller-side context after stock code has
  received the source-array object.
- Leaves resolver call `0x01a0da54` stock.
- Hooks `0x01a0dab4`, after stock refresh has already used `P4`.
- Caches slot6/slot7 into scratch words, then applies those cached values from
  the note path before remapping notes.

Verification:

- Payload range `0x02030000..0x02034864` remains inside the verified free LDR
  gap.
- Repacked archive SHA256:
  `71c0774684c94a8b69526eceb709d33cd68518f32d86c8b39de9f20feeedd5f4`
- Packaged `OP1_vdk.ldr` SHA256:
  `9251d0c2959351b5f6f005128f42608194fb903c25bd7db97d70f001058770d9`
- Payload SHA256:
  `7c621611a29d7309f7171f079704f3ef295a9cd8626d5f8868ef9bad4fe921c0`
- Packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and it matches stock byte-for-byte.

Hardware test script:

1. Install `firmware/op1_246_scale_shift2_source_array_post_refresh_cache_gbundle.op1`.
2. Boot normally and open an instrument.
3. Press `[2]`, hold shift.
4. If it does not freeze, turn knobs 3 and 4, then play notes and listen for
   scale/type audio changes.
5. Visual values may still not update in this candidate.

Hardware result:

- Crashed as soon as a note was played on an instrument, even before pressing
  `[2]`.
- This showed the note-path cache application must be gated until shifted `[2]`
  has actually populated the cache.

## Current Candidate: Post-Refresh P4 Cache Driver With Valid Gate

Installable candidate:

```text
firmware/op1_246_scale_shift2_source_array_post_refresh_cache_valid_gbundle.op1
```

Purpose:

- Same as the previous post-refresh P4 cache driver, but with a cache-valid
  flag at `0x020301cc`.
- The note path ignores cached slot values until this flag is set.
- The post-refresh cache hook sets the flag only after slot7 has been cached.

Verification:

- Payload range `0x02030000..0x02034864` remains inside the verified free LDR
  gap.
- Repacked archive SHA256:
  `7354586a122994e6a990792190064dc5a9b8b8521c17177d7b78e155739a3d20`
- Packaged `OP1_vdk.ldr` SHA256:
  `1bdc7b3e43e6b6417648960cc0e89eb847b57e44fdb531023d460cbbe614d5a5`
- Payload SHA256:
  `8b534f913ecaa59a25eb1635940a1ae30dd59c1b2e307169088f64d54930ef27`
- Packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and it matches stock byte-for-byte.

Hardware test script:

1. Install `firmware/op1_246_scale_shift2_source_array_post_refresh_cache_valid_gbundle.op1`.
2. Boot normally and open an instrument.
3. Before touching `[2]`, play a few notes. This should no longer crash.
4. Press `[2]`, hold shift, and turn knobs 3/4.
5. Play notes again and listen for scale/type audio changes.
6. Visual values may still not update in this candidate.

Hardware result:

- Pressing a key while holding shift on `[2]` froze the OP-1.
- After holding shift on `[2]`, changing a knob, then pressing a key, the OP-1
  froze with:

```text
SEQSTAT 0x21 : RETX 0x2
ADDR 0xffa09e74 : STATUS 0x34cfc
0xffa00424
0xffa035a8
```

Interpretation:

- The valid gate prevented the pre-`[2]` note crash, but note-path cache
  application is still unsafe after shifted `[2]` populates the cache.
- Next shape: remove the note-path application completely and write the
  already-working scale globals from the post-refresh context.

## Current Candidate: Post-Refresh Direct Scale/Type Driver

Installable candidate:

```text
firmware/op1_246_scale_shift2_source_array_post_refresh_direct_gbundle.op1
```

Purpose:

- Leave resolver call `0x01a0da54` stock.
- Hook `0x01a0dab4`, after stock refresh has already used `P4`.
- Read slot6/slot7 from `P4`, convert them to scale root/type, and write the
  existing hidden scale globals directly.
- No cache-valid flag and no extra note-path cache-application call.

Verification:

- Payload range `0x02030000..0x02034864` remains inside the verified free LDR
  gap.
- Repacked archive SHA256:
  `698ea3d2d91acefee42fd6678b8d5b2b9f64efffa9363afb4d3c51ae60e54bf8`
- Packaged `OP1_vdk.ldr` SHA256:
  `e9f831974cf943f1927d4ab1e760fbf748fdf924040aa1fabb80c83167d86329`
- Payload SHA256:
  `aa5e5fb165dcc1c195da76f664e65fe4f2d256a52b9202b041229346a6c0981f`
- Packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and it matches stock byte-for-byte.

Hardware test script:

1. Install `firmware/op1_246_scale_shift2_source_array_post_refresh_direct_gbundle.op1`.
2. Boot normally and open an instrument.
3. Play a few notes before touching `[2]`; they should behave normally.
4. Press `[2]`, hold shift, and turn knobs 3/4.
5. Release shift and play notes again. Listen for scale/type audio changes.
6. Visual values may still not update in this candidate.

Hardware result:

- Pressing shift on `[2]` froze the OP-1 with:

```text
SEQSTAT 0x21 : RETX 0x1a0d350
ADDR 0x1 : STATUS 0
0xffa00424
0xffa035a8
0x1a431ae
0x1a9c290
0xffa09d3e
```

Interpretation:

- The direct post-refresh write context is unsafe.
- Do not write scale globals from the shifted `[2]` resolver or post-refresh
  paths.
- Next probe should keep the same late `P4` vantage point but only log raw
  source-array data through AIF.

## Current Candidate: Post-Refresh P4 Source-Array AIF Probe

Installable candidate:

```text
firmware/op1_246_scale_shift2_post_refresh_aif_p4_probe_gbundle.op1
```

Purpose:

- Keep resolver call `0x01a0da54` stock.
- Hook `0x01a0dab4` after stock refresh has assigned and used `P4`.
- Log post-refresh `P4` source-array object/start/end/count plus slot6 and
  slot7 values through AIF export.
- Log only; no global writes, no cache-valid flag, no note-path application.

Verification:

- Payload range `0x02030000..0x02034d64` remains inside the verified free LDR
  gap.
- Repacked archive SHA256:
  `94297b2bea65750abd493cda68e9460cb2b7bc69c40c5d658c2274a1f99bfb1e`
- Packaged `OP1_vdk.ldr` SHA256:
  `6687381273b2b42c67c8b90d7868014614e67eb1a39150e444f7c1a27e293178`
- Payload SHA256:
  `f090ea2a5f2d2a540ebde463671bb3b069bb3f484f5bc165ea5d38a004446e45`
- Packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and it matches stock byte-for-byte in staged and repacked firmware.

Hardware test script:

1. Install `firmware/op1_246_scale_shift2_post_refresh_aif_p4_probe_gbundle.op1`.
2. Boot normally and open an instrument.
3. Press `[2]`, hold shift, and turn knobs 3 and 4.
4. Also turn knobs 1 and 2 once, since stock playmode/portamento movement gives
   useful comparison data.
5. Enter disk mode and copy the exported AIF files into `_logs`.
6. Report any freeze or crash exactly; if it mounts cleanly, decode with
   `tools/inspect_op1_aif_markers.py _logs`.

Hardware result:

- After switching to `[2]`, holding shift froze the OP-1.
- Crash top:

```text
SEQSTAT 0x24 : RETX 0x1a54d84
ADDR 0x7fff7ffc : STATUS 0x20000
```

Interpretation:

- The old P4 logger made nested `CALL`s from an epilogue hook and then returned
  via `RTS`; that likely corrupted the return path.
- The next build keeps the read-only logging behavior but owns the stock
  epilogue directly and tail-jumps to the original caller with `JUMP (P0)`.

## Current Candidate: Post-Refresh P4 AIF Probe With Tail Exit

Installable candidate:

```text
firmware/op1_246_scale_shift2_post_refresh_aif_p4_tail_probe_gbundle.op1
```

Purpose:

- Same raw P4 source-array logging as the previous candidate.
- Avoid returning from the hook with `RTS` after nested logging calls.
- Reproduce the stock function epilogue inside the hook:
  `SP += 0xc`, `P0 = [FP + 4]`, restore `(R7:7, P5:4)`, `UNLINK`,
  `JUMP (P0)`.

Verification:

- Payload range `0x02030000..0x02034d64` remains inside the verified free LDR
  gap.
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

- Freezes immediately when `[2]` is selected and shift is pressed.
- This makes the SVG/text helper path unsafe from the post-refresh
  `0x01a0dab4` hook.

## Current Candidate: Direct Tail With UI Snapshot AIF Probe

Installable candidate:

```text
firmware/op1_246_scale_shift2_direct_tail_ui_snapshot_aif_gbundle.op1
```

Purpose:

- Keep the working default-tail audio path.
- Avoid all SVG/text helper calls.
- Use the proven AIF logging channel to capture the post-refresh UI context:
  `P5`, `P4`, saved caller registers, the cached playmode value-object
  globals, current scale globals, and raw slot6/slot7.

New decoder labels:

```text
68 shifted-[2]-post-refresh-P5
69 shifted-[2]-post-refresh-P4
70..73 shifted-[2]-post-refresh-saved-R0..R3
74..76 shifted-[2]-post-refresh-saved-P0..P2
77 shifted-[2]-playmode-scale-value-object
78 shifted-[2]-playmode-type-value-object
79 shifted-[2]-scale-globals root/type
80 shifted-[2]-post-refresh-ui-snapshot-slot6
81 shifted-[2]-post-refresh-ui-snapshot-slot7
```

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

Hardware test script:

1. Install `firmware/op1_246_scale_shift2_direct_tail_ui_snapshot_aif_gbundle.op1`.
2. Boot, open an instrument, press `[2]`, then hold shift once.
3. While still on shifted `[2]`, turn knobs 3 and 4 a little.
4. Enter disk mode and copy the exported AIF/AIFC files into `_logs`.
5. Decode with `python3 tools/inspect_op1_aif_markers.py _logs`.

What to learn:

- If label `68` is not `0x01de4c88`, the hardcoded helper singleton was wrong
  for this context.
- If labels `77` and `78` are zero, the visible value text objects were never
  bound.
- If labels `80` and `81` move while `77` and `78` are zero, the audio source
  is correct and the remaining problem is finding a safe bind/display context.

Hardware result:

- Stable; no crash.
- Pressing shift on `[2]` immediately disabled black keys before any knob turn.
- Knobs 3/4 still changed audio; screen values did not move.

Decoded log:

```text
KLG count=14 overflow=0 active=0
KLG[00] shifted-[2]-post-refresh-P5 current=0x01de4c88
KLG[01] shifted-[2]-post-refresh-P4 current=0x01ab3238
KLG[02] shifted-[2]-post-refresh-saved-R0 current=0x00000000
KLG[03] shifted-[2]-post-refresh-saved-R1 current=0x00000000
KLG[04] shifted-[2]-post-refresh-saved-R2 current=0xffffffe8
KLG[05] shifted-[2]-post-refresh-saved-R3 current=0x00800000
KLG[06] shifted-[2]-post-refresh-saved-P0 current=0x014c3104
KLG[07] shifted-[2]-post-refresh-saved-P1 current=0x014c3104
KLG[08] shifted-[2]-post-refresh-saved-P2 current=0x01a3bbe4
KLG[09] shifted-[2]-playmode-scale-value-object current=0x00000000
KLG[10] shifted-[2]-playmode-type-value-object current=0x00000000
KLG[11] shifted-[2]-scale-globals root=6 type=5
KLG[12] shifted-[2]-post-refresh-ui-snapshot-slot6 current=0x3f080110
KLG[13] shifted-[2]-post-refresh-ui-snapshot-slot7 current=0x3f280150
```

Interpretation:

- The `P5` object is the same `0x01de4c88` seen earlier, so the hardcoded
  object was not the reason the UI refresh froze.
- The value text object globals are zero, so our screen updater had no bound
  `gval` / `dtval` objects to update.
- The direct-tail audio hook was eagerly applying slot6/slot7 on page open,
  explaining the immediate non-default scale.

## Current Candidate: Direct Tail With First-Observation Gate

Installable candidate:

```text
firmware/op1_246_scale_shift2_direct_tail_change_gated_gbundle.op1
```

Purpose:

- Keep the working direct-tail slot6/slot7 audio control.
- Prevent shifted `[2]` page entry from changing scale by treating the first
  observed slot6 and slot7 values as baselines.
- Only write hidden scale globals after slot6 or slot7 changes from its last
  seen value.
- Leave AIF export stock.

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

Hardware test script:

1. Install `firmware/op1_246_scale_shift2_direct_tail_change_gated_gbundle.op1`.
2. Boot, open an instrument, press `[2]`, hold shift, and test black keys
   before turning any knobs.
3. Turn knob 3 and knob 4 while holding shift; listen for scale/type changes.
4. Confirm whether black keys become silent only after a knob change.

Hardware test script:

1. Install `firmware/op1_246_scale_shift2_post_refresh_aif_p4_tail_probe_gbundle.op1`.
2. Boot normally and open an instrument.
3. Press `[2]`, hold shift, and turn knobs 1-4.
4. If it freezes, record the crash top.
5. If it is stable, enter disk mode, copy exported AIF files into `_logs`, and
   decode with `tools/inspect_op1_aif_markers.py _logs`.

Hardware result:

- Stable.
- Exported `_logs/20110913_0734.aif` decoded as:

```text
KLG count=8 overflow=0 active=0
object=0x01ab3238
start=0x014b0ccc
end=0x014b0cec
count=8
slot6 current=0x3f800000
slot7 current=0x3d7fe200
slot6-change previous=0x3f77fff0 current=0x3f800000
slot7-change previous=0x3dfff200 current=0x3d7fe200
```

Interpretation:

- The tail-owned epilogue fixed the crash.
- Source-array slots 6/7 move at the late post-refresh `P4` context.
- Slot6/slot7 raw values were approximately `0.968749 -> 1.0` and
  `0.124973 -> 0.062471`.
- Next behavior build should retry direct hidden scale/type writes from this
  context, using the corrected tail exit.

## Current Candidate: Post-Refresh Direct Scale/Type With Tail Exit

Installable candidate:

```text
firmware/op1_246_scale_shift2_source_array_post_refresh_direct_tail_gbundle.op1
```

Purpose:

- Leave resolver call `0x01a0da54` stock.
- Hook `0x01a0dab4`, after stock refresh has assigned and used `P4`.
- Read slot6/slot7 from `P4`, convert them to scale root/type, and write the
  existing hidden scale globals directly.
- Exit through the corrected stock-epilogue tail path instead of `RTS`.
- No AIF export hook in this build.

Verification:

- Payload range `0x02030000..0x02034d64` remains inside the verified free LDR
  gap.
- Repacked archive SHA256:
  `bc278775deb63067a9abbdec5dd5c1f74cd45b116adc59c70854b289640e389d`
- Packaged `OP1_vdk.ldr` SHA256:
  `e0d496010e825e29805fcd999e3eea0149cc93bbf8736c38e32fc93e381ff29b`
- Payload SHA256:
  `7cbd22b01572f4134235f2c2a996e89986da80f7627e6a0e5513628f4b9d748e`
- Packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and verified byte-for-byte stock in staged and repacked firmware.

Hardware test script:

1. Install `firmware/op1_246_scale_shift2_source_array_post_refresh_direct_tail_gbundle.op1`.
2. Boot normally and open an instrument.
3. Press `[2]`, hold shift, and turn knob 3; listen for root/scale movement.
4. Hold shift on `[2]` and turn knob 4; listen for type/mode movement.
5. Release shift and play white and black keys. Black keys should stay silent
   once scale is non-default.
6. Report whether the screen values move, whether audio changes, and any crash
   top if it freezes.

Hardware result:

- Stable.
- Knobs 3/4 changed note audio.
- Screen values did not move.
- Boot started with non-default scale behavior because the build still used
  `SCALE_AUDIO_PROBE_D_MAJOR_G_UP`, initializing `scale_root` to D-major.

Corrected behavior candidate:

```text
firmware/op1_246_scale_shift2_direct_tail_default_gbundle.op1
```

Purpose:

- Same working direct-tail audio path.
- Initial scale root/type are `default, major`, so boot should behave like
  stock and black keys should work.
- D-major G-up calibration remains in the sorted scale table for when D major
  is selected.

Verification:

- Payload range `0x02030000..0x02034d64` remains inside the verified free LDR
  gap.
- Repacked archive SHA256:
  `689ce59fbdf4e9034cc206551f006f922d4ce0fb6b2c5e040a351e09fd269244`
- Packaged `OP1_vdk.ldr` SHA256:
  `c85712ee44f0c13c4e9d55e4b0a96f948dff28f0d92d504aea6969266468c3b8`
- Payload SHA256:
  `30201e7ab3394ad783a8d41c04f2ed018fb79cba252a7e48630670006912dcc0`
- Packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and verified byte-for-byte stock in staged and repacked firmware.

Hardware result:

- Confirmed stable and working.
- Boot/default black keys work.
- Shift `[2]` knobs 3/4 change audio.
- Screen values do not change.

## Current Candidate: Direct Tail With UI Refresh

Installable candidate:

```text
firmware/op1_246_scale_shift2_direct_tail_ui_refresh_gbundle.op1
```

Purpose:

- Reuse the working default-tail audio build.
- After writing hidden scale root/type from source-array slots 6/7, call the
  existing playmode scale/type SVG value refresh helper.
- Test whether `gval` and `dtval` can be bound/refreshed safely from the same
  post-refresh P4 hook.

Verification:

- Payload range `0x02030000..0x02034d64` remains inside the verified free LDR
  gap.
- Repacked archive SHA256:
  `6cfbf63e5c740bbef7cb7cdd6ed9925a5b0866bec9e02e461a5df36a198b10f6`
- Packaged `OP1_vdk.ldr` SHA256:
  `c51e8cc88fe6775de1cacb688257450b579ed6073f09b913b741caa485551589`
- Payload SHA256:
  `dde9cb8b1b1ee8935e27e8ad1a2b2dceb6fa95b638621d9ca34ebde41255a448`
- Packaged `te-boot.ldr` SHA256:
  `f6233b974bdb6c92f39e73401f206721924ef3ce52abd66b642a5350cebcad93`
  and verified byte-for-byte stock in staged and repacked firmware.
