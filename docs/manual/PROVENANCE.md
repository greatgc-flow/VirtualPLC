# Manual cross-check

Source: MELSEC Communication Protocol Reference Manual, SH-080008, revision AB (RJ71C24 edition; also covers QJ71C24N/LJ71C24).
URL: https://dl.mitsubishielectric.com/dl/fa/document/manual/plc/sh080008/sh080008ab.pdf (fetched 2026-10-30)
SHA-256: b5b601f8d6b0eaa4e63d8ba7244301d009d671e406ea4ad62b1d06178d84ae02
Extraction: `markitdown-gc[pdf]` (manual.md) and `pdftotext -layout` (m.txt). The PDF and transcripts are Mitsubishi Electric copyright; they are kept locally in `.manual/` (git-ignored) and not redistributed. Re-fetch from the URL and verify the hash.

## Findings (page = printed page in the PDF)
| Item | Manual says | Status |
|---|---|---|
| Remote STOP 1002 mode | Fixed value `0001H` (p.174) | verified; current `(1,)` correct |
| Loopback 0619 data | Numerals 0-9 and characters A-F, 1-960 bytes (p.184) | applied: restricted to 0-9, A-F, a-f (case unverified) |
| Device number notation | Decimal or hexadecimal by device type; X, Y, B, W (and others) are hexadecimal (p.68 device code list, device number field) | implemented as opt-in |
| Batch read/write points | SH-080008 p.87/91/96 (Ethernet E71 column): `Q`, `L`, `iQ-L`, `iQ-R` word `1..960`, bit binary `1..7168`, bit ASCII `1..3584`; `QnA` word `1..480`, bit binary `1..3584`, bit ASCII `1..1792`. | applied in `virtual_plc/profiles.py` (`BATCH_MAX`) and `virtual_plc/commands.py` (`batch`); see [BEHAVIOR.md](../BEHAVIOR.md#public-api) |
| Error code table | Not in SH-080008. See SH-081257 below. | see below |
| Error information in abnormal response and bad_end_code frame shape | Abnormal response carries access route, command, subcommand after end code with response data dropped and length updated (5.2 p.92, 5.3 p.102) | applied (manual-derived; other-station routing and real-PLC no-error-info unverified) |
| Random-access point limits (zero and upper bounds) | SH-080008 p.98/105/108: read 0403 (`192`/`96`), word/dword write 1402 (`1920`/`960`), bit write 1402 (`188`/`94`). | applied in `virtual_plc/profiles.py` (`WIRE_CLASSES`) and `virtual_plc/commands.py` (`random_access`); see [BEHAVIOR.md](../BEHAVIOR.md#public-api) |

## Second source: MELSEC iQ-R Ethernet User's Manual (Application), SH-081257ENG rev AD
URL: https://dl.mitsubishielectric.com/dl/fa/document/manual/plc/sh081257eng/sh081257engad.pdf (fetched 2026-10-30)
SHA-256: 21039bce5832a420a138da52ffab1c8b7e5f19ee7d67e9c1033f3b0fbc6a7dbc
Section: 3.5 List of Error Codes (p.447+; C050H-C05DH on p.453, C2xxH on pp.458-459). Extraction: `pdftotext -layout` (columns interleave; read rows carefully).

| Code | Manual meaning | Simulator today |
|---|---|---|
| C050H | ASCII data that cannot be converted to binary | not used; non-hex ASCII fields return C05C (documented divergence) |
| C051H | word read/write points out of range; long-counter write points not in two-word units | `POINTS_OUT_OF_RANGE` (`0xC051`), including odd-word batch writes to LCN; see `virtual_plc/commands.py` (`EndCode`) and [BEHAVIOR.md](../BEHAVIOR.md#public-api) |
| C052H / C053H / C054H | bit points / random bit points / random word-dword points out of range | `BIT_POINTS_OUT_OF_RANGE` (`0xC052`), `RANDOM_BIT_POINTS_OUT_OF_RANGE` (`0xC053`), `RANDOM_POINTS_OUT_OF_RANGE` (`0xC054`); see `virtual_plc/commands.py` (`EndCode`) and [BEHAVIOR.md](../BEHAVIOR.md#public-api) |
| C056H | read/write exceeds largest address | ADDRESS_OUT_OF_RANGE (ok) |
| C057H | request data length does not match number of data in text | applied: DATA_LENGTH_MISMATCH (0xC057) |
| C058H | request data length after ASCII/binary conversion mismatch | not used |
| C059H | command/subcommand incorrect or unsupported | UNSUPPORTED_COMMAND (ok) |
| C05AH / C05BH | cannot read/write the specified device | not used in 3E/4E: unknown device codes return C05C (documented divergence; manual does not choose C05A vs C05B); `0xC05B` used in 1E `virtual_plc/one_e.py` |
| C05CH | request data incorrect | REQUEST_DATA_ERROR (ok) |
| C061H | request message with no-response command sent to another network | applied: remapped data-length mismatch to C057 |
| C202H | remote password could not be unlocked on another station | simulator uses C202 as INVALID_STATE (not supported by manual SH-081257 3.5; remap remains unverified simulator policy) |
| C203H | error checking the remote password | documented remote-password error code; simulator uses C200/C201 (remap remains unverified simulator policy) |
| C204H | lock request from a different device than the unlock requester | documented remote-password lock code (remap remains unverified simulator policy) |
| C200H / C201H | listed with SLMPSND dedicated-instruction failure (layout ambiguous) | simulator: LOCKED / WRONG_PASSWORD (not supported by manual SH-081257 3.5; C203/C204 are the documented remote-password codes; remap remains unverified simulator policy) |

Note (review 2026-10-30, extended 2026-11-10 to C056/C057/C059/C05C, all on printed p.453): `source: manual` for `C051..C054`, `C056`, `C057`, `C059` and `C05C` in `virtual_plc/commands.py` means the code list is from SH-081257; the path-to-code assignment and non-Q/iQ-R profile inheritance remain unverified simulator policy.
