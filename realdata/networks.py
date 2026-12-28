"""The two small recurrent networks: one predicts disruptions, one fills in lost readings.

A recurrent network reads a discharge in order, so it cannot look ahead.
"""

from __future__ import annotations

import copy

import numpy as np
import torch
from torch import nn


class Reader(nn.Module):
    def __init__(self, inputs: int, hidden: int, outputs: int) -> None:
        super().__init__()
        self.memory = nn.GRU(inputs, hidden, batch_first=True)
        self.answer = nn.Linear(hidden, outputs)

    def forward(self, x):
        return self.answer(self.memory(x)[0])


def pad(rows: list[np.ndarray]) -> torch.Tensor:
    """Arrays of (signals, times) with different lengths into one (discharge, times, signals)."""
    out = np.zeros((len(rows), max(r.shape[1] for r in rows), rows[0].shape[0]), "f4")
    for i, row in enumerate(rows):
        out[i, :row.shape[1]] = row.T
    return torch.from_numpy(out)


def run(network: Reader, inputs: list[np.ndarray], batch: int = 64) -> list[np.ndarray]:
    """Network outputs as (outputs, times), in the order of `inputs`."""
    order = sorted(range(len(inputs)), key=lambda i: inputs[i].shape[1])
    out: list = [None] * len(inputs)
    network.eval()
    with torch.no_grad():
        for k in range(0, len(order), batch):
            chosen = order[k:k + batch]
            answers = network(pad([inputs[i] for i in chosen])).numpy()
            for i, answer in zip(chosen, answers):
                out[i] = answer[:inputs[i].shape[1]].T
    return out


def batches(lengths, size: int, random):
    """Random batches of discharges of about the same length, which saves empty steps."""
    order = random.permutation(len(lengths))
    pools = [sorted(order[k:k + 10 * size], key=lambda i: lengths[i])
             for k in range(0, len(order), 10 * size)]
    out = [pool[k:k + size] for pool in pools for k in range(0, len(pool), size)]
    return [out[i] for i in random.permutation(len(out))]


def train(network: Reader, lengths, make_batch, validation_loss, *, rounds: int,
          patience: int, batch: int, rate: float, seed: int, log=print) -> Reader:
    """Train until the validation loss stops improving, and keep the best version.

    `make_batch(chosen, random)` returns the loss of those training discharges.
    """
    random = np.random.default_rng(seed)
    optimiser = torch.optim.Adam(network.parameters(), rate)
    best, best_state, waited = np.inf, None, 0
    for n in range(rounds):
        network.train()
        for chosen in batches(lengths, batch, random):
            optimiser.zero_grad()
            make_batch(chosen, random).backward()
            nn.utils.clip_grad_norm_(network.parameters(), 1.0)
            optimiser.step()
        network.eval()
        with torch.no_grad():
            now = validation_loss()
        log(f"round {n + 1}: validation loss {now:.4f}", flush=True)
        if now < best - 1e-5:
            best, best_state, waited = now, copy.deepcopy(network.state_dict()), 0
        else:
            waited += 1
            if waited >= patience:
                break
    network.load_state_dict(best_state)
    return network.eval()
