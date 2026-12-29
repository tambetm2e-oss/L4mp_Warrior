# L4mp modpack 1.1.5 - World of Tanks EU 2.4.2.2

L4mp is a small set of optional World of Tanks mods (ratings, hit review, marks of excellence,
garage helpers and similar) with a Windows installer. This repository contains everything that
is needed to inspect what the modpack is and what the installer does. All code is our own, apart from
one third-party dependency (OpenWG Gameface 1.2.2, included unmodified).

## What is in this repository

| Folder | Content |
|---|---|
| `mods/` | The 34 `.wotmod` files exactly as the installer embeds them, plus `SHA256SUMS.txt` |
| `unpacked/` | The same wotmods unzipped (Python bytecode, JavaScript, HTML, images, models) so you can read them without tools |
| `src/` | Python 2.7 source (`.py`) of every compiled `.pyc` inside the wotmods (67 files: 65 of the installed set plus 2 of the optional HP colour variant) |
| `verify/` | `verify.bat` / `verify.py`: compiles `src/` with Python 2.7 and compares with the `.pyc` in `mods/` |
| `installer/` | Source of the installer (Go, standard library only) and its non-game resources |
| `CHECK.md` | A short checklist for reviewers |

## How to run it (players)

1. Close World of Tanks.
2. Run `L4mp-Installer-1.1.5-WoT-EU-2.4.2.2.exe`.
3. Choose the language and the game folder that contains `WorldOfTanks.exe`.
4. Tick the modules you want and click Install. Every module has a green (i) button with details.
5. Start the game. After each game update run the installer made for that version again.

