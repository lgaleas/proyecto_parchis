# backend/app/ai/model.py
import os
import tempfile

import torch
from torch import nn

from .features import FEATURE_SIZE, FEATURE_VERSION

LEGACY_VERSION = 1
FILE_MODE = 0o644


class ValueNet(nn.Module):
    def __init__(self, hidden: int = 128):
        super().__init__()
        self.hidden = hidden
        self.layers = nn.Sequential(
            nn.Linear(FEATURE_SIZE, hidden),
            nn.ReLU(),
            nn.Linear(hidden, hidden),
            nn.ReLU(),
            nn.Linear(hidden, 1),
        )

    @property
    def device(self) -> torch.device:
        return next(self.parameters()).device

    def logits(self, x: torch.Tensor) -> torch.Tensor:
        return self.layers(x).squeeze(-1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return torch.sigmoid(self.logits(x))


def resolve_device(name: str) -> torch.device:
    if name == "auto":
        return torch.device("cuda" if torch.cuda.is_available() else "cpu")
    if name.startswith("cuda") and not torch.cuda.is_available():
        raise ValueError("PyTorch no ve la GPU: revisa torch.cuda.is_available() y la versión de CUDA")
    return torch.device(name)


def save_model(model: ValueNet, path: str) -> None:
    """Escritura atómica: se guarda en un temporal y se renombra."""
    folder = os.path.dirname(path) or "."
    os.makedirs(folder, exist_ok=True)
    state = {k: v.detach().cpu() for k, v in model.state_dict().items()}
    fd, tmp = tempfile.mkstemp(dir=folder, suffix=".tmp")
    os.close(fd)
    try:
        torch.save(
            {
                "hidden": model.hidden,
                "feature_size": FEATURE_SIZE,
                "feature_version": FEATURE_VERSION,
                "state_dict": state,
            },
            tmp,
        )
        os.chmod(tmp, FILE_MODE)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


def load_model(path: str, device: str = "cpu") -> ValueNet:
    data = torch.load(path, map_location="cpu", weights_only=True)
    version = data.get("feature_version", LEGACY_VERSION)
    if data.get("feature_size") != FEATURE_SIZE or version != FEATURE_VERSION:
        raise ValueError(
            f"{path} se entrenó con otra codificación de estados "
            f"(rasgos v{version}, ahora v{FEATURE_VERSION}): vuelve a entrenar"
        )
    model = ValueNet(data["hidden"])
    model.load_state_dict(data["state_dict"])
    model.eval()
    return model.to(resolve_device(device))