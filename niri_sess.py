import subprocess
import json
import sys
import time
import os
from collections import Counter


SESSION_FILE = os.path.expanduser("~/.config/niri/session.json")

APP_OVERRIDES = {
    "WhatsApp Desktop": ["/opt/whatsapp-linux-desktop/whatsapp-linux-desktop"],
    "md.obsidian.Obsidian": ["obsidian"],
}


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


def save_session():

    with open(SESSION_FILE, "w", encoding="utf-8") as f:
        json.dump(get_windows(), f, indent=2, ensure_ascii=False)


def current_window():

    window = niri_json("focused-window")

    if not window:
        return None
    return {
        "workspace_id": window["workspace_id"],
        "pos_in_scrolling_layout": window["layout"]["pos_in_scrolling_layout"],
    }


def restore_session():

    with open(SESSION_FILE, "r", encoding="utf-8") as f:
        target_windows = json.load(f)

    current_windows = niri_json("windows")
    used_ids = set()

    for item in target_windows:
        found = None

        for w in current_windows:
            if w["app_id"] == item["app_id"] and w["id"] not in used_ids:
                found = w
                break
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

    wait_for_windows(target_windows)

    current_windows = niri_json("windows")
    used_ids = set()

    for item in target_windows:
        found = None
        for w in current_windows:
            if w["app_id"] == item["app_id"] and w["id"] not in used_ids:
                found = w
                break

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
    used_ids = set()
    time.sleep(0.3)

    for item in target_windows:
        found = None
        current_windows = niri_json("windows")
        for w in current_windows:
            if (
                w["app_id"] == item["app_id"]
                and w["workspace_id"] == item["workspace_id"]
                and w["id"] not in used_ids
            ):
                found = w
                break
        if not found:
            for w in current_windows:
                if w["app_id"] == item["app_id"] and w["id"] not in used_ids:
                    found = w
                    break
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

    current_windows = niri_json("windows")
    for w in current_windows:
        if w["id"] not in used_ids:
            subprocess.run(
                ["niri", "msg", "action", "close-window", "--id", str(w["id"])]
            )


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(
            "Usage: niri_sess.py [save | restore | close-workspace | close-column | close-all]"
        )
        sys.exit(1)

    cmd = sys.argv[1]

    if cmd == "save":
        save_session()
    elif cmd == "close-workspace":
        close_workspace()
    elif cmd == "close-column":
        close_column()
    elif cmd == "close-all":
        close_all()
    elif cmd == "restore":
        restore_session()
    else:
        print("Unknown command: ", cmd)
