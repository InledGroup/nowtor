# NowTor

Aplicación sencilla en Python y GTK4 para activar y desactivar [Transparent Tor Proxy (TTP)](https://onyks-os.github.io/ttp/#quick-usage) con un solo botón grande que muestra el estado en su interior.

## Requisitos del sistema

- Linux con `systemd` y `nftables`
- `tor` y `polkit` (`pkexec`)
- Python >= 3.12
- GTK4 y PyGObject (`python-gobject` / `python3-gi`)

## Instalación

Se recomienda instalarlo en un entorno virtual con acceso a los paquetes GTK del sistema:

```bash
python3 -m venv --system-site-packages .venv
.venv/bin/pip install .
```

Esto instalará automáticamente `transparent-tor-proxy` (`ttp`) como dependencia.

## Uso

```bash
nowtor
```

## Créditos

- Icono de la aplicación por [macOSicons (KJTLU2bjSW)](https://macosicons.com/?icon=KJTLU2bjSW).

