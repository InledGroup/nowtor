<p align="center">
  <img src="src/nowtor/assets/nowtor.png" alt="NowTor Logo" width="128" />
</p>

<h1 align="center">NowTor</h1>

<p align="center">
  A minimal Python &amp; GTK4 toggle app to enable and disable <a href="https://onyks-os.github.io/ttp/#quick-usage">Transparent Tor Proxy (TTP)</a> with a single button that displays the live status inside.
</p>

## System Requirements

- Linux with `systemd` and `nftables`
- `tor` and `polkit` (`pkexec`)
- Python >= 3.12
- GTK4 and PyGObject (`python3-gi` / `python-gobject`)

## Installation

Packages for **Debian/Ubuntu** (`.deb`), **Fedora** (`.rpm`), and **Arch Linux** (`.pkg.tar.zst`) are published on [GitHub Releases](https://github.com/InledGroup/nowtor/releases) and deployed to the [Inled Repository](https://apt.inled.es).

### From Source (Virtual Environment)

```bash
python3 -m venv --system-site-packages .venv
.venv/bin/pip install .
```

This automatically installs `transparent-tor-proxy` (`ttp`) as a dependency.

## Usage

```bash
nowtor
```

## Credits

- Application icon by [macOSicons (KJTLU2bjSW)](https://macosicons.com/?icon=KJTLU2bjSW).
- Powered by [Transparent Tor Proxy (TTP)](https://onyks-os.github.io/ttp/).
