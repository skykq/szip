# Szip

Szip compresses and extracts files on Windows. Archives use the `.sz` extension.

- Drop files onto the top box to compress them.
- The setup program asks for a language first.
- After setup, the right-click menu can compress or extract files.

## Download

The setup program is `szip.exe` on the [latest release](https://github.com/jjsdafkl/szip/releases/latest). Double-click it, choose a language, then follow the steps. Setup does not need administrator rights. Open Szip from the Start menu or the desktop icon.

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
