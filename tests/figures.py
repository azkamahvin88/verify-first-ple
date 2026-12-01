#!/usr/bin/env python3
"""Generate the three required writeup figures (matplotlib, stdlib data).

Fig 1 — architecture diagram (drawn, not measured).
Fig 2 — dev-set score vs cost per task, from the PUBLISHED PLE leaderboard
         (ple-bench.com/leaderboard?set=dev, retrieved 1 Dec 2026). These
         are the organizers' numbers, not ours; our harness target zone is
         marked as a projection, not a measurement.
Fig 3 — failure breakdown from OUR local runs only (5 verifier unit tests
         + 4 synthetic e2e tasks + 1 real-model smoke test). Not PLE dev
         failures — the dev set was never run here (gated dataset, no Docker).
"""

import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "harness", "figures")
os.makedirs(OUT, exist_ok=True)

# ---------------------------------------------------------------- fig 1
fig, ax = plt.subplots(figsize=(10, 5.2))
ax.set_xlim(0, 10)
ax.set_ylim(0, 5.2)
ax.axis("off")
ax.set_title("verify-first-ple — five stages, one recompute gate",
             fontsize=13, fontweight="bold", pad=10)


def box(x, y, w, h, title, body, color="#dceefb", edge="#2b6cb0"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.08",
                                facecolor=color, edgecolor=edge, lw=1.5))
    ax.text(x + w / 2, y + h - 0.32, title, ha="center", va="top",
            fontsize=10, fontweight="bold")
    ax.text(x + w / 2, y + h - 0.75, body, ha="center", va="top",
            fontsize=8.5, linespacing=1.45)


def arrow(x1, y1, x2, y2):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>",
                                 mutation_scale=14, color="#2b6cb0", lw=1.5))


box(0.2, 2.6, 1.7, 1.9, "1 · PLAN", "read-only\ntools only\nnames every\ndeliverable")
box(2.2, 2.6, 1.7, 1.9, "2 · WORK", "calc.py → run\nquote RESULT\nlines in files")
box(4.2, 2.6, 1.9, 1.9, "3 · VERIFY (code)", "re-run calc.py\ndiff numbers\nplaceholders\nCSV / JSON parse",
    color="#fef3c7", edge="#b7791f")
box(6.4, 2.6, 1.7, 1.9, "4 · VERIFY (LLM)", "fresh context\nPASS or\nnumbered issues")
box(8.4, 2.6, 1.4, 1.9, "5 · FIX", "≤ 2 rounds\nre-verify\nafter each")
for x1, x2 in [(1.9, 2.2), (3.9, 4.2), (6.1, 6.4), (8.1, 8.4)]:
    arrow(x1, 3.55, x2, 3.55)
# fix loop back to verify
ax.add_patch(FancyArrowPatch((9.1, 2.6), (9.1, 1.55), arrowstyle="-",
                             mutation_scale=14, color="#b7791f", lw=1.5))
ax.add_patch(FancyArrowPatch((9.1, 1.55), (5.15, 1.55), arrowstyle="-",
                             mutation_scale=14, color="#b7791f", lw=1.5))
ax.add_patch(FancyArrowPatch((5.15, 1.55), (5.15, 2.6), arrowstyle="-|>",
                             mutation_scale=14, color="#b7791f", lw=1.5))
ax.text(7.1, 1.25, "fix loop re-runs the deterministic gate", ha="center",
        fontsize=8.5, color="#b7791f")
box(0.2, 0.15, 4.6, 0.85, "Task container", "project files · exec / read / write · MCP servers",
    color="#e6fffa", edge="#2c7a7b")
box(5.2, 0.15, 4.6, 0.85, "Model (OpenAI-compatible)", "Gemini 4 Neon · stdlib urllib · retries + cache marks",
    color="#f0fff4", edge="#276749")
ax.text(5.0, 4.85, "Evaluator: WebSocket protocol v1  ·  6 h per task  ·  done + final_message always sent",
        ha="center", fontsize=9, style="italic")
