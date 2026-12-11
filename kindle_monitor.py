from pathlib import Path
import os
import re
import subprocess
from PIL import Image, ImageDraw, ImageFont, ImageOps
import psutil

def load_dotenv(path: Path) -> None:
  if not path.exists():
    return
  for line in path.read_text(encoding="utf-8").splitlines():
    line = line.strip()
    if not line or line.startswith("#") or "=" not in line:
      continue
    key, value = line.split("=", 1)
    os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

# Kindle 8th generation example: 600x800 portrait.
# Set screen dimensions in .env; the code derives the pre-rotation canvas size.
SCREEN_WIDTH = int(os.getenv("SCREEN_WIDTH", "600"))
SCREEN_HEIGHT = int(os.getenv("SCREEN_HEIGHT", "800"))
WIDTH, HEIGHT = SCREEN_HEIGHT, SCREEN_WIDTH
OUTPUT_PATH = BASE_DIR / "monitor.png"
CUSTOM_IMG_DIR = BASE_DIR / "assets"
CUSTOM_IMG_PATH = CUSTOM_IMG_DIR / "custom.png"
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".gif", ".webp"}


def get_slide_path(index: int = 0) -> Path:
  if CUSTOM_IMG_DIR.exists():
    slides = sorted(
        (
            path
            for path in CUSTOM_IMG_DIR.iterdir()
            if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS
        ),
        key=lambda path: path.name.lower(),
    )
    if slides:
      return slides[index % len(slides)]
  return CUSTOM_IMG_PATH


def get_ping_ms(host: str = "1.1.1.1") -> str:
  try:
    out = subprocess.check_output(
        ["ping", "-n", "1", "-w", "1000", host],
        text=True,
        stderr=subprocess.DEVNULL,
    )
    if re.search(r"<\s*1\s*ms", out):
      return "<1 ms"
    m = re.search(r"(\d+)\s*ms", out)
    return f"{m.group(1)} ms" if m else "timeout"
  except Exception:
    return "err"


def get_gpu_stats() -> tuple[str, str]:
  """Ritorna (percentuale_str, temp_str) via nvidia-smi se disponibile."""
  try:
    out = subprocess.check_output(
        [
            "nvidia-smi",
            "--query-gpu=utilization.gpu,temperature.gpu",
            "--format=csv,noheader,nounits",
        ],
        text=True,
        stderr=subprocess.DEVNULL,
    ).strip()
    if out:
      parts = [p.strip() for p in out.split(",")]
      pct = f"{parts[0]}%" if len(parts) > 0 and parts[0].isdigit() else "N/A"
      temp = (
          f"{parts[1]}°C" if len(parts) > 1 and parts[1].isdigit() else "N/A"
      )
      return pct, temp
  except Exception:
    pass
  return "N/A", "N/A"


def get_cpu_temp() -> str:
  """Prova a leggere temp CPU via psutil (soprattutto Linux); su Windows spesso N/A."""
  try:
    temps = psutil.sensors_temperatures()
    if temps:
      for _, entries in temps.items():
        for entry in entries:
          if entry.current is not None:
            return f"{entry.current:.0f}°C"
  except Exception:
    pass
  return "N/A"


def load_font(size: int, bold: bool = False):
  candidates = [
      "segoeui.ttf" if not bold else "segoeuib.ttf",
      "arial.ttf" if not bold else "arialbd.ttf",
      "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
      "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
  ]
  for path in candidates:
    try:
      return ImageFont.truetype(path, size=size)
    except OSError:
      pass
  return ImageFont.load_default()


def prepare_right_panel(
    img_path: Path, box_w: int, box_h: int, dither: bool = True
) -> Image.Image:
  """Adatta qualsiasi immagine alla metà destra e ottimizza i toni per E-Ink."""
  if not img_path.exists():
    placeholder = Image.new("L", (box_w, box_h), color=242)
    d = ImageDraw.Draw(placeholder)
    d.rectangle([16, 16, box_w - 16, box_h - 16], outline=120, width=2)
    f = load_font(20, bold=True)
    d.text(
        (box_w // 2, box_h // 2),
        "Inserisci assets/custom.png",
        fill=60,
        font=f,
        anchor="mm",
    )
    return placeholder

  with Image.open(img_path) as source:
    src = ImageOps.exif_transpose(source)
    # Rimuove eventuale trasparenza su sfondo bianco
    if src.mode in ("RGBA", "LA") or (
          src.mode == "P" and "transparency" in src.info
    ):
        rgba = src.convert("RGBA")
        bg = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
        src = Image.alpha_composite(bg, rgba).convert("L")
    else:
        src = src.convert("L")

  # Riempie esattamente 400x600; EXIF corretto e ritaglio centrale uniforme
  fitted = ImageOps.fit(
      src, (box_w, box_h), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5)
  )
  # Migliora il contrasto limitando i pixel estremi dovuti a rumore
  contrasted = ImageOps.autocontrast(fitted, cutoff=1)

  if dither:
    # Dithering Floyd-Steinberg per conservare dettagli fino a 16 tonalita
    quantized = contrasted.quantize(
          colors=16,
          method=Image.Quantize.MEDIANCUT,
          dither=Image.Dither.FLOYDSTEINBERG,
    )
    return quantized.convert("L")

  return contrasted.quantize(
        colors=16,
        method=Image.Quantize.MEDIANCUT,
        dither=Image.Dither.NONE,
  ).convert("L")


