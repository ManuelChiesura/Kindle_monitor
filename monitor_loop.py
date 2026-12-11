
import os
import subprocess
import time
import importlib
from pathlib import Path
import kindle_monitor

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
INTERVAL_SECONDS = int(os.getenv("INTERVAL_SECONDS", "10"))
GENERATED_IMAGE_PATH = str(PROJECT_DIR / "monitor.png")

def run_cmd(args: list[str], timeout: int = 15) -> tuple[bool, str, str]:
  try:
    res = subprocess.run(
        args, capture_output=True, text=True, timeout=timeout + 2
    )
    return res.returncode == 0, res.stdout.strip(), res.stderr.strip()
  except subprocess.TimeoutExpired:
    return False, "", "Timeout durante l'esecuzione"


def send_and_show_image(
    local_img_path: str, remote_dir: str = "/mnt/us", use_fbink: bool = False
) -> bool:
  if not os.path.isfile(local_img_path):
    print("File immagine non trovato:", local_img_path)
    return False

  filename = os.path.basename(local_img_path)
  remote_path = f"{remote_dir.rstrip('/')}/{filename}"

  common_opts = [
      "-i",
      KEY_PATH,
      "-o",
      "BatchMode=yes",
      "-o",
      "ConnectTimeout=10",
      "-o",
      "StrictHostKeyChecking=accept-new",
  ]

  # 1) Copia l'immagine sul Kindle
  ok, _, err = run_cmd(
      ["scp", *common_opts, local_img_path, f"root@{KINDLE_IP}:{remote_path}"]
  )
  if not ok:
    print("Errore copia SCP:", err)
    return False

  # 2) Mostra l'immagine usando il percorso completo /usr/sbin/eips oppure fbink
  if use_fbink:
    show_cmd = f"/mnt/us/usbnet/bin/fbink -c -i '{remote_path}'"
  else:
    show_cmd = f"/usr/sbin/eips -g '{remote_path}'"

  ok, out, err = run_cmd(["ssh", *common_opts, f"root@{KINDLE_IP}", show_cmd])
  if not ok:
    print("Errore visualizzazione sul Kindle:", err)
    return False

  print("Immagine inviata e mostrata:", remote_path, out)
  return True


def loop_kindle_display(interval: int = 30, use_fbink: bool = False) -> None:
  print(f"Avvio ciclo continuo (ogni {interval}s). Premi Ctrl+C per fermare.")
  first_run = True
  slide_index = 0
  try:
    while True:
      start = time.monotonic()

      # All'import iniziale viene caricato il modulo, ma img.py esegue main()
      # solo esplicitamente. Rigenera l'immagine ad ogni giro.
      if not first_run:
        importlib.reload(kindle_monitor)
      kindle_monitor.main(slide_index)
      slide_index += 1
      first_run = False
      # Ora l'immagine è pronta nel percorso atteso e viene inviata al Kindle
      ok = send_and_show_image(GENERATED_IMAGE_PATH, use_fbink=use_fbink)
      stato = "OK" if ok else "FALLITO (riprovo al prossimo giro)"
      print(f"[{time.strftime('%H:%M:%S')}] {stato}")

      elapsed = time.monotonic() - start
      sleep_for = max(1.0, interval - elapsed)
      time.sleep(sleep_for)

  except KeyboardInterrupt:
    print("\nCiclo interrotto dall'utente. Uscita pulita.")


if __name__ == "__main__":
  loop_kindle_display(interval=INTERVAL_SECONDS, use_fbink=False)