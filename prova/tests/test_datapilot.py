"""Testes do Data Pilot. Rode com:  pytest"""
import json
from types import SimpleNamespace

import pandas as pd
import pytest

from src import chat, metrics, tools
from src.data_prep import COLUNAS as C, limpar, padronizar_status


@pytest.fixture
def df():
    """Base pequena, com números fáceis de conferir à mão."""
    linhas = [
        # pedido, data, cliente, cidade, categoria, produto, qtd, preço, status
        (1, "2025-01-10", 10, "São Paulo", "Moda", "Camiseta", 2, 50.0, "concluido"),    # 100
        (2, "2025-01-20", 11, "Curitiba", "Moda", "Tênis", 1, 200.0, "concluido"),       # 200
        (3, "2025-02-05", 10, "São Paulo", "Casa", "Luminária", 1, 100.0, "concluido"),  # 100
        (4, "2025-02-06", 12, "São Paulo", "Casa", "Panela", 1, 300.0, "cancelado"),
        (5, "2025-02-07", 13, "Recife", "Moda", "Jaqueta", 1, 400.0, "pendente"),
    ]
    d = pd.DataFrame(linhas, columns=[C["pedido"], C["data"], C["cliente"], C["cidade"], C["categoria"],
                                      C["produto"], C["quantidade"], C["preco_unitario"], C["status"]])
    d[C["data"]] = pd.to_datetime(d[C["data"]])
    d[C["receita"]] = d[C["quantidade"]] * d[C["preco_unitario"]]
    return d


def test_metricas_usam_so_pedidos_concluidos(df):
    assert metrics.receita_total(df) == 400.0
    assert metrics.total_pedidos(df) == 3
    assert metrics.ticket_medio(df) == pytest.approx(133.33)
    assert metrics.clientes_unicos(df) == 2
    assert metrics.receita_media_por_cliente(df) == 200.0


def test_taxa_de_cancelamento_considera_todos_os_pedidos(df):
    assert metrics.taxa_cancelamento(df) == 0.2  # 1 de 5


def test_filtros_de_categoria_e_periodo(df):
    assert metrics.receita_total(df, categoria="Moda") == 300.0
    assert metrics.receita_total(df, categoria="moda") == 300.0
    assert metrics.receita_total(df, data_inicio="2025-02-01", data_fim="2025-02-28") == 100.0


def test_receita_por_mes_e_top_cidades(df):
    mensal = metrics.receita_por_mes(df)
    assert mensal.to_dict("records") == [{"mes": "2025-01", "receita": 300.0}, {"mes": "2025-02", "receita": 100.0}]
    top = metrics.top_cidades(df, n=5)  # só cidades com pedido concluído (Recife só tem pendente)
    assert dict(zip(top["cidade"], top["receita"])) == {"São Paulo": 200.0, "Curitiba": 200.0}
    assert len(metrics.top_cidades(df, n=1)) == 1


def test_filtro_sem_resultado_nao_quebra(df):
    assert metrics.ticket_medio(df, categoria="Moda", data_inicio="2030-01-01") == 0.0
    assert metrics.receita_media_por_cliente(df, data_inicio="2030-01-01") == 0.0


def test_padronizar_status():
    s = pd.Series(["Concluído ", "CONCLUÍDO", "concluido", "Cancelada", " pendente"])
    assert padronizar_status(s).tolist() == ["concluido", "concluido", "concluido", "cancelado", "pendente"]


def test_limpeza_remove_duplicados_e_datas_invalidas():
    bruto = pd.DataFrame({
        "order_id": [1, 1, 2, 3], "order_date": ["2025-01-01", "2025-01-01", None, "2025-01-03"],
        "customer_id": [1, 1, 2, 3], "city": ["SP", "SP", None, "RJ"], "category": ["A"] * 4,
        "product": ["x"] * 4, "quantity": [1, 1, 1, 2], "unit_price": [10.0, 10.0, 10.0, 5.0],
        "status": ["Concluído", "concluido ", "Pendente", "Cancelado"],
    })
    limpo, rel = limpar(bruto)
    assert len(limpo) == 2 and rel["duplicados_removidos"] == 1 and rel["sem_data_removidas"] == 1
    assert limpo[C["receita"]].tolist() == [10.0, 10.0]


