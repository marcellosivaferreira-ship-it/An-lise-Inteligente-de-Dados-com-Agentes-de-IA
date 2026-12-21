"""Data Pilot: painel de vendas + conversa com os dados.

Rode com:  streamlit run app.py   (não com "python app.py")
"""
import plotly.express as px
import streamlit as st

from src import chat, metrics, tools
from src.data_prep import ARQUIVO_BRUTO, ARQUIVO_LIMPO, carregar_bruto, carregar_limpo, limpar, salvar_limpo

ROXO = "#660099"

st.set_page_config(page_title="Data Pilot", page_icon="📊", layout="wide")


def brl(valor: float) -> str:
    """Formata em reais no padrão brasileiro: R$ 1.234,56."""
    return "R$ " + f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


@st.cache_data(show_spinner="Carregando dados...")
def carregar_dados():
    if not ARQUIVO_LIMPO.exists():  # primeira execução: gera o arquivo limpo
        limpo, _ = limpar(carregar_bruto(ARQUIVO_BRUTO))
        salvar_limpo(limpo)
    return carregar_limpo()


df = carregar_dados()

# ------------------------------------------------------------------ menu
st.sidebar.title("📊 Data Pilot")
menu = st.sidebar.radio("Menu", ["Painel", "Conversa com os dados"], label_visibility="collapsed")
st.sidebar.caption("O Python calcula; a IA só explica.")


# ------------------------------------------------------------------ painel
def pagina_painel():
    st.title("Painel de vendas")
    categorias = ["Todas"] + tools.categorias_disponiveis(df)
    escolha = st.selectbox("Categoria", categorias)
    filtro = {"categoria": None if escolha == "Todas" else escolha}

    st.caption("Métricas sobre pedidos concluídos (a taxa de cancelamento considera todos os pedidos).")
    c1, c2, c3 = st.columns(3)
    c1.metric("Receita total", brl(metrics.receita_total(df, **filtro)))
    c2.metric("Pedidos", f"{metrics.total_pedidos(df, **filtro):,}".replace(",", "."))
    c3.metric("Ticket médio", brl(metrics.ticket_medio(df, **filtro)))
    c4, c5, c6 = st.columns(3)
    c4.metric("Clientes únicos", f"{metrics.clientes_unicos(df, **filtro):,}".replace(",", "."))
    c5.metric("Taxa de cancelamento", f"{metrics.taxa_cancelamento(df, **filtro) * 100:.1f}%".replace(".", ","))
    c6.metric("Receita média por cliente", brl(metrics.receita_media_por_cliente(df, **filtro)))

    esq, dir_ = st.columns([3, 2])
    with esq:
        mensal = metrics.receita_por_mes(df, **filtro)
        fig = px.bar(mensal, x="mes", y="receita", title="Receita por mês",
                     labels={"mes": "Mês", "receita": "Receita (R$)"}, color_discrete_sequence=[ROXO])
        fig.update_layout(margin=dict(t=50, b=10), yaxis_tickprefix="R$ ")
        st.plotly_chart(fig, width="stretch")
    with dir_:
        top = metrics.top_cidades(df, n=5, **filtro).sort_values("receita")
        fig2 = px.bar(top, x="receita", y="cidade", orientation="h", title="Top 5 cidades que mais vendem",
                      labels={"cidade": "", "receita": "Receita (R$)"}, color_discrete_sequence=[ROXO])
        fig2.update_layout(margin=dict(t=50, b=10), xaxis_tickprefix="R$ ")
        st.plotly_chart(fig2, width="stretch")


# ------------------------------------------------------------------ conversa
def pagina_chat():
    st.title("Conversa com os dados")
    st.caption(f"Modelo: `{chat.modelo_configurado()}` · O modelo escolhe uma ferramenta e o Python calcula o número.")

    if not chat.chave_configurada():
        st.warning("Chave do OpenRouter não configurada. Copie `.env.example` para `.env`, "
                   "preencha `OPENROUTER_API_KEY` e reinicie o app.")

    with st.expander("Perguntas para testar"):
        st.markdown(
            "- Qual foi a receita total?\n"
            "- Qual o ticket médio da categoria Moda?\n"
            "- Quantos pedidos tivemos em março?\n"
            "- Qual a taxa de cancelamento?\n"
            "- Quais as 3 cidades que mais vendem?\n"
            "- Qual a receita média por cliente?\n"
            "- Quanto vendemos entre 2025-10-01 e 2025-12-15?"
        )

    if "mensagens" not in st.session_state:
        st.session_state["mensagens"] = []
    if st.sidebar.button("Limpar conversa"):
        st.session_state["mensagens"] = []

    for m in st.session_state["mensagens"]:
        with st.chat_message(m["role"]):
            st.markdown(m["content"])
            if m.get("chamadas"):
                with st.expander("Ferramentas chamadas"):
                    for c in m["chamadas"]:
                        st.code(f"{c['ferramenta']}({c['argumentos']})\n→ {c['resultado']}", language="python")

    pergunta = st.chat_input("Pergunte algo sobre as vendas...")
    if not pergunta:
        return

    historico = [{"role": m["role"], "content": m["content"]} for m in st.session_state["mensagens"]]
    st.session_state["mensagens"].append({"role": "user", "content": pergunta})
    with st.chat_message("user"):
        st.markdown(pergunta)

    with st.chat_message("assistant"):
        with st.spinner("Pensando..."):
            try:
                texto, chamadas = chat.responder(pergunta, historico, df)
            except chat.ErroChat as e:
                texto, chamadas = f"⚠️ {e}", []
        st.markdown(texto)
        if chamadas:
            with st.expander("Ferramentas chamadas"):
                for c in chamadas:
                    st.code(f"{c['ferramenta']}({c['argumentos']})\n→ {c['resultado']}", language="python")
    st.session_state["mensagens"].append({"role": "assistant", "content": texto, "chamadas": chamadas})


if menu == "Painel":
    pagina_painel()
else:
    pagina_chat()
