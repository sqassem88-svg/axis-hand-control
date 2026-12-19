"""يعمل داخل بايثون الحزمة نفسه على وندوز حقيقي. يكتب النتيجة في out/smoke.txt."""
import ctypes
import os
import subprocess
import sys
import time
import traceback

out, base = sys.argv[1], sys.argv[2]
log = open(os.path.join(out, "smoke.txt"), "w", encoding="utf-8")
sys.stdout = sys.stderr = log
failed = 0


def check(name, f):
    global failed
    try:
        r = f()
        ok = r is not False
        print("PASS" if ok else "FAIL", name, "" if r in (True, False, None) else r)
    except Exception:
        ok = False
        print("FAIL", name)
        traceback.print_exc()
    failed += not ok
    log.flush()


from axis import netlock, system_win as sw
from axis.model import ACTIONS, CONTINUOUS


def firewall():
    c = os.path.join(os.environ["SystemRoot"], "System32", "cmd.exe")
    assert not netlock.firewall_blocked()
    r = subprocess.run(f"{c} {netlock.firewall_command(sys.executable)}", capture_output=True)   # الخادم يعمل بصلاحية المدير
    assert netlock.firewall_blocked(), (r.returncode, r.stdout[-400:], r.stderr[-400:])


def firewall_effective():
    """اتصال حقيقي قبل قفل بايثون: جدار الحماية وحده يجب أن يمنعه."""
    import socket
    t = time.time()
    try:
        socket.create_connection(("github.com", 443), timeout=6).close()
        return False
    except OSError as e:
        return f"{type(e).__name__} {e} ({time.time() - t:.1f}s)"


def reachable():
    import socket
    socket.create_connection(("github.com", 443), timeout=8).close()


check("network open before lock", reachable)
check("firewall rule added and recognised", firewall)
check("firewall blocks real connection", firewall_effective)
netlock.engage()
check("python lock", netlock.python_blocked)
check("INPUT size", lambda: ctypes.sizeof(sw.INPUT) == 40)
check("prepare_process", sw.prepare_process)

s = sw.SystemSink()


def move():
    for x, y in ((200, 200), (431, 317), (600, 400)):
        s.move(x, y, False)
        time.sleep(0.1)
        cx, cy = s.cursor()
        assert abs(cx - x) <= 1.5 and abs(cy - y) <= 1.5, (x, y, cx, cy)


check("mouse move", move)
check("screen", lambda: s.screen())
check("corner stop idle", lambda: not s.emergency_stop())


def corner():
    ctypes.windll.user32.SetCursorPos(0, 0)
    r = s.emergency_stop()
    s.move(500, 400, False)
    return r


check("corner stop", corner)
check("foreground", lambda: str(s.foreground()))
check("start menu", lambda: f"{len(sw.start_menu_apps())} apps")
check("clipboard privacy", lambda: sw.clipboard_is_private() in (True, False))


def detector():
    import numpy as np
    from axis.detector import HandDetector
    d = HandDetector()
    t = time.time()
    for i in range(20):
        d.detect(np.full((480, 640, 3), 90, np.uint8), i / 30)
    d.close()
    return f"{(time.time() - t) / 20 * 1000:.0f} ms/frame"


check("hand model loads from Arabic path", detector)


def camera_error():
    from axis.detector import CameraThread
    e = []
    c = CameraThread(0, lambda *a: None, e.append)
    c.start()
    c.join(40)
    c.stop()
    return e[0] if e else False


check("missing camera gives clear message", camera_error)


def ui():
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QLineEdit
    from axis import ui as U
    from axis.model import Settings
    app = U.build_app()
    m = U.AppModel(s, Settings())
    m.settings.save = lambda *a: None
    m.start_camera = lambda: None

    def spin(sec):
        end = time.time() + sec
        while time.time() < end:
            app.processEvents()
            time.sleep(0.01)
    w = U.Main(m)
    w.show()
    for p in ("welcome", "privacy", "style", "finish"):
        w.onboarding.go(p)
        spin(0.3)
        w.grab().save(f"{out}/on-{p}.png")
    w.onboarding.lesson(7)
    spin(0.3)
    w.grab().save(f"{out}/lesson-back.png")
    w.onboarding.finish(False)
    spin(0.3)
    w.grab().save(f"{out}/dash.png")
    # كتابة وتراجع حقيقيان عبر SendInput
    e = QLineEdit()
    e.resize(400, 60)
    e.show()
    e.activateWindow()
    e.setFocus()
    spin(0.6)
    r = e.mapToGlobal(e.rect().center())
    s.move(r.x() * e.devicePixelRatio(), r.y() * e.devicePixelRatio(), False)
    s.click("left", 1)
    spin(0.4)
    e.insert("نص")
    s.perform("smartBack")
    spin(0.6)
    assert e.text() == "", f"undo: {e.text()!r} active={e.isActiveWindow()}"
    s.perform("smartForward")
    spin(0.6)
    assert e.text() == "نص", f"redo: {e.text()!r}"
    # اللوحة لا تسرق التركيز، وتُنقر بالماوس
    s.perform("quickPanel")
    spin(0.8)
    assert w.quick.isVisible() and e.isActiveWindow(), "panel focus"
    w.quick.grab().save(f"{out}/panel.png")
    b = w.quick.tabs[3][0]
    q = b.mapToGlobal(b.rect().center())
    s.move(q.x() * b.devicePixelRatio(), q.y() * b.devicePixelRatio(), False)
    s.click("left", 1)
    spin(0.6)
    assert b.property("kind") == "main", "panel click"
    assert e.isActiveWindow(), "panel click stole focus"
    w.quick.open_tab(1)
    spin(0.5)
    w.quick.grab().save(f"{out}/panel-apps.png")
    w.quick.hide()
    # مفتاح الإيقاف
    hits = []
    m.hotkey.disconnect()
    m.hotkey.connect(lambda: hits.append(1))
    m.start_hotkey()
    spin(0.5)
    s.jobs.put(("keys", ["ctrl", "alt", "a"]))
    spin(0.8)
    assert hits, "hotkey"
    m.set_control(True)
    spin(0.3)
    assert w.hud.isVisible()
    w.hud.grab().save(f"{out}/hud.png")
    m.set_control(False)


check("ui, undo/redo, panel, hotkey", ui)


def all_keys():
    for a in ACTIONS:
        if a not in CONTINUOUS and a not in ("none", "quickPanel"):
            s.perform(a)
    end = time.time() + 15
    while s.jobs.qsize() and time.time() < end:
        time.sleep(0.1)
    time.sleep(0.5)
    u = ctypes.windll.user32
    stuck = [n for n in ("ctrl", "alt", "shift", "win") if u.GetAsyncKeyState(sw.VK[n]) & 0x8000]
    assert not stuck, stuck
    s.jobs.put(("keys", ["esc"]))
    time.sleep(0.5)


check("all shortcuts, nothing stuck", all_keys)
print("failed:", failed)
log.close()
os._exit(1 if failed else 0)
