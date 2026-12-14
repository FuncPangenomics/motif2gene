"""Plotly charts for Motif_Instance_Neighbors_Report.csv.

Pure functions (DataFrame in, plotly Figure out) so they can be tested without Streamlit.

  locus_figure      genome-browser style view of ONE region location: the motif instances
                    and the closest gene in each of the 4 strand/direction slots
  slot_heatmap      motif x slot: how often each slot holds the nearest gene
  distance_chart    distance from each instance to its nearest gene, per motif
  top_genes_chart   genes that are nearest to the most motif instances
"""
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

SLOT_ORDER = ["Same_Up", "Same_Down", "Opp_Up", "Opp_Down"]
SLOT_LABEL = {
    "Same_Up": "Same strand, upstream",
    "Same_Down": "Same strand, downstream",
    "Opp_Up": "Opposite strand, upstream",
    "Opp_Down": "Opposite strand, downstream",
}
_PALETTE = px.colors.qualitative.Safe + px.colors.qualitative.Bold + px.colors.qualitative.Pastel
_NUMERIC = ["Location_Index", "Location_Count", "Site_Local_Start", "Site_Local_End", "Pvalue", "Qvalue",
            "Instance_Start", "Instance_Start_1based", "Instance_End"]
for _s in SLOT_ORDER:
    _NUMERIC += [f"{_s}_Start", f"{_s}_Start_1based", f"{_s}_End", f"{_s}_Distance_bp", f"{_s}_Rank"]

_LAYOUT = dict(plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
               margin=dict(l=10, r=10, t=45, b=25))


def load_instances(path_or_df) -> pd.DataFrame:
    """Read the report and convert the numeric columns. Adds Motif_Label and Nearest_* columns."""
    df = path_or_df.copy() if isinstance(path_or_df, pd.DataFrame) else pd.read_csv(
        path_or_df, dtype=str, keep_default_na=False)
    for col in _NUMERIC:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    first_tf = df["TOMTOM_TF_Matches"].astype(str).str.split(",").str[0].str.strip()
    label = df["Motif_Name"].astype(str)
    has_tf = (df["Source"] == "MEME") & (first_tf != "")
    label = label.where(~has_tf, label + " (" + first_tf + ")")
    df["Motif_Label"] = label
    slot = df["Rank1_Slot"].astype(str)
    df["Nearest_Gene_Slot"] = slot
    df["Nearest_Distance_bp"] = [
        row.get(f"{s}_Distance_bp") if s in SLOT_ORDER else float("nan")
        for s, row in zip(slot, df.to_dict("records"))
    ]
    return df


def _colors(labels) -> dict:
    return {lab: _PALETTE[i % len(_PALETTE)] for i, lab in enumerate(sorted(set(labels)))}


# ---------------------------------------------------------------------------
# 1. Locus view
# ---------------------------------------------------------------------------

