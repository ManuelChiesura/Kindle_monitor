import subprocess
import os
from pathlib import Path


def load_dotenv(path: Path) -> None:
  if not path.exists():
    return
  for line in path.read_text(encoding="utf-8").splitlines():
    line = line.strip()
    if not line or line.startswith("#") or "=" not in line:
      continue
    key, value = line.split("=", 1)
    os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


PROJECT_DIR = Path(__file__).resolve().parent
load_dotenv(PROJECT_DIR / ".env")

KINDLE_IP = os.getenv("KINDLE_IP", "")
KEY_PATH = os.getenv(
    "KINDLE_SSH_KEY",
    str(Path.home() / ".ssh" / "id_ed25519_kindle"),
)
KEY_PATH = str(Path(KEY_PATH).expanduser())


def run_kindle_cmd(cmd: str, timeout: int = 10) -> subprocess.CompletedProcess:
  ssh_cmd = [
      "ssh",
      "-i",
      KEY_PATH,
      "-o",
      "BatchMode=yes",
      "-o",
      f"ConnectTimeout={timeout}",
      f"root@{KINDLE_IP}",
      cmd,
  ]
  return subprocess.run(
      ssh_cmd, capture_output=True, text=True, timeout=timeout + 2
  )


res = run_kindle_cmd("echo OK")
print("Return code:", res.returncode)
print("Stdout:", res.stdout.strip())
if res.returncode != 0:
  print("Stderr:", res.stderr.strip())