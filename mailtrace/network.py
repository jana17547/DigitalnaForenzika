"""Komunikaciona mreža (NetworkX).

Čvor = email adresa, grana = pošiljalac -> primalac.
Težina grane = broj poruka između te dve adrese.

Mreža je napravljena iz jednog sandučeta, pa sadrži samo poruke
koje je vlasnik poslao ili primio 

"""

import networkx as nx


def build_graph(df):
    graph = nx.DiGraph()
    for row in df.itertuples():
        if not row.from_address:
            continue
        for recipient in set(row.to + row.cc + row.bcc):
            if recipient == row.from_address:
                continue
            if graph.has_edge(row.from_address, recipient):
                graph[row.from_address][recipient]["weight"] += 1
            else:
                graph.add_edge(row.from_address, recipient, weight=1)
    return graph


def top_edges(graph, n=15):
    """Najjače veze (najviše poruka)."""
    edges = sorted(graph.edges(data="weight"), key=lambda e: e[2], reverse=True)
    return [{"pošiljalac": a, "primalac": b, "poruka": w} for a, b, w in edges[:n]]


def graph_summary(graph):
    return {
        "čvorova": graph.number_of_nodes(),
        "grana": graph.number_of_edges(),
        "gustina": round(nx.density(graph), 3),
        "recipročnost": round(nx.reciprocity(graph), 3) if graph.number_of_edges() else 0,
    }