def test_ferramenta_bate_com_a_metrica_do_painel(df):
    """Os números do chat precisam ser os mesmos do painel."""
    assert tools.executar("receita_total", {}, df)["receita_total_reais"] == metrics.receita_total(df)
    r = tools.executar("ticket_medio", {"categoria": "Moda"}, df)
    assert r["ticket_medio_reais"] == metrics.ticket_medio(df, categoria="Moda")
    r = tools.executar("taxa_cancelamento", {}, df)
    assert r["taxa_cancelamento_percentual"] == 20.0


def test_ferramenta_com_periodo_de_datas(df):
    r = tools.executar("total_pedidos", {"data_inicio": "2025-02-01", "data_fim": "2025-02-28"}, df)
    assert r["pedidos_concluidos"] == 1
    assert r["filtros"] == {"data_inicio": "2025-02-01", "data_fim": "2025-02-28"}


def test_ferramenta_erros_sao_devolvidos_ao_modelo(df):
    assert "categorias_validas" in tools.executar("receita_total", {"categoria": "Games"}, df)
    assert "erro" in tools.executar("receita_total", {"data_inicio": "ontem"}, df)
    assert "erro" in tools.executar("nao_existe", {}, df)


def test_schemas_descrevem_todas_as_ferramentas(df):
    schemas = tools.construir_schemas(tools.categorias_disponiveis(df))
    nomes = {s["function"]["name"] for s in schemas}
    assert {"receita_total", "total_pedidos", "ticket_medio", "clientes_unicos", "taxa_cancelamento",
            "receita_media_por_cliente", "receita_por_mes", "receita_por_categoria", "top_cidades"} == nomes
    for s in schemas:  # toda ferramenta tem descrição e parâmetros
        assert s["function"]["description"] and s["function"]["parameters"]["properties"]


# ---- o laço do chat, com um "modelo" falso (não usa internet) ----
class ModeloFalso:
    """Primeiro pede uma ferramenta; depois escreve a resposta usando o resultado dela."""
    def __init__(self, nome_ferramenta, argumentos):
        self.nome, self.argumentos, self.voltas, self.vistas = nome_ferramenta, argumentos, 0, []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, model, messages, tools, tool_choice):
        self.vistas.append(messages)
        self.voltas += 1
        if self.voltas == 1:
            pedido = SimpleNamespace(id="call_1", function=SimpleNamespace(
                name=self.nome, arguments=json.dumps(self.argumentos)))
            msg = SimpleNamespace(content=None, tool_calls=[pedido])
        else:
            resultado = json.loads(messages[-1]["content"])
            msg = SimpleNamespace(content=f"Resultado: {resultado}", tool_calls=None)
        return SimpleNamespace(choices=[SimpleNamespace(message=msg)])


def test_chat_executa_a_ferramenta_pedida_e_usa_o_resultado(df):
    modelo = ModeloFalso("receita_total", {"categoria": "Moda"})
    texto, chamadas = chat.responder("Qual a receita de Moda?", [], df, cliente=modelo, modelo="falso")
    assert chamadas[0]["ferramenta"] == "receita_total"
    assert chamadas[0]["resultado"]["receita_total_reais"] == 300.0
    assert "300.0" in texto
    assert modelo.vistas[1][-1]["role"] == "tool"  # o resultado voltou ao modelo


def test_chat_traduz_erro_de_limite():
    class Limite(Exception):
        pass
    Limite.__name__ = "RateLimitError"

    def falha(**_):
        raise Limite("429")
    cliente = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=falha)))
    d = pd.DataFrame({C["data"]: pd.to_datetime(["2025-01-01"]), C["categoria"]: ["A"]})
    with pytest.raises(chat.ErroChat, match="limite"):
        chat.responder("oi", [], d, cliente=cliente, modelo="x")
