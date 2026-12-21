"""Etapa 1 do Data Pilot: preparação dos dados.

Lê o sales.csv bruto, limpa e salva o arquivo limpo em data/sales_clean.csv,
com ';' como separador e vírgula como decimal (o padrão do Excel em português).

Uso (a partir da pasta do projeto):
    python -m src.data_prep
"""
import unicodedata
from pathlib import Path

import pandas as pd

# ---------------------------------------------------------------------------
# Configuração: se o seu sales.csv tiver outros nomes de coluna, ajuste aqui.
# ---------------------------------------------------------------------------
COLUNAS = {
    "pedido": "order_id",
    "data": "order_date",
    "cliente": "customer_id",
    "cidade": "city",
    "categoria": "category",
    "produto": "product",
    "quantidade": "quantity",
    "preco_unitario": "unit_price",
    "status": "status",
    "receita": "revenue",  # coluna criada pela limpeza
}

RAIZ = Path(__file__).resolve().parent.parent
ARQUIVO_BRUTO = RAIZ / "data" / "sales.csv"
ARQUIVO_LIMPO = RAIZ / "data" / "sales_clean.csv"

# Formato do arquivo limpo (e da leitura dele)
SEP = ";"
DECIMAL = ","
ENCODING = "utf-8-sig"  # o Excel abre acentos corretamente com esse encoding

# Todas as variações de escrita de status que viram um valor padrão
STATUS_PADRAO = {
    "concluido": "concluido",
    "concluida": "concluido",
    "entregue": "concluido",
    "cancelado": "cancelado",
    "cancelada": "cancelado",
    "pendente": "pendente",
    "aguardando": "pendente",
}


def _sem_acento(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c))


def padronizar_status(serie: pd.Series) -> pd.Series:
    """Tira espaços, deixa minúsculo e sem acento, e agrupa as variações.

    Ex.: 'Concluído ', 'CONCLUÍDO' e 'concluido' viram todos 'concluido'.
    """
    limpo = serie.astype("string").str.strip().str.lower().map(
        lambda t: _sem_acento(t) if isinstance(t, str) else t
    )
    return limpo.map(lambda t: STATUS_PADRAO.get(t, t))


def carregar_bruto(caminho: Path = ARQUIVO_BRUTO) -> pd.DataFrame:
    """Lê o sales.csv original (vírgula como separador, ponto como decimal)."""
    return pd.read_csv(caminho)


def limpar(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Aplica a limpeza e devolve (dados limpos, relatório do que foi feito)."""
    c = COLUNAS
    relatorio = {"linhas_originais": len(df)}
    df = df.copy()

    # 1. Datas: texto -> data. O que não for data válida vira NaT e é descartado.
    df[c["data"]] = pd.to_datetime(df[c["data"]], errors="coerce")
    antes = len(df)
    df = df.dropna(subset=[c["data"]])
    relatorio["sem_data_removidas"] = antes - len(df)

    # 2. Números: garante tipo numérico; linhas sem quantidade/preço não servem.
    for col in (c["quantidade"], c["preco_unitario"]):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    antes = len(df)
    df = df.dropna(subset=[c["quantidade"], c["preco_unitario"]])
    df = df[(df[c["quantidade"]] > 0) & (df[c["preco_unitario"]] > 0)]
    relatorio["valores_invalidos_removidos"] = antes - len(df)

    # 3. Status padronizado (antes de remover duplicados, para que
    #    'Concluído' e 'concluido ' sejam reconhecidos como a mesma linha).
    df[c["status"]] = padronizar_status(df[c["status"]])
    relatorio["status_nao_reconhecidos"] = sorted(
        set(df[c["status"]].dropna()) - set(STATUS_PADRAO.values())
    )

    # 4. Textos: cidade ausente vira 'Não informada'; espaços nas pontas saem.
    for col in (c["cidade"], c["categoria"], c["produto"]):
        df[col] = df[col].astype("string").str.strip()
    df[c["cidade"]] = df[c["cidade"]].fillna("Não informada")

    # 5. Duplicados: o mesmo pedido repetido conta uma vez só.
    antes = len(df)
    df = df.drop_duplicates()
    relatorio["duplicados_removidos"] = antes - len(df)

    # 6. Receita de cada linha = quantidade x preço unitário.
    df[c["receita"]] = (df[c["quantidade"]] * df[c["preco_unitario"]]).round(2)

    df = df.sort_values(c["data"]).reset_index(drop=True)
    relatorio["linhas_finais"] = len(df)
    return df, relatorio


def salvar_limpo(df: pd.DataFrame, caminho: Path = ARQUIVO_LIMPO) -> None:
    """Salva com ';' como separador e vírgula como decimal."""
    df.to_csv(caminho, index=False, sep=SEP, decimal=DECIMAL, encoding=ENCODING)


def carregar_limpo(caminho: Path = ARQUIVO_LIMPO) -> pd.DataFrame:
    """Lê o arquivo limpo do mesmo jeito que foi salvo (as etapas seguintes usam isto)."""
    return pd.read_csv(
        caminho, sep=SEP, decimal=DECIMAL, encoding=ENCODING,
        parse_dates=[COLUNAS["data"]],
    )


def main() -> None:
    bruto = carregar_bruto()
    limpo, relatorio = limpar(bruto)
    salvar_limpo(limpo)

    print("Relatório da limpeza")
    for chave, valor in relatorio.items():
        print(f"  {chave}: {valor}")
    print(f"\nArquivo limpo salvo em: {ARQUIVO_LIMPO}")


if __name__ == "__main__":
    main()
