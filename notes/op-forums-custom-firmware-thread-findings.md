# OP Forums Custom Firmware Thread Findings

Source thread: https://op-forums.com/t/custom-firmware-on-the-op-1/4283

Research date: 2026-05-19.

Coverage: fetched the Discourse topic JSON and all 879 visible posts in the topic stream. The thread's highest post number is 890, so the visible stream appears to omit deleted/hidden post numbers.

## Most Relevant Takeaways For Our Scale/Type Firmware Work

- Keep `te-boot.ldr` stock. The old researchers repeatedly treated the bootloader as the recovery boundary: as long as the bootloader still works, COM-on-boot can get back to firmware upload/recovery. This matches our project rule that staged and archived `te-boot.ldr` must remain byte-for-byte stock. Sources: [post 35](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/35), [post 187](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/187), [post 237](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/237).

- The OP-1 package format notes align with our repacker approach. The forum describes `.op1` as a 4-byte CRC32 prefix followed by LZMA-compressed tar contents: `content/`, `OP1_vdk.ldr`, and `te-boot.ldr`. Compression settings matter because the OP-1 can fail with `Alloc failed`, `Decode failed`, or `Missing ustar tag` if the LZMA stream requires too much RAM or the tar stream is malformed. Our stock-order, stock-LZMA-property repacker is the right conservative shape. Sources: [post 1](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/1), [post 35](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/35), [post 60](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/60), [post 136](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/136), [post 137](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/137), [post 147](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/147), [post 199](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/199).

- The OP-1 SVG renderer/parser is fragile. The thread repeatedly says OP-1 graphics depend on `id`s, groups, and hide/show state. Inkscape and other editors can rewrite structure enough to cause glitches or boot/display failures. The best method is surgical SVG editing against the stock file shape. This directly explains why our flattened/custom `playmode.svg` attempts broke the page, and supports our current "stock shell, tiny label-group changes" rule. Sources: [post 5](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/5), [post 72](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/72), [post 187](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/187), [post 320](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/320), [post 434](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/434), [post 599](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/599), [post 601](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/601), [post 603](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/603).

- The display code likely uses RapidXML for XML parsing plus a custom TE SVG layer. One posted firmware string mentions `rapidxml.hpp`, and another mentions a custom parser error about decoding SVG ids and non-ASCII ids. For us: avoid non-ASCII ids, CSS-heavy output, exotic SVG constructs, and editor-generated transforms unless they are already present in the stock asset. Source: [post 601](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/601).

- The main CPU is identified as an Analog Devices Blackfin ADSP-BF524/BF524C2, running something closer to VisualDSP VDK than Linux. The LDR is block based, with load/fill behavior, and represents a DXE-style executable image. This matches our current BF524 assembler and LDR block-patch workflow. Sources: [post 6](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/6), [post 124](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/124), [post 220](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/220).

- The old IDA efforts struggled with `OP1_vdk.ldr`, while `te-boot.ldr` disassembled more cleanly. Jakeokay specifically suspected missing/mislabeled Blackfin instructions and incorrect handling of Blackfin parallel-mode opcodes. This is a useful warning for our own disassembly reads: validate instruction bytes and branch targets before trusting objdump output blindly, especially around parallel instructions. Sources: [post 207](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/207), [post 220](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/220), [post 231](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/231).

- TabascoEye later said the missing piece for fuller static analysis was likely encrypted/obfuscated blocks in the main firmware, with the bootloader containing the decryption path. In 2022 he mentioned XTEA-encrypted blocks in flash and an OTP-derived secret. Our current approach does not depend on fully reconstructing the original DXE, but this explains why full decompilation may remain uneven. Sources: [post 388](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/388), [post 441](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/441), [post 800](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/800).

- The boot process model from the thread: Blackfin ROM loads `te-boot.ldr` from flash; TE's bootloader checks COM; if COM is held it presents rescue/upload functionality, otherwise it loads `OP1_vdk.ldr`. `te-boot.ldr` was described as containing two DXE sections, with the second likely containing the menu/load path. This reinforces treating `te-boot.ldr` as its own firmware component, not a harmless archive member. Sources: [post 229](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/229), [post 230](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/230), [post 233](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/233).

