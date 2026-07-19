"""
Dashboard Streamlit que consome a API do Zabbix e usa uma IA gratuita
(Groq / Llama 3.3) só pra escrever o resumo executivo do dia — o resto
(números, tabelas, gráfico) é dado real vindo direto do Zabbix.

Requisitos:
    pip install streamlit requests groq pandas

Rodar:
    export GROQ_API_KEY="sua_chave"
    streamlit run app.py
"""

import json
import os
from collections import Counter

import pandas as pd
import requests
import streamlit as st
from groq import Groq

GROQ_MODEL = "llama-3.3-70b-versatile"

st.set_page_config(page_title="Zabbix + IA — Resumo executivo", layout="wide")


# --- Cliente Zabbix (JSON-RPC) --------------------------------------------------
def zabbix_call(base_url, token, method, params):
    resp = requests.post(
        f"{base_url.rstrip('/')}/api_jsonrpc.php",
        json={"jsonrpc": "2.0", "method": method, "params": params, "id": 1},
        headers={
            "Content-Type": "application/json-rpc",
            "Authorization": f"Bearer {token}",
        },
        timeout=15,
    )
    resp.raise_for_status()
    data = resp.json()
    if "error" in data:
        raise RuntimeError(data["error"])
    return data["result"]


@st.cache_data(ttl=60, show_spinner=False)
def fetch_problems(base_url, token):
    return zabbix_call(
        base_url,
        token,
        "problem.get",
        {
            "output": ["eventid", "name", "severity", "clock"],
            "selectHosts": ["host"],
            "recent": False,
            "sortfield": ["eventid"],
            "sortorder": "DESC",
            "limit": 200,
        },
    )


@st.cache_data(ttl=300, show_spinner=False)
def fetch_hosts(base_url, token):
    return zabbix_call(
        base_url,
        token,
        "host.get",
        {"output": ["hostid", "name", "status"]},
    )


SEVERITY_MAP = {
    "0": "Não classificado",
    "1": "Informação",
    "2": "Aviso",
    "3": "Média",
    "4": "Alta",
    "5": "Desastre",
}


def build_dataframe(problems):
    rows = []
    for p in problems:
        hosts = ", ".join(h["host"] for h in p.get("hosts", []))
        rows.append(
            {
                "host": hosts,
                "problema": p["name"],
                "severidade": SEVERITY_MAP.get(p["severity"], p["severity"]),
                "desde": pd.to_datetime(int(p["clock"]), unit="s"),
            }
        )
    return pd.DataFrame(rows)


# --- IA: resumo executivo ------------------------------------------------------
def generate_executive_summary(df, total_hosts):
    counts_by_severity = df["severidade"].value_counts().to_dict()
    top_hosts = df["host"].value_counts().head(5).to_dict()

    resumo_input = {
        "total_hosts_monitorados": total_hosts,
        "total_problemas_ativos": len(df),
        "problemas_por_severidade": counts_by_severity,
        "hosts_com_mais_problemas": top_hosts,
        "exemplos_de_problemas": df["problema"].head(15).tolist(),
    }

    prompt = f"""Você é um analista de infraestrutura escrevendo o resumo
executivo diário de monitoramento pra liderança não-técnica. Use os dados
abaixo (vindos do Zabbix) pra escrever um resumo curto (4-6 frases), em
português, direto ao ponto, destacando o que precisa de atenção primeiro.
Não invente números que não estão nos dados.

Dados:
{json.dumps(resumo_input, indent=2, ensure_ascii=False)}
"""

    client = Groq(api_key=os.environ["GROQ_API_KEY"])
    completion = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.3,
    )
    return completion.choices[0].message.content


# --- UI --------------------------------------------------------------------------
st.title("📊 Zabbix + IA — Resumo executivo")

with st.sidebar:
    st.header("Conexão")
    zabbix_url = st.text_input("URL do Zabbix", value=os.environ.get("ZABBIX_URL", "http://zabbix.exemplo.com"))
    zabbix_token = st.text_input(
        "API Token", value=os.environ.get("ZABBIX_TOKEN", ""), type="password"
    )
    carregar = st.button("Carregar dados", type="primary")

if not carregar and "df" not in st.session_state:
    st.info("Preencha a conexão na barra lateral e clique em 'Carregar dados'.")
    st.stop()

if carregar:
    with st.spinner("Consultando Zabbix..."):
        hosts = fetch_hosts(zabbix_url, zabbix_token)
        problems = fetch_problems(zabbix_url, zabbix_token)
        st.session_state["df"] = build_dataframe(problems)
        st.session_state["total_hosts"] = len(hosts)

df = st.session_state["df"]
total_hosts = st.session_state["total_hosts"]

col1, col2, col3 = st.columns(3)
col1.metric("Hosts monitorados", total_hosts)
col2.metric("Problemas ativos", len(df))
col3.metric(
    "Severidade alta/desastre",
    int(df["severidade"].isin(["Alta", "Desastre"]).sum()) if not df.empty else 0,
)

st.subheader("Problemas por severidade")
if not df.empty:
    st.bar_chart(df["severidade"].value_counts())
else:
    st.success("Nenhum problema ativo no momento.")

st.subheader("Detalhe dos problemas ativos")
st.dataframe(df, use_container_width=True)

st.subheader("Resumo executivo (gerado por IA)")
if st.button("Gerar resumo executivo com IA"):
    if df.empty:
        st.info("Sem problemas ativos — nada crítico a resumir hoje.")
    else:
        with st.spinner("Consultando a IA..."):
            resumo = generate_executive_summary(df, total_hosts)
        st.markdown(resumo)
