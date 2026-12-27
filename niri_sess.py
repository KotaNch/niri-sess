import subprocess
import json

result = subprocess.run(
    ["niri", "msg", "--json", "windows"], capture_output=True, text=True
)
data = json.loads(result.stdout)

print(data[0]["id"])
