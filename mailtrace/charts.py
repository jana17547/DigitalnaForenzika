"""Grafikoni - svaka funkcija prima tabelu iz stats.py i vraća Figure."""

import matplotlib

matplotlib.use("Agg")   # crtanje bez prozora (radi i u Streamlit-u)          

import matplotlib.pyplot as plt
import networkx as nx
import numpy as np

from .stats import WEEKDAYS

COLORS = {"poslato": "#2a78d6", "primljeno": "#eb6834"}


def bar_chart(table, title, xlabel):
    """Poslato/primljeno za svaku vrednost (sat, dan, mesec...)."""
    fig, ax = plt.subplots(figsize=(9, 3.8))
    table.plot.bar(ax=ax, color=[COLORS["poslato"], COLORS["primljeno"]], width=0.8)
    ax.set_title(title, loc="left")
    ax.set_xlabel(xlabel)
    ax.set_ylabel("broj poruka")
    ax.legend(title=None)
    ax.tick_params(axis="x", rotation=0)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    return fig


def domain_chart(table):
    fig, ax = plt.subplots(figsize=(9, 4))
    table[["poslato", "primljeno"]].iloc[::-1].plot.barh(
        ax=ax, stacked=True, color=[COLORS["poslato"], COLORS["primljeno"]])
    ax.set_title("Najčešći domeni korespondenata", loc="left")
    ax.set_xlabel("broj poruka")
    ax.set_ylabel("")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    return fig


def calendar_heatmap(daily, title="Kalendar aktivnosti"):
    """Kalendar u stilu GitHub-a: kolona = nedelja, red = dan u nedelji, boja = broj poruka."""
    first = daily.index[0]
    offset = first.weekday()                       # koliko polja je prazno u prvoj nedelji
    weeks = (offset + len(daily) + 6) // 7
    grid = np.full((7, weeks), np.nan)
    for i, value in enumerate(daily.values):
        position = offset + i
        grid[position % 7, position // 7] = value

    fig, ax = plt.subplots(figsize=(min(14, 2 + weeks * 0.35), 3))
    image = ax.imshow(grid, cmap="Blues", aspect="equal")
    ax.set_yticks(range(7), WEEKDAYS)

    # oznake meseci iznad kolona
    ticks, labels = [], []
    for i, day in enumerate(daily.index):
        if day.day == 1 or i == 0:
            ticks.append((offset + i) // 7)
            labels.append(day.strftime("%m.%Y"))
    ax.set_xticks(ticks, labels)
    ax.set_title(title, loc="left")
    fig.colorbar(image, ax=ax, label="poruka", shrink=0.8)
    fig.tight_layout()
    return fig


def network_chart(graph, owner_key, top=20):
    """Graf komunikacije: vlasnik i `top` kontakata sa najviše poruka."""
    strength = {}
    for a, b, w in graph.edges(data="weight"):
        for node in (a, b):
            if node != owner_key:
                strength[node] = strength.get(node, 0) + w
    keep = sorted(strength, key=strength.get, reverse=True)[:top] + [owner_key]
    sub = graph.subgraph(n for n in keep if n in graph)

    fig, ax = plt.subplots(figsize=(10, 8))
    positions = nx.spring_layout(sub, seed=1, weight=None)
    max_weight = max((w for _, _, w in sub.edges(data="weight")), default=1)
    widths = [0.5 + 4 * w / max_weight for _, _, w in sub.edges(data="weight")]
    colors = ["#0b0b0b" if n == owner_key else COLORS["poslato"] for n in sub.nodes]
    sizes = [900 if n == owner_key else 150 + 10 * strength.get(n, 0) ** 0.8 for n in sub.nodes]
    nx.draw_networkx_edges(sub, positions, ax=ax, width=widths, alpha=0.35, arrows=False)
    nx.draw_networkx_nodes(sub, positions, ax=ax, node_color=colors, node_size=sizes)
    nx.draw_networkx_labels(sub, positions, ax=ax, font_size=7,
                            labels={n: n.split("@")[0] for n in sub.nodes if n != owner_key})
    # natpis vlasnika belom bojom, da se vidi na crnom čvoru
    nx.draw_networkx_labels(sub, positions, ax=ax, font_size=7, font_color="white", font_weight="bold",
                            labels={owner_key: "VLASNIK"})
    ax.set_title(f"Graf komunikacije (vlasnik + {len(sub) - 1} kontakata)", loc="left")
    ax.axis("off")
    fig.tight_layout()
    return fig
