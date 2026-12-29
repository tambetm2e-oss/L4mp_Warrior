# L4mp 1.1.7 for World of Tanks EU 2.4.2.2

L4mp is a free modpack for World of Tanks (EU). This repository holds the installer source code and every file the installer puts into the game, so that everything can be reviewed.

**Download (players):** open the latest [Release](../../releases) and download `L4mp-1.1.7-UNZIP-FIRST.zip`.
Unpack the **whole** zip, then open `START-HERE-L4mp-Installer.exe` (see `READ-ME-FIRST.txt`).
Requires the free **.NET Desktop Runtime 8 or newer** (x64). If it is missing, Windows shows a window with "Download it now"; install it once and open the installer again (https://dotnet.microsoft.com/download/dotnet/8.0).

L4mp is not affiliated with Wargaming.net.

## What is in this repository

| Path | What it is |
|---|---|
| `src\` | Installer source code (C#, .NET 8 (runs on 8/9/10), Windows Forms) |
| `L4mp-Installer.csproj`, `build.cmd` | Build files (needs the .NET 8 or newer SDK; run `build.cmd`) |
| `payload\mods\` | The `.wotmod` files (stored zip archives) that are copied to `<game>\mods\<version>\` |
| `payload\swf\`, `swf_ring\`, `swf_settings\` | Replacement UI files for the selected options |
| `payload\box\` | Battle Results Theme files |
| `payload\ui\` | Pictures shown in the installer window only (they are not copied to the game) |
| `SHA256SUMS.txt` | SHA-256 of every payload file and of the released installer |

## What the installer does
- Lets the player choose the game folder and the modules, then copies the chosen files from `payload\` into the game folder.
- Removes old L4mp files and replaces files with the same names. Existing L4mp settings in `mods\configs\l4mp` are kept.
- Atmospheric Fog: creates the changed map files from the player's own installed game during installation (nothing is downloaded and no game file is overwritten); a list with checksums of every written file is saved in `mods\configs\l4mp`.
- The installer itself makes no network connection. The donation link opens in the browser only if the player clicks it.
- Some modules use the network while the game runs (shown in each module's description in the installer): player statistics from the Wargaming public API, expected-value tables from XVM and Tomato.gg, and (Marks of Excellence in the Garage) unicum.gg and the Wargaming API. These downloads contain no passwords.

## Where to read what the installer does
| File | What it does |
|---|---|
| `src\Installer.cs` | Copies the chosen files from `payload\` into the game folder, removes old L4mp files, writes the checksum list; the list of fog-protected files is checked so that only map `environment.xml` paths are accepted (no `..`, no drive letters, no absolute paths) |
| `src\Fog.cs` | Atmospheric Fog. Reads the map environment files (`spaces\...\environments\...\environment.xml`) from the player's own installed game, moves the fog start distance (`startDistance`) to at least 565 m, and writes the changed copies to `res_mods`. Maps where fog is a game rule are never changed. The SHA-256 of every original and changed file is saved in `mods\configs\l4mp` |
| `src\Data.cs` | Module list and all texts (English, Estonian, Polish, German, Russian) |
| `src\Ui.cs`, `src\Strings.cs`, `src\Util.cs`, `src\Program.cs` | Installer window, texts, helpers, start-up |
| `payload\` | Every file the installer can place into the game |

The installer contains no network code. The only web address in the code is the optional donation link, which opens in the browser when the player clicks it.

## Updating a module / making a release
Put the new `.wotmod` into `payload\mods` and delete the old file of the same module (the installer finds each module's file by its name, whatever the version number is; two versions of one module stop the build). Then run `release.cmd`: it checks the payload, builds the installer, rewrites `SHA256SUMS.txt` and the hash below, and makes `out\L4mp-<version>-UNZIP-FIRST.zip`. Needs the .NET SDK (8 or newer); it makes no network connection.

## Release file and checks
- Released installer (`L4mp-Installer.exe` as built from this source, shipped as `START-HERE-L4mp-Installer.exe`): SHA-256 `d0f01f1210d37064cb5a56f8576e229b442432dd68682e70e5e055d06a77714f`
- The release zip contains exactly: `START-HERE-L4mp-Installer.exe`, `payload\` (identical to this repository's `payload\`), `READ-ME-FIRST.txt`.
- Note: building the source yourself produces an equivalent installer, but the file hash can differ between computers.

## Licence
No licence is granted; all rights reserved. The source is public so that it can be reviewed.

## Support
L4mp is free. If it helps you, you can optionally support it here: https://paypal.me/L4mpSupport. Thank you!
All modules stay free and fully functional.