def to_16_level_grayscale(image: Image.Image) -> Image.Image:
  """Riduce l'immagine a esattamente 16 livelli uniformi di grigio: 0..255."""
  gray = image.convert("L")
  width, height = gray.size
  pixels = gray.load()
  working = [[float(pixels[x, y]) for x in range(width)] for y in range(height)]

  def spread_error(x: int, y: int, error: float, factor: float) -> None:
    if 0 <= x < width and 0 <= y < height:
        working[y][x] += error * factor

  output = Image.new("L", (width, height))
  output_pixels = output.load()
  for y in range(height):
    for x in range(width):
        old = max(0.0, min(255.0, working[y][x]))
        level = round(old * 15 / 255)
        new = level * 255 // 15
        output_pixels[x, y] = new
        error = old - new
        spread_error(x + 1, y, error, 7 / 16)
        spread_error(x - 1, y + 1, error, 3 / 16)
        spread_error(x, y + 1, error, 5 / 16)
        spread_error(x + 1, y + 1, error, 1 / 16)

  return output


def draw_metric_card(
    draw, x: int, y: int, w: int, h: int, title: str, main_val: str, sub_val: str
):
  draw.rounded_rectangle(
      [x, y, x + w, y + h], radius=10, outline=0, fill=255, width=2
  )
  f_lbl = load_font(18, bold=True)
  f_val = load_font(28, bold=True)
  f_sub = load_font(16, bold=False)

  draw.text((x + 14, y + 12), title, fill=0, font=f_lbl)
  draw.text((x + 14, y + 44), main_val, fill=0, font=f_val)
  if sub_val:
    draw.text((x + 14, y + 84), sub_val, fill=70, font=f_sub)


def main(slide_index: int = 0):
  cpu_pct = psutil.cpu_percent(interval=0.4)
  ram_pct = psutil.virtual_memory().percent
  gpu_pct, gpu_temp = get_gpu_stats()
  cpu_temp = get_cpu_temp()
  ping = get_ping_ms()

  canvas = Image.new("L", (WIDTH, HEIGHT), color=255)
  draw = ImageDraw.Draw(canvas)

  half_w = WIDTH // 2  # 400px sinistra (dati) | 400px destra (immagine)

  # --- METÀ SINISTRA: DUE COLONNE ---
  col_gap = 12
  margin = 16
  col_w = (half_w - margin * 2 - col_gap) // 2
  col1_x = margin
  col2_x = margin + col_w + col_gap

  # Colonna 1: CPU & RAM
  draw_metric_card(
      draw,
      col1_x,
      18,
      col_w,
      165,
      "CPU",
      f"{cpu_pct:.0f}%",
      f"Temp: {cpu_temp}",
  )
  draw_metric_card(
      draw,
      col1_x,
      200,
      col_w,
      165,
      "RAM",
      f"{ram_pct:.0f}%",
      "Memoria",
  )

  # Colonna 2: GPU & PING
  draw_metric_card(
      draw,
      col2_x,
      18,
      col_w,
      165,
      "GPU",
      gpu_pct,
      f"Temp: {gpu_temp}",
  )
  draw_metric_card(
      draw,
      col2_x,
      200,
      col_w,
      165,
      "PING",
      ping,
      "1.1.1.1",
  )

  # Box riassuntivo in basso a sinistra
  draw.rounded_rectangle(
      [margin, 385, half_w - margin, HEIGHT - 18],
      radius=10,
      outline=0,
      fill=240,
      width=2,
  )
  f_note = load_font(18, bold=True)
  draw.text(
      (margin + 14, 405),
      "Sei meraviglioso",
      fill=0,
      font=f_note,
  )

  # Linea divisoria centrale netta
  draw.line([(half_w, 0), (half_w, HEIGHT)], fill=0, width=3)

  # --- METÀ DESTRA: IMMAGINE PERSONALIZZATA ---
  slide_path = get_slide_path(slide_index)
  right_panel = prepare_right_panel(slide_path, half_w, HEIGHT, dither=True)
  canvas.paste(right_panel, (half_w, 0))

  final_img = canvas.rotate(-90, expand=True)
  final_img = to_16_level_grayscale(final_img)

  final_img.save(OUTPUT_PATH)
  print(f"Salvata: {OUTPUT_PATH} ({final_img.size}) - slide: {slide_path.name}")

if __name__ == "__main__":
  main()
  print(f"img re-create")