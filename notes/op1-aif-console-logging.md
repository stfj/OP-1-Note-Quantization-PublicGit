# OP-1 AIF Console Logging

This note describes the confirmed runtime logging method for OP-1 original
firmware #246. The short version: instrument firmware code to store log entries
in RAM, then use the USB/filesync AIF export path to write those entries into
the beginning of one exported `.aif` file.

## Confirmed Export Hook

The safe hook is the filesync AIF export call at:

```text
0x0199d8b4 -> stock target 0x019d16bc
```

Safe wrapper shape:

```asm
LINK 0;
...
P0.L = 0x16bc;
P0.H = 0x019d;
CALL (P0);
P0 = [FP + 4];
UNLINK;
JUMP (P0);
```

Do not use the old frameless `CALL (P0); RTS` wrapper shape here. Hardware
testing showed that shape freezes disk mode because the nested call can destroy
the original return path.

The confirmed payload region is the LDR gap:

```text
0x02025800..0x02040000
```

Current payloads use:

```text
0x02030000
```

## What The Exporter Writes

The exported OP-1 files are AIFC files with 16-bit little-endian `sowt` sample
data. At the confirmed hook, the OP-1 source samples are 32-bit words. The AIF
exporter preserves the high 16 bits of each 32-bit source word.

To make exported bytes spell `OP1LOG05`, write four 32-bit source words whose
high halves are:

```text
0x504f  # OP
0x4c31  # 1L
0x474f  # OG
0x3530  # 05
```

Example source-word stamp:

```asm
R3.L = 0x4f4c;  /* low half can be anything, here "LO" */
R3.H = 0x504f;  /* exported bytes: OP */
[P0] = R3;

R3.L = 0x3530;
R3.H = 0x4c31;  /* exported bytes: 1L */
[P0 + 0x4] = R3;

R3.L = 0x4f4c;
R3.H = 0x474f;  /* exported bytes: OG */
[P0 + 0x8] = R3;

R3.L = 0x3530;
R3.H = 0x3530;  /* exported bytes: 05 */
[P0 + 0xc] = R3;
```

Confirmed hardware result:

```text
_logs/20110913_0734.aif: OP1LOG05
file_offset=0x1ee
ssnd_sample_delta=0x0
```

The marker landed at the first byte of the `SSND` sample data in exactly one
exported AIF. No new recording was required; entering disk mode exported an
existing sample.

## Console Log Architecture

Use two pieces:

1. Runtime probe hooks write entries into a RAM log buffer in the payload gap.
2. The AIF export hook flushes that RAM log buffer into exported sample data.

The important separation is that the live knob/input path should do minimal
work. It should not try to call file APIs or AIF writer functions directly.
It should only store a few words in RAM and return to stock code.

Suggested memory layout:

```text
0x02030000  export-hook code
0x02030100  log header
0x02030120  log entries
0x02030400  probe-specific code
```

Suggested header:

```text
u32 magic        # e.g. "OLG1"
u32 write_index
u32 overflow
u32 boot/session counter or reserved
```

Suggested 16-byte entry:

```text
u16 tag          # probe id, e.g. "R0", "K1", "EV"
u16 flags        # mode/shift bits or lane
u32 value0       # register, memory value, or pointer
u32 value1       # optional second value
u32 value2       # optional third value
```

When flushing to AIF, encode each output byte pair into the high 16 bits of one
32-bit source sample word. A 16-byte exported log line needs eight source sample
words, or 32 bytes in the internal buffer.

## Practical Retrieval

After installing a logging build:

1. Boot normally.
2. Perform the test action, such as holding shift on `[2]` and turning knobs.
3. Enter disk mode.
4. Copy the visible `.aif` files to a local folder.
5. Run:

```sh
python3 tools/inspect_op1_aif_markers.py <folder-with-exported-aifs>
```

For future binary log formats, add a decoder that:

1. Finds a marker such as `OP1LOG06`.
2. Reads bytes after the marker from the `SSND` sample data.
3. Parses fixed-size log entries.

## Safety Rules

- Never modify `te-boot.ldr`.
- Every candidate must verify staged and repacked `te-boot.ldr` match stock
  byte-for-byte.
- Keep archive member delta to `OP1_vdk.ldr` unless the test explicitly needs
  an asset change.
- Avoid logging from boot-sensitive constructor or bind paths unless already
  proven safe.
- Avoid nested calls from frameless instruction-replacement probes.
- Keep live logging hooks tiny: store to RAM, restore clobbered registers,
  replay any replaced instruction, and return.
- The export hook intentionally corrupts the beginning of one exported AIF.
  Use disposable sample content and treat the stamped AIF as a log carrier.

## Why This Helps Knob Probing

Before this, probes had to communicate through coarse side effects: boot/no
boot, screen changes, note remapping, or crashes. With AIF logging, a probe can
record exact runtime facts:

- did this hook fire?
- how many times did it fire?
- what was the current edit mode?
- was shift held?
- what were selected register values?
- what did candidate global words contain before and after knob motion?
- did knobs 1/2 and knobs 3/4 reach different code paths?

That changes the next shifted `[2]` work from blind polling to data capture.