- Hardware recovery beyond TE-Boot was not solved in the thread. People discussed JTAG, UART/ICSP-like pads, NAND/flash failure, and physical reflashing of the DSP board, but no public repeatable recovery flow emerged. One TE response quoted later says some TE-Boot failures require physical DSP reflashing. So our install safety should continue assuming "if COM boot is gone, this becomes hardware-service territory." Sources: [post 227](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/227), [post 246](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/246), [post 250](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/250), [post 834](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/834).

## Packaging And Recovery Details

- Early manual repack command discussed:

```sh
tar cf - content/ OP1_vdk.ldr te-boot.ldr | xz --format=lzma > custom.op1
```

  Then prepend the CRC32 as 4 little-endian bytes. The thread later showed that default `xz --format=lzma` properties can be close to stock, but memory usage and file size are important. Sources: [post 35](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/35), [post 147](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/147).

- `lzmainfo` after stripping the first 4 bytes from an older firmware reported: dictionary size 8 MB, `lc=3`, `lp=0`, `pb=2`. Wavi also reported one working Python LZMA1 filter configuration: preset 9, `lc=3`, `lp=1`, `pb=2`, dictionary `2**23`. These were old-version observations, so our stock-preservation repacker is still safer than recreating settings by hand. Sources: [post 137](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/137), [post 147](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/147), [post 310](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/310).

- Errors seen by others:
  - `CRC wrong`: likely bad prepended CRC.
  - `Alloc failed` / `Decode failed`: likely decompression memory pressure.
  - `Missing ustar tag`: likely tar/LZMA/repack mismatch.
  Sources: [post 39](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/39), [post 60](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/60), [post 136](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/136), [post 199](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/199).

- The cleanest rollback path mentioned is bootloader "format drive" / firmware upload, after backing up user data. This matches our real-world recovery experience with stock #246. Sources: [post 139](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/139), [post 199](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/199).

## LDR / Reverse Engineering Notes

- A historical script converted `.ldr` to `.dxe`, but the output was huge: the thread claims `OP1_vdk.ldr` around 2.1 MB became an uncompressed DXE around 120 MB. That is a warning that "flat memory reconstruction" can balloon because load/fill regions are expanded. Source: [post 124](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/124).

- The thread's ideal full-code workflow was: decode LDR to DXE, understand DXE, disassemble Blackfin, analyze code flow, patch machine code, rebuild LDR, repack `.op1`. We have effectively avoided full DXE reconstruction by inserting LDR payload blocks and targeted call/table patches. Sources: [post 6](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/6), [post 440](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/440), [post 833](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/833).

- Useful tool references from the thread:
  - `op1hacks/op1repacker`: https://github.com/op1hacks/op1repacker
  - old `op1hacks` organization: https://github.com/op1hacks
  - old Blackfin IDA plugin fork: https://github.com/op1hacks/Blackfin-IDA-Pro-Plugin
  - Ghidra Blackfin support: https://github.com/sualk/ghidra-blackfin
  - OP-1 decryptor: https://github.com/sualk/op1-decryptor
  - OP-1 dumps / OTP-related work: https://github.com/Tolsi/op1dumps
  - LDR Viewer reference: http://www.dolomitics.com/downloads/ldrviewer.html
  - Choplifter port: https://github.com/kylophone/choplifter
  Sources: [post 181](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/181), [post 201](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/201), [post 207](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/207), [post 463](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/463), [post 800](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/800).

- Do not over-trust nearby strings. Jakeokay pointed out that adjacent readable strings can be compiler/linker layout artifacts unless an actual pointer array or code reference proves a relationship. For our work, this supports using xrefs and table references rather than only `strings` adjacency. Sources: [post 291](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/291), [post 292](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/292), [post 293](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/293).

