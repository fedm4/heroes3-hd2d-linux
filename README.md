# heroes3-hd2d-linux

Run the [Heroes III HD-2D](https://github.com/flamacore/heroes3-hd2d) renderer by flamacore on Linux, with Proton or Wine.

Without this patch the mod loads, but the game crashes the first time you open a town. Its ddraw.dll uses the Windows Compression API (LZMS), which Wine doesn't have. `patch_ddraw.py` unpacks the town data from your own ddraw.dll, wraps it in a small replacement DLL (`h3lzmsx.dll`) and points the mod at that DLL. No mod files are shipped here.

Tested with HotA 1.8.0, HD Mod 5.6 R7, HD-2D v0.1.7 and Proton 11.0 on an AMD RX 9060 XT (Mesa).

## Steps

1. Install Heroes III Complete (GOG) and then [Horn of the Abyss](https://h3hota.com/en/download) in a Proton/Wine prefix. HotA includes HD Mod. Start the game once.
2. Install the mod by hand from `heroes3-hd2d-manual.zip` ([releases](https://github.com/flamacore/heroes3-hd2d/releases)): copy `ddraw.dll`, `h3rt.exe` and `h3rt_nvngx.dll_forwarder.dll` into the game folder. In `_HD3_Data/Settings/hota.ini`, set `<Graphics.Mode> = 4` (or `<Graphics.v2.Mode>`, depending on your HD Mod version).
3. Install `wimlib`, `clang` and `lld`. Then run this, with the game closed:
   ```
   python3 patch_ddraw.py "/path/to/prefix/drive_c/Games/HoMM3"
   ```
4. Start the game with `WINEDLLOVERRIDES="ddraw=n,b"`. `run.sh` does this with `umu-run`: edit the paths at the top of the file, then run it.

If you install a new version of the mod, run step 3 again. `--restore` puts the original ddraw.dll back.

## Notes

- **Ray tracing** doesn't work under Proton yet. Its helper (`h3rt.exe`, D3D12) can't hand its images to the game. When this happens, the mod turns ray tracing off by itself and keeps the rest of the 3D. `--rt` applies an experimental fix for one part of the problem, the handle `h3rt.exe` receives. It hasn't been confirmed to work.
- **DLSS** needs an NVIDIA card. Set `dlss = 0` in `h3hd.ini` on AMD and Intel.
- Logs: `h3hd.log` and `h3rt.log` in the game folder.

## License

MIT. Heroes III HD-2D is © flamacore (MIT). This project is not affiliated with flamacore, the HotA Crew or HD Mod's author.
