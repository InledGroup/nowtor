"""GTK4 user interface for NowTor."""

from __future__ import annotations

from pathlib import Path
import threading

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, GLib, Gtk

from nowtor.ttp_client import TorState, get_status, start_tor, stop_tor

LOGO_PATH = Path(__file__).resolve().parent / "assets" / "nowtor.png"

APP_CSS = """
window.nowtor-window {
    background-color: #16161d;
    color: #f2f2f7;
}

button.tor-toggle {
    border-radius: 999px;
    min-width: 210px;
    min-height: 210px;
    padding: 20px;
    border: 3px solid rgba(255, 255, 255, 0.12);
    transition: all 220ms ease;
    box-shadow: 0 10px 28px rgba(0, 0, 0, 0.35);
}

button.tor-toggle.inactive {
    background: linear-gradient(160deg, #272736, #1e1e2a);
    color: #e5e5ef;
}

button.tor-toggle.inactive:hover {
    background: linear-gradient(160deg, #323246, #252534);
    border-color: rgba(167, 139, 250, 0.55);
}

button.tor-toggle.active {
    background: linear-gradient(160deg, #7d4698, #582c70);
    border-color: #c084fc;
    color: #ffffff;
    box-shadow: 0 0 32px rgba(168, 85, 247, 0.45);
}

button.tor-toggle.active:hover {
    background: linear-gradient(160deg, #8b52a8, #643380);
}

button.tor-toggle.busy {
    background: linear-gradient(160deg, #3b334a, #282334);
    border-color: rgba(250, 204, 21, 0.65);
    color: #fef3c7;
}

label.tor-title {
    font-size: 18px;
    font-weight: 700;
}

label.tor-state {
    font-size: 12px;
    font-weight: 600;
    padding: 4px 12px;
    border-radius: 999px;
    background-color: rgba(0, 0, 0, 0.25);
}

label.tor-error {
    color: #fca5a5;
    font-size: 12px;
}

image.tor-logo-dim {
    opacity: 0.65;
}
"""

STATE_UI = {
    TorState.INACTIVE: (
        "inactive",
        "network-offline-symbolic",
        "Activar Tor",
        "Desactivado",
    ),
    TorState.ACTIVE: (
        "active",
        "security-high-symbolic",
        "Desactivar Tor",
        "Activo · TTP",
    ),
    TorState.ACTIVATING: (
        "busy",
        None,
        "Activando...",
        "Conectando a Tor",
    ),
    TorState.DEACTIVATING: (
        "busy",
        None,
        "Desactivando...",
        "Restaurando red",
    ),
}