## SQLite / Preset / Factory Data Notes

- The firmware contains SQLite databases such as `op1.db`, `op1_factory.db`, `tape.db`, and `kerntable.db`. The thread says `op1_factory.db` is the factory-default source used after firmware install/factory reset, while live/current settings are created from defaults and stored on an inaccessible system area, not the USB user disk. This is important for eventual scale/type persistence: patching the install database may seed defaults, but runtime persistence likely lives elsewhere. Sources: [post 8](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/8), [post 9](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/9), [post 274](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/274).

- Hidden feature mods that worked publicly were mostly database/resource mods, not deep code modifications. Examples included enabling `filter` and `iter` by inserting into `fx_types` and `synth_types` with plausible `default_params`. This is less directly useful for our keyboard-remap feature, but it shows where stock parameter metadata and generic knob defaults may live. Source: [post 297](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/297).

- Built-in preset limits are likely hard-coded. Multiple posts mention a hard limit of 16 factory synth presets, possibly similar for drums. If we add persistent scale/type values later, avoid assuming the DB can grow arbitrarily without code-side limits. Sources: [post 371](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/371), [post 626](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/626).

## SVG Editing Notes Worth Keeping Close

- Original display assets were often created with Adobe Illustrator CS3/CS4. The parser appears to tolerate the stock Illustrator-style output better than arbitrary editor output. Sources: [post 5](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/5), [post 602](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/602).

- Boxy SVG was suggested as an editor that may preserve SVG code better than Inkscape for OP-1 assets. This may be worth trying if we need another manual UI asset pass, but still diff against the stock shell. Source: [post 320](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/320).

- Known original SVG tags/attributes found by a thread participant:
  - Tags: `svg`, `g`, `path`, `circle`, `line`, `polyline`, `ellipse`, `polygon`, `rect`, `defs`, `clipPath`, `use`.
  - Attributes include: `id`, `x`, `y`, `width`, `height`, `viewBox`, `fill`, `stroke`, `d`, `stroke-width`, `display`, `opacity`, `transform`, `clip-path`.
  - Firmware strings suggest support for `transform`, `matrix`, `translate`, and `scale`, but support may still be partial.
  Source: [post 603](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/603).

- Strong project rule from this thread plus our tests: edit only the smallest necessary SVG groups/paths, preserve stock ids, preserve stock group order, and validate that stock code still binds/hides the ids it expects.

## Modern Device Notes, Mostly Background

- OP-1 field, OP-Z, and OP-XY firmware appear to use a newer encrypted/signed-style format, not the original OP-1 `.op1` LZMA tar format. OP-1 field firmware is described as having an encrypted blob starting around `0x380`, and later devices are described with `babecafe` / `beefcafe` header blocks. This is not directly relevant to original OP-1 #246, but it explains why later TE products are much harder to patch. Sources: [post 791](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/791), [post 794](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/794), [post 850](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/850), [post 857](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/857), [post 859](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/859), [post 883](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/883), [post 889](https://op-forums.com/t/custom-firmware-on-the-op-1/4283/889).

## Action Items For Our Current Work

- Keep the `te-boot.ldr` byte-for-byte verifier as a hard gate. The thread reinforces that this is the recovery line.

- Continue using the stock-preserving repacker. Do not switch to a generic tar/LZMA pipeline unless the output is proven on hardware and verified against OP-1 decompression constraints.

- For UI, keep using stock-shell SVG surgery. Our `playmode-scale-type-gbundle.svg` approach is consistent with the thread's best-known advice.

- For the knob route, prioritize code paths that can be proven by xrefs/tables, not nearby strings. If static disassembly looks weird, inspect raw bytes and Blackfin parallel instructions carefully.

- If we eventually want scale/type persistence, investigate runtime DB/system storage separately from install-time `op1_factory.db`; the thread suggests the USB-visible files are not where current parameter state lives.

- Treat JTAG/UART as a last-resort research path, not a normal recovery plan. The thread never produced a complete public hardware reflashing method.