Every file the installer replaces is first moved to `<game>\L4mp-varukoopiad\<timestamp>\`.
The player's own L4mp settings (`mods\configs\l4mp`) are kept. The EXE is not code-signed, so Windows
SmartScreen may warn (More info -> Run anyway).

The installer is a Go program built with
`CGO_ENABLED=0 GOOS=windows GOARCH=amd64 go build -trimpath -ldflags "-H=windowsgui"`.
Two builds from the same source give an identical file. The mods are Python 2.7 (the game's own scripting
language, compiled to `.pyc`) plus JavaScript/HTML/CSS for the Gameface panels.

## What the installer does

* It copies the selected `.wotmod` files to `<game>\mods\2.4.2.2\` (only one version of each L4mp module is kept; older L4mp versions are moved to the backup folder).
* It writes default config files to `<game>\mods\configs\l4mp\` only when they do not exist yet.
* **It downloads nothing.** There is no HTTP code in the installer; all wotmods are embedded in the EXE. The only link it can open is the donation link, in the browser, on click.
* The following steps write into `<game>\res_mods\2.4.2.2\`:
  * the optional `battle.swf`, `battleVehicleMarkersApp.swf`, `battleCrosshairsApp.swf` (needed by HP bars, win rate, distance, armor, reticle options). These three are modified versions of the game's own SWF files and are embedded in the EXE (`payload/swf*`). They are **not** published in this repository, because they are derived from Wargaming files; they are available to a reviewer on request. The distance marker text size and colour are patched into the file at install time (`install.go`, `distSWF`);
  * the battle results theme: a short block replaces one element in the game's own `post_battle` `bundle.js`, which the installer reads from the player's game at install time (anchor and replacement are in `installer/payload/box/`);
  * Atmospheric Fog: generated from the player's own game files by `installer/fog.go`, nothing of it is shipped.
* The game files themselves are never modified. Everything is placed in `mods` or `res_mods` and can be removed by deleting those files (or restoring the backup folder).
* Private developer diagnostics are not part of the modpack.

## Modules

| Module | Default | Installed wotmods | What it does |
|---|---|---|---|
| Battle Hits / Armor Hits | on | `l4mp.hits_viewer_1.0.164.14`, `l4mp.hits_recorder_0.1.6`, `l4mp.hits_extra_0.1.5` | Review recorded hits on the tank in Tank view. Switch to Armor to see armor colored by penetration probability. |
| Vehicle HP Bars | on | l4mp.hp_0.1.11.cb or l4mp.hp_0.1.11.std | Shows vehicle hit points beside both team lists, with a colorblind option. |
| Distance Indicator | on | `l4mp.distance_0.1.6`, `l4mp.overhead_distance_0.3.0` | Shows distance above vehicles. Select Size and color to customize the text. |
| Armor Indicator | on | `l4mp.armor_0.1.7` | Shows armor thickness at the point you are aiming at. |
| Marks of Excellence | on | `l4mp.moe_battle_0.1.22`, `l4mp.moe_garage_0.1.47` | Shows Marks of Excellence progress in the Garage and in battle. |
| Automatic Equipment Transfer | on | `l4mp.equipment_0.4.8`, `l4mp.eqtrophy_0.1.1` | Transfers compatible equipment automatically when you switch vehicles. |
| L4mp Clock | on | `l4mp.clock_0.1.3` | Displays the current time in the Garage. |
| L4mp Sixth Sense Icon | on | `l4mp.spot_logo_0.1.12` | Displays the L4mp icon when Sixth Sense activates. |
| L4mp Server Ping | on | `l4mp.ping_0.1.5` | Shows the server ping in the Garage (green = working, red = error). |
| Personal Missions Tracker | on | `l4mp.missions_0.3.3` | Shows your active Personal Missions in the Garage, with progress and the game's own mission text. |
| Battle Results Theme | on | (installer writes the battle-results theme into res_mods, see below) | Applies the L4mp theme to the battle results screen. |
| Reticle Size Limit Remover | on | `l4mp.reticle_limit_0.1.0` | Removes the minimum displayed reticle size limit. |
| Pet Gift Auto Claim | on | `l4mp.rewards_0.1.2` | Automatically collects available gifts from your Garage pet. |
| Clan Rewards Auto Claim (Tour of Duty) | on | `l4mp.rewards_0.1.2` | Automatically collects available Tour of Duty mission rewards. |
| Crew Book Auto Claim (Post-Progression) | on | `l4mp.crew_book_claim_0.1.0` | Automatically collects eligible Post-Progression Crew Books and sends them to the Depot. |
| Battle Ratings | on | `l4mp.battle_ratings_0.4.8`, `l4mp.ratings_guard_0.4.9` | Battle Ratings 0.4.7 shows your WN8 estimate and WNX in battle and your account ratings in the garage. |
| Win Rate (Alt) | on | `l4mp.win_rate_0.2.6` | Hold Alt to display available account win rates. |
| High Caliber | on | `l4mp.high_caliber_0.1.17` | High Caliber 0.1.16 shows damage progress beside the clock with corrected text and colors. |
| Atmospheric Fog | on | (generated locally by the installer, see below) | Moves atmospheric fog beyond the view range using local game files. After a game update, rerun the compatible installer. |
| Zoom Out | on | l4mp.zoom_out_0.2.0 (+ res/mods/l4mp_zoom_out.xml inside it) | Choose 100, 200, 300 or 400 m as the Commander Camera maximum in Arcade mode. Enable Commander Camera in the game settings. |
| Minimap Grid and Coordinates | on | `l4mp.minimap_grid_0.2.1` | Adds a minimap grid, numbers (1–0) along the top and letters (A–K) on the left. |
| Holiday Ops Advent Calendar Auto Claim | on | `l4mp.advent_claim_0.1.2` | Automatically opens eligible free Advent Calendar doors in the Garage. |
| Compact Platoon Window | on | `l4mp.platoon_pin_0.2.7` | Keeps the compact platoon window open in the Garage and reopens it after minimization or returning from battle. |
| Garage Menu on Top | **off** | `l4mp.menutop_0.1.32` | Puts the garage menu buttons in one row at the top (layout only; the buttons are the game's own). |
| Reserves Icons Position | **off** | `l4mp.reserves_0.5.11` | Moves the reserves icons in the Garage top bar (layout only). |
| L4mp Settings | **off** | `l4mp.settings_1.2.1` | Adds an L4mp button in the Garage footer that opens a settings window: distance text colour and Marks of Excellence panel colours. A reticle ring page appears only if the separate L4mp Ring module is installed. |
| L4mp Ring (own reticle ring) | **off** | `l4mp.ring_0.2.0` | Optional own reticle ring in four designs (I–IV). You choose the design, colour and thickness in L4mp Settings. Off by default; without it the game's own reticle is never touched. |

Module texts in the installer are available in English, Polish, German, Russian and Estonian.

## Network use (only inside the game, only by these mods)

| Mod | Contacts | Why |
|---|---|---|
| Battle Ratings, Win Rate | `api.worldoftanks.eu` (`wot/account/info`, `wot/tanks/stats`); `static.modxvm.com` (WN8 expected values); `api.tomato.gg` (WNX expected values) | account statistics and the public expected-value tables for WN8/WNX |
| Marks of Excellence | `unicum.gg` (marks of excellence / mastery); `api.worldoftanks.eu` (`wot/tanks/mastery`) | the damage thresholds |

All other modules work locally. Battle Hits (recorder and viewer) stores its data only on the player's computer.

## Third-party

* **OpenWG Gameface 1.2.2** (`net.openwg.gameface_1.2.2.wotmod`) is a third-party library used by the Gameface panels. It is included unmodified, without source, and is skipped by `verify.py`.

* **DejaVu Sans Bold** (`unpacked/l4mp.battle_ratings_0.4.8/.../DejaVuSans-Bold.ttf`) is a third-party font (free DejaVu licence), used by the ratings panel.

## Licence

L4mp's own material is covered by `L4MP-LICENSE.txt` (included in the wotmods): personal use, all rights reserved. Reading, inspecting and verifying the code for review is what this repository is for.

## Verification

See `CHECK.md`. In short: run `verify\verify.bat` with Python 2.7. It prints how many compiled L4mp files match their source (65 of 65), and on a second line the 2 files of the optional alternative colour variant of the HP bars (`l4mp.hp_0.1.11.std`, 2 of 2).

Comments and layout in `src/` may differ from the original working files. The check compares the compiled
result (bytecode, names, constants, flags, nested functions) and ignores only file names and line numbers,
so a source file passes only if it produces exactly the same program as the compiled file in the wotmod.
