# Reviewer checklist

1. **Hashes.** `mods\SHA256SUMS.txt` lists the SHA-256 of every wotmod. The same files are embedded in the installer EXE.
   The EXE itself is published as a GitHub Release together with its SHA-256 and a VirusTotal link.
2. **Source matches the compiled mods.** Install Python 2.7 and run `verify\verify.bat`.
   Expected last line: `RESULT: 65 of 65 compiled L4mp files match their source` and `Optional HP colour variant (l4mp.hp_*.std): 2 of 2 match`.
   A report is written to `verify\verify-report.txt`. The script only reads files.
3. **Read what the mods do.** `src\<wotmod>\...` is the Python source, `unpacked\<wotmod>\...` has the JavaScript/HTML/images.
4. **Read what the installer does.** `installer\install.go` (file placement), `installer\fog.go` (Atmospheric Fog generation),
   `installer\modules.go` (module list and texts). `grep -n "http" installer\*.go` shows there is no download code.
5. **Network use** is limited to the table in `README.md`.

Third-party code: only OpenWG Gameface 1.2.2 (unmodified).
