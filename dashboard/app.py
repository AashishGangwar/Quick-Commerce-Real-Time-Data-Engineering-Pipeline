import os
import requests
import pandas as pd
import streamlit as st

API = os.getenv("API_BASE_URL", "http://localhost:8000")
st.set_page_config(page_title="QuickCommerce Intelligence", page_icon="◈", layout="wide", initial_sidebar_state="expanded")

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Space+Grotesk:wght@500;600;700&display=swap');
:root { --bg:#090d14; --panel:#111824; --panel2:#151f2d; --line:#243244; --muted:#8b9bb0; --text:#edf3fb; --cyan:#55d6d0; --blue:#7aa7ff; }
html, body, [class*="css"] { font-family:'DM Sans',sans-serif; }
.stApp { background:radial-gradient(ellipse at 80% 0%, #15263a 0%, #090d14 42%); color:var(--text); }
.block-container { max-width:1480px; padding-top:2.1rem; padding-bottom:3rem; }
h1,h2,h3 { font-family:'Space Grotesk',sans-serif!important; letter-spacing:-.035em; color:#f4f7fb!important; }
h1 { font-size:2.35rem!important; }
[data-testid="stSidebar"] { background:#0d1420; border-right:1px solid #1e2b3c; }
[data-testid="stMetric"] { background:linear-gradient(145deg,#141f2d,#101722); border:1px solid #263548; padding:17px 19px; border-radius:13px; }
[data-testid="stMetricLabel"] { color:#9bacc0!important; font-size:.82rem!important; }
[data-testid="stMetricValue"] { color:#f2f7ff!important; font-family:'Space Grotesk',sans-serif; }
[data-testid="stMetricDelta"] { font-size:.78rem!important; }
div[data-testid="stVerticalBlockBorderWrapper"] { border-color:#263548!important; background:#101824; border-radius:14px; }
.stButton>button { border:1px solid #33465d; background:#172334; color:#e9f2ff; border-radius:9px; font-weight:600; }
.stButton>button[kind="primary"] { background:#176c75; border:1px solid #258f96; color:white; }
.stTextInput input { background:#111c2a; border:1px solid #34465c; color:#f4f7fb; border-radius:10px; }
.stDataFrame { border:1px solid #273548; border-radius:10px; overflow:hidden; }
.qc-eyebrow { color:#55d6d0; font-size:.72rem; font-weight:700; letter-spacing:.16em; text-transform:uppercase; }
.qc-sub { color:#93a3b7; font-size:.92rem; margin-top:-.55rem; }
.qc-card { background:linear-gradient(145deg,#131e2c,#101722); border:1px solid #263548; padding:16px 18px; border-radius:13px; min-height:100px; }
.qc-card-label { color:#91a2b7; font-size:.75rem; text-transform:uppercase; letter-spacing:.08em; }
.qc-card-value { color:#f2f7ff; font-family:'Space Grotesk'; font-size:1.55rem; font-weight:600; margin-top:7px; }
.qc-card-note { color:#7f91a7; font-size:.75rem; margin-top:3px; }
.qc-good { color:#62d9ae; } .qc-warn { color:#f0bd68; } .qc-bad { color:#ff7c86; }
hr { border-color:#253347!important; }
</style>
""", unsafe_allow_html=True)

def get_json(path, timeout=8):
    r = requests.get(f"{API}{path}", timeout=timeout)
    r.raise_for_status()
    return r.json()

def metric_card(label, value, note=""):
    st.markdown(f'<div class="qc-card"><div class="qc-card-label">{label}</div><div class="qc-card-value">{value}</div><div class="qc-card-note">{note}</div></div>', unsafe_allow_html=True)

def status_label(value):
    return str(value or "unknown").replace("_", " ").title()

try:
    snap = get_json("/observability")
    api_up = True
except Exception as exc:
    snap, api_up = {}, False
    api_error = str(exc)

with st.sidebar:
    st.markdown('<div class="qc-eyebrow">QUICKCOMMERCE / DATA PLATFORM</div>', unsafe_allow_html=True)
    st.markdown("## ◈ Intelligence")
    st.caption("Operations control room")
    page = st.radio("WORKSPACE", ["Overview", "Live operations", "Pipeline observability", "Data quality", "Lineage", "AI analytics"], label_visibility="visible")
    st.divider()
    st.markdown("**Platform status**")
    st.markdown(f'<span class="{"qc-good" if api_up else "qc-bad"}">● {"API connected" if api_up else "API unavailable"}</span>', unsafe_allow_html=True)
    if st.button("↻ Refresh snapshot", use_container_width=True):
        st.rerun()
    st.caption("Local development environment · synthetic dataset")

st.markdown('<div class="qc-eyebrow">QUICKCOMMERCE INTELLIGENCE</div>', unsafe_allow_html=True)
st.title(page)
st.markdown('<div class="qc-sub">A governed analytics and streaming data platform for quick-commerce operations.</div>', unsafe_allow_html=True)
if not api_up:
    st.error(f"Observability API unavailable: {api_error}. Check the API container and refresh.")
    st.stop()

db = snap.get("database", {})
services = snap.get("services", {})
spark = snap.get("spark", {})
consumer = snap.get("kafka_consumer", {})
dq = snap.get("data_quality", {})
lineage = snap.get("lineage", [])

if page == "Overview":
    st.markdown("### Business pulse")
    cols = st.columns(4)
    cols[0].metric("Orders", f'{db.get("orders",0):,}')
    cols[1].metric("Gross merchandise value", f'₹{db.get("gmv",0):,.2f}')
    cols[2].metric("Average order value", f'₹{db.get("aov",0):,.2f}')
    cols[3].metric("Events processed", f'{db.get("events_processed",0):,}')
    st.markdown("### Platform at a glance")
    health = [
        ("PostgreSQL", services.get("postgres",{}).get("status","unknown")),
        ("Redpanda", services.get("redpanda",{}).get("status","unknown")),
        ("Event consumer", consumer.get("status","unknown")),
        ("Spark streaming", spark.get("status","unknown")),
        ("Data quality", dq.get("status","unknown")),
    ]
    cols = st.columns(5)
    for col,(name,state) in zip(cols,health):
        col.markdown(f'<div class="qc-card"><div class="qc-card-label">{name}</div><div class="qc-card-value" style="font-size:1.08rem">{status_label(state)}</div></div>',unsafe_allow_html=True)
    st.markdown("### Warehouse readiness")
    models = db.get("warehouse_models_present",[])
    if models:
        st.dataframe(pd.DataFrame({"Model":models,"Layer":["Fact" if x.startswith("fct_") else "Mart" for x in models]}),hide_index=True,use_container_width=True)
    else: st.info("No analytics models detected yet.")
    st.caption(f"Snapshot generated: {snap.get('generated_at','unknown')}")

elif page == "Live operations":
    st.markdown("### Event pipeline")
    c = st.columns(4)
    c[0].metric("Events processed", f'{db.get("events_processed",0):,}')
    c[1].metric("Unique event IDs", f'{db.get("unique_events_processed",0):,}')
    c[2].metric("Consumer lag", str(consumer.get("total_lag")) if consumer.get("total_lag") is not None else status_label(consumer.get("status")))
    c[3].metric("Partitions monitored", len(consumer.get("partitions",[])))
    left,right=st.columns(2)
    with left:
        st.markdown("#### Event timestamps")
        st.write("Latest order",db.get("latest_order_at") or "No order timestamp")
        st.write("Latest processed event",db.get("latest_event_processed_at") or "No processed event")
    with right:
        st.markdown("#### Kafka consumer offsets")
        if consumer.get("partitions"): st.dataframe(pd.DataFrame(consumer["partitions"]),hide_index=True,use_container_width=True)
        elif consumer.get("error"): st.warning(consumer["error"])
        else: st.info("No consumer offset data available.")

elif page == "Pipeline observability":
    st.markdown("### Service health")
    rows=[]
    for name,info in services.items():
        rows.append({"Service":name.title(),"Status":status_label(info.get("status")),"Latency (ms)":info.get("latency_ms")})
    rows.append({"Service":"Spark","Status":status_label(spark.get("status")),"Latency (ms)":None})
    rows.append({"Service":"Kafka consumer","Status":status_label(consumer.get("status")),"Latency (ms)":None})
    st.dataframe(pd.DataFrame(rows),hide_index=True,use_container_width=True)
    st.markdown("### Streaming telemetry")
    c=st.columns(3)
    c[0].metric("Parquet files",spark.get("parquet_file_count",0))
    c[1].metric("Checkpoint", "Present" if spark.get("checkpoint_directory_present") else "Not detected")
    c[2].metric("Consumer lag",consumer.get("total_lag") if consumer.get("total_lag") is not None else "Unavailable")
    st.write("Latest Spark output",spark.get("latest_output_at") or "No output detected")
    st.caption("Spark output and consumer lag are runtime diagnostics from the local single-node environment.")

elif page == "Data quality":
    st.markdown("### Latest quality run")
    if dq.get("status")=="available":
        c=st.columns(4)
        c[0].metric("Quality score",f'{dq.get("quality_score") or 0:.2f}%')
        c[1].metric("Checks",dq.get("total_checks",0))
        c[2].metric("Passed",dq.get("passed_checks",0))
        c[3].metric("Failed / warnings",dq.get("failed_checks",0))
        st.write("Completed at",dq.get("completed_at") or "Not recorded")
        st.info("The quality score reflects the latest persisted audit run. Review warnings separately; they are not automatically blocking failures.")
    else:
        st.info("No persisted data-quality run was found. Run `python quality/run_quality_checks.py` from the project folder.")
    st.markdown("### Quality governance")
    st.write("Checks cover identifiers, referential integrity, order values, quantities, accepted statuses, delivery-duration completeness and source-to-warehouse reconciliation.")
    st.caption("Detailed check history is stored in analytics.dq_runs and analytics.dq_results.")

elif page == "Lineage":
    st.markdown("### End-to-end system lineage")
    st.caption("Implemented system-level lineage. Column-level lineage is not currently implemented.")
    stages = [
        ("01","Operational API","FastAPI","Orders and lifecycle events"),
        ("02","Event broker","Redpanda / Kafka API","order-events topic"),
        ("03","Event consumer","Python KafkaConsumer","processed_events"),
        ("04","Stream processing","PySpark Structured Streaming","Windowed Parquet aggregates"),
        ("05","Warehouse","dbt + PostgreSQL","Dimensions, facts and marts"),
        ("06","Data quality","Python SQL checks","Persisted audit results"),
        ("07","Semantic analytics","Approved SQL templates","Governed business metrics"),
    ]
    for n,name,tech,out in stages:
        st.markdown(f'<div class="qc-card" style="margin-bottom:9px;min-height:0"><div class="qc-eyebrow">STAGE {n}</div><div style="font-size:1.05rem;font-weight:700;margin:4px 0">{name}</div><div style="color:#55d6d0;font-size:.8rem">{tech}</div><div class="qc-card-note">{out}</div></div>',unsafe_allow_html=True)
    if lineage: st.dataframe(pd.DataFrame(lineage),hide_index=True,use_container_width=True)

elif page == "AI analytics":
    st.markdown("### Ask the warehouse")
    st.caption("Natural-language intent classification maps to reviewed, read-only SQL templates. The model never writes or executes SQL.")
    examples=["Which stores have the highest GMV?","Show daily GMV trend","Show sales by product category","Show orders by status","Compare average delivery time by store","Show business performance summary"]
    with st.expander("Example questions",expanded=True):
        st.write(" · ".join(f"`{x}`" for x in examples))
    question=st.text_input("Business question",placeholder="e.g. Which stores have the highest GMV?",max_chars=500,key="phase8_ai_question")
    if st.button("Run governed analysis",type="primary",disabled=not question.strip()):
        try:
            response=requests.post(f"{API}/ai/query",json={"question":question},timeout=20)
            try: result=response.json()
            except Exception: result={"message":response.text}
            # FastAPI wraps HTTPException payloads under "detail".
            if isinstance(result.get("detail"), dict):
                result = result["detail"]
            if response.status_code==429 or result.get("error_code") in ("insufficient_quota", "credit_balance_exhausted"):
                st.error("OpenAI API credits exhausted. Add credits to continue using AI analytics.")
                st.caption(result.get("message","The AI provider returned insufficient_quota."))
            elif response.status_code>=400:
                st.error(result.get("message","AI analytics request failed."))
                if result.get("error_code"): st.caption(f'Error code: {result["error_code"]}')
                if result.get("detail"): st.caption(str(result["detail"]))
            elif result.get("status")=="success":
                st.success(result.get("title","Analysis complete"))
                st.write(result.get("description",""))
                frame=pd.DataFrame(result.get("rows",[]))
                if not frame.empty:
                    st.dataframe(frame,hide_index=True,use_container_width=True)
                    numeric=frame.select_dtypes(include="number").columns.tolist()
                    label=next((c for c in frame.columns if c not in numeric),None)
                    if len(frame)>1 and numeric and label:
                        st.markdown("#### Result visualisation")
                        st.bar_chart(frame.set_index(label)[numeric[:2]])
                st.caption(f'Source: {", ".join(result.get("source_models",[]))} · SQL policy: approved, read-only template')
                st.caption(f'Intent routing: {result.get("interpretation",{}).get("mode","not reported")}')
            elif result.get("status")=="unsupported":
                st.warning(result.get("message","Question not supported."))
                st.write("Supported analyses:",", ".join(result.get("supported_questions",[])))
            else:
                st.error(result.get("message","AI analytics could not complete the request."))
        except requests.RequestException as exc:
            st.error(f"Could not reach the analytics API: {exc}")
    with st.expander("Semantic catalogue and governance"):
        try:
            catalog=get_json("/ai/catalog")
            cfg=catalog.get("llm",{})
            st.write("Provider mode",cfg.get("mode","unknown"))
            st.write("Model",cfg.get("model","unknown"))
            if cfg.get("enabled"): st.success("API key detected in the API container environment.")
            else: st.info("No API key configured. Approved deterministic routing is active.")
            st.json(catalog)
        except Exception as exc: st.warning(f"Catalogue unavailable: {exc}")

st.divider()
st.caption("QuickCommerce Intelligence · Portfolio engineering project · Synthetic operational dataset")
