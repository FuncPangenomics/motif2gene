#!/usr/bin/env python3
"""
Motif2Gene -- Streamlit Web UI (v3).

Launch with:  streamlit run app.py --server.address=0.0.0.0
"""
import io
import os
import shutil
import tempfile
import uuid
import zipfile

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import networkx as nx

from motif2gene.pipeline_config import PipelineConfig
from motif2gene.pipeline_core import run_pipeline, collect_summary_from_dir
from motif2gene.llm_literature import (
    generate_literature_report,
    load_existing_literature_report,
    load_citation_verification,
)
from motif2gene.reference_store import (
    list_references, get_reference, save_reference, delete_reference,
    YEAST_CHROM_MAPPING,
    list_jaspar_dbs, save_jaspar_db, delete_jaspar_db,
)

# ---------------------------------------------------------------------------
PERSISTENT_OUTPUT = os.environ.get("PIPELINE_OUTPUT", "/app/output")
os.makedirs(PERSISTENT_OUTPUT, exist_ok=True)

# ---------------------------------------------------------------------------
# CSS
# ---------------------------------------------------------------------------
CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
html, body, [class*="css"] { font-family: 'Inter', sans-serif; }

/* ---- Tighter layout ---- */
.block-container {
    max-width: 960px; padding-top: 0.5rem;
    padding-left: 1.5rem; padding-right: 1.5rem;
}
section.main > div { max-width: 960px; margin: 0 auto; }
h1, h2, h3, .stSubheader { margin-top: 0.3rem !important; }
.stDivider { margin-top: 0.4rem !important; margin-bottom: 0.4rem !important; }