fig.tight_layout()
fig.savefig(os.path.join(OUT, "fig1-architecture.png"), dpi=200)
plt.close(fig)

# ---------------------------------------------------------------- fig 2
# Published dev-leaderboard points (model, harness, score, $/task).
PUBLISHED = [
    ("Gemini 4 Neon", "hermes", 0.599, 13.01), ("Gemini 4 Neon", "codex", 0.593, 16.83),
    ("Gemini 4 Neon", "agy", 0.591, 8.84), ("Gemini 4 Neon", "claude-code", 0.563, 7.94),
    ("Gemini 4 Neon", "pi", 0.563, 8.78), ("Gemini 4 Neon", "opencode", 0.539, 7.18),
    ("Gemini 4 Neon", "openhands", 0.515, 15.40),
    ("Gemini 4 Carbon", "claude-code", 0.553, 17.71), ("Gemini 4 Carbon", "agy", 0.538, 5.10),
    ("Gemini 4 Carbon", "hermes", 0.507, 15.49), ("Gemini 4 Carbon", "codex", 0.507, 12.55),
    ("Gemini 4 Carbon", "opencode", 0.492, 11.88), ("Gemini 4 Carbon", "pi", 0.449, 13.48),
    ("Gemini 4 Carbon", "openhands", 0.281, 22.68),
    ("Claude Opus 5.5", "claude-code", 0.551, 17.30), ("Claude Opus 5.5", "codex", 0.549, 30.38),
    ("Claude Opus 5.5", "hermes", 0.526, 17.17), ("Claude Opus 5.5", "openhands", 0.525, 14.72),
    ("Claude Opus 5.5", "agy", 0.496, 42.32), ("Claude Opus 5.5", "opencode", 0.492, 11.87),
    ("Claude Opus 5.5", "pi", 0.474, 13.29),
    ("Gemini 4 Hydrogen", "pi", 0.502, 3.82), ("Gemini 4 Hydrogen", "hermes", 0.502, 7.56),
    ("Gemini 4 Hydrogen", "opencode", 0.501, 3.64), ("Gemini 4 Hydrogen", "claude-code", 0.492, 3.99),
    ("Gemini 4 Hydrogen", "agy", 0.461, 4.60), ("Gemini 4 Hydrogen", "codex", 0.460, 23.21),
    ("Gemini 4 Hydrogen", "openhands", 0.301, 14.98),
    ("Gemini 3.8 Flash", "claude-code", 0.303, 2.43), ("Gemini 3.8 Flash", "codex", 0.272, 3.56),
    ("Gemini 3.8 Flash", "pi", 0.270, 2.24), ("Gemini 3.8 Flash", "opencode", 0.261, 2.06),
    ("Gemini 3.8 Flash", "agy", 0.243, 2.68), ("Gemini 3.8 Flash", "openhands", 0.265, 3.20),
    ("Gemini 3.8 Flash", "hermes", 0.186, 2.26),
    ("Gemini 3.1 Pro", "claude-code", 0.135, 4.61), ("Gemini 3.1 Pro", "agy", 0.135, 2.70),
]
COLORS = {"Gemini 4 Neon": "#1a73e8", "Gemini 4 Carbon": "#188038",
          "Claude Opus 5.5": "#d93025", "Gemini 4 Hydrogen": "#e37400",
          "Gemini 3.8 Flash": "#9334e6", "Gemini 3.1 Pro": "#5f6368"}

fig, ax = plt.subplots(figsize=(9, 5.6))
for model in COLORS:
    pts = [(c, s) for (m, _h, s, c) in PUBLISHED if m == model]
    ax.scatter([c for c, _ in pts], [s for _, s in pts], color=COLORS[model],
               s=42, label=model, alpha=0.85, edgecolors="white", linewidths=0.6)
# Pareto frontier over all published points (max score at increasing cost)
front = []
best = -1
for c, s in sorted(((c, s) for (_m, _h, s, c) in PUBLISHED)):
    if s > best:
        front.append((c, s))
        best = s
