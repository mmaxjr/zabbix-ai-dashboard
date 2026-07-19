# Zabbix AI Dashboard

Dashboard em Streamlit que consome a API do Zabbix (hosts, problemas
ativos, severidade) e usa uma IA gratuita (Groq / Llama 3.3) só pra
escrever o resumo executivo do dia — números e gráficos são sempre dado
real do Zabbix, a IA nunca inventa métrica.

## Arquivo

| Arquivo | O que é |
|---|---|
| `app.py` | O dashboard Streamlit completo (conexão, métricas, gráfico, resumo por IA). |

## Como funciona

```
 Zabbix API                 Streamlit                    IA (Groq)
 ┌────────────────┐   JSON-RPC   ┌───────────────────┐   ┌──────────────────┐
 │ host.get        │─────────────▶│ métricas, tabela,  │──▶│ escreve resumo    │
 │ problem.get     │              │ gráfico (dado real)│   │ executivo em texto│
 └────────────────┘              └───────────┬─────────┘   └──────────────────┘
                                              │
                                              ▼
                                    tela do navegador
```

1. **Conexão** — a barra lateral pede a URL do Zabbix e um API Token
   (Zabbix 6.4+ permite gerar token direto em *Administration > API tokens*,
   sem precisar de usuário/senha no código).
2. **`fetch_hosts` / `fetch_problems`** — chamam `host.get` e `problem.get`
   via JSON-RPC. Os resultados ficam em cache por 60s/300s
   (`@st.cache_data`) pra não bater na API a cada interação da tela.
3. **`build_dataframe`** — transforma a resposta do Zabbix num DataFrame
   pandas (host, problema, severidade traduzida, data/hora).
4. **Métricas e gráfico** — tudo isso é renderizado direto do DataFrame,
   sem IA: total de hosts, total de problemas ativos, quantos são
   severidade alta/desastre, gráfico de barras por severidade, tabela
   detalhada.
5. **`generate_executive_summary`** — só quando você clica no botão,
   monta um resumo agregado (contagem por severidade, hosts com mais
   problemas, exemplos de descrição) e manda pra IA escrever um texto
   corrido de 4-6 frases, em português, para leitura de liderança
   não-técnica. A IA só redige o texto — os números vêm prontos, ela não
   "inventa" métrica.

## Configuração

```bash
pip install streamlit requests groq pandas

export GROQ_API_KEY="sua_chave"          # console.groq.com/keys
export ZABBIX_URL="http://zabbix.exemplo.com"    # opcional, só preenche o campo
export ZABBIX_TOKEN="seu_token"                  # opcional, idem
```

### Gerando o API Token no Zabbix

No Zabbix 6.4+: *Administration > General > API tokens > Create API token*,
associe a um usuário com permissão de leitura nos hosts que quer ver, e
copie o token gerado (só aparece uma vez).

## Rodando

```bash
streamlit run app.py
```

Abre em `http://localhost:8501`. Preenche URL + token na barra lateral,
clica em "Carregar dados", e depois em "Gerar resumo executivo com IA"
quando quiser o texto.

## Status do projeto

Projeto de estudo. Próximos passos possíveis: histórico de problemas
resolvidos (não só os ativos), agendamento automático do resumo (enviar
por e-mail/Slack todo dia às 8h em vez de esperar clique manual), e
comparação com o dia anterior ("piorou ou melhorou em relação a ontem").
