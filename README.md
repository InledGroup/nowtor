<p align="center">
  <img src="src/nowtor/assets/nowtor.png" alt="NowTor Logo" width="128" />
</p>

<h1 align="center">NowTor</h1>

<p align="center">
  Tor VPN-like GUI for Linux. Reclaim your right to browse the internet without censorship. Freedom.
</p>  

---

A minimal Python &amp; GTK4 toggle app to enable and disable  [Transparent Tor Proxy (TTP)](https://onyks-os.github.io/ttp/#quick-usage") with a single button that displays the live status inside.  

## Why this app?    
In Spain, massive blocks on Cloudflare are being implemented by telecommunications operators and VPN providers, such as Proton, under compulsion from L4Liga and Telefónica Audiovisual, following a ruling by a commercial court and the endorsement of the Constitutional Court.  
As long as this censorship, along with other forms of censorship emerging in a Europe that increasingly fails to defend our rights, remains in place, this application offers users a convenient tool to reclaim their freedom.

**(original)**  
España está sufriendo bloqueos masivos a Cloudflare, ejecutados por operadoras de telefonía y proveedores de VPN como Proton que son obligados por L4Liga y Telefonica Audiovisual, gracias a una resolucion de un juzgado mercantil y el visto bueno del tribunal constitucional.  
Mientras nadie acabe con esta censura y otras censuras que están surgiendo en la Europa que cada vez defiende menos nuestros derechos, esta aplicacion ofrece una utilidad comoda para los usuarios para reclamar su libertad.

## System Requirements

- Linux with `systemd` and `nftables`
- `tor` and `polkit` (`pkexec`)
- Python >= 3.12
- GTK4 and PyGObject (`python3-gi` / `python-gobject`)

## Installation

Packages for **Debian/Ubuntu** (`.deb`), **Fedora** (`.rpm`), and **Arch Linux** (`.pkg.tar.zst`) are published on [GitHub Releases](https://github.com/InledGroup/nowtor/releases) and deployed to the [Inled Repository](https://apt.inled.es). **It is recommended to set up the Inled repo to receive automatic updates**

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
- Powered by [Transparent Tor Proxy (TTP)](https://onyks-os.github.io/ttp/), the full implementation, our repo is only a UI, kudos!

## Legal  
Este software no pretende fomentar la piratería de contenido audiovisual, basicamente por que me da igual el futbol y es lo menos importante en mi vida, me interesa mas poder acceder a parte de mi infraestructura corporativa sin que me censure el acceso a internet una empresa privada en un pais supuestamente democratico.