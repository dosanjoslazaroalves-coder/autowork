"""Configuração local da voz Piper."""
from pathlib import Path
import sys

ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
MODEL_PATH = ROOT / "models" / "piper" / "pt_BR-faber-medium.onnx"
SAMPLE_RATE = 22050
LENGTH_SCALE = 1.10
VOLUME = 1.0
# None preserva os valores padrão do modelo.
NOISE_SCALE = None
NOISE_W_SCALE = None
BLOCK_SECONDS = 0.04
