# Szip (Shenya)

![Szip](docs/szip.png)

An open-source compression and decompression tool with high-speed compression and decompression, using the custom `.sz` extension.

Supports drag-and-drop for batch files and folders, adjustable compression levels, streaming processing for large files, and low memory usage.

## Features

- Extremely fast decompression
- Custom `.sz` format, validated via magic bytes instead of relying solely on file extensions
- Graphical user interface with drag-and-drop support
- Tunable compression levels: Fast / Balanced / High Quality / Maximum
- Open source, freely buildable and redistributable

## Comparison

Same computer, same source: the folder `test` (8.34 GB), measured on 13 December 2026. Szip’s default level is 3 (Balanced). Levels 6 (High) and 10 (Maximum) were measured on the same folder. The 7-Zip and WinRAR levels were not shown on the result screens.

Szip, Balanced level 3:

![Szip Balanced level 3](docs/comparison/szip-balanced.png)

Szip, High level 6:

![Szip High level 6](docs/comparison/szip-high.png)

Szip, Maximum level 10:

![Szip Maximum level 10](docs/comparison/szip-maximum.png)

7-Zip:

![7-Zip result](docs/comparison/7zip.png)

WinRAR, last frame before the window closed:

![WinRAR result](docs/comparison/winrar.png)

| Tool | Level | Time | Speed | Archive size | Size relative to the original |
| --- | --- | --- | --- | --- | --- |
| Szip | 3 Balanced (default) | 30.73 s | 278 MB/s | 8.14 GB | 97.6% |
| Szip | 6 High | 40.46 s | 211 MB/s | 8.04 GB | 96.4% |
| Szip | 10 Maximum | 88.98 s | 96.0 MB/s | 7.79 GB | 93.4% |
| 7-Zip | not shown | 10 min 16 s | 13 MB/s | 7570 MB | 88% |
| WinRAR | not shown | 27 min 19 s | — | — | 90% |

WinRAR closes its progress window when it finishes. The last frame showed 99% and no time remaining, then the window disappeared. The 90% figure is the ratio shown on that frame. WinRAR did not show a separate final file size.

At the default level, Szip finished about 20 times faster than 7-Zip. At Maximum, it still finished in about 89 seconds, about 7 times faster than 7-Zip and about 18 times faster than WinRAR. 7-Zip produced the smallest archive.

## Download

The setup program is `szip.exe` on the [latest release](https://github.com/skykq/szip/releases/latest). Double-click it, choose a language, then follow the steps. Setup does not need administrator rights. Open Szip from the Start menu or the desktop icon.

## Run from source

Python 3.9 or newer.

```bat
py -3.9 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python szip.py
```

## License

Szip's own code is under the [MIT License](LICENSE).

The bundled compression library is under the BSD License. See [LICENSE-zstd.txt](LICENSE-zstd.txt) and [NOTICE.txt](NOTICE.txt).

Other bundled components are listed in [THIRD-PARTY-NOTICES.txt](THIRD-PARTY-NOTICES.txt).
