import subprocess
import json

result = subprocess.run(
    ["niri", "msg", "--json", "windows"], capture_output=True, text=True
)
data = json.loads(result.stdout)

clean_windows = []

for w in data:
    layout = w["layout"]

    item = {
        "id": w["id"],
        "app_id": w["app_id"],
        "pid": w["pid"],
        "workspace_id": w["workspace_id"],
        "tile_size": layout["tile_size"],
        "pos_in_scrolling_layout": layout["pos_in_scrolling_layout"],
    }
    clean_windows.append(item)

clean_windows.sort(
    key=lambda w: (
        w["workspace_id"],
        w["pos_in_scrolling_layout"][0],
        w["pos_in_scrolling_layout"][1],
    )
)
with open("session.json", "w", encoding="utf-8") as f:
    json.dump(clean_windows, f, indent=2, ensure_ascii=False)

print(clean_windows)
