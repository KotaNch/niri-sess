import subprocess
import json
import sys
import time
import os
from collections import Counter


SESSIONS_DIR = os.path.expanduser("~/.config/niri/sessions")

APP_OVERRIDES = {
    "WhatsApp Desktop": ["/opt/whatsapp-linux-desktop/whatsapp-linux-desktop"],
    "md.obsidian.Obsidian": ["obsidian"],
}


def get_session_file(name="default"):
    os.makedirs(SESSIONS_DIR, exist_ok=True)
    return os.path.join(SESSIONS_DIR, f"{name}.json")


def wait_for_windows(target_windows, timeout=15):
    needed = Counter(
        w["app_id"]
        for w in target_windows
        if w["cmdline"] and w["cmdline"][0] != "xwayland-satellite"
    )
    deadline = time.time() + timeout

    while time.time() < deadline:
        current = Counter(w["app_id"] for w in niri_json("windows"))
        if all(current[app] >= count for app, count in needed.items()):
            return True
        time.sleep(0.5)
    return False


def niri_json(*args):
    res = subprocess.run(
        ["niri", "msg", "--json", *args], capture_output=True, text=True
    )
    return json.loads(res.stdout)


def get_cmdline(pid):
    try:
        with open(f"/proc/{pid}/cmdline", "rb") as f:
            raw = f.read()
        return [
            part.decode("utf-8", errors="ignore") for part in raw.split(b"\x00") if part
        ]
    except OSError:
        return []


def get_windows():
    data = niri_json("windows")
    clean_windows = []

    for w in data:
        layout = w["layout"]

        item = {
            "id": w["id"],
            "app_id": w["app_id"],
            "pid": w["pid"],
            "cmdline": get_cmdline(w["pid"]),
            "workspace_id": w["workspace_id"],
            "tile_size": layout["tile_size"],
            "pos_in_scrolling_layout": layout["pos_in_scrolling_layout"],
        }
        if item["app_id"] in APP_OVERRIDES:
            item["cmdline"] = APP_OVERRIDES[item["app_id"]]
        clean_windows.append(item)

    clean_windows.sort(
        key=lambda w: (
            w["workspace_id"],
            w["pos_in_scrolling_layout"][0],
            w["pos_in_scrolling_layout"][1],
        )
    )
    return clean_windows


def find_window(current_windows, item, used_ids):
    for w in current_windows:
        if (
            w["app_id"] == item["app_id"]
            and w["workspace_id"] == item["workspace_id"]
            and w["id"] not in used_ids
        ):
            return w

    for w in current_windows:
        if w["app_id"] == item["app_id"] and w["id"] not in used_ids:
            return w
    return None


def close_workspace():
    focused = current_window()
    if not focused:
        return
    ws_id = focused["workspace_id"]

    for w in get_windows():
        if w["workspace_id"] == ws_id:
            subprocess.run(
                ["niri", "msg", "action", "close-window", "--id", str(w["id"])]
            )


def close_all():
    for w in get_windows():
        subprocess.run(["niri", "msg", "action", "close-window", "--id", str(w["id"])])


def close_column():
    focused = current_window()
    if not focused:
        return

    ws_id = focused["workspace_id"]
    col = focused["pos_in_scrolling_layout"][0]

    for w in get_windows():
        if w["workspace_id"] == ws_id and w["pos_in_scrolling_layout"][0] == col:
            subprocess.run(
                ["niri", "msg", "action", "close-window", "--id", str(w["id"])]
            )


def save_session(name="default"):
    session_file = get_session_file(name)
    with open(session_file, "w", encoding="utf-8") as f:
        json.dump(get_windows(), f, indent=2, ensure_ascii=False)


def current_window():

    window = niri_json("focused-window")

    if not window:
        return None
    return {
        "workspace_id": window["workspace_id"],
        "pos_in_scrolling_layout": window["layout"]["pos_in_scrolling_layout"],
    }


def align_windows(target_windows):
    used_ids = set()

    for item in target_windows:
        current_windows = niri_json("windows")
        found = find_window(current_windows, item, used_ids)
        if not found:
            continue
        used_ids.add(found["id"])
        if found["workspace_id"] != item["workspace_id"]:
            subprocess.run(
                [
                    "niri",
                    "msg",
                    "action",
                    "move-window-to-workspace",
                    "--window-id",
                    str(found["id"]),
                    "--focus",
                    "false",
                    str(item["workspace_id"]),
                ]
            )
            time.sleep(0.1)
            current_windows = niri_json("windows")
            for w in current_windows:
                if w["id"] == found["id"]:
                    found = w
                    break

        cur_col = found["layout"]["pos_in_scrolling_layout"][0]
        target_col = item["pos_in_scrolling_layout"][0]

        if cur_col != target_col:
            subprocess.run(
                ["niri", "msg", "action", "focus-window", "--id", str(found["id"])]
            )
            action = "move-column-right" if cur_col < target_col else "move-column-left"
            for _ in range(abs(cur_col - target_col)):
                subprocess.run(["niri", "msg", "action", action])

        width = int(item["tile_size"][0])
        subprocess.run(
            ["niri", "msg", "action", "focus-window", "--id", str(found["id"])]
        )
        subprocess.run(["niri", "msg", "action", "set-column-width", str(width)])
    return used_ids


def restore_session(name="default"):
    session_file = get_session_file(name)
    if not os.path.exists(session_file):
        print(f"Session file not found: {session_file}")
        return

    with open(session_file, "r", encoding="utf-8") as f:
        target_windows = json.load(f)

    current_windows = niri_json("windows")
    used_ids = set()

    for item in target_windows:
        found = find_window(current_windows, item, used_ids)
        if found:
            used_ids.add(found["id"])
            print(f"Opened yet: {item['app_id']} (id={found['id']})")
        else:
            cmd = item["cmdline"]
            if not cmd or cmd[0] == "xwayland-satellite":
                continue

            subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )

    wait_for_windows(target_windows, timeout=30)

    align_windows(target_windows)
    time.sleep(0.5)
    used_ids = align_windows(target_windows)

    current_windows = niri_json("windows")
    for w in current_windows:
        if w["id"] not in used_ids:
            subprocess.run(
                ["niri", "msg", "action", "close-window", "--id", str(w["id"])]
            )


def watch_session(name="default", interval=10):
    last_state = None
    while True:
        current = get_windows()
        if current != last_state:
            save_session(name)
            last_state = current
        time.sleep(interval)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(
            "Usage: niri_sess.py [save | restore | watch | close-workspace | close-column | close-all]"
        )
        sys.exit(1)

    cmd = sys.argv[1]
    preset = sys.argv[2] if len(sys.argv) > 2 else "default"

    if cmd == "save":
        save_session(preset)
    elif cmd == "close-workspace":
        close_workspace()
    elif cmd == "close-column":
        close_column()
    elif cmd == "close-all":
        close_all()
    elif cmd == "restore":
        restore_session(preset)
    elif cmd == "watch":
        watch_session(preset)
    else:
        print("Unknown command: ", cmd)
