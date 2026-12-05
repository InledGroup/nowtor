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
    background-color: #15151b;
    color: #f4f4f8;
}

button.tor-toggle {
    border-radius: 36px;
    padding: 22px;
    border: 2px solid rgba(255, 255, 255, 0.10);
    transition: all 200ms ease;
    box-shadow: 0 12px 32px rgba(0, 0, 0, 0.45);
}

button.tor-toggle.inactive {
    background-image: linear-gradient(165deg, #252532, #1b1b24);
    color: #f0f0f6;
}

button.tor-toggle.inactive:hover {
    background-image: linear-gradient(165deg, #2e2e3f, #22222e);
    border-color: rgba(192, 132, 252, 0.55);
}

button.tor-toggle.active {
    background-image: linear-gradient(165deg, #7d4698, #4f2568);
    border-color: #c084fc;
    color: #ffffff;
    box-shadow: 0 0 36px rgba(168, 85, 247, 0.45);
}

button.tor-toggle.active:hover {
    background-image: linear-gradient(165deg, #8b52a8, #5c2c78);
}

button.tor-toggle.busy {
    background-image: linear-gradient(165deg, #342c44, #231e2e);
    border-color: rgba(250, 204, 21, 0.6);
    color: #fef3c7;
}

label.tor-title {
    font-size: 19px;
    font-weight: 700;
    letter-spacing: -0.2px;
}

box.tor-pill {
    padding: 5px 14px;
    border-radius: 999px;
    background-color: rgba(0, 0, 0, 0.30);
}

label.tor-dot {
    font-size: 10px;
}

label.tor-dot.inactive {
    color: #9ca3af;
}

label.tor-dot.active {
    color: #4ade80;
}

label.tor-dot.busy {
    color: #facc15;
}

label.tor-state {
    font-size: 12px;
    font-weight: 600;
}

label.tor-error {
    color: #fca5a5;
    font-size: 12px;
}

image.tor-logo-dim {
    opacity: 0.72;
}
"""

STATE_UI = {
    TorState.INACTIVE: (
        "inactive",
        "network-offline-symbolic",
        "Enable Tor",
        "Disconnected",
    ),
    TorState.ACTIVE: (
        "active",
        "security-high-symbolic",
        "Disable Tor",
        "Protected · TTP",
    ),
    TorState.ACTIVATING: (
        "busy",
        None,
        "Connecting...",
        "Starting Tor",
    ),
    TorState.DEACTIVATING: (
        "busy",
        None,
        "Disconnecting...",
        "Restoring network",
    ),
}


class NowTorWindow(Gtk.ApplicationWindow):
    """Main window containing a single large Tor toggle button."""

    def __init__(self, app: Gtk.Application) -> None:
        super().__init__(application=app, title="NowTor")
        self.set_default_size(296, 308)
        self.set_resizable(False)
        self.add_css_class("nowtor-window")

        self._state = TorState.INACTIVE
        self._busy = False

        root = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=14,
            halign=Gtk.Align.CENTER,
            valign=Gtk.Align.CENTER,
        )
        root.set_margin_top(22)
        root.set_margin_bottom(22)
        root.set_margin_start(22)
        root.set_margin_end(22)

        self._button = Gtk.Button()
        self._button.set_size_request(236, 236)
        self._button.add_css_class("tor-toggle")
        self._button.connect("clicked", self._on_toggle_clicked)

        btn_box = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=12,
            halign=Gtk.Align.CENTER,
            valign=Gtk.Align.CENTER,
        )

        self._icon = Gtk.Image(pixel_size=84)
        self._spinner = Gtk.Spinner()
        self._spinner.set_size_request(84, 84)
        self._spinner.set_visible(False)

        self._title_label = Gtk.Label()
        self._title_label.add_css_class("tor-title")

        pill = Gtk.Box(
            orientation=Gtk.Orientation.HORIZONTAL,
            spacing=6,
            halign=Gtk.Align.CENTER,
        )
        pill.add_css_class("tor-pill")

        self._dot_label = Gtk.Label(label="●")
        self._dot_label.add_css_class("tor-dot")

        self._state_label = Gtk.Label()
        self._state_label.add_css_class("tor-state")

        pill.append(self._dot_label)
        pill.append(self._state_label)

        btn_box.append(self._icon)
        btn_box.append(self._spinner)
        btn_box.append(self._title_label)
        btn_box.append(pill)
        self._button.set_child(btn_box)

        self._error_label = Gtk.Label()
        self._error_label.add_css_class("tor-error")
        self._error_label.set_wrap(True)
        self._error_label.set_max_width_chars(30)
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
            self._dot_label.remove_css_class(cls)
        self._button.add_css_class(css_class)
        self._dot_label.add_css_class(css_class)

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