def locus_figure(df: pd.DataFrame, region_id: str, location_index: int = 1) -> go.Figure:
    """Motif instances of one region location and their closest genes in the 4 slots."""
    sub = df[(df["Region_ID"] == region_id) & (df["Location_Index"] == location_index)]
    fig = go.Figure()
    if sub.empty:
        fig.update_layout(title="No motif instances for this region/location", height=200, **_LAYOUT)
        return fig

    # one lane per motif (ordered by position), then the four gene slots
    motif_lanes = list(sub.groupby("Motif_Label")["Instance_Start"].min().sort_values().index)
    lanes = motif_lanes + [SLOT_LABEL[s] for s in SLOT_ORDER]
    ypos = {name: len(lanes) - i for i, name in enumerate(lanes)}  # first lane on top
    colors = _colors(sub["Motif_Label"])

    # genes per slot (one box per distinct gene; keep the closest rank/distance)
    genes = {}
    for _, r in sub.iterrows():
        for s in SLOT_ORDER:
            g = r.get(f"{s}_Gene")
            if not isinstance(g, str) or not g:
                continue
            key = (s, g)
            dist = r.get(f"{s}_Distance_bp")
            cand = (abs(dist) if pd.notna(dist) else 1e12, r.get(f"{s}_Rank"), dist)
            if key not in genes or cand[0] < genes[key]["abs"]:
                genes[key] = {
                    "abs": cand[0], "rank": cand[1], "dist": dist,
                    "start": r[f"{s}_Start_1based"], "end": r[f"{s}_End"],
                    "strand": r.get(f"{s}_Strand"), "overlap": r.get(f"{s}_Overlap"),
                }

    inst_start = sub["Instance_Start_1based"].min()
    inst_end = sub["Instance_End"].max()
    xs = [inst_start, inst_end] + [g["start"] for g in genes.values()] + [g["end"] for g in genes.values()]
    x0, x1 = min(xs), max(xs)
    span = max(x1 - x0, 1)
    pad = span * 0.04
    min_w = span * 0.004  # keep tiny instances visible
    inst_mid = float(((sub["Instance_Start_1based"] + sub["Instance_End"]) / 2).mean())

    # span covered by the motif instances
    fig.add_vrect(x0=inst_start - 1, x1=inst_end, fillcolor="rgba(102,126,234,0.12)", line_width=0,
                  layer="below")

    h = 0.28
    for name in lanes:
        fig.add_hline(y=ypos[name], line_width=1, line_color="rgba(150,150,150,0.25)", layer="below")

    # genes
    for (slot, gene), g in genes.items():
        y = ypos[SLOT_LABEL[slot]]
        is_top = g["rank"] == 1
        fig.add_shape(type="rect", x0=g["start"], x1=g["end"], y0=y - h, y1=y + h,
                      line=dict(color="#222" if is_top else "#888", width=2 if is_top else 1),
                      fillcolor="rgba(255,193,7,0.55)" if is_top else "rgba(190,190,190,0.45)")
        arrow = "▶" if g["strand"] == "+" else "◀"
        label = f"{gene} {arrow}" + (f"  #{int(g['rank'])}" if pd.notna(g["rank"]) else "")
        if g["overlap"] == "Yes":
            label += "  (overlaps)"
        elif pd.notna(g["dist"]):
            label += f"  ({int(g['dist']):+,} bp)"
        # narrow boxes: put the label beside the box, towards the middle of the plot
        wide = (g["end"] - g["start"]) > 0.3 * span
        if wide:
            tx, tpos = (g["start"] + g["end"]) / 2, "middle center"
        elif (g["start"] + g["end"]) / 2 > x0 + span / 2:
            tx, tpos = g["start"], "middle left"
        else:
            tx, tpos = g["end"], "middle right"
        if is_top:  # dotted connector from the instances to the nearest edge of the nearest gene
            edge = g["start"] if g["start"] > inst_mid else (g["end"] if g["end"] < inst_mid else inst_mid)
            fig.add_trace(go.Scatter(
                x=[inst_mid, edge], y=[ypos[motif_lanes[-1]] - h, y + h], mode="lines",
                line=dict(color="#444", width=1.2, dash="dot"), showlegend=False, hoverinfo="skip"))
        fig.add_trace(go.Scatter(
            x=[tx], y=[y], mode="text", text=[label],
            textposition=tpos, showlegend=False,
            hovertemplate=(f"<b>{gene}</b> ({g['strand']} strand)<br>{SLOT_LABEL[slot]}<br>"
                           f"{int(g['start']):,}-{int(g['end']):,}<br>"
                           f"distance {int(g['dist']) if pd.notna(g['dist']) else 'n/a'} bp, "
                           f"rank {int(g['rank']) if pd.notna(g['rank']) else 'n/a'}, "
                           f"overlap {g['overlap']}<extra></extra>")))

    # instances
    seen = set()
    for _, r in sub.sort_values("Instance_Start").iterrows():
        lab = r["Motif_Label"]
        y_inst = ypos[lab]
        s, e = r["Instance_Start_1based"], r["Instance_End"]
        if e - s < min_w:
            mid = (s + e) / 2
            s, e = mid - min_w / 2, mid + min_w / 2
        arrow = "▶" if r["Instance_Strand"] == "+" else ("◀" if r["Instance_Strand"] == "-" else "")
        qv = f", q={r['Qvalue']:.2g}" if pd.notna(r.get("Qvalue")) else ""
        fig.add_trace(go.Scatter(
            x=[s, e, e, s, s], y=[y_inst - h, y_inst - h, y_inst + h, y_inst + h, y_inst - h],
            fill="toself", mode="lines", line=dict(color="#222", width=1),
            fillcolor=colors[lab], name=lab, legendgroup=lab, showlegend=lab not in seen,
            hovertemplate=(f"<b>{lab}</b> {arrow}<br>{r['Source']}, strand {r['Instance_Strand']}<br>"
                           f"{int(r['Instance_Start_1based']):,}-{int(r['Instance_End']):,}<br>"
                           f"local {int(r['Site_Local_Start'])}-{int(r['Site_Local_End'])}, "
                           f"p={r['Pvalue']:.2g}{qv}<br>nearest: {r['Rank1_Gene']} "
                           f"({r['Rank1_Slot']})<extra></extra>")))
        # direction marker at the instance centre (right = + strand, left = - strand)
        fig.add_trace(go.Scatter(
            x=[(r["Instance_Start_1based"] + r["Instance_End"]) / 2], y=[y_inst], mode="markers",
            marker=dict(symbol="triangle-right" if r["Instance_Strand"] == "+" else "triangle-left",
                        size=12, color=colors[lab], line=dict(color="#222", width=1)),
            legendgroup=lab, showlegend=False, hoverinfo="skip"))
        seen.add(lab)

    chrom = sub["Instance_Chrom_Name"].iloc[0]
    n_loc = int(sub["Location_Count"].iloc[0]) if pd.notna(sub["Location_Count"].iloc[0]) else 1
    fig.update_layout(
        title=f"{region_id} — {chrom}, location {int(location_index)} of {n_loc}   "
              "(yellow = nearest of the four, #n = rank)",
        height=130 + 58 * len(lanes),
        xaxis=dict(title=f"{chrom} position (bp, 1-based)", range=[x0 - pad, x1 + pad],
                   tickformat=",d", showgrid=True, gridcolor="rgba(150,150,150,0.2)"),
        yaxis=dict(tickmode="array", tickvals=[ypos[n] for n in lanes], ticktext=[n if len(n) <= 30 else n[:28] + "…" for n in lanes],
                   range=[0.4, len(lanes) + 0.6], showgrid=False, zeroline=False),
        showlegend=False, **_LAYOUT)
    fig.update_layout(margin=dict(l=10, r=10, t=45, b=25))
    return fig


