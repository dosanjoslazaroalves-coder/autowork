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
EDGE_SILENCE_LEVEL = 160  # Amplitude em PCM int16.
LEADING_PADDING_SECONDS = 0.08
TRAILING_PADDING_SECONDS = 0.12
MAX_EDGE_TRIM_SECONDS = 0.25
SHORT_PHRASE_SECONDS = 0.85
SHORT_PHRASE_LOOKAHEAD_SECONDS = 0.08
OUTPUT_IDLE_SECONDS = 30.0
INFERENCE_THREADS = 4
