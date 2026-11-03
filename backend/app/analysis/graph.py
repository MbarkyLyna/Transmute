"""Dependency graph, communities and the JSON the UI (Cytoscape) consumes."""
import networkx as nx
from networkx.algorithms import community

from .cobol import Analysis


def build_graph(a: Analysis) -> nx.DiGraph:
    g = nx.DiGraph()
    for p in a.paragraphs:
        g.add_node(p.name, type="paragraph", unreachable=p.name not in a.reachable)
    for it in a.data_items:
        if it.pic:
            g.add_node(it.name, type="data", pic=it.pic)
    for p in a.paragraphs:
        for t in p.performs:
            g.add_edge(p.name, t, kind="perform")
        for c in p.calls:
            g.add_node(c, type="call")
            g.add_edge(p.name, c, kind="call")
        for c in p.copies:
            g.add_node(c, type="copy")
            g.add_edge(p.name, c, kind="copy")
        for t in p.gotos:
            g.add_edge(p.name, t, kind="goto")
        for f in p.files:
            g.add_node(f, type="file")
            g.add_edge(p.name, f, kind="io")
        for d in p.uses:
            if d in g:
                g.add_edge(p.name, d, kind="uses")
    return g


def communities(g: nx.DiGraph) -> dict[str, int]:
    if g.number_of_edges() == 0:
        return {n: i for i, n in enumerate(g.nodes)}
    groups = community.greedy_modularity_communities(g.to_undirected())
    return {n: i for i, grp in enumerate(groups) for n in grp}


def to_cytoscape(a: Analysis) -> dict:
    g = build_graph(a)
    comm = communities(g)
    nodes = [{"data": {"id": n, "label": n, "type": d["type"], "group": comm.get(n, 0),
                       "unreachable": d.get("unreachable", False), "pic": d.get("pic")}}
             for n, d in g.nodes(data=True)]
    edges = [{"data": {"id": f"{u}>{v}", "source": u, "target": v, "kind": d["kind"]}}
             for u, v, d in g.edges(data=True)]
    return {
        "program_id": a.program_id,
        "elements": nodes + edges,
        "unreachable": a.unreachable,
        "source_format": a.source_format,
        "files": [f.__dict__ for f in a.files],
        "data_items": [{"name": i.name, "pic": i.pic, "kind": i.kind, "ints": i.ints, "decs": i.decs, "usage": i.usage}
                       for i in a.data_items if i.pic],
        "rules": {p.name: p.rules for p in a.paragraphs if p.rules},
    }


def summary_text(a: Analysis) -> str:
    """Compact analysis handed to the LLM."""
    out = [f"PROGRAM-ID {a.program_id} ({a.source_format} format)", "Data items (name PIC kind ints decs signed usage):"]
    out += [f"  {i.name} {i.pic} {i.kind} ints={i.ints} decs={i.decs} signed={i.signed} usage={i.usage}{f" bytes={i.nbytes}" if i.nbytes else ""}"
            for i in a.data_items if i.pic]
    if a.files:
        out.append("Files (SELECT name -> external file, FILE STATUS var):")
        out += [f"  {f.name} -> {f.path} ({f.organization}) status={f.status_var}" for f in a.files]
    if a.risks:
        out.append("Constructs outside verified support: " + ", ".join(f"{k} x{v['count']} ({v['severity']})" for k, v in a.risks.items()))
    if a.unsupported:
        out.append(f"WARNING binary (COMP) fields not supported by cobol_rt: {a.unsupported}")
    if a.missing_copybooks:
        out.append(f"WARNING unresolved COPY books: {a.missing_copybooks}")
    out.append("Paragraphs in source order with PERFORM targets:")
    out += [f"  {p.name} -> performs {p.performs or '-'} gotos {p.gotos or '-'}"
            f"{' [terminates]' if p.terminates else ''}{' [ends with GO TO: no fall-through]' if p.ends_with_goto else ''}"
            for p in a.paragraphs]
    out.append(f"Unreachable paragraphs (do not translate): {a.unreachable or 'none'}")
    out.append("Business rules:")
    out += [f"  [{p.name}] {r}" for p in a.paragraphs for r in p.rules]
    return "\n".join(out)


def translation_units(a: Analysis) -> list[dict]:
    """Units of translation in dependency order, callees first.

    Graph: reachable paragraph -> paragraph it PERFORMs or GOes TO. Strongly connected components (GO TO loops,
    recursion) cannot be split, so each SCC is one unit. Units are ordered so every unit comes after all units
    it depends on ("wave" = longest chain of dependencies below it). Unreachable paragraphs are never translated.
    """
    order = [p.name for p in a.paragraphs if p.name in a.reachable]
    pos = {n: i for i, n in enumerate(order)}
    g = nx.DiGraph()
    g.add_nodes_from(order)
    for p in a.paragraphs:
        if p.name in a.reachable:
            for t in set(p.performs) | set(p.gotos):
                if t in a.reachable and t != p.name:
                    g.add_edge(p.name, t)
    cond = nx.condensation(g)
    wave: dict[int, int] = {}
    for n in reversed(list(nx.topological_sort(cond))):  # callees before callers
        wave[n] = 1 + max((wave[s] for s in cond.successors(n)), default=-1)
    comm = communities(build_graph(a))
    units = []
    for n in cond.nodes:
        members = sorted(cond.nodes[n]["members"], key=pos.get)
        deps = sorted({t for m in members for t in g.successors(m) if t not in members}, key=pos.get)
        cs = [comm.get(m, 0) for m in members]
        units.append({"paragraphs": members, "depends_on": deps, "wave": wave[n], "community": max(set(cs), key=cs.count)})
    units.sort(key=lambda u: (u["wave"], pos[u["paragraphs"][0]]))
    for i, u in enumerate(units, 1):
        u["id"] = f"U{i}"
    return units
