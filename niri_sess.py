import subprocess
import json
import sys
import time

APP_OVERRIDES = {
    "WhatsApp Desktop": ["/opt/whatsapp-linux-desktop/whatsapp-linux-desktop"],
    "md.obsidian.Obsidian": ["obsidian"],
}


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


def close_workspace():
    focused = current_window()
    if not focused:
        return
    ws_id = focused["workspace_id"]

    for w in clean_windows:
        if w["workspace_id"] == ws_id:
            subprocess.run(
                ["niri", "msg", "action", "close-window", "--id", str(w["id"])]
            )


def close_all():
    for w in clean_windows:
        subprocess.run(["niri", "msg", "action", "close-window", "--id", str(w["id"])])


def close_column():
    focused = current_window()
    if not focused:
        return

    ws_id = focused["workspace_id"]
    col = focused["pos_in_scrolling_layout"][0]

    for w in clean_windows:
        if w["workspace_id"] == ws_id and w["pos_in_scrolling_layout"][0] == col:
            subprocess.run(
                ["niri", "msg", "action", "close-window", "--id", str(w["id"])]
            )


def save_session():

    with open("session.json", "w", encoding="utf-8") as f:
        json.dump(clean_windows, f, indent=2, ensure_ascii=False)


def current_window():

    window = niri_json("focused-window")

    if not window:
        return None
    return {
        "workspace_id": window["workspace_id"],
        "pos_in_scrolling_layout": window["layout"]["pos_in_scrolling_layout"],
    }


def restore_session():

    with open("session.json", "r", encoding="utf-8") as f:
        windows = json.load(f)

    current_windows = niri_json("windows")
    open_apps = {w["app_id"] for w in current_windows}

    for item in windows:
        if item["app_id"] in open_apps:
            continue

        cmd = item["cmdline"]
        if not cmd or cmd[0] == "xwayland-satellite":
            continue

        subprocess.run(
            ["niri", "msg", "action", "focus-workspace", str(item["workspace_id"])]
        )
        subprocess.Popen(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        open_apps.add(item["app_id"])
        time.sleep(0.5)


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
