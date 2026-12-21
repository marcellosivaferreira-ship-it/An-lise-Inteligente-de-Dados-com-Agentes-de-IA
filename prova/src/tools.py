"""Etapa 5: ferramentas que o modelo pode chamar.

Cada função de métrica é descrita para o modelo com nome, descrição e
parâmetros (formato de "function calling"). O modelo escolhe a ferramenta; o
código a executa pelo nome e devolve o número calculado pelo Python.
"""
import pandas as pd

from . import metrics
from .data_prep import COLUNAS as C


def categorias_disponiveis(df: pd.DataFrame) -> list[str]:
    return sorted(df[C["categoria"]].dropna().unique().tolist())


def periodo_dos_dados(df: pd.DataFrame) -> tuple[str, str]:
    return df[C["data"]].min().strftime("%Y-%m-%d"), df[C["data"]].max().strftime("%Y-%m-%d")


# --------------------------------------------------------------------------
# Descrição das ferramentas (o que o modelo "enxerga")
# --------------------------------------------------------------------------
def _filtros_schema(categorias: list[str]) -> dict:
    return {
        "categoria": {
            "type": "string",
            "description": "Filtra por categoria de produto. Omita para considerar todas.",
            "enum": categorias,
        },
        "data_inicio": {
            "type": "string",
            "description": "Data inicial do período, no formato AAAA-MM-DD (inclusive). Omita para não limitar.",
        },
        "data_fim": {
            "type": "string",
            "description": "Data final do período, no formato AAAA-MM-DD (inclusive). Omita para não limitar.",
        },
    }


def _ferramenta(nome: str, descricao: str, propriedades: dict) -> dict:
    return {
        "type": "function",
        "function": {
            "name": nome,
            "description": descricao,
            "parameters": {"type": "object", "properties": propriedades, "required": []},
        },
    }


def construir_schemas(categorias: list[str]) -> list[dict]:
    f = _filtros_schema(categorias)
    return [
        _ferramenta("receita_total",
                    "Receita total (em reais) dos pedidos concluídos. Use para perguntas como 'quanto vendemos?' ou 'qual o faturamento?'.", f),
        _ferramenta("total_pedidos",
                    "Quantidade de pedidos concluídos. Use para 'quantos pedidos?' ou 'quantas vendas?'.", f),
        _ferramenta("ticket_medio",
                    "Ticket médio (em reais): receita dividida pelo número de pedidos concluídos.", f),
        _ferramenta("clientes_unicos",
                    "Número de clientes diferentes que tiveram pelo menos um pedido concluído.", f),
        _ferramenta("taxa_cancelamento",
                    "Percentual de pedidos cancelados em relação a todos os pedidos do período.", f),
        _ferramenta("receita_media_por_cliente",
                    "Receita média (em reais) por cliente: receita total dividida pelos clientes únicos.", f),
        _ferramenta("receita_por_mes",
                    "Receita de cada mês (pedidos concluídos). Use para evolução ou comparação entre meses.", f),
        _ferramenta("receita_por_categoria",
                    "Receita de cada categoria, da maior para a menor. Use para 'qual categoria vende mais?'.", f),
        _ferramenta("top_cidades",
                    "Cidades que mais vendem, ordenadas pela receita. Use para 'quais as melhores cidades?'.",
                    {**f, "n": {"type": "integer", "description": "Quantas cidades listar (padrão 5, máximo 20)."}}),
    ]


# --------------------------------------------------------------------------
# Execução (o que o código faz quando o modelo pede uma ferramenta)
# --------------------------------------------------------------------------
def _df_para_lista(df: pd.DataFrame) -> list[dict]:
    return df.to_dict(orient="records")


def executar(nome: str, argumentos: dict | None, df: pd.DataFrame) -> dict:
    """Roda a ferramenta pelo nome. Sempre devolve um dicionário (inclusive em erro)."""
    argumentos = dict(argumentos or {})
    categorias = categorias_disponiveis(df)

    categoria = argumentos.get("categoria")
    if categoria and categoria.lower() not in [c.lower() for c in categorias]:
        return {"erro": f"Categoria '{categoria}' não existe.", "categorias_validas": categorias}

    datas = {}
    for chave in ("data_inicio", "data_fim"):
        if argumentos.get(chave):
            try:
                datas[chave] = pd.Timestamp(argumentos[chave]).strftime("%Y-%m-%d")
            except (ValueError, TypeError):
                return {"erro": f"Data inválida em {chave}: '{argumentos[chave]}'. Use AAAA-MM-DD."}

    filtros = {"categoria": categoria, **datas}
    eco = {k: v for k, v in filtros.items() if v}  # filtros realmente aplicados
    m = metrics

    if nome == "receita_total":
        return {"receita_total_reais": m.receita_total(df, **filtros), "filtros": eco}
    if nome == "total_pedidos":
        return {"pedidos_concluidos": m.total_pedidos(df, **filtros), "filtros": eco}
    if nome == "ticket_medio":
        return {"ticket_medio_reais": m.ticket_medio(df, **filtros), "filtros": eco}
    if nome == "clientes_unicos":
        return {"clientes_unicos": m.clientes_unicos(df, **filtros), "filtros": eco}
    if nome == "taxa_cancelamento":
        return {"taxa_cancelamento_percentual": round(m.taxa_cancelamento(df, **filtros) * 100, 2), "filtros": eco}
    if nome == "receita_media_por_cliente":
        return {"receita_media_por_cliente_reais": m.receita_media_por_cliente(df, **filtros), "filtros": eco}
    if nome == "receita_por_mes":
        return {"receita_por_mes": _df_para_lista(m.receita_por_mes(df, **filtros)), "filtros": eco}
    if nome == "receita_por_categoria":
        return {"receita_por_categoria": _df_para_lista(m.receita_por_categoria(df, **filtros)), "filtros": eco}
    if nome == "top_cidades":
        try:
            n = max(1, min(int(argumentos.get("n", 5)), 20))
        except (ValueError, TypeError):
            n = 5
        return {"top_cidades": _df_para_lista(m.top_cidades(df, n=n, **filtros)), "filtros": eco}

    return {"erro": f"Ferramenta '{nome}' não existe."}