# ---------------------------------------------------------------------------
# 2-4. Summary charts
# ---------------------------------------------------------------------------

def slot_heatmap(df: pd.DataFrame) -> go.Figure:
    d = df[df["Nearest_Gene_Slot"].isin(SLOT_ORDER)]
    fig = go.Figure()
    if d.empty:
        fig.update_layout(title="No instances with a nearest gene", height=200, **_LAYOUT)
        return fig
    tab = pd.crosstab(d["Motif_Label"], d["Nearest_Gene_Slot"]).reindex(columns=SLOT_ORDER, fill_value=0)
    tab = tab.loc[tab.sum(axis=1).sort_values(ascending=False).index]
    pct = tab.div(tab.sum(axis=1), axis=0) * 100
    fig = go.Figure(go.Heatmap(
        z=pct.values, x=[SLOT_LABEL[c] for c in tab.columns], y=list(tab.index),
        text=tab.values, texttemplate="%{text}", colorscale="Viridis", zmin=0, zmax=100,
        colorbar=dict(title="% of motif's<br>instances"),
        hovertemplate="%{y}<br>%{x}<br>%{text} instances (%{z:.0f}%)<extra></extra>"))
    fig.update_layout(title="Which strand/direction slot holds the nearest gene (counts in cells)",
                      height=max(320, 28 * len(tab) + 130), yaxis=dict(autorange="reversed"), **_LAYOUT)
    return fig


def distance_chart(df: pd.DataFrame, max_abs_bp: int | None = None) -> go.Figure:
    d = df[df["Nearest_Distance_bp"].notna()].copy()
    if max_abs_bp:
        d = d[d["Nearest_Distance_bp"].abs() <= max_abs_bp]
    if d.empty:
        fig = go.Figure()
        fig.update_layout(title="No distances to plot", height=200, **_LAYOUT)
        return fig
    order = d.groupby("Motif_Label")["Nearest_Distance_bp"].median().abs().sort_values().index.tolist()
    fig = px.box(d, x="Nearest_Distance_bp", y="Motif_Label", color="Motif_Label", points="all",
                 category_orders={"Motif_Label": order}, color_discrete_map=_colors(d["Motif_Label"]),
                 hover_data=["Region_ID", "Rank1_Gene", "Nearest_Gene_Slot", "Instance_Strand"],
                 labels={"Nearest_Distance_bp": "Signed distance to nearest gene (bp; <0 upstream, >0 downstream, 0 overlap)",
                         "Motif_Label": ""})
    fig.add_vline(x=0, line_dash="dot", line_color="#888")
    fig.update_layout(title="Distance from each motif instance to its nearest gene",
                      height=max(340, 34 * len(order) + 140), showlegend=False, **_LAYOUT)
    return fig


def top_genes_chart(df: pd.DataFrame, top_n: int = 20) -> go.Figure:
    d = df[df["Rank1_Gene"].astype(str) != ""]
    if d.empty:
        fig = go.Figure()
        fig.update_layout(title="No nearest genes", height=200, **_LAYOUT)
        return fig
    counts = d.groupby("Rank1_Gene").size().sort_values(ascending=False).head(top_n)
    d = d[d["Rank1_Gene"].isin(counts.index)]
    tab = d.groupby(["Rank1_Gene", "Motif_Label"]).size().reset_index(name="Instances")
    fig = px.bar(tab, x="Instances", y="Rank1_Gene", color="Motif_Label", orientation="h",
                 category_orders={"Rank1_Gene": counts.index.tolist()[::-1]},
                 color_discrete_map=_colors(tab["Motif_Label"]),
                 labels={"Rank1_Gene": "Nearest gene", "Motif_Label": "Motif"})
    fig.update_layout(title=f"Genes nearest to the most motif instances (top {len(counts)})",
                      height=max(380, 26 * len(counts) + 120), **_LAYOUT)
    return fig
