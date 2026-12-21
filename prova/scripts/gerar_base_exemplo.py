"""Gera uma base de vendas de exemplo (propositalmente "suja") para o Data Pilot.

Uso: python scripts/gerar_base_exemplo.py [caminho_de_saida]
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

rng = np.random.default_rng(42)
N = 2000

catalogo = {
    "Eletrônicos": [("Fone Bluetooth", 120, 350), ("Smartwatch", 250, 900), ("Carregador Turbo", 40, 120), ("Caixa de Som", 150, 600)],
    "Moda": [("Camiseta", 40, 120), ("Calça Jeans", 100, 260), ("Tênis", 150, 480), ("Jaqueta", 180, 520)],
    "Casa": [("Jogo de Panelas", 120, 380), ("Luminária", 50, 160), ("Cafeteira", 110, 330), ("Kit Toalhas", 60, 180)],
    "Esporte": [("Bola de Futebol", 60, 190), ("Halteres", 70, 240), ("Tapete de Yoga", 50, 140), ("Garrafa Térmica", 35, 110)],
    "Beleza": [("Perfume", 90, 420), ("Hidratante", 25, 90), ("Kit Maquiagem", 80, 300), ("Shampoo", 20, 70)],
    "Livros": [("Romance", 30, 70), ("Técnico", 60, 180), ("Infantil", 25, 65), ("Biografia", 40, 95)],
}
cat_pesos = [0.22, 0.24, 0.16, 0.12, 0.14, 0.12]
cidades = ["São Paulo", "Rio de Janeiro", "Belo Horizonte", "Curitiba", "Porto Alegre", "Salvador", "Recife", "Fortaleza"]
cid_pesos = [0.28, 0.17, 0.12, 0.10, 0.09, 0.09, 0.08, 0.07]

cats = rng.choice(list(catalogo), size=N, p=cat_pesos)
produtos, precos = [], []
for c in cats:
    nome, lo, hi = catalogo[c][rng.integers(0, 4)]
    produtos.append(nome)
    precos.append(round(float(rng.uniform(lo, hi)), 2))

# datas com leve sazonalidade (mais vendas no fim do ano)
dias = pd.date_range("2025-01-01", "2025-12-15")
w = np.linspace(1, 1, len(dias)) + (dias.month.values >= 10) * 0.6 + (dias.month.values == 11) * 0.5
datas = rng.choice(dias, size=N, p=w / w.sum())

status_cru = rng.choice(
    ["Concluído", "concluido", "CONCLUÍDO", "Concluído ", "Cancelado", "cancelado", "CANCELADO", "Pendente", "pendente "],
    size=N, p=[0.52, 0.12, 0.05, 0.05, 0.07, 0.04, 0.01, 0.10, 0.04],
)

df = pd.DataFrame({
    "order_id": np.arange(1001, 1001 + N),
    "order_date": pd.to_datetime(datas).strftime("%Y-%m-%d"),
    "customer_id": rng.integers(1, 421, size=N),
    "city": rng.choice(cidades, size=N, p=cid_pesos),
    "category": cats,
    "product": produtos,
    "quantity": rng.choice([1, 2, 3, 4], size=N, p=[0.62, 0.24, 0.10, 0.04]),
    "unit_price": precos,
    "status": status_cru,
})

# sujeira: datas ausentes, cidades ausentes
df.loc[rng.choice(N, 12, replace=False), "order_date"] = np.nan
df.loc[rng.choice(N, 25, replace=False), "city"] = np.nan
# duplicados exatos (mesma linha repetida)
dups = df.sample(60, random_state=7)
df = pd.concat([df, dups]).sample(frac=1, random_state=3).reset_index(drop=True)

destino = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "data" / "sales.csv"
destino.parent.mkdir(parents=True, exist_ok=True)
df.to_csv(destino, index=False)
print(f"{len(df)} linhas salvas em {destino}")
