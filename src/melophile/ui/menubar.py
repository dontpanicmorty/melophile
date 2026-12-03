"""The menu bar's shared parts: menus every window has (Edit, Window, Help and the ends of File and View), and
the app's name in the macOS app menu.

Each app builds its own File, View and Tools items and calls these for the rest. On macOS, Qt moves the items
with an About, Settings or Quit role into the app menu, where Mac users look for them.
"""
from __future__ import annotations

import ctypes
import ctypes.util
import sys
from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (QApplication, QDialog, QDialogButtonBox, QLineEdit, QMainWindow, QMenu, QMenuBar,
                               QMessageBox, QTextBrowser, QVBoxLayout, QWidget)

MENUS = ("File", "Edit", "View", "Tools", "Window", "Help")


def set_app_name(name: str) -> None:
    """Call before QApplication exists. A bundled Python has no app bundle of its own, so macOS would otherwise
    name the app menu's items after the script ("Hide __main__.py", "Quit __main__.py")."""
    if sys.platform != "darwin":
        return
    try:
        objc = ctypes.cdll.LoadLibrary(ctypes.util.find_library("objc"))
        ctypes.cdll.LoadLibrary(ctypes.util.find_library("Foundation"))
        objc.objc_getClass.restype = ctypes.c_void_p
        objc.sel_registerName.restype = ctypes.c_void_p

        def send(obj, sel: str, *args, argtypes=()):
            fn = ctypes.CFUNCTYPE(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, *argtypes)(
                ctypes.cast(objc.objc_msgSend, ctypes.c_void_p).value)
            return fn(obj, objc.sel_registerName(sel.encode()), *args)

        def nsstring(text: str):
            return send(objc.objc_getClass(b"NSString"), "stringWithUTF8String:", text.encode(),
                        argtypes=(ctypes.c_char_p,))

        info = send(send(objc.objc_getClass(b"NSBundle"), "mainBundle"), "infoDictionary")
        if info:
            send(info, "setObject:forKey:", nsstring(name), nsstring("CFBundleName"),
                 argtypes=(ctypes.c_void_p, ctypes.c_void_p))
    except (OSError, AttributeError, TypeError):
        pass  # only the app menu's wording is affected


def add(menu: QMenu, text: str, slot: Callable, shortcut=None, role: QAction.MenuRole | None = None) -> QAction:
    """One menu item. The shortcut can be a string such as "Ctrl+R" (Ctrl is ⌘ on macOS) or a standard key."""
    action = QAction(text, menu)
    action.triggered.connect(lambda _=False: slot())
    if shortcut is not None:
        action.setShortcut(QKeySequence(shortcut))
        action.setShortcutContext(Qt.ShortcutContext.ApplicationShortcut)
    action.setMenuRole(role if role is not None else QAction.MenuRole.NoRole)
    menu.addAction(action)
    return action


def menus(win: QMainWindow) -> dict[str, QMenu]:
    """The six menus, in order, on the window's menu bar."""
    bar: QMenuBar = win.menuBar()
    return {name: bar.addMenu(name) for name in MENUS}


def finish_file(menu: QMenu, win: QMainWindow) -> None:
    """Close Window and Quit at the end of File (Quit moves to the app menu on macOS)."""
    menu.addSeparator()
    add(menu, "Close Window", win.close, QKeySequence.StandardKey.Close)
    add(menu, "Quit", QApplication.closeAllWindows, QKeySequence.StandardKey.Quit, QAction.MenuRole.QuitRole)


# ---- Edit: works on whichever text box or list has the keyboard focus

def _focus() -> QWidget | None:
    return QApplication.focusWidget()


def _call(method: str) -> None:
    w = _focus()
    if w is not None and hasattr(w, method):
        getattr(w, method)()


def _delete() -> None:
    w = _focus()
    if isinstance(w, QLineEdit):
        w.del_()
    elif w is not None and hasattr(w, "textCursor"):
        w.textCursor().removeSelectedText()


def _editable(w: QWidget | None) -> bool:
    return w is not None and hasattr(w, "isReadOnly") and not w.isReadOnly()


def edit_menu(menu: QMenu) -> None:
    items = [
        (add(menu, "Undo", lambda: _call("undo"), QKeySequence.StandardKey.Undo), "undo", True),
        (add(menu, "Redo", lambda: _call("redo"), QKeySequence.StandardKey.Redo), "redo", True),
    ]
    menu.addSeparator()
    items += [
        (add(menu, "Cut", lambda: _call("cut"), QKeySequence.StandardKey.Cut), "cut", True),
        (add(menu, "Copy", lambda: _call("copy"), QKeySequence.StandardKey.Copy), "copy", False),
        (add(menu, "Paste", lambda: _call("paste"), QKeySequence.StandardKey.Paste), "paste", True),
        (add(menu, "Delete", _delete), "textCursor", True),
        (add(menu, "Select All", lambda: _call("selectAll"), QKeySequence.StandardKey.SelectAll), "selectAll", False),
    ]

    def update() -> None:
        w = _focus()
        for action, method, needs_edit in items:
            ok = w is not None and (hasattr(w, method) or (method == "textCursor" and isinstance(w, QLineEdit)))
            action.setEnabled(ok and (_editable(w) or not needs_edit))

    menu.aboutToShow.connect(update)
    menu.aboutToHide.connect(lambda: [a.setEnabled(True) for a, _, _ in items])  # shortcuts keep working


# ---- View and Window

def full_screen_item(menu: QMenu, win: QMainWindow) -> None:
    """Enter Full Screen at the end of View. macOS adds its own to every View menu, so only elsewhere."""
    if sys.platform == "darwin":
        return
    menu.addSeparator()
    action = add(menu, "Enter Full Screen", lambda: win.showNormal() if win.isFullScreen() else win.showFullScreen(),
                 QKeySequence.StandardKey.FullScreen)
    menu.aboutToShow.connect(
        lambda: action.setText("Exit Full Screen" if win.isFullScreen() else "Enter Full Screen"))


def window_menu(menu: QMenu, win: QMainWindow) -> None:
    add(menu, "Minimize", win.showMinimized, "Ctrl+M")
    add(menu, "Zoom", lambda: win.showNormal() if win.isMaximized() else win.showMaximized())
    menu.addSeparator()

    def bring_all() -> None:
        for w in QApplication.topLevelWidgets():
            if w.isVisible():
                w.raise_()
        win.activateWindow()

    add(menu, "Bring All to Front", bring_all)
    menu.addSeparator()
    add(menu, win.windowTitle(), lambda: (win.showNormal() if win.isMinimized() else None, win.raise_(),
                                          win.activateWindow()))


# ---- Help

def help_menu(menu: QMenu, win: QMainWindow, name: str, version: str, summary: str, help_html: str) -> None:
    def show_help() -> None:
        dlg = QDialog(win)
        dlg.setWindowTitle(f"{name} Help")
        dlg.resize(620, 640)
        v = QVBoxLayout(dlg)
        text = QTextBrowser()
        text.setOpenExternalLinks(True)
        text.setHtml(help_html)
        v.addWidget(text)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(dlg.reject)
        v.addWidget(buttons)
        dlg.exec()

    def about() -> None:
        QMessageBox.about(win, f"About {name}", f"<h3>{name}</h3><p>Version {version}</p><p>{summary}</p>")

    add(menu, f"{name} Help", show_help, QKeySequence.StandardKey.HelpContents)
    menu.addSeparator()
    add(menu, f"About {name}", about, role=QAction.MenuRole.AboutRole)