fx, fy = zip(*front)
ax.plot(fx, fy, color="#111111", lw=1.6, ls="--", label="Published Pareto frontier")
ax.annotate("Neon + hermes\n0.599 · $13.01", (13.01, 0.599), textcoords="offset points",
            xytext=(18, 6), fontsize=8.5,
            arrowprops=dict(arrowstyle="->", color="#1a73e8"))
ax.annotate("Neon + agy\n0.591 · $8.84", (8.84, 0.591), textcoords="offset points",
            xytext=(18, -22), fontsize=8.5,
            arrowprops=dict(arrowstyle="->", color="#1a73e8"))
ax.annotate("Hydrogen + opencode\n0.501 · $3.64", (3.64, 0.501), textcoords="offset points",
            xytext=(12, -24), fontsize=8.5,
            arrowprops=dict(arrowstyle="->", color="#e37400"))
# Our target zone (projection, not a measurement)
ax.add_patch(plt.Rectangle((5.0, 0.59), 4.0, 0.045, facecolor="#1a73e8",
                           alpha=0.10, edgecolor="#1a73e8", ls="--"))
ax.text(7.0, 0.652, "OUR TARGET (projected, not measured):\nNeon, score ≥ 0.59 at ≤ $9/task",
        ha="center", fontsize=8.5, color="#1a73e8")
ax.axhline(0.138, color="#d93025", lw=1.2, ls=":")
ax.text(2.05, 0.148, "Stage-2 prize threshold: mean 0.138", fontsize=8.5, color="#d93025",
        ha="left")
ax.set_xscale("log")
ax.set_xlabel("Cost per task (USD, log scale — published dev leaderboard)")
ax.set_ylabel("Dev-set mean score (0–1, 29 tasks)")
ax.set_title("Score vs cost: published PLE dev leaderboard (1 Dec 2026)",
             fontsize=12, fontweight="bold")
ax.set_ylim(0.08, 0.68)
ax.grid(True, alpha=0.3)
ax.legend(fontsize=8.5, loc="lower right")
fig.tight_layout()
fig.savefig(os.path.join(OUT, "fig2-score-vs-cost.png"), dpi=200)
plt.close(fig)

# ---------------------------------------------------------------- fig 3
# Local-run failure breakdown (counts of observed events, not PLE scores).
labels = [
    "Caught by deterministic verifier:\nwrong number quoted (unit test)",
    "Caught by deterministic verifier:\ndeflection quoted 10x wrong (e2e)",
    "Caught by format checks:\nmissing deliverable (unit test)",
    "Caught by format checks:\nplaceholder text (unit test)",
    "Caught by format checks:\nempty CSV cell (unit test)",
    "Model ramble, number never\nstated (Gemini smoke test)",
    "Clean passes:\n3 e2e tasks + 1 good unit test",
]
counts = [1, 1, 1, 1, 1, 1, 4]
colors = ["#b7791f", "#b7791f", "#2b6cb0", "#2b6cb0", "#2b6cb0", "#d93025", "#188038"]
fig, ax = plt.subplots(figsize=(9.5, 5.4))
y = range(len(labels))
ax.barh(list(y), counts, color=colors, edgecolor="white")
ax.set_yticks(list(y))
ax.set_yticklabels(labels, fontsize=9)
ax.invert_yaxis()
ax.set_xlabel("Observed events in local runs (n = 10 checks)")
ax.set_title("Local failure breakdown — synthetic runs only, not PLE dev tasks",
             fontsize=12, fontweight="bold")
for i, c in enumerate(counts):
    ax.text(c + 0.08, i, str(c), va="center", fontsize=10, fontweight="bold")
ax.set_xlim(0, 4.8)
ax.grid(axis="x", alpha=0.3)
fig.tight_layout()
fig.savefig(os.path.join(OUT, "fig3-failure-breakdown.png"), dpi=200)
plt.close(fig)

print("figures written to", OUT)
for f in sorted(os.listdir(OUT)):
    print(" -", f, os.path.getsize(os.path.join(OUT, f)), "bytes")
