# Szip (Shenya)

An open-source compression and decompression tool with high-speed compression and decompression, using the custom `.sz` extension.

Supports drag-and-drop for batch files and folders, adjustable compression levels, streaming processing for large files, and low memory usage.

## Features

- Extremely fast decompression
- Custom `.sz` format, validated via magic bytes instead of relying solely on file extensions
- Graphical user interface with drag-and-drop support
- Tunable compression levels: Fast / Balanced / High Quality / Maximum
- Open source, freely buildable and redistributable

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
