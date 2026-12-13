from __future__ import annotations

import html
from datetime import datetime

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from frontend.api_client import APIError, delete, export_file, get, post


st.set_page_config(
    page_title="QA Copilot | Requirements Intelligence",
    page_icon="🧭",
    layout="wide",
    initial_sidebar_state="expanded",
)

NAV_ITEMS = [
    "🏠  Dashboard",
    "📄  Documents",
    "💬  AI Chat",
    "📝  Test Cases",
    "📋  Test Scenarios",
    "✅  Acceptance Tests",
    "🔍  Gap Analysis",
    "🧾  Requirement Summary",
    "⚠️  QA Risk Analysis",
    "📊  Analytics",
    "⚙️  Settings",
]


def inject_styles(theme: str) -> None:
    dark = theme == "Dark"
    bg = "#0B1220" if dark else "#F5F7FB"
    panel = "rgba(17, 27, 46, .82)" if dark else "rgba(255,255,255,.88)"
    text = "#E5EEF9" if dark else "#15243A"
    muted = "#9BAEC7" if dark else "#64748B"
    border = "rgba(148,163,184,.18)" if dark else "rgba(148,163,184,.26)"
    st.markdown(
        f"""
        <style>
        :root {{ --qa-bg:{bg}; --qa-panel:{panel}; --qa-text:{text}; --qa-muted:{muted}; --qa-border:{border};
                --qa-blue:#2563EB; --qa-blue2:#3B82F6; --qa-green:#10B981; }}
        .stApp {{ background: radial-gradient(ellipse at 12% 0%, rgba(37,99,235,.14), transparent 35%), var(--qa-bg); color:var(--qa-text); }}
        [data-testid="stHeader"] {{ background:transparent; }}
        [data-testid="stSidebar"] {{ background:linear-gradient(180deg, {('#101B2F' if dark else '#FFFFFF')}, {('#0D1728' if dark else '#F8FAFC')}); border-right:1px solid var(--qa-border); }}
        [data-testid="stSidebar"] * {{ color:var(--qa-text); }}
        .block-container {{ padding-top:1.6rem; padding-bottom:3rem; max-width:1500px; }}
        h1,h2,h3 {{ color:var(--qa-text) !important; letter-spacing:-.035em; }}
        p, label, li {{ color:var(--qa-text); }}
        .qa-brand {{ display:flex; align-items:center; gap:12px; margin:8px 0 24px; }}
        .qa-mark {{ width:42px;height:42px;border-radius:14px;background:linear-gradient(135deg,#2563EB,#10B981);display:flex;align-items:center;justify-content:center;color:white;font-size:21px;box-shadow:0 10px 25px rgba(37,99,235,.25); }}
        .qa-brand-name {{ font-size:19px;font-weight:800;color:var(--qa-text);line-height:1.1; }}
        .qa-brand-sub {{ font-size:10px;color:var(--qa-muted);letter-spacing:.13em;text-transform:uppercase;margin-top:4px; }}
        .qa-eyebrow {{ color:var(--qa-blue2);font-size:11px;text-transform:uppercase;letter-spacing:.16em;font-weight:800;margin-bottom:7px; }}
        .qa-title {{ font-size:clamp(27px,3vw,39px);font-weight:850;letter-spacing:-.05em;line-height:1.08;color:var(--qa-text);margin:0 0 9px; }}
        .qa-subtitle {{ color:var(--qa-muted);font-size:14px;max-width:850px;line-height:1.6;margin-bottom:23px; }}
        .qa-card {{ background:var(--qa-panel);border:1px solid var(--qa-border);border-radius:18px;padding:18px 20px;backdrop-filter:blur(15px);box-shadow:0 12px 30px rgba(2,6,23,.06);height:100%;transition:transform .18s ease,border-color .18s ease,box-shadow .18s ease; }}
        .qa-card:hover {{ transform:translateY(-2px);border-color:rgba(59,130,246,.45);box-shadow:0 16px 35px rgba(2,6,23,.11); }}
        .qa-card-label {{ color:var(--qa-muted);font-size:12px;font-weight:650;letter-spacing:.02em; }}
        .qa-card-value {{ color:var(--qa-text);font-size:29px;font-weight:850;letter-spacing:-.05em;margin-top:8px; }}
        .qa-card-foot {{ color:var(--qa-muted);font-size:11px;margin-top:5px; }}
        .qa-section {{ display:flex;align-items:center;justify-content:space-between;margin:25px 0 12px;gap:10px; }}
        .qa-section h3 {{ margin:0;font-size:18px;font-weight:780; }}
        .qa-pill {{ display:inline-flex;align-items:center;gap:6px;border-radius:999px;padding:5px 10px;font-size:11px;font-weight:750;background:rgba(16,185,129,.12);color:#10B981;border:1px solid rgba(16,185,129,.24); }}
        .qa-note {{ border:1px solid var(--qa-border);border-left:3px solid #3B82F6;background:var(--qa-panel);border-radius:12px;padding:12px 14px;color:var(--qa-muted);font-size:12px;line-height:1.55; }}
        .qa-source {{ border:1px solid var(--qa-border);border-radius:12px;padding:12px;margin:8px 0;background:var(--qa-panel); }}
        .qa-source-title {{ font-weight:750;color:var(--qa-text);font-size:13px; }}
        .qa-source-meta {{ color:var(--qa-muted);font-size:11px;margin:4px 0 8px; }}
        .qa-source-context {{ color:var(--qa-text);font-size:12px;line-height:1.55; }}
        div[data-testid="stMetric"] {{ background:var(--qa-panel);border:1px solid var(--qa-border);border-radius:16px;padding:14px 16px; }}
        div[data-testid="stMetricLabel"] p {{ color:var(--qa-muted)!important;font-size:12px!important; }}
        div[data-testid="stMetricValue"] {{ color:var(--qa-text)!important;font-weight:800; }}
        .stButton>button, .stDownloadButton>button {{ border-radius:11px;border:1px solid rgba(37,99,235,.25);font-weight:700;min-height:42px;transition:all .15s ease; }}
        .stButton>button[kind="primary"] {{ background:linear-gradient(135deg,#2563EB,#3B82F6);color:white;border:none; }}
        .stButton>button:hover, .stDownloadButton>button:hover {{ border-color:#3B82F6;transform:translateY(-1px); }}
        input,textarea,[data-baseweb="select"]>div {{ border-radius:10px!important; }}
        [data-testid="stDataFrame"] {{ border:1px solid var(--qa-border);border-radius:12px;overflow:hidden; }}
        .stChatMessage {{ border:1px solid var(--qa-border);border-radius:16px;background:var(--qa-panel); }}
        hr {{ border-color:var(--qa-border); }}
        @media(max-width:800px) {{ .block-container{{padding-left:1rem;padding-right:1rem;}} .qa-card-value{{font-size:24px;}} }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def hero(eyebrow: str, title: str, subtitle: str) -> None:
    st.markdown(
        f'<div class="qa-eyebrow">{html.escape(eyebrow)}</div>'
        f'<div class="qa-title">{html.escape(title)}</div>'
        f'<div class="qa-subtitle">{html.escape(subtitle)}</div>',
        unsafe_allow_html=True,
    )


def section(title: str, hint: str | None = None) -> None:
    right = f'<span class="qa-pill">{html.escape(hint)}</span>' if hint else ""
    st.markdown(f'<div class="qa-section"><h3>{html.escape(title)}</h3>{right}</div>', unsafe_allow_html=True)


def kpi(label: str, value: object, foot: str = "") -> None:
    st.markdown(
        f'<div class="qa-card"><div class="qa-card-label">{html.escape(label)}</div>'
        f'<div class="qa-card-value">{html.escape(str(value))}</div>'
        f'<div class="qa-card-foot">{html.escape(foot)}</div></div>',
        unsafe_allow_html=True,
    )


def document_option_label(doc: dict) -> str:
    return f"{doc['filename']} · {doc['id'][:8]}"


def format_bytes(size: int) -> str:
    amount = float(size)
    for unit in ["B", "KB", "MB", "GB"]:
        if amount < 1024 or unit == "GB":
            return f"{amount:.1f} {unit}"
        amount /= 1024
    return f"{amount:.1f} GB"


def load_data():
    try:
        return get("/analytics"), get("/documents"), get("/health"), None
    except APIError as exc:
        return None, [], None, str(exc)


def show_exports(kind: str, payload: dict, title: str) -> None:
    left, right = st.columns(2)
    with left:
        try:
            pdf_bytes = export_file("pdf", kind, payload, title)
            st.download_button("⬇ Download PDF", pdf_bytes, file_name=f"qa_copilot_{kind}.pdf", mime="application/pdf", use_container_width=True)
        except APIError as exc:
            st.error(f"PDF export failed: {exc}")
    with right:
        try:
            excel_bytes = export_file("xlsx", kind, payload, title)
            st.download_button("⬇ Download Excel", excel_bytes, file_name=f"qa_copilot_{kind}.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", use_container_width=True)
        except APIError as exc:
            st.error(f"Excel export failed: {exc}")


def render_dashboard(analytics: dict, docs: list[dict], health: dict | None) -> None:
    hero("QUALITY INTELLIGENCE WORKSPACE", "Turn requirements into test-ready insight.",
         "A local-first AI copilot for specification analysis, traceable answers, risk discovery, and QA artifact generation.")
    doc_stats = analytics["documents"]
    qa = analytics["qa_metrics"]
    requirement = analytics["requirement_analysis"]
    usage = analytics["ai_usage"]

    if health and health.get("ollama_available") and health.get("configured_model_available"):
        st.markdown('<span class="qa-pill">● AI model connected</span>', unsafe_allow_html=True)
    elif health and health.get("ollama_available"):
        st.warning(f"Ollama is online, but `{health['configured_model']}` is not listed. Pull the model from your terminal.")
    elif health:
        st.warning("Ollama is not reachable. Start Ollama before using AI features.")

    section("Document overview", "LIVE WORKSPACE")
    cols = st.columns(4)
    for col, label, value, foot in zip(cols,
        ["Total documents", "Total pages", "Requirements detected", "User stories detected"],
        [doc_stats["total_documents"], doc_stats["total_pages"], doc_stats["requirements_count"], doc_stats["user_stories_count"]],
        ["Indexed source files", "Across all uploaded PDFs", "Heuristic count from document text", "User-story phrasing detected"]):
        with col:
            kpi(label, value, foot)

    section("QA metrics", "GENERATED ARTIFACTS")
    cols = st.columns(4)
    metric_items = [
        ("Generated test cases", qa["total_generated_test_cases"], "Test cases + UAT"),
        ("Positive tests", qa["positive_tests"], "Expected behavior"),
        ("Negative tests", qa["negative_tests"], "Invalid / failure paths"),
        ("High-priority tests", qa["high_priority_tests"], "Execution focus"),
    ]
    for col, item in zip(cols, metric_items):
        with col:
            kpi(*item)
    chart_a, chart_b = st.columns(2)
    with chart_a:
        with st.container(border=True):
            section("Test type distribution")
            distribution = qa.get("test_type_distribution", {})
            if distribution:
                df = pd.DataFrame({"Test Type": list(distribution.keys()), "Count": list(distribution.values())})
                fig = px.pie(df, names="Test Type", values="Count", hole=.62)
                fig.update_layout(height=300, margin=dict(l=5,r=5,t=5,b=5), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", legend_title="")
                st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
            else:
                st.info("Generate test cases to populate this chart.")
    with chart_b:
        with st.container(border=True):
            section("Priority distribution")
            priority = qa.get("priority_distribution", {})
            if priority:
                df = pd.DataFrame({"Priority": list(priority.keys()), "Count": list(priority.values())})
                fig = px.bar(df, x="Priority", y="Count", color="Priority", text_auto=True)
                fig.update_layout(height=300, margin=dict(l=5,r=5,t=5,b=5), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", showlegend=False)
                st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
            else:
                st.info("Priority analytics will appear after artifact generation.")

    section("Requirement quality", "GAP SIGNALS")
    gap_cols = st.columns(5)
    for col, label, value in zip(gap_cols,
        ["Traceable coverage", "Missing requirements", "Ambiguities", "Contradictions", "Risks identified"],
        ["Not measured", requirement["missing_requirements"], requirement["ambiguous_requirements"], requirement["contradictions"], requirement["risks"]]):
        with col:
            kpi(label, value, "From generated analysis")
    issue_dist = requirement.get("issue_distribution", {})
    if issue_dist and sum(issue_dist.values()) > 0:
        gap_df = pd.DataFrame({"Issue category": list(issue_dist.keys()), "Count": list(issue_dist.values())})
        fig = px.bar(gap_df, x="Issue category", y="Count", color="Count", text_auto=True)
        fig.update_layout(height=280, margin=dict(l=5,r=5,t=10,b=5), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", showlegend=False)
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
    st.markdown('<div class="qa-note">Requirement and user-story totals are heuristic document-text estimates. QA coverage is intentionally not shown as a percentage until requirements are traceably linked to tests; a guessed percentage would be misleading.</div>', unsafe_allow_html=True)

    section("AI usage", "LOCAL MODEL ACTIVITY")
    usage_cols = st.columns(4)
    for col, label, value, foot in zip(usage_cols,
        ["Questions asked", "Generated artifacts", "Avg. processing", "Retrieved chunks"],
        [usage["questions_asked"], usage["generated_artifacts"], f"{usage['average_processing_ms']:,} ms", usage["retrieved_chunks"]],
        ["Chat interactions", "Saved generations", "Across recorded activity", "RAG evidence chunks"]):
        with col:
            kpi(label, value, foot)

    section("Recent activity")
    recent = analytics.get("recent_artifacts", [])
    if recent:
        st.dataframe(pd.DataFrame(recent), use_container_width=True, hide_index=True)
    else:
        st.info("No artifacts generated yet. Start by uploading a specification, then generate your first QA artifact.")


def render_documents(docs: list[dict]) -> None:
    hero("KNOWLEDGE BASE", "Your source documents.",
         "Upload BRDs, SRSs, user stories, API references, and functional specifications. Each PDF is parsed, chunked, embedded, and indexed with page-level metadata.")
    with st.container(border=True):
        st.markdown("**Add documents**")
        files = st.file_uploader("Choose one or more PDF files", type=["pdf"], accept_multiple_files=True, help="Text-based PDFs are supported. Scanned image-only PDFs require OCR and are not indexed by this version.")
        if files and st.button("Process selected PDFs", type="primary", use_container_width=True):
            payload = [("files", (file.name, file.getvalue(), "application/pdf")) for file in files]
            with st.spinner("Extracting pages, creating embeddings, and indexing documents..."):
                try:
                    result = post("/documents/upload", files=payload)
                    for item in result.get("uploaded", []):
                        doc = item["document"]
                        status = "Already indexed" if item.get("duplicate") else "Indexed successfully"
                        st.success(f"{doc['filename']} — {status} · {doc['page_count']} pages · {doc['chunk_count']} chunks")
                    for error in result.get("errors", []):
                        st.error(f"{error['filename']}: {error['error']}")
                    st.rerun()
                except APIError as exc:
                    st.error(str(exc))
    section("Document library", f"{len(docs)} FILES")
    if not docs:
        st.info("No documents uploaded. Add your first PDF to create the knowledge base.")
        return
    frame = pd.DataFrame([{
        "File name": doc["filename"],
        "Size": format_bytes(doc["size_bytes"]),
        "Uploaded": doc.get("uploaded_at", "")[:19].replace("T", " "),
        "Pages": doc["page_count"],
        "Requirements*": doc["requirement_count"],
        "User stories*": doc["user_story_count"],
        "Chunks": doc["chunk_count"],
        "Status": doc["processing_status"],
    } for doc in docs])
    st.dataframe(frame, use_container_width=True, hide_index=True)
    with st.expander("Manage indexed documents"):
        for doc in docs:
            col_a, col_b = st.columns([5, 1])
            col_a.write(f"**{doc['filename']}** · {doc['page_count']} pages · {doc['processing_status']}")
            if col_b.button("Remove", key=f"delete_{doc['id']}"):
                try:
                    delete(f"/documents/{doc['id']}")
                    st.success(f"Removed {doc['filename']} from the knowledge base.")
                    st.rerun()
                except APIError as exc:
                    st.error(str(exc))
    st.caption("*Requirement and user-story counts are estimates based on common requirement language and user-story phrasing; verify them before using them as formal project metrics.")


def render_chat(docs: list[dict]) -> None:
    hero("DOCUMENT-GROUNDED ASSISTANT", "Ask your requirements.",
         "Ask questions across the uploaded specifications. Answers are grounded in retrieved excerpts and include source document/page references. Standalone greetings are handled without RAG retrieval.")
    if not docs:
        st.info("Upload at least one PDF before asking document-specific questions.")
    doc_options = {document_option_label(doc): doc["id"] for doc in docs}
    selected_names = st.multiselect("Search scope", list(doc_options.keys()), default=list(doc_options.keys()), help="Leave all selected to search across the full document library.")
    selected_ids = [doc_options[name] for name in selected_names] if selected_names else []

    if "chat_messages" not in st.session_state:
        st.session_state.chat_messages = []
    for message in st.session_state.chat_messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            if message.get("sources"):
                with st.expander(f"Sources and supporting context ({len(message['sources'])})"):
                    for source in message["sources"]:
                        st.markdown(
                            f'<div class="qa-source"><div class="qa-source-title">{html.escape(source["document_name"])}</div>'
                            f'<div class="qa-source-meta">{html.escape(source["source_id"])} · Page {source["page"]} · Relevance {source["relevance"]:.2f}</div>'
                            f'<div class="qa-source-context">{html.escape(source["supporting_context"])}</div></div>',
                            unsafe_allow_html=True,
                        )
    if docs and not selected_names:
        st.warning("Select at least one source document to start a document-grounded chat.")
    prompt = st.chat_input("Ask about a requirement, rule, workflow, or API...", disabled=bool(docs) and not bool(selected_names))
    if prompt:
        st.session_state.chat_messages.append({"role": "user", "content": prompt})
        try:
            with st.spinner("Searching your documents and preparing an evidence-based answer..."):
                result = post("/chat", {"question": prompt, "document_ids": selected_ids or None})
            st.session_state.chat_messages.append({
                "role": "assistant",
                "content": result["answer"],
                "sources": result.get("sources", []),
            })
            st.rerun()
        except APIError as exc:
            st.error(str(exc))
    if st.session_state.chat_messages and st.button("Clear conversation"):
        st.session_state.chat_messages = []
        st.rerun()


def render_artifact_generator(kind: str, title: str, subtitle: str, quantity_default: int = 12) -> None:
    hero("AI-POWERED QA DESIGN", title, subtitle)
    analytics, docs, health, err = load_data()
    if err:
        st.error(err)
        return
    if not docs:
        st.info("Upload and index a PDF before generating artifacts.")
        return
    with st.form(f"generate_{kind}"):
        focus = st.text_input("Focus area (optional)", placeholder="e.g. merchant login, password reset, create shipment API")
        quantity = st.slider("Maximum number of items", min_value=1, max_value=40, value=quantity_default) if kind in {"test_cases", "scenarios", "acceptance_tests"} else 1
        doc_labels = [document_option_label(doc) for doc in docs]
        selected_names = st.multiselect("Source documents", doc_labels, default=doc_labels, key=f"scope_{kind}")
        ids_by_name = {document_option_label(doc): doc["id"] for doc in docs}
        submitted = st.form_submit_button("✨ Generate with local AI", type="primary", use_container_width=True)
    if submitted:
        selected_ids = [ids_by_name[name] for name in selected_names]
        if not selected_ids:
            st.warning("Select at least one document.")
        else:
            try:
                with st.spinner("Retrieving relevant requirements and generating the artifact with Ollama..."):
                    result = post("/artifacts/generate", {
                        "kind": kind,
                        "focus": focus or None,
                        "document_ids": selected_ids,
                        "quantity": quantity,
                    })
                st.session_state[f"artifact_{kind}"] = result
            except APIError as exc:
                st.error(str(exc))
    result = st.session_state.get(f"artifact_{kind}")
    if not result:
        return
    payload = result.get("payload", {})
    section("Generated result", f"{result.get('total_items', 0)} ITEMS")
    st.caption(f"Model: {result.get('model')} · {result.get('processing_ms', 0):,} ms · {result.get('retrieved_chunks', 0)} retrieved chunks")
    items = payload.get("items", [])
    if items:
        show_df = pd.DataFrame([{
            "ID": item.get("id"),
            "Title": item.get("title"),
            "Type": item.get("type"),
            "Preconditions": item.get("preconditions"),
            "Steps": "\n".join(item.get("steps", [])),
            "Expected Result": item.get("expected_result"),
            "Priority": item.get("priority"),
            "Severity": item.get("severity"),
            "Requirement Reference": item.get("requirement_reference"),
        } for item in items])
        st.dataframe(show_df, use_container_width=True, hide_index=True)
        for item in items:
            with st.expander(f"{item.get('id')} · {item.get('title')}"):
                st.markdown(f"**Type:** {item.get('type')}  ·  **Priority:** {item.get('priority')}  ·  **Severity:** {item.get('severity')}")
                st.markdown(f"**Preconditions**\n\n{item.get('preconditions') or 'Not specified'}")
                st.markdown("**Test steps**")
                for step in item.get("steps", []):
                    st.write(step)
                st.markdown(f"**Expected result**\n\n{item.get('expected_result') or 'Not specified'}")
    elif kind == "gap_analysis":
        render_gap_payload(payload)
    elif kind == "summary":
        for label, key in [("Executive Summary", "executive_summary"), ("Functional Summary", "functional_summary"), ("Technical Summary", "technical_summary")]:
            section(label)
            st.write(payload.get(key) or "Not returned")
        if payload.get("key_unknowns"):
            section("Key unknowns")
            for unknown in payload["key_unknowns"]:
                st.warning(unknown)
    elif kind == "risk_analysis":
        risks = payload.get("risks", [])
        if risks:
            st.dataframe(pd.DataFrame(risks), use_container_width=True, hide_index=True)
        else:
            st.info("No risks returned in structured output.")
    if payload.get("generation_note"):
        st.warning(payload["generation_note"])
        if payload.get("raw_response"):
            with st.expander("View raw model response"):
                st.code(payload["raw_response"])
    if result.get("sources"):
        with st.expander("Evidence used by the generator"):
            for source in result["sources"]:
                st.write(f"**{source['document_name']} — page {source['page']}** · {source['source_id']}")
                st.caption(source["supporting_context"])
    section("Export")
    show_exports(kind, payload, title)


def render_gap_payload(payload: dict) -> None:
    observation = payload.get("executive_observation")
    if observation:
        st.info(observation)
    categories = [
        ("ambiguities", "Ambiguities"),
        ("missing_requirements", "Missing requirements"),
        ("contradictions", "Contradictions"),
        ("missing_acceptance_criteria", "Missing acceptance criteria"),
        ("risks", "Risks"),
    ]
    cols = st.columns(len(categories))
    for col, (key, label) in zip(cols, categories):
        with col:
            kpi(label, len(payload.get(key, []) or []), "Identified observations")
    for key, label in categories:
        entries = payload.get(key, []) or []
        section(label, f"{len(entries)} FINDINGS")
        if not entries:
            st.success("No findings returned in this category.")
        for index, entry in enumerate(entries, start=1):
            if isinstance(entry, dict):
                heading = entry.get("item", f"Finding {index}")
                with st.expander(f"{index}. {heading}"):
                    st.markdown(f"**Evidence:** {entry.get('evidence', 'Not provided')}")
                    st.markdown(f"**Impact:** {entry.get('impact', 'Not provided')}")
                    st.markdown(f"**Recommendation:** {entry.get('recommendation', 'Not provided')}")
                    st.caption(f"Severity: {entry.get('severity', 'Unknown')}")
            else:
                st.write(str(entry))


def render_analytics(analytics: dict) -> None:
    hero("PERFORMANCE & TRACEABILITY", "Analytics workspace.",
         "Monitor generated test assets, requirement quality signals, and local AI activity. Metrics are based on saved artifacts and application events.")
    qa = analytics["qa_metrics"]
    req = analytics["requirement_analysis"]
    usage = analytics["ai_usage"]
    doc = analytics["documents"]
    section("Document intelligence")
    cols = st.columns(4)
    for col, label, value in zip(cols, ["Documents", "Pages", "Requirements*", "User stories*"], [doc["total_documents"], doc["total_pages"], doc["requirements_count"], doc["user_stories_count"]]):
        with col:
            kpi(label, value)
    section("Test generation metrics")
    cols = st.columns(4)
    for col, label, value in zip(cols, ["Test cases", "Positive", "Negative", "Boundary"], [qa["total_generated_test_cases"], qa["positive_tests"], qa["negative_tests"], qa["boundary_tests"]]):
        with col:
            kpi(label, value)
    col1, col2 = st.columns(2)
    with col1:
        prio = qa.get("priority_distribution", {})
        df = pd.DataFrame({"Priority": list(prio), "Count": list(prio.values())})
        if not df.empty:
            st.plotly_chart(px.pie(df, names="Priority", values="Count", hole=.55, title="Priority split"), use_container_width=True)
    with col2:
        types = qa.get("test_type_distribution", {})
        df = pd.DataFrame({"Type": list(types), "Count": list(types.values())})
        if not df.empty:
            st.plotly_chart(px.bar(df, x="Type", y="Count", color="Type", title="Test design mix", text_auto=True), use_container_width=True)
    section("Requirement analysis & risk")
    gap_data = {
        "Missing requirements": req["missing_requirements"],
        "Ambiguities": req["ambiguous_requirements"],
        "Contradictions": req["contradictions"],
        "Missing acceptance criteria": req["missing_acceptance_criteria"],
        "Risks": req["risks"],
    }
    gap_df = pd.DataFrame({"Finding": list(gap_data), "Count": list(gap_data.values())})
    st.plotly_chart(px.bar(gap_df, x="Finding", y="Count", color="Count", title="Requirement quality signals", text_auto=True), use_container_width=True)
    quality_trend = req.get("quality_trend", [])
    if quality_trend:
        trend_df = pd.DataFrame(quality_trend).fillna(0)
        trend_columns = [column for column in ["ambiguities", "missing_requirements", "contradictions", "missing_acceptance_criteria", "risks"] if column in trend_df]
        if trend_columns:
            trend_long = trend_df.melt(id_vars=["date"], value_vars=trend_columns, var_name="Issue", value_name="Findings")
            st.plotly_chart(px.line(trend_long, x="date", y="Findings", color="Issue", markers=True, title="Requirement quality trend across gap analyses"), use_container_width=True)
    # Severity heatmap from recorded gap findings (not generated from document counts).
    severity_matrix = req.get("issue_severity_matrix", {})
    heat_col, risk_col = st.columns(2)
    with heat_col:
        if severity_matrix:
            cats = list(severity_matrix.keys())
            levels = ["High", "Medium", "Low"]
            z = [[severity_matrix.get(category, {}).get(level, 0) for level in levels] for category in cats]
            heat = go.Figure(data=go.Heatmap(z=z, x=levels, y=cats, colorscale="Blues", text=z, texttemplate="%{text}"))
            heat.update_layout(title="Issue severity heatmap", height=320, margin=dict(l=5,r=5,t=45,b=5), paper_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(heat, use_container_width=True, config={"displayModeBar": False})
        else:
            st.info("Run Gap Analysis to populate the issue severity heatmap.")
    with risk_col:
        risk_matrix = req.get("risk_matrix", {})
        if risk_matrix:
            levels = ["High", "Medium", "Low"]
            z = [[risk_matrix.get(likelihood, {}).get(impact, 0) for impact in levels] for likelihood in levels]
            matrix = go.Figure(data=go.Heatmap(z=z, x=["Impact: High", "Impact: Medium", "Impact: Low"], y=["Likelihood: High", "Likelihood: Medium", "Likelihood: Low"], colorscale="Reds", text=z, texttemplate="%{text}"))
            matrix.update_layout(title="Likelihood × impact risk matrix", height=320, margin=dict(l=5,r=5,t=45,b=5), paper_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(matrix, use_container_width=True, config={"displayModeBar": False})
        else:
            st.info("Generate a QA Risk Analysis with stated likelihood and impact to populate the risk matrix.")
    st.markdown('<div class="qa-note">A defensible requirement coverage value needs traceability records linking each requirement ID to one or more test cases and execution results. This version does not manufacture a coverage percentage from document counts.</div>', unsafe_allow_html=True)
    section("AI usage")
    cols = st.columns(4)
    for col, label, value in zip(cols, ["Questions", "Artifacts", "Average processing", "Retrieved chunks"], [usage["questions_asked"], usage["generated_artifacts"], f"{usage['average_processing_ms']:,} ms", usage["retrieved_chunks"]]):
        with col:
            kpi(label, value)
    dist = usage.get("artifact_type_distribution", {})
    if dist:
        dist_df = pd.DataFrame({"Artifact": list(dist), "Generations": list(dist.values())})
        st.plotly_chart(px.bar(dist_df, x="Artifact", y="Generations", title="Artifact generation by type", text_auto=True), use_container_width=True)
    trend = usage.get("daily_activity", [])
    if trend:
        trend_df = pd.DataFrame(trend).fillna(0)
        if "questions" not in trend_df: trend_df["questions"] = 0
        if "artifacts" not in trend_df: trend_df["artifacts"] = 0
        trend_long = trend_df.melt(id_vars=["date"], value_vars=["questions", "artifacts"], var_name="Activity", value_name="Count")
        st.plotly_chart(px.line(trend_long, x="date", y="Count", color="Activity", markers=True, title="AI activity trend"), use_container_width=True)
    st.caption("*Counts are heuristic estimates from uploaded PDF text, not formally validated requirement records.")


def render_settings(health: dict | None) -> None:
    hero("WORKSPACE CONFIGURATION", "Settings & system health.",
         "This build is designed for a local, single-user portfolio environment. Model execution and document embeddings stay on your machine when Ollama is configured locally.")
    if not health:
        st.error("Backend health endpoint is unavailable.")
        return
    cols = st.columns(3)
    with cols[0]:
        kpi("API status", health.get("status", "Unknown"), "FastAPI service")
    with cols[1]:
        kpi("Ollama", "Connected" if health.get("ollama_available") else "Offline", "Local model runtime")
    with cols[2]:
        kpi("Configured model", health.get("configured_model", "Unknown"), "Set in .env")
    section("Model availability")
    if health.get("configured_model_available"):
        st.success(f"{health['configured_model']} is available in the Ollama model list.")
    else:
        st.warning(f"Model `{health.get('configured_model')}` is not currently available. Run `ollama pull {health.get('configured_model')}` in a terminal.")
    st.write("**Models detected by Ollama**")
    st.code("\n".join(health.get("available_models", [])) or "No local models detected")
    section("Recommended local setup")
    st.code("ollama serve\nollama pull qwen2.5:3b\n# Then start the FastAPI and Streamlit services", language="bash")
    st.markdown('<div class="qa-note">Security note: this starter is not configured for multi-user internet exposure. Before deploying publicly, add authentication, per-user document isolation, rate limits, secrets management, audit retention, and a hardened upload policy.</div>', unsafe_allow_html=True)


# Sidebar shell
if "theme" not in st.session_state:
    st.session_state.theme = "Dark"
with st.sidebar:
    st.markdown('<div class="qa-brand"><div class="qa-mark">🧭</div><div><div class="qa-brand-name">QA Copilot</div><div class="qa-brand-sub">Requirements intelligence</div></div></div>', unsafe_allow_html=True)
    st.caption("LOCAL AI WORKSPACE")
    selected = st.radio("Navigation", NAV_ITEMS, label_visibility="collapsed")
    st.divider()
    st.session_state.theme = st.selectbox("Appearance", ["Dark", "Light"], index=0 if st.session_state.theme == "Dark" else 1)
    st.caption("Powered by Ollama · LangChain · Chroma")

inject_styles(st.session_state.theme)
analytics, documents, health, load_error = load_data()
if load_error:
    hero("SYSTEM CONNECTION", "Start your QA workspace.", "The Streamlit interface is running, but it cannot reach the FastAPI service yet.")
    st.error(load_error)
    st.code("# Terminal 1 — from the project root\nuvicorn backend.app.main:app --reload\n\n# Terminal 2 — from the project root\nstreamlit run frontend/app.py", language="bash")
    st.stop()

if selected.startswith("🏠"):
    render_dashboard(analytics, documents, health)
elif selected.startswith("📄"):
    render_documents(documents)
elif selected.startswith("💬"):
    render_chat(documents)
elif selected.startswith("📝"):
    render_artifact_generator("test_cases", "Test cases built from evidence.", "Generate positive, negative, boundary, edge, and functional test cases with preconditions, steps, expected results, priority, severity, and requirement references.")
elif selected.startswith("📋"):
    render_artifact_generator("scenarios", "Explore the complete test surface.", "Generate happy-path, negative, regression, and integration test scenarios from the uploaded specifications.")
elif selected.startswith("✅"):
    render_artifact_generator("acceptance_tests", "Validate business outcomes.", "Generate acceptance test cases and UAT scenarios based on documented user stories, business rules, and acceptance criteria.")
elif selected.startswith("🔍"):
    render_artifact_generator("gap_analysis", "Find requirement quality gaps.", "Identify ambiguities, missing requirements, contradictions, missing acceptance criteria, and delivery risks. Treat unknowns as clarification items, not invented defects.", 1)
elif selected.startswith("🧾"):
    render_artifact_generator("summary", "Make the specification easier to understand.", "Generate executive, functional, and technical summaries, plus a list of important unknowns that need clarification.", 1)
elif selected.startswith("⚠️"):
    render_artifact_generator("risk_analysis", "Surface the risks that matter to QA.", "Assess evidence-backed QA and delivery risks with likelihood, impact, severity, mitigation, and verification approach.", 1)
elif selected.startswith("📊"):
    render_analytics(analytics)
elif selected.startswith("⚙️"):
    render_settings(health)
