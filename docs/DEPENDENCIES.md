# Dependencies and installation contract (coding)

## Installed by the deb

```
Depends: python3 (>= 3.10), systemd, python3-gi, gir1.2-gtk-3.0,
         gir1.2-webkit2-4.1, python3-fastapi, python3-uvicorn
```

The Python source, TUI, web console, specs and native artefacts are packaged.
No new third-party dependency was added by the final-output artifact slice; it
uses the standard library and the shared `adverge/output_manifest.py`.

## Required on the host

- Linux with systemd (the deb runs a service) or a user-run checkout.
- Python 3.10+ at `/usr/bin/python3`.
- GTK/WebKit for the native window, already declared by the package.
- A writable task/store directory and outbound network for model/harness work.
- For media rendering, the optional tools below; the final-output **run-status
  figure** is generated as inline SVG and needs none of them.

## Optional

| tool | used for | if missing |
|---|---|---|
| Playwright + Chromium | future animated-SVG/video preview | `unavailable`; status SVG/Download .md still work |
| ffmpeg | future MP4/GIF export | `unavailable` |
| Manim / ManimGL | future technical animations | `unavailable` |

Check: `python3 --version`, `command -v ffmpeg ffprobe`, `python3 -c "import playwright"` (optional).
