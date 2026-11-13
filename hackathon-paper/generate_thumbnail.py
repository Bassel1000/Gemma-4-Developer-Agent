"""Generate high-resolution Kaggle writeup thumbnail card for PRISM."""

import matplotlib.pyplot as plt
import matplotlib.patches as patches
from pathlib import Path

fig, ax = plt.subplots(figsize=(12, 6.75), dpi=300)
fig.patch.set_facecolor('#0B0F19')
ax.set_facecolor('#0B0F19')

# Bounding box limits
ax.set_xlim(0, 120)
ax.set_ylim(0, 67.5)
ax.axis('off')

# Title & Badges
ax.text(6, 59, "PRISM", fontsize=34, fontweight='black', color='#38BDF8', family='sans-serif')
ax.text(28, 59.5, "| Epistemic Agent Architecture for Quantized LLMs", fontsize=16, fontweight='bold', color='#E2E8F0', family='sans-serif')

ax.text(6, 54, "Solving the Graph Intelligence Fallacy & the Turn Bottleneck in Resource-Constrained Software Repair", 
        fontsize=13, color='#94A3B8', family='sans-serif')

# Horizontal accent rule
ax.plot([6, 114], [51, 51], color='#1E293B', lw=2)

# 4 Key Pillars / Flow Cards
cards = [
    ("1. Bounded Localization", 
     "Replaces noisy AST graph queries with\nstrict bounded `git grep -n -F` and `sed`.\nZero context pollution across 32k window.", 
     "#0284C7", 6, 22),
    ("2. Invariant Micro-Editing", 
     "Strict minimal causal slicing with native\n3-tier exact->flexible->regex fallback.\nEliminates FileEditError whitespace drift.", 
     "#0D9488", 33.5, 22),
    ("3. In-Situ Verification", 
     "Narrow keyword sub-selection (`pytest -k`).\nDiscards pre-existing fixture errors.\nZero buggy synthetic reproduction scripts.", 
     "#6366F1", 61, 22),
    ("4. Turn-Preserving Sampling", 
     "`thinking_budget: 1024` & stripped thoughts\n(`include_thoughts: false`). Preserves KV cache\n& unlocks 18+ turns inside 8-min cap.", 
     "#F59E0B", 88.5, 22)
]

for title, desc, border_color, x, y in cards:
    # Card background
    rect = patches.FancyBboxPatch((x, y), 25.5, 25, boxstyle="round,pad=1,rounding_size=2",
                                  facecolor='#111827', edgecolor=border_color, linewidth=2)
    ax.add_patch(rect)
    # Header badge
    ax.text(x + 1.5, y + 21, title, fontsize=12, fontweight='bold', color=border_color, family='sans-serif')
    # Description
    ax.text(x + 1.5, y + 15, desc, fontsize=9.5, color='#CBD5E1', family='sans-serif', va='top', linespacing=1.4)

# Flow arrows between cards
for ax_pos in [32, 59.5, 87]:
    ax.annotate('', xy=(ax_pos + 1.2, 34.5), xytext=(ax_pos - 0.8, 34.5),
                arrowprops=dict(arrowstyle="->", color="#475569", lw=2.5))

# Bottom metrics bar / Empirical Progression
bar_rect = patches.FancyBboxPatch((6, 4.5), 108, 13.5, boxstyle="round,pad=0.8,rounding_size=1.5",
                                  facecolor='#0F172A', edgecolor='#334155', linewidth=1.5)
ax.add_patch(bar_rect)

ax.text(9, 14, "EMPIRICAL SWE-GEMMA BENCHMARK PROGRESSION", fontsize=10.5, fontweight='black', color='#38BDF8', family='sans-serif')
ax.text(9, 9.5, "• Baseline (0.20): Heuristic action policy with budget caps", fontsize=9.5, color='#94A3B8', family='sans-serif')
ax.text(9, 6.5, "• PRISM-v1 (0.17): Graph bloat & synthetic mock traps", fontsize=9.5, color='#F87171', family='sans-serif')
ax.text(62, 9.5, "• PRISM-v2 (0.15): Schema pollution & 16k output latency bottleneck", fontsize=9.5, color='#F87171', family='sans-serif')
ax.text(62, 6.5, "• APEX / PRISM-Lean (0.18+): 6-tool registry + turn-preserving sampling", fontsize=9.5, color='#4ADE80', family='sans-serif')

# Tags / Badges in top right
badge_rect = patches.FancyBboxPatch((78, 57.5), 36, 6, boxstyle="round,pad=0.5,rounding_size=1",
                                    facecolor='#1E293B', edgecolor='#38BDF8', linewidth=1)
ax.add_patch(badge_rect)
ax.text(96, 60.5, "Gemma 4 31B W4A16 • SWE-Gemma", fontsize=10, fontweight='bold', color='#38BDF8', ha='center', va='center')

out_path = Path(__file__).resolve().parent / "thumbnail.png"
plt.tight_layout()
plt.savefig(out_path, dpi=300, bbox_inches='tight', facecolor=fig.get_facecolor(), edgecolor='none')
plt.close()
print("Saved thumbnail to:", out_path)