class NowTorWindow(Gtk.ApplicationWindow):
    """Main window containing a single large Tor toggle button."""

    def __init__(self, app: Gtk.Application) -> None:
        super().__init__(application=app, title="NowTor")
        self.set_default_size(320, 340)
        self.set_resizable(False)
        self.add_css_class("nowtor-window")

        self._state = TorState.INACTIVE
        self._busy = False

        root = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=16,
            halign=Gtk.Align.CENTER,
            valign=Gtk.Align.CENTER,
        )
        root.set_margin_top(24)
        root.set_margin_bottom(24)
        root.set_margin_start(24)
        root.set_margin_end(24)

        self._button = Gtk.Button()
        self._button.add_css_class("tor-toggle")
        self._button.connect("clicked", self._on_toggle_clicked)

        btn_box = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=10,
            halign=Gtk.Align.CENTER,
            valign=Gtk.Align.CENTER,
        )

        self._icon = Gtk.Image(pixel_size=64)
        self._spinner = Gtk.Spinner()
        self._spinner.set_size_request(64, 64)
        self._spinner.set_visible(False)

        self._title_label = Gtk.Label()
        self._title_label.add_css_class("tor-title")

        self._state_label = Gtk.Label()
        self._state_label.add_css_class("tor-state")

        btn_box.append(self._icon)
        btn_box.append(self._spinner)
        btn_box.append(self._title_label)
        btn_box.append(self._state_label)
        self._button.set_child(btn_box)

        self._error_label = Gtk.Label()
        self._error_label.add_css_class("tor-error")
        self._error_label.set_wrap(True)
        self._error_label.set_max_width_chars(32)
        self._error_label.set_justify(Gtk.Justification.CENTER)
        self._error_label.set_visible(False)

        root.append(self._button)
        root.append(self._error_label)
        self.set_child(root)

        self.connect("notify::is-active", self._on_window_focus)
        self._apply_state(TorState.INACTIVE)
        self._refresh_status_async()

    def _apply_state(self, state: TorState) -> None:
        self._state = state
        css_class, icon_name, title, badge = STATE_UI[state]

        for cls in ("inactive", "active", "busy"):
            self._button.remove_css_class(cls)
        self._button.add_css_class(css_class)

        is_busy = state in (TorState.ACTIVATING, TorState.DEACTIVATING)
        self._busy = is_busy
        self._button.set_sensitive(not is_busy)

        if icon_name:
            self._spinner.stop()
            self._spinner.set_visible(False)
            if LOGO_PATH.is_file():
                self._icon.set_from_file(str(LOGO_PATH))
                if state == TorState.INACTIVE:
                    self._icon.add_css_class("tor-logo-dim")
                else:
                    self._icon.remove_css_class("tor-logo-dim")
            else:
                self._icon.set_from_icon_name(icon_name)
            self._icon.set_visible(True)
        else:
            self._icon.set_visible(False)
            self._spinner.set_visible(True)
            self._spinner.start()

        self._title_label.set_text(title)
        self._state_label.set_text(badge)

    def _set_error(self, message: str) -> None:
        if message:
            self._error_label.set_text(message)
            self._error_label.set_visible(True)
        else:
            self._error_label.set_text("")
            self._error_label.set_visible(False)

    def _on_window_focus(self, _window: Gtk.Window, _param: object) -> None:
        if self.is_active() and not self._busy:
            self._refresh_status_async()

    def _refresh_status_async(self) -> None:
        def worker() -> None:
            current = get_status()
            GLib.idle_add(self._on_status_refreshed, current)

        threading.Thread(target=worker, daemon=True).start()

    def _on_status_refreshed(self, current: TorState) -> bool:
        if not self._busy:
            self._apply_state(current)
        return False

    def _on_toggle_clicked(self, _button: Gtk.Button) -> None:
        if self._busy:
            return

        self._set_error("")
        turning_on = self._state == TorState.INACTIVE
        self._apply_state(TorState.ACTIVATING if turning_on else TorState.DEACTIVATING)

        def worker() -> None:
            result = start_tor() if turning_on else stop_tor()
            actual_state = get_status()
            GLib.idle_add(self._on_action_finished, result.ok, result.message, actual_state)

        threading.Thread(target=worker, daemon=True).start()

    def _on_action_finished(self, ok: bool, message: str, actual_state: TorState) -> bool:
        self._apply_state(actual_state)
        self._set_error("" if ok else message)
        return False


class NowTorApp(Gtk.Application):
    """Main GTK4 application."""

    def __init__(self) -> None:
        super().__init__(application_id="io.github.nowtor.App")

    def do_activate(self) -> None:
        provider = Gtk.CssProvider()
        provider.load_from_data(APP_CSS.encode("utf-8"))
        display = Gdk.Display.get_default()
        if display is not None:
            Gtk.StyleContext.add_provider_for_display(
                display,
                provider,
                Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
            )

        win = self.props.active_window
        if win is None:
            Gtk.Window.set_default_icon_name("nowtor")
            win = NowTorWindow(self)
        win.present()


def main() -> int:
    """Entry point for the `nowtor` CLI command."""
    app = NowTorApp()
    return app.run(None)


if __name__ == "__main__":
    raise SystemExit(main())
