"""GTK4 user interface for NowTor."""

from __future__ import annotations

from pathlib import Path
import threading

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, GLib, Gtk, Pango

from nowtor.ttp_client import TorState, TtpResult, get_status, start_tor, stop_tor

LOGO_PATH = Path(__file__).resolve().parent / "assets" / "nowtor.png"

APP_CSS = """
window.nowtor-window {
    color: #f4f4f8;
    transition: background-image 220ms ease;
}

window.nowtor-window.inactive {
    background-image: linear-gradient(165deg, #242431, #191923);
}

window.nowtor-window.active {
    background-image: linear-gradient(165deg, #7d4698, #4b2264);
}

window.nowtor-window.busy {
    background-image: linear-gradient(165deg, #352d46, #221c2d);
}

windowcontrols.nowtor-controls {
    padding: 0;
    margin: 0;
}

button.tor-toggle {
    background-color: transparent;
    background-image: none;
    border: none;
    border-radius: 0;
    box-shadow: none;
    padding: 28px 20px 20px 20px;
    color: inherit;
    transition: background-color 180ms ease;
}

button.tor-toggle:hover {
    background-color: rgba(255, 255, 255, 0.04);
}

button.tor-toggle:active {
    background-color: rgba(0, 0, 0, 0.10);
}

label.tor-title {
    font-size: 20px;
    font-weight: 700;
    letter-spacing: -0.2px;
}

box.tor-pill {
    padding: 5px 14px;
    border-radius: 999px;
    background-color: rgba(0, 0, 0, 0.28);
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
    font-size: 11px;
    padding: 0 16px 12px 16px;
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


def _build_window_controls_bar() -> Gtk.WindowHandle:
    """Create a slim draggable top overlay with native window controls."""
    handle = Gtk.WindowHandle(hexpand=True, valign=Gtk.Align.START)
    bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, hexpand=True)
    bar.set_margin_top(8)
    bar.set_margin_start(10)
    bar.set_margin_end(10)

    settings = Gtk.Settings.get_default()
    layout = settings.get_property("gtk-decoration-layout") if settings else ":close"
    left_side = bool(layout and layout.split(":", 1)[0].strip())

    controls = Gtk.WindowControls(
        side=Gtk.PackType.START if left_side else Gtk.PackType.END
    )
    controls.add_css_class("nowtor-controls")
    controls.set_halign(Gtk.Align.START if left_side else Gtk.Align.END)
    controls.set_hexpand(True)

    bar.append(controls)
    handle.set_child(bar)
    return handle


class NowTorWindow(Gtk.ApplicationWindow):
    """Compact full-bleed window with integrated controls and one toggle button."""

    def __init__(self, app: Gtk.Application) -> None:
        super().__init__(application=app, title="NowTor")
        self.set_default_size(264, 264)
        self.set_size_request(264, 264)
        self.set_resizable(False)
        self.add_css_class("nowtor-window")

        # Keep CSD rounded corners without a tall titlebar.
        empty_titlebar = Gtk.Box()
        empty_titlebar.set_size_request(0, 0)
        self.set_titlebar(empty_titlebar)

        self._state = TorState.INACTIVE
        self._busy = False

        overlay = Gtk.Overlay(hexpand=True, vexpand=True)

        root = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=0,
            hexpand=True,
            vexpand=True,
        )

        self._button = Gtk.Button(hexpand=True, vexpand=True)
        self._button.add_css_class("tor-toggle")
        self._button.connect("clicked", self._on_toggle_clicked)

        btn_box = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=12,
            halign=Gtk.Align.CENTER,
            valign=Gtk.Align.CENTER,
        )

        self._icon = Gtk.Image(pixel_size=88)
        self._spinner = Gtk.Spinner()
        self._spinner.set_size_request(88, 88)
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
        self._error_label.set_wrap_mode(Pango.WrapMode.WORD_CHAR)
        self._error_label.set_max_width_chars(28)
        self._error_label.set_lines(2)
        self._error_label.set_ellipsize(Pango.EllipsizeMode.END)
        self._error_label.set_justify(Gtk.Justification.CENTER)
        self._error_label.set_visible(False)

        root.append(self._button)
        root.append(self._error_label)

        overlay.set_child(root)
        overlay.add_overlay(_build_window_controls_bar())
        self.set_child(overlay)

        self.connect("notify::is-active", self._on_window_focus)
        self._apply_state(TorState.INACTIVE)
        self._refresh_status_async()

    def _apply_state(self, state: TorState) -> None:
        self._state = state
        css_class, icon_name, title, badge = STATE_UI[state]

        for cls in ("inactive", "active", "busy"):
            self.remove_css_class(cls)
            self._dot_label.remove_css_class(cls)
        self.add_css_class(css_class)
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
            try:
                current = get_status()
            except Exception:
                current = TorState.INACTIVE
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
            try:
                result = start_tor() if turning_on else stop_tor()
            except Exception as exc:
                result = TtpResult(ok=False, message=str(exc))
            try:
                actual_state = get_status()
            except Exception:
                actual_state = TorState.INACTIVE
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