/* ---- Header banner ---- */
.app-header {
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    padding: 1rem 1.5rem; border-radius: 10px; color: #fff;
    margin-bottom: 0.5rem;
}
.app-header h1 { color: #fff; font-size: 1.5rem; margin: 0; }
.app-header p  { color: rgba(255,255,255,.8); margin: .2rem 0 0; font-size: .85rem; }

/* ---- Status badge ---- */
.status-badge {
    display: inline-block; padding: 3px 10px; border-radius: 20px;
    font-size: .78rem; font-weight: 600; letter-spacing: .3px;
}
.status-ok   { background: #d4edda; color: #155724; }
.status-none { background: #e2e3e5; color: #636c72; }

/* ---- Metric cards ---- */
.metric-row { display: flex; gap: .6rem; margin: .5rem 0; }
.metric-card {
    flex: 1; padding: .75rem .5rem; border-radius: 10px; text-align: center;
    color: #fff; box-shadow: 0 4px 14px rgba(0,0,0,.08);
}
.metric-card .value { font-size: 1.6rem; font-weight: 700; }
.metric-card .label { font-size: .78rem; opacity: .9; margin-top: .15rem; }
.mc-purple { background: linear-gradient(135deg,#667eea,#764ba2); }
.mc-teal   { background: linear-gradient(135deg,#11998e,#38ef7d); }
.mc-orange { background: linear-gradient(135deg,#f7971e,#ffd200); }
.mc-pink   { background: linear-gradient(135deg,#ee0979,#ff6a00); }

/* ---- Pipeline steps ---- */
.step-row { display:flex; align-items:center; gap:.55rem; padding:.3rem 0; }
.step-icon {
    width:28px; height:28px; border-radius:50%; display:flex;
    align-items:center; justify-content:center; font-size:.8rem; flex-shrink:0;
}
.step-pending .step-icon  { background:#e0e0e0; color:#999; }
.step-running .step-icon  { background:#667eea; color:#fff; animation:pulse 1.2s infinite; }
.step-done    .step-icon  { background:#38ef7d; color:#fff; }
.step-failed  .step-icon  { background:#ee0979; color:#fff; }
.step-label { font-size:.85rem; }
.step-pending .step-label { color:#999; }
.step-running .step-label { color:#667eea; font-weight:600; }
.step-done    .step-label { color:#2d8a56; }
.step-failed  .step-label { color:#ee0979; font-weight:600; }
@keyframes pulse {
    0%{box-shadow:0 0 0 0 rgba(102,126,234,.5)}
    70%{box-shadow:0 0 0 10px rgba(102,126,234,0)}
    100%{box-shadow:0 0 0 0 rgba(102,126,234,0)}
}

/* ---- Sidebar ---- */
section[data-testid="stSidebar"] {
    background: linear-gradient(180deg,#f8f9fc 0%,#eef1f7 100%);
}
section[data-testid="stSidebar"] .stMarkdown h3 {
    font-size: 1rem; margin-bottom: .2rem;
}

/* ---- Tabs ---- */
.stTabs [data-baseweb="tab-list"] { gap:6px; }
.stTabs [data-baseweb="tab"] {
    height:38px; border-radius:8px 8px 0 0; padding:0 16px; font-weight:600;
}

/* ---- Progress ---- */
.stProgress > div > div > div > div { background: linear-gradient(90deg,#667eea,#764ba2); }

/* ---- Reduce subheader top gaps ---- */
.stTabs [data-baseweb="tab-panel"] { padding-top: 0.5rem; }
div[data-testid="stVerticalBlock"] > div:has(> .stSubheader) { margin-top: 0; }

/* ---- Run summary card ---- */
.run-summary {
    background: linear-gradient(135deg, #f0f4ff 0%, #faf5ff 100%);
    border: 1px solid #e0e7ff; border-radius: 12px;
    padding: 1rem 1.25rem; margin-bottom: .75rem;
}
.run-summary h4 {
    margin: 0 0 .5rem 0; font-size: 1rem; color: #4338ca;
}
.summary-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
    gap: .5rem;
}
.summary-item {
    background: #fff; border-radius: 8px; padding: .5rem .75rem;
    border-left: 3px solid #667eea;
}
.summary-item .si-value { font-size: 1.1rem; font-weight: 700; color: #1e1b4b; }
.summary-item .si-label { font-size: .75rem; color: #6b7280; margin-top: .1rem; }
.summary-item.si-green  { border-left-color: #38ef7d; }
.summary-item.si-orange { border-left-color: #f59e0b; }
.summary-item.si-pink   { border-left-color: #ec4899; }
.summary-item.si-purple { border-left-color: #8b5cf6; }
.summary-genes {
    margin-top: .5rem; font-size: .82rem; color: #374151;
}
.summary-genes code {
    background: #ede9fe; padding: 1px 6px; border-radius: 4px;
    font-size: .78rem; color: #5b21b6;
}

/* Hide file_uploader dropzone subtext (includes per-file size limit + extensions; limit is in .streamlit/config.toml). */
[data-testid="stFileUploader"] [data-testid="stFileUploaderDropzoneInstructions"] {
    display: none !important;
}
</style>
"""

# ---------------------------------------------------------------------------
# Pipeline step definitions
# ---------------------------------------------------------------------------
STEPS_FULL   = [("📋","GFF → BED"),("🧭","Bowtie2 align"),("📄","SAM → BED"),
                ("📍","Alt. locations"),
                ("🔍","Nearest genes"),("↕️","Strand neighbors"),("🔬","FIMO known motifs"),
                ("🧬","MEME motifs"),("🎯","TOMTOM TFs"),
                ("🔗","Integrate"),("🗺️","Map TF→genes"),("📊","Final CSV")]
STEPS_SKIP   = [s for i,s in enumerate(STEPS_FULL) if i not in (7,8)]
STEPS_REPORT = STEPS_FULL[9:]

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _list_runs():
    runs = []
    if os.path.isdir(PERSISTENT_OUTPUT):
        for n in sorted(os.listdir(PERSISTENT_OUTPUT)):
            fp = os.path.join(PERSISTENT_OUTPUT, n)
            if os.path.isdir(fp):
                runs.append((n, fp))
    return runs

def _find_in_run(d, *fns):
    for r, _, fs in os.walk(d):
        for fn in fns:
            if fn in fs:
                return os.path.join(r, fn)
    return None

def _run_files(p):
    out = []
    for r, _, fs in os.walk(p):
        for f in fs:
            ap = os.path.join(r, f)
            out.append((os.path.relpath(ap, p), ap, os.path.getsize(ap)/1024))
    out.sort()
    return out

def _zip(p):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for r, _, fs in os.walk(p):
            for f in fs:
                a = os.path.join(r, f)
                z.write(a, os.path.relpath(a, p))
    b.seek(0)
    return b

def _mime(f):
    return {".csv":"text/csv",".tsv":"text/tab-separated-values",
            ".txt":"text/plain",".bed":"text/plain",".sam":"text/plain",
            ".gff":"text/plain",".xml":"application/xml",".html":"text/html",
            ".png":"image/png",".eps":"application/postscript",
            }.get(os.path.splitext(f)[1].lower(),"application/octet-stream")

def _save(up, d):
    if up is None: return None
    p = os.path.join(d, up.name)
    with open(p, "wb") as f: f.write(up.getbuffer())
    return p

def _load_csv(p):
    c = os.path.join(p, "TF_Closest_Genes_Report.csv")
    if os.path.isfile(c):
        df = pd.read_csv(c)
        return df if not df.empty else None
    return None

def _motif_logos(p):
    d = os.path.join(p, "meme_output")
    if not os.path.isdir(d): return []
    return [(f, os.path.join(d, f)) for f in sorted(os.listdir(d))
            if f.startswith("logo") and f.endswith(".png")]

def _tomtom_df(p):
    t = os.path.join(p, "tomtom_output", "tomtom.tsv")
    if not os.path.isfile(t): return None
    rows = []
    with open(t) as f:
        h = f.readline()
        if not h.startswith("Query_ID"): return None
        for l in f:
            if l.startswith("#") or not l.strip(): continue
            c = l.strip().split("\t")
            if len(c)>=6:
                rows.append({"Query_Motif":c[0],"Target_TF":c[1],
                             "p_value":float(c[3]),"E_value":float(c[4]),"q_value":float(c[5])})
    return pd.DataFrame(rows) if rows else None


def _load_summary(run_path, run_name=""):
    """Load run_summary.json if available, otherwise regenerate from outputs."""
    import json
    sp = os.path.join(run_path, "run_summary.json")
    if os.path.isfile(sp):
        with open(sp, "r", encoding="utf-8") as f:
            return json.load(f)
    # Fallback: generate on-the-fly for older runs
    return collect_summary_from_dir(run_path, analysis_name=run_name)


def _summary_html(s):
    """Render a pipeline run summary as an HTML card."""
    name = s.get("analysis_name", "")
    items = []

    # Alignment stats
    total = s.get("total_input_regions")
    aligned = s.get("aligned_regions")
    apct = s.get("alignment_pct")
    if aligned is not None:
        if total:
            items.append(
                f'<div class="summary-item">'
                f'<div class="si-value">{aligned}/{total} ({apct}%)</div>'
                f'<div class="si-label">Regions aligned</div></div>'
            )
        else:
            items.append(
                f'<div class="summary-item">'
                f'<div class="si-value">{aligned}</div>'
                f'<div class="si-label">Regions aligned</div></div>'
            )

    # Gene overlap
    with_overlap = s.get("regions_with_overlap")
    gopct = s.get("gene_overlap_pct")
    if with_overlap is not None and aligned:
        items.append(
            f'<div class="summary-item si-green">'
            f'<div class="si-value">{with_overlap} ({gopct}%)</div>'
            f'<div class="si-label">Regions overlap genes</div></div>'
        )
    elif with_overlap is not None:
        items.append(
            f'<div class="summary-item si-green">'
            f'<div class="si-value">{with_overlap}</div>'
            f'<div class="si-label">Regions overlap genes</div></div>'
        )

    # Regions with nearest gene mapped
    with_gene = s.get("regions_with_gene")
    if with_gene is not None:
        items.append(
            f'<div class="summary-item si-orange">'
            f'<div class="si-value">{with_gene}</div>'
            f'<div class="si-label">Regions mapped to nearest gene</div></div>'
        )

    # Motifs & TFs
    motifs = s.get("motifs_discovered")
    tfs = s.get("tf_matches")
    if motifs is not None and tfs is not None:
        items.append(
            f'<div class="summary-item si-pink">'
            f'<div class="si-value">{motifs} motifs; {tfs} TFs</div>'
            f'<div class="si-label">MEME motifs / TOMTOM TF matches</div></div>'
        )
    elif motifs is not None:
        items.append(
            f'<div class="summary-item si-pink">'
            f'<div class="si-value">{motifs}</div>'
            f'<div class="si-label">Motifs discovered (MEME)</div></div>'
        )

    if not items:
        return ""

    top_genes = s.get("top_genes", [])
    genes_html = ""
    if top_genes:
        gene_tags = " ".join(f"<code>{g}</code>" for g in top_genes)
        genes_html = f'<div class="summary-genes">Top genes: {gene_tags}</div>'

    return (
        f'<div class="run-summary">'
        f'<h4>📋 Summary ({name})</h4>'
        f'<div class="summary-grid">{"".join(items)}</div>'
        f'{genes_html}</div>'
    )


# ---------------------------------------------------------------------------
# Chart builders
# ---------------------------------------------------------------------------
def _chart_tf(df):
    tc = df.groupby("TF_Name")["Gene"].nunique().sort_values(ascending=True).tail(20)
    fig = px.bar(x=tc.values, y=tc.index, orientation="h",
                 labels={"x":"Genes","y":"TF"}, color=tc.values,
                 color_continuous_scale="Viridis")
    fig.update_layout(title="Top TFs by Gene Count",
        height=max(380, len(tc)*26), showlegend=False, coloraxis_showscale=False,
        margin=dict(l=10,r=10,t=45,b=25),
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
    fig.update_traces(marker_line_width=0)
    return fig

def _chart_gene(df):
    gc = df.groupby("Gene")["TF_Name"].nunique().sort_values(ascending=True).tail(20)
    fig = px.bar(x=gc.values, y=gc.index, orientation="h",
                 labels={"x":"TFs","y":"Gene"}, color=gc.values,
                 color_continuous_scale="Magma")
    fig.update_layout(title="Top Genes by TF Count",
        height=max(380, len(gc)*26), showlegend=False, coloraxis_showscale=False,
        margin=dict(l=10,r=10,t=45,b=25),
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
    fig.update_traces(marker_line_width=0)
    return fig

def _chart_hist(df):
    fig = px.histogram(df, x="Region_Count", nbins=20,
        labels={"Region_Count":"Region Count","count":"Frequency"},
        color_discrete_sequence=["#667eea"])
    fig.update_layout(title="Region Count Distribution", height=320,
        margin=dict(l=10,r=10,t=45,b=25),
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
    return fig

def _chart_network(df):
    top = df.groupby("TF_Name")["Gene"].nunique().nlargest(15).index.tolist()
    sub = df[df["TF_Name"].isin(top)]
    G = nx.Graph()
    for _, r in sub.iterrows():
        tf, gn = r["TF_Name"], r["Gene"]
        if not G.has_node(tf): G.add_node(tf, t="tf")
        if not G.has_node(gn): G.add_node(gn, t="gene")
        if G.has_edge(tf, gn): G[tf][gn]["w"] += r.get("Region_Count",1)
        else: G.add_edge(tf, gn, w=r.get("Region_Count",1))
    if not G.nodes: return None
    pos = nx.spring_layout(G, k=2.5, iterations=60, seed=42)
    ex, ey = [], []
    for a, b in G.edges():
        x0,y0 = pos[a]; x1,y1 = pos[b]
        ex += [x0,x1,None]; ey += [y0,y1,None]
    et = go.Scatter(x=ex,y=ey,mode="lines",line=dict(width=.7,color="#c0c0c0"),hoverinfo="none")
    tf_n = [n for n in G if G.nodes[n]["t"]=="tf"]
    gn_n = [n for n in G if G.nodes[n]["t"]=="gene"]
    tft = go.Scatter(x=[pos[n][0] for n in tf_n],y=[pos[n][1] for n in tf_n],
        mode="markers+text", text=tf_n, textposition="top center",
        textfont=dict(size=9,color="#333"),
        marker=dict(size=[max(14,G.degree(n)*4) for n in tf_n],
                    color="#667eea",line=dict(width=2,color="#fff")),
        hovertext=[f"<b>{n}</b><br>{G.degree(n)} genes" for n in tf_n],
        hoverinfo="text", name="TFs")
    gnt = go.Scatter(x=[pos[n][0] for n in gn_n],y=[pos[n][1] for n in gn_n],
        mode="markers",
        marker=dict(size=[max(7,G.degree(n)*3) for n in gn_n],
                    color="#38ef7d",symbol="diamond",line=dict(width=1,color="#fff")),
        hovertext=[f"<b>{n}</b><br>{G.degree(n)} TFs" for n in gn_n],
        hoverinfo="text", name="Genes")
    fig = go.Figure([et,gnt,tft])
    fig.update_layout(title="TF–Gene Network (top 15 TFs)", showlegend=True,
        height=560, hovermode="closest",
        margin=dict(l=0,r=0,t=45,b=0),
        xaxis=dict(showgrid=False,zeroline=False,showticklabels=False),
        yaxis=dict(showgrid=False,zeroline=False,showticklabels=False),
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
        legend=dict(orientation="h",yanchor="bottom",y=1.02,xanchor="right",x=1))
    return fig

def _metric_html(df):
    nt = df["TF_Name"].nunique() if "TF_Name" in df.columns else df["TF_ID"].nunique()
    ng = df["Gene"].nunique()
    np_ = len(df)
    nr = int(df["Region_Count"].sum()) if "Region_Count" in df.columns else np_
    return (
        '<div class="metric-row">'
        f'<div class="metric-card mc-purple"><div class="value">{nt}</div><div class="label">Transcription Factors</div></div>'
        f'<div class="metric-card mc-teal"><div class="value">{ng}</div><div class="label">Unique Genes</div></div>'
        f'<div class="metric-card mc-orange"><div class="value">{np_}</div><div class="label">TF–Gene Pairs</div></div>'
        f'<div class="metric-card mc-pink"><div class="value">{nr}</div><div class="label">Total Regions</div></div>'
        '</div>'
    )

_STRAND_SLOTS = [
    ("Same_Up", "Same strand, upstream"),
    ("Same_Down", "Same strand, downstream"),
    ("Opp_Up", "Opposite strand, upstream"),
    ("Opp_Down", "Opposite strand, downstream"),
]


def _compact_strand_view(df):
    """One cell per slot: GENE | distance | rank. Keeps the table readable."""
    out = pd.DataFrame(index=df.index)
    for col in ("Source", "Motif_Name", "Motif_ID", "TOMTOM_TF_Matches", "Region_ID",
                "Region_Chrom_Name", "Region_Start_1based", "Region_End",
                "Instance_Chrom_Name", "Instance_Start_1based", "Instance_End", "Instance_Strand",
                "Site_Local_Start", "Site_Local_End", "Pvalue", "Qvalue",
                "Location_Index", "Location_Count", "Motifs_Found", "TF_Name",
                "Genomic_Start", "Genomic_End"):
        if col in df.columns:
            out[col] = df[col]
    for slot, _label in _STRAND_SLOTS:
        gene, dist, rank = f"{slot}_Gene", f"{slot}_Distance_bp", f"{slot}_Rank"
        if gene not in df.columns:
            continue

        def _cell(r, gene=gene, dist=dist, rank=rank):
            if not str(r[gene]).strip() or str(r[gene]) == "nan":
                return ""
            return f"{r[gene]} | {r[dist]} bp | #{r[rank]}"
        out[slot] = df.apply(_cell, axis=1)
    for col in ("Rank1_Slot", "Rank1_Gene"):
        if col in df.columns:
            out[col] = df[col]
    return out


def _render_strand_neighbors(run_path, key_prefix="res"):
    """Show the 4 strand-aware gene records per region (MEME/TOMTOM and FIMO)."""
    import glob
    region_csv = os.path.join(run_path, "Region_Strand_Neighbors_Report.csv")
    fimo_csvs = sorted(glob.glob(os.path.join(run_path, "FIMO_*_Hit_Level_Report.csv")))
    sources = {}
    if os.path.isfile(region_csv):
        sources["MEME / TOMTOM regions"] = region_csv
    instance_csv = os.path.join(run_path, "Motif_Instance_Neighbors_Report.csv")
    if os.path.isfile(instance_csv):
        sources["Motif instances (MEME sites + FIMO hits)"] = instance_csv
    for p in fimo_csvs:
        try:
            cols = pd.read_csv(p, nrows=0).columns
        except Exception:
            continue
        if "Rank1_Slot" in cols:
            sources[f"FIMO hits ({os.path.basename(p).replace('_Hit_Level_Report.csv', '')})"] = p
    if not sources:
        return

    st.divider()
    st.subheader("Strand-aware gene neighbors")
    st.caption(
        "For each region, the closest gene in four slots: same or opposite strand as the region, "
        "upstream or downstream of it (direction relative to the region strand). "
        "Each slot shows gene | signed distance | rank (#1 = nearest of the four). "
        "A gene overlapping the region has distance 0 and is placed upstream/downstream by midpoint. "
        "The motif-instance table measures from each motif occurrence (its own coordinates and strand) "
        "instead of the whole region."
    )
    c1, c2, c3 = st.columns([2, 2, 1.4])
    with c1:
        src = st.selectbox("Report", list(sources), key=f"{key_prefix}_sn_src")
    df = pd.read_csv(sources[src], dtype=str, keep_default_na=False)
    with c2:
        slots = st.multiselect("Nearest slot", [s for s, _ in _STRAND_SLOTS], key=f"{key_prefix}_sn_slot")
    with c3:
        full = st.checkbox("Show coordinates", value=False, key=f"{key_prefix}_sn_full",
                           help="Gene start (0-based BED and 1-based), end, strand, overlap flag and rank "
                                "for every slot. BED start is 0-based; *_Start_1based = start + 1.")
    if "Location_Count" in df.columns:
        n_multi = df.loc[df["Location_Count"].astype(float) > 1, "Region_ID"].nunique()
        if n_multi:
            st.info(
                f"{n_multi} region(s) fit more than one genome location (near-identical copies). "
                "Each location has its own row; Location_Index 1 is the primary alignment."
            )
            if st.checkbox("Only regions with more than one location", key=f"{key_prefix}_sn_multi"):
                df = df[df["Location_Count"].astype(float) > 1]
    if slots:
        df = df[df["Rank1_Slot"].isin(slots)]
    gene_q = st.text_input("Find gene (any slot)", key=f"{key_prefix}_sn_gene").strip().upper()
    if gene_q:
        gcols = [f"{s}_Gene" for s, _ in _STRAND_SLOTS if f"{s}_Gene" in df.columns]
        mask = False
        for g in gcols:
            mask = mask | df[g].str.upper().str.contains(gene_q, regex=False)
        df = df[mask]
    view = df if full else _compact_strand_view(df)
    st.dataframe(view, use_container_width=True, hide_index=True, height=450)
    st.download_button(
        "⬇ Download table (CSV)", df.to_csv(index=False).encode(),
        f"strand_neighbors_{key_prefix}.csv", "text/csv",
        use_container_width=True, key=f"{key_prefix}_sn_dl",
    )


def _render_motif_instance_viz(run_path, key_prefix="res"):
    """Charts for Motif_Instance_Neighbors_Report.csv (MEME sites + FIMO hits)."""
    import re
    from motif2gene import instance_charts as ic
    csv_path = os.path.join(run_path, "Motif_Instance_Neighbors_Report.csv")
    if not os.path.isfile(csv_path):
        return
    try:
        df = ic.load_instances(csv_path)
    except Exception as exc:
        st.warning(f"Could not read the motif-instance report: {exc}")
        return
    if df.empty:
        return

    st.divider()
    st.subheader("Motif instances and their nearest genes")
    st.caption(
        "Each motif occurrence (MEME site or FIMO hit) with the closest gene in four slots: same or "
        "opposite strand as the motif, upstream or downstream of it. Distances are measured from the "
        "motif instance itself."
    )
    f1, f2, f3 = st.columns([1.2, 1.2, 2])
    with f1:
        sources = st.multiselect("Source", sorted(df["Source"].unique()),
                                 default=sorted(df["Source"].unique()), key=f"{key_prefix}_mi_src")
    with f2:
        multi = bool((df["Location_Count"] > 1).any())
        primary_only = st.checkbox("Primary location only", value=False, disabled=not multi,
                                   key=f"{key_prefix}_mi_prim",
                                   help="Regions that match several genome copies have one row per copy.")
    with f3:
        motifs = st.multiselect("Motif (empty = all)", sorted(df["Motif_Label"].unique()),
                                key=f"{key_prefix}_mi_motif")
    d = df[df["Source"].isin(sources)] if sources else df.iloc[0:0]
    if primary_only:
        d = d[d["Is_Primary"] == "Yes"]
    if motifs:
        d = d[d["Motif_Label"].isin(motifs)]
    if d.empty:
        st.info("No motif instances match these filters.")
        return
    st.caption(f"{len(d):,} instances, {d['Region_ID'].nunique():,} regions, "
               f"{d['Motif_Label'].nunique()} motifs")

    t_locus, t_slots, t_dist, t_genes = st.tabs(
        ["Locus view", "Nearest-gene slots", "Distances", "Top genes"])

    with t_locus:
        def _num(x):
            m = re.search(r"\d+", x)
            return int(m.group()) if m else 0
        regions = sorted(d["Region_ID"].unique(), key=_num)
        lc1, lc2 = st.columns([2, 1])
        with lc1:
            region = st.selectbox("Region", regions, key=f"{key_prefix}_mi_region")
        locs = sorted(d.loc[d["Region_ID"] == region, "Location_Index"].dropna().astype(int).unique())
        with lc2:
            loc = st.selectbox("Genome location", locs, key=f"{key_prefix}_mi_loc",
                               help="Location 1 is the primary alignment.")
        st.plotly_chart(ic.locus_figure(d, region, loc), use_container_width=True,
                        key=f"{key_prefix}_mi_locus")
        st.caption("Boxes on the top lane are motif instances (coloured by motif, arrow = strand). The lanes "
                   "below hold the closest gene in each slot; yellow marks the nearest of the four. "
                   "Hover for coordinates, distance and p-values; drag to zoom.")
    with t_slots:
        st.plotly_chart(ic.slot_heatmap(d), use_container_width=True, key=f"{key_prefix}_mi_heat")
    with t_dist:
        lim = st.select_slider("Show instances within (bp)", options=[500, 1000, 2500, 5000, 10000, "all"],
                               value="all", key=f"{key_prefix}_mi_lim")
        st.plotly_chart(ic.distance_chart(d, None if lim == "all" else int(lim)),
                        use_container_width=True, key=f"{key_prefix}_mi_dist")
    with t_genes:
        n = st.slider("Top genes", 5, 40, 20, key=f"{key_prefix}_mi_topn")
        st.plotly_chart(ic.top_genes_chart(d, n), use_container_width=True, key=f"{key_prefix}_mi_genes")


def _render_steps(steps, idx=-1, fail=-1):
    h = ""
    for i,(ic,lb) in enumerate(steps):
        if i < idx:   c,s = "step-done","✓"
        elif i==fail: c,s = "step-failed","✗"
        elif i==idx:  c,s = "step-running","⟳"
        else:         c,s = "step-pending","·"
        h += f'<div class="step-row {c}"><div class="step-icon">{s}</div><div class="step-label">{ic} {lb}</div></div>'
    return h


# ===========================================================================
# PAGE CONFIG
# ===========================================================================
st.set_page_config(page_title="Motif2Gene", page_icon="🧬", layout="wide")
st.markdown(CSS, unsafe_allow_html=True)

# Show success toast if pipeline just finished (set before rerun)
if st.session_state.pop("_pipeline_just_finished", False):
    st.balloons()
    st.toast("Pipeline complete! Results are ready.", icon="✅")


# ===========================================================================
# SIDEBAR — compact 3-section layout
# ===========================================================================
with st.sidebar:
    # ---- Logo / brand (name only; subtitle lives in the main header) ----
    st.markdown("### 🧬 Motif2Gene")

    # ===== 📌 RESOURCES ====================================================
    st.markdown("### 📌 Resources")

    with st.expander("🧬 Reference Genomes", expanded=False):
        stored_refs = list_references()
        if stored_refs:
            for ref in stored_refs:
                c1, c2 = st.columns([4,1])
                with c1:
                    st.caption(f"**{ref['_name']}** — {ref.get('display_name','')}")
                    st.caption(f"{'✅' if ref['_has_fasta'] else '❌'} FASTA  {'✅' if ref['_has_gff'] else '❌'} GFF  {'🔗' if ref.get('chrom_mapping') else ''}")
                with c2:
                    if st.button("🗑", key=f"dr_{ref['_name']}"):
                        delete_reference(ref["_name"]); st.rerun()
            st.markdown("---")
        # Add new
        st.markdown("**Add reference:**")
        rn = st.text_input("Name", key="rn", placeholder="e.g. yeast")
        rd = st.text_input("Display", key="rd", placeholder="e.g. S. cerevisiae")
        rf = st.file_uploader("FASTA", type=["fa","fasta","fsa","fna"], key="rf")
        rg = st.file_uploader("GFF", type=["gff","gff3"], key="rg")
        ry = st.checkbox("Yeast chrom mapping", key="ry")
        if st.button("💾 Save", key="sr", type="primary", use_container_width=True):
            cn = rn.strip().replace(" ","_")
            if not cn: st.error("Name required.")
            elif not rf and not get_reference(cn): st.error("FASTA required.")
            elif not rg and not get_reference(cn): st.error("GFF required.")
            else:
                save_reference(cn, rd.strip() or cn,
                    rf.getbuffer() if rf else None, rf.name if rf else "",
                    rg.getbuffer() if rg else None, rg.name if rg else "",
                    YEAST_CHROM_MAPPING if ry else {})
                st.success(f"Saved: {cn}"); st.rerun()

    with st.expander("📄 Motif DB (JASPAR)", expanded=False):
        jaspar_dbs = list_jaspar_dbs()
        for db in jaspar_dbs:
            c1, c2 = st.columns([4,1])
            with c1:
                st.caption(f"**{db['name']}** ({db['size_kb']:.0f} KB)")
            with c2:
                if db["deletable"]:
                    if st.button("🗑", key=f"dj_{db['name']}"):
                        delete_jaspar_db(db["name"]); st.rerun()
        st.markdown("---")
        ju = st.file_uploader("Upload .meme", type=["meme","txt"], key="ju")
        if st.button("💾 Save DB", key="sj", use_container_width=True):
            if ju: save_jaspar_db(ju.name, ju.getbuffer()); st.success("Saved"); st.rerun()
            else: st.error("Upload a file first.")

    # ===== 🧪 HISTORY =====================================================
    st.markdown("---")
    st.markdown("### 🧪 History")
    prev_runs = _list_runs()

    with st.expander(f"📁 Previous Runs ({len(prev_runs)})", expanded=False):
        if prev_runs:
            for rn, rp in prev_runs:
                rf = _run_files(rp)
                with st.expander(f"{rn} ({len(rf)} files)", expanded=False):
                    zd = _zip(rp)
                    st.download_button(f"⬇ ZIP", data=zd, file_name=f"{rn}.zip",
                        mime="application/zip", use_container_width=True, key=f"z_{rn}")
                    if st.button("🗑 Delete", key=f"db_{rn}", use_container_width=True):
                        st.session_state["cd"] = rn
                    if st.session_state.get("cd") == rn:
                        st.warning(f"Delete {rn}?")
                        ya, na = st.columns(2)
                        with ya:
                            if st.button("Yes", key=f"dy_{rn}", type="primary"):
                                shutil.rmtree(rp, True); st.session_state.pop("cd",None); st.rerun()
                        with na:
                            if st.button("No", key=f"dn_{rn}"):
                                st.session_state.pop("cd",None); st.rerun()
                    for rel, ap, sz in rf:
                        fc1, fc2 = st.columns([3,1])
                        with fc1: st.caption(f"{rel} ({sz:.1f}K)")
                        with fc2:
                            with open(ap,"rb") as fh:
                                st.download_button("⬇",fh.read(),os.path.basename(rel),_mime(rel),key=f"f_{rn}_{rel}")
        else:
            st.caption("No runs yet.")

    # ===== ⚙ SETTINGS =====================================================
    st.markdown("---")
    st.markdown("### ⚙ Settings")

    with st.expander("Pipeline mode & output", expanded=True):
        run_mode = st.selectbox("Mode", [
            ("full","Full Pipeline"),
            ("skip_motifs","Skip Motif Discovery"),
            ("report_only","Report Only"),
        ], format_func=lambda x:x[1], key="rm_sel")[0]

        analysis_name = st.text_input("Output folder", value="analysis", key="an")
        st.caption(f"`/app/output/{analysis_name}/`")


# ===========================================================================
# MAIN — Header
# ===========================================================================
st.markdown(
    '<div class="app-header">'
    '<h1>🧬 Motif2Gene</h1>'
    '<p>From Motifs to Genes — Transcription Factor Analysis Pipeline</p>'
    '</div>', unsafe_allow_html=True)

# Refresh run list (used by multiple tabs)
all_runs = _list_runs()
run_names = [n for n, _ in all_runs]

# ===========================================================================
# TABS
# ===========================================================================
tab_run_p, tab_results, tab_explore, tab_llm, tab_compare = st.tabs(
    ["▶️ Run Pipeline", "📊 Results", "🔬 Explore", "🤖 LLM", "🔄 Compare"]
)

# ===== TAB 1: RUN PIPELINE =================================================
with tab_run_p:
    stored_refs = list_references()
    ref_names_l = [r["_name"] for r in stored_refs]

    # ---- Input section ----
    ref_fasta_path = ref_gff_path = None
    ref_meta = {}
    ref_fasta_upload = ref_gff_upload = None
    regions_fasta_file = None
    jaspar_db_path = None
    meme_txt_file = tomtom_tsv_file = nearest_genes_file = None
    previous_run_dir = None

    if run_mode in ("full", "skip_motifs"):
        st.subheader("Reference Genome")
        if ref_names_l:
            ref_source = st.radio("Source", ["Stored reference","Upload (one-time)"],
                horizontal=True, key="rsr")
        else:
            ref_source = "Upload (one-time)"
            st.info("Add a reference in **sidebar → Resources**")

        if ref_source == "Stored reference" and ref_names_l:
            sel = st.selectbox("Reference", ref_names_l,
                format_func=lambda n: f"{n} — {get_reference(n).get('display_name','')}",
                key="sr2")
            rd2 = get_reference(sel)
            if rd2:
                ref_fasta_path = rd2["_fasta"] if rd2["_has_fasta"] else None
                ref_gff_path = rd2["_gff"] if rd2["_has_gff"] else None
                ref_meta = rd2
                p = []
                p.append("✅ FASTA" if ref_fasta_path else "❌ FASTA")
                p.append("✅ GFF" if ref_gff_path else "❌ GFF")
                if rd2.get("chrom_mapping"): p.append("✅ Chrom map")
                st.caption(" | ".join(p))
        else:
            c1, c2 = st.columns(2)
            with c1: ref_fasta_upload = st.file_uploader("FASTA *", type=["fa","fasta","fsa","fna"], key="rfu")
            with c2: ref_gff_upload = st.file_uploader("GFF *", type=["gff","gff3"], key="rgu")

        st.divider()
        st.subheader("Input Data")
        regions_fasta_file = st.file_uploader("Important Regions FASTA *",
            type=["fa","fasta","fna"], key="reg_up")

        if run_mode == "full":
            st.subheader("JASPAR Database")
            jl = list_jaspar_dbs()
            if jl:
                jo = [(d["name"],d["path"]) for d in jl]
                ji = st.selectbox("Database", range(len(jo)),
                    format_func=lambda i:jo[i][0], key="js2")
                jaspar_db_path = jo[ji][1]
            else:
                st.warning("No JASPAR DB. Upload in sidebar.")

    if run_mode in ("skip_motifs","report_only"):
        st.subheader("Pre-computed Outputs")
        use_prev = False
        if prev_runs:
            pn = ["(upload)"] + [n for n,_ in prev_runs]
            ps = st.selectbox("Reuse from", pn, key="prs")
            if ps != "(upload)":
                use_prev = True; previous_run_dir = dict(prev_runs)[ps]
                st.success(f"Using: {previous_run_dir}")
        if not use_prev:
            c1, c2 = st.columns(2)
            with c1: meme_txt_file = st.file_uploader("meme.txt *", type=["txt"], key="mu2")
            with c2: tomtom_tsv_file = st.file_uploader("tomtom.tsv *", type=["tsv"], key="tu2")
            if run_mode == "report_only":
                nearest_genes_file = st.file_uploader("nearest_genes.bed *", type=["bed"], key="gu2")

    # ---- Pipeline steps preview ----
    st.divider()
    st.subheader("Pipeline Steps")
    sd = STEPS_FULL if run_mode=="full" else (STEPS_SKIP if run_mode=="skip_motifs" else STEPS_REPORT)
    sph = st.empty()
    sph.markdown(_render_steps(sd), unsafe_allow_html=True)

    st.divider()
    if st.button("🚀 Run Pipeline", type="primary", use_container_width=True, key="rbtn"):
        od = os.path.join(PERSISTENT_OUTPUT, analysis_name)
        os.makedirs(od, exist_ok=True)
        wd = os.path.join(tempfile.gettempdir(), f"tf_{uuid.uuid4().hex[:8]}")
        os.makedirs(wd, exist_ok=True)

        frf = ref_fasta_path; frg = ref_gff_path
        if not frf and run_mode in ("full","skip_motifs") and ref_fasta_upload:
            frf = _save(ref_fasta_upload, wd)
        if not frg and run_mode in ("full","skip_motifs") and ref_gff_upload:
            frg = _save(ref_gff_upload, wd)

        rp = _save(regions_fasta_file, wd)
        mp = _save(meme_txt_file, wd)
        tp = _save(tomtom_tsv_file, wd)
        gp = _save(nearest_genes_file, wd)

        if previous_run_dir:
            if not mp: mp = _find_in_run(previous_run_dir, "meme.txt")
            if not tp: tp = _find_in_run(previous_run_dir, "tomtom.tsv")
            if not gp: gp = _find_in_run(previous_run_dir, "nearest_genes.bed")

        cm = ref_meta.get("chrom_mapping", {})
        cfg = PipelineConfig(name=analysis_name, regions_fasta=rp,
            reference_fasta=frf, gff_file=frg, output_dir=od, run_mode=run_mode,
            meme_txt=mp, tomtom_tsv=tp, nearest_genes_bed=gp,
            jaspar_db=jaspar_db_path, chrom_mapping=cm)

        errs = cfg.validate()
        if errs:
            for e in errs: st.error(e)
            st.stop()

        logs = []; fi = -1
        def _prog(s, t, m):
            sph.markdown(_render_steps(sd, idx=s, fail=fi), unsafe_allow_html=True)
            logs.append(f"[{s}/{t}] {m}")

        try:
            fc = run_pipeline(cfg, on_progress=_prog)
            sph.markdown(_render_steps(sd, idx=len(sd)), unsafe_allow_html=True)
            st.session_state["last_run_dir"] = od
            st.session_state["last_run_name"] = analysis_name
            st.session_state["_pipeline_just_finished"] = True
            st.session_state["_pipeline_log"] = logs
            # Rerun so all_runs list, action bar, and Results tab pick up the new run
            st.rerun()
        except Exception as exc:
            fi = len(logs)
            sph.markdown(_render_steps(sd, idx=len(logs), fail=len(logs)), unsafe_allow_html=True)
            st.error(f"Failed: {exc}")
            with st.expander("Log"): st.code("\n".join(logs))

    # Show log from previous successful run if available
    prev_log = st.session_state.pop("_pipeline_log", None)
    if prev_log:
        with st.expander("Pipeline log (last run)"): st.code("\n".join(prev_log))


# ===== TAB 2: RESULTS ======================================================
with tab_results:
    if not all_runs:
        st.info("No runs yet. Use **▶️ Run Pipeline** first.")
    else:
        # ---- Run selector bar inside this tab ----
        last = st.session_state.get("last_run_name")
        didx = run_names.index(last) if last and last in run_names else 0
        rc1, rc2, rc3, rc4 = st.columns([3, 2, 1.2, 1.2])
        with rc1:
            sel = st.selectbox("Run", run_names, index=didx, key="res_run")
        sp = dict(all_runs)[sel]
        has_csv = os.path.isfile(os.path.join(sp, "TF_Closest_Genes_Report.csv"))
        with rc2:
            if has_csv:
                st.markdown('<span class="status-badge status-ok">✓ Completed</span>', unsafe_allow_html=True)
            else:
                st.markdown('<span class="status-badge status-none">— No results</span>', unsafe_allow_html=True)
        with rc3:
            csv_p = os.path.join(sp, "TF_Closest_Genes_Report.csv")
            if has_csv:
                with open(csv_p, "rb") as fh:
                    st.download_button("⬇ CSV", fh.read(), f"{sel}_report.csv", "text/csv",
                        use_container_width=True, key="res_dl_csv")
            else:
                st.button("⬇ CSV", disabled=True, use_container_width=True, key="res_dl_csv_d")
        with rc4:
            zd = _zip(sp)
            st.download_button("⬇ ZIP", zd, f"{sel}.zip", "application/zip",
                use_container_width=True, key="res_dl_zip")

        # ---- Run Summary Card ----
        summ = _load_summary(sp, sel)
        sh = _summary_html(summ)
        if sh:
            st.markdown(sh, unsafe_allow_html=True)

        st.divider()
        df = _load_csv(sp)

        if df is not None and not df.empty:
            st.markdown(_metric_html(df), unsafe_allow_html=True)
            st.divider()

            c1, c2 = st.columns(2)
            with c1: st.plotly_chart(_chart_tf(df), use_container_width=True)
            with c2: st.plotly_chart(_chart_gene(df), use_container_width=True)
            st.plotly_chart(_chart_hist(df), use_container_width=True)

            st.divider()
            st.subheader("TF–Gene Network")
            nf = _chart_network(df)
            if nf: st.plotly_chart(nf, use_container_width=True)
            else: st.info("Not enough data for network.")

            logos = _motif_logos(sp)
            if logos:
                st.divider()
                st.subheader("Motif Logos")
                cols = st.columns(min(4, len(logos)))
                for i,(fn,fp) in enumerate(logos):
                    with cols[i%len(cols)]:
                        st.image(fp, caption=fn.replace(".png",""), use_container_width=True)

            st.divider()
            st.subheader("Data Table")
            fc1, fc2 = st.columns(2)
            with fc1: tff = st.multiselect("Filter TF", sorted(df["TF_Name"].unique()), key="tff")
            with fc2: gff = st.multiselect("Filter Gene", sorted(df["Gene"].unique()), key="gff")
            fd = df.copy()
            if tff: fd = fd[fd["TF_Name"].isin(tff)]
            if gff: fd = fd[fd["Gene"].isin(gff)]
            st.dataframe(fd, use_container_width=True, hide_index=True, height=450)
            st.download_button("⬇ Download filtered CSV",
                fd.to_csv(index=False).encode(), "filtered.csv", "text/csv",
                use_container_width=True, key="dfc")
        else:
            st.warning("No results CSV in this run.")

        _render_strand_neighbors(sp, key_prefix="res")
        _render_motif_instance_viz(sp, key_prefix="res")


# ===== TAB 3: EXPLORE ======================================================
with tab_explore:
    if not all_runs:
        st.info("No runs yet.")
    else:
        last = st.session_state.get("last_run_name")
        didx = run_names.index(last) if last and last in run_names else 0
        sel = st.selectbox("Run", run_names, index=didx, key="exp_run")
        sp = dict(all_runs)[sel]
        st.divider()
        df = _load_csv(sp)
        if df is not None and not df.empty:
            em = st.radio("Explore by", ["Transcription Factor","Gene"], horizontal=True, key="em")
            if em == "Transcription Factor":
                tfs = sorted(df["TF_Name"].unique())
                ct = st.selectbox("Select TF", tfs, key="et")
                td = df[df["TF_Name"]==ct]
                st.markdown(f"### {ct}")
                st.caption(f"ID: {td['TF_ID'].iloc[0]}")
                m1, m2 = st.columns(2)
                m1.metric("Genes", td["Gene"].nunique())
                m2.metric("Regions", int(td["Region_Count"].sum()))
                fig = px.bar(td.sort_values("Region_Count",ascending=True),
                    x="Region_Count",y="Gene",orientation="h",
                    color="Region_Count",color_continuous_scale="Viridis")
                fig.update_layout(title=f"Genes → {ct}",
                    height=max(280,len(td)*28),showlegend=False,coloraxis_showscale=False,
                    margin=dict(l=10,r=10,t=45,b=25),plot_bgcolor="rgba(0,0,0,0)")
                st.plotly_chart(fig, use_container_width=True)
                st.dataframe(td, use_container_width=True, hide_index=True)
                tdf = _tomtom_df(sp)
                if tdf is not None:
                    tm = tdf[tdf["Target_TF"]==td["TF_ID"].iloc[0]]
                    if not tm.empty:
                        st.markdown("#### TOMTOM Details")
                        st.dataframe(tm, use_container_width=True, hide_index=True)
            else:
                genes = sorted(df["Gene"].unique())
                cg = st.selectbox("Select Gene", genes, key="eg")
                gd = df[df["Gene"]==cg]
                st.markdown(f"### {cg}")
                m1, m2 = st.columns(2)
                m1.metric("TFs", gd["TF_Name"].nunique())
                m2.metric("Regions", int(gd["Region_Count"].sum()))
                fig = px.bar(gd.sort_values("Region_Count",ascending=True),
                    x="Region_Count",y="TF_Name",orientation="h",
                    color="Region_Count",color_continuous_scale="Magma")
                fig.update_layout(title=f"TFs → {cg}",
                    height=max(280,len(gd)*28),showlegend=False,coloraxis_showscale=False,
                    margin=dict(l=10,r=10,t=45,b=25),plot_bgcolor="rgba(0,0,0,0)")
                st.plotly_chart(fig, use_container_width=True)
                st.dataframe(gd, use_container_width=True, hide_index=True)
        else:
            st.warning("No results for this run.")


# ===== TAB 4: LLM ==========================================================
with tab_llm:
    if not all_runs:
        st.info("No runs yet. Run the pipeline first.")
    else:
        last = st.session_state.get("last_run_name")
        didx = run_names.index(last) if last and last in run_names else 0
        sel = st.selectbox("Run", run_names, index=didx, key="llm_run")
        sp = dict(all_runs)[sel]

        st.caption(
            "Generate an LLM-assisted literature interpretation from this run's "
            "`TF_Closest_Genes_Report.csv` and `run_summary.json`."
        )

        citation_status = load_citation_verification(sp)

        provider_labels = {
            "auto": "Auto (Groq -> OpenRouter fallback)",
            "groq": "Groq",
            "openrouter": "OpenRouter",
            "openai_compatible": "Custom OpenAI-compatible API",
            "generic": "Custom Generic API",
        }
        provider = st.selectbox(
            "Provider",
            list(provider_labels.keys()),
            format_func=lambda p: provider_labels[p],
            index=0,
            key="llm_provider_tab",
        )

        default_model = ""
        default_api_key = ""
        default_endpoint = ""
        if provider == "groq":
            default_model = os.environ.get("M2G_GROQ_MODEL", "llama-3.1-8b-instant")
            default_api_key = os.environ.get("GROQ_API_KEY", "")
        elif provider == "openrouter":
            default_model = os.environ.get("M2G_OPENROUTER_MODEL", "meta-llama/llama-3.1-8b-instruct:free")
            default_api_key = os.environ.get("OPENROUTER_API_KEY", "")
        elif provider == "openai_compatible":
            default_model = os.environ.get("M2G_LLM_MODEL", "")
            default_api_key = os.environ.get("M2G_LLM_API_KEY", "")
            default_endpoint = os.environ.get("M2G_LLM_ENDPOINT", "")
        elif provider == "generic":
            default_model = os.environ.get("M2G_LLM_MODEL", "")
            default_api_key = os.environ.get("M2G_LLM_API_KEY", "")
            default_endpoint = os.environ.get("M2G_LLM_ENDPOINT", "")
        else:  # auto
            default_model = os.environ.get("M2G_GROQ_MODEL", "llama-3.1-8b-instant")

        model = st.text_input(
            "Model name",
            value=default_model,
            placeholder="e.g. llama-3.1-8b-instant",
            key="llm_model_tab",
        )

        ep = ""
        if provider in ("openai_compatible", "generic"):
            ep = st.text_input(
                "Endpoint / Base URL",
                value=default_endpoint,
                placeholder=(
                    "OpenAI-compatible base URL (without /chat/completions) or "
                    "generic endpoint URL"
                ),
                key="llm_ep_tab",
            )

        api_key = st.text_input(
            "API key (optional if set via env)",
            value=default_api_key,
            type="password",
            key="llm_api_key_tab",
        )
        mt = st.slider(
            "Max tokens",
            min_value=256,
            max_value=4096,
            value=1500,
            step=256,
            key="llm_max_tokens_tab",
        )
        temp = st.slider(
            "Temperature",
            min_value=0.0,
            max_value=1.0,
            value=0.2,
            step=0.05,
            key="llm_temp_tab",
        )

        if st.button("Generate literature summary", use_container_width=True, key="llm_generate_tab"):
            if provider in ("openai_compatible", "generic") and not ep:
                st.info("Provide endpoint/base URL for custom provider.")
            else:
                with st.spinner("Calling LLM backend and generating literature_report.md ..."):
                    try:
                        text, _ = generate_literature_report(
                            sp,
                            endpoint=ep or None,
                            run_name=sel,
                            provider=provider,
                            api_key=api_key or None,
                            model=model or None,
                            max_tokens=mt,
                            temperature=temp,
                        )
                        st.success("Generated literature_report.md in this run folder.")
                        st.markdown(text)
                        st.download_button(
                            "⬇ Download literature_report.md",
                            text.encode("utf-8"),
                            "literature_report.md",
                            "text/markdown",
                            use_container_width=True,
                            key="llm_dl_new_tab",
                        )
                        citation_status = load_citation_verification(sp)
                        if citation_status:
                            with st.popover("🛡️ Citation status"):
                                st.markdown(citation_status)
                                st.caption("Close this popup by clicking outside.")
                    except Exception as exc:
                        st.info("Generation could not be completed. Check 🛡️ Citation status for details.")
                        citation_status = load_citation_verification(sp)
                        if citation_status:
                            with st.popover("🛡️ Citation status"):
                                st.markdown(citation_status)
                                st.caption("Close this popup by clicking outside.")

        existing_text = load_existing_literature_report(sp)
        if existing_text:
            st.divider()
            c1, c2 = st.columns([4, 1])
            with c1:
                st.subheader("Existing Literature Report")
            with c2:
                if citation_status:
                    with st.popover("🛡️ Status"):
                        st.markdown(citation_status)
                        st.caption("Close this popup by clicking outside.")
            st.markdown(existing_text)
            st.download_button(
                "⬇ Download existing literature_report.md",
                existing_text.encode("utf-8"),
                "literature_report.md",
                "text/markdown",
                use_container_width=True,
                key="llm_dl_existing_tab",
            )


# ===== TAB 5: COMPARE ======================================================
with tab_compare:
    if len(all_runs) < 2:
        st.info("Need 2+ runs to compare.")
    else:
        c1, c2 = st.columns(2)
        with c1: ra = st.selectbox("Run A", run_names, index=0, key="ca")
        with c2: rb = st.selectbox("Run B", run_names, index=min(1,len(run_names)-1), key="cb")
        if ra == rb:
            st.warning("Pick two different runs.")
        else:
            da = _load_csv(dict(all_runs)[ra])
            db = _load_csv(dict(all_runs)[rb])
            if da is None or db is None:
                st.warning("One or both runs lack results.")
            else:
                st.subheader("Summary")
                cc = st.columns(4)
                for i,(lb,cl) in enumerate([("TFs","TF_Name"),("Genes","Gene"),("Pairs",None),("Regions","Region_Count")]):
                    if cl=="Region_Count": va,vb = int(da[cl].sum()),int(db[cl].sum())
                    elif cl is None: va,vb = len(da),len(db)
                    else: va,vb = da[cl].nunique(),db[cl].nunique()
                    with cc[i]: st.metric(lb, f"{va} vs {vb}", delta=vb-va)

                st.divider()
                ta = set(da["TF_Name"].unique()); tb = set(db["TF_Name"].unique())
                sh = ta & tb; oa = ta-tb; ob = tb-ta
                st.subheader("TF Overlap")
                o1,o2,o3 = st.columns(3)
                o1.metric(f"Only {ra}", len(oa))
                o2.metric("Shared", len(sh))
                o3.metric(f"Only {rb}", len(ob))

                ovd = pd.DataFrame({"Category":[f"Only {ra}","Shared",f"Only {rb}"],
                    "Count":[len(oa),len(sh),len(ob)]})
                fig = px.bar(ovd, x="Category",y="Count",color="Category",
                    color_discrete_map={f"Only {ra}":"#667eea","Shared":"#38ef7d",f"Only {rb}":"#764ba2"})
                fig.update_layout(showlegend=False,height=320,
                    plot_bgcolor="rgba(0,0,0,0)",paper_bgcolor="rgba(0,0,0,0)")
                st.plotly_chart(fig, use_container_width=True)

                ga = set(da["Gene"].unique()); gb = set(db["Gene"].unique())
                st.subheader("Gene Overlap")
                g1,g2,g3 = st.columns(3)
                g1.metric(f"Only {ra}", len(ga-gb))
                g2.metric("Shared", len(ga&gb))
                g3.metric(f"Only {rb}", len(gb-ga))

                st.divider()
                st.subheader("Top TFs Side-by-Side")
                ac = da.groupby("TF_Name")["Gene"].nunique().reset_index().rename(columns={"Gene":"A"})
                bc = db.groupby("TF_Name")["Gene"].nunique().reset_index().rename(columns={"Gene":"B"})
                mg = ac.merge(bc,on="TF_Name",how="outer").fillna(0)
                mg["A"]=mg["A"].astype(int); mg["B"]=mg["B"].astype(int)
                mg = mg.sort_values("A",ascending=False).head(20)
                fig2 = go.Figure()
                fig2.add_trace(go.Bar(name=ra,y=mg["TF_Name"],x=mg["A"],orientation="h",marker_color="#667eea"))
                fig2.add_trace(go.Bar(name=rb,y=mg["TF_Name"],x=mg["B"],orientation="h",marker_color="#764ba2"))
                fig2.update_layout(barmode="group",height=max(380,len(mg)*28),
                    margin=dict(l=10,r=10,t=45,b=25),
                    plot_bgcolor="rgba(0,0,0,0)",paper_bgcolor="rgba(0,0,0,0)",
                    legend=dict(orientation="h",yanchor="bottom",y=1.02))
                st.plotly_chart(fig2, use_container_width=True)

                with st.expander(f"TFs only in {ra} ({len(oa)})"):
                    st.write(", ".join(sorted(oa)) if oa else "None")
                with st.expander(f"TFs only in {rb} ({len(ob)})"):
                    st.write(", ".join(sorted(ob)) if ob else "None")
