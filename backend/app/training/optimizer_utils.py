# backend/app/training/optimizer_utils.py
import argparse
import math
from typing import List, Tuple

import numpy as np
import torch
from torch.nn import functional as F

from ..ai.model import ValueNet
from .cli import EVAL_SEED_SPACE, EVAL_SEED_STRIDE, final_epsilon
from .selfplay import Exploration


def loss_of(model: ValueNet, x: torch.Tensor, y: torch.Tensor, name: str) -> torch.Tensor:
    if name == "bce":
        return F.binary_cross_entropy_with_logits(model.logits(x), y)
    return F.mse_loss(model(x), y)


def fit(
    model: ValueNet,
    optimizer: torch.optim.Optimizer,
    features: np.ndarray,
    labels: np.ndarray,
    batch_size: int,
    loss_name: str,
    clip: float,
) -> Tuple[float, float]:
    x = torch.from_numpy(features).to(model.device)
    y = torch.from_numpy(labels).to(model.device)
    limit = clip if clip > 0 else float("inf")
    total_loss = total_norm = 0.0
    steps = 0

    for indices in torch.randperm(len(y), device=model.device).split(batch_size):
        loss = loss_of(model, x[indices], y[indices], loss_name)
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        total_norm += torch.nn.utils.clip_grad_norm_(model.parameters(), limit).item()
        optimizer.step()
        total_loss += loss.item() * len(indices)
        steps += 1

    return total_loss / len(y), total_norm / max(steps, 1)


def split(total: int, parts: int) -> List[int]:
    base, extra = divmod(total, parts)
    return [n for n in (base + (i < extra) for i in range(parts)) if n > 0]


def cosine(start: float, end: float, t: float) -> float:
    return end + 0.5 * (start - end) * (1 + math.cos(math.pi * t))


def advance(args: argparse.Namespace, played: int) -> float:
    return min(played / args.partidas, 1.0)


def learning_rate(args: argparse.Namespace, played: int) -> float:
    lr = cosine(args.lr, args.lr_final, advance(args, played))
    warmup = getattr(args, "calentamiento", 0) or 0
    if played < warmup:
        lr *= (played + 1) / warmup
    return lr


def exploration(args: argparse.Namespace, played: int) -> Exploration:
    return Exploration(cosine(args.epsilon, final_epsilon(args), advance(args, played)), args.ventana)


def evaluation_seed(args: argparse.Namespace, index: int) -> int:
    """Primera semilla de la evaluación `index`: nunca se repite entre evaluaciones ni entre corridas."""
    return (args.semilla + 1) * EVAL_SEED_SPACE + index * EVAL_SEED_STRIDE