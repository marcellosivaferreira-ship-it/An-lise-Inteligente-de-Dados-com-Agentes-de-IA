# Data Pilot

Painel de vendas em Python que também conversa: você pergunta em português e um agente de IA responde com as métricas que o **código** calculou.

> **A regra que segura tudo: o Python calcula, a IA só explica.** O modelo não faz conta nem inventa número. Ele escolhe uma ferramenta (uma função de métrica), o código a executa e o modelo escreve a resposta com o resultado. Por isso dá para usar um modelo gratuito.

![Painel de vendas](images/painel.png)

## O que o Data Pilot faz

O app tem dois menus:

1. **Painel:** receita total, pedidos, ticket médio, clientes únicos, taxa de cancelamento, receita média por cliente, gráfico de receita por mês e top 5 cidades. Tudo filtrável por categoria.
2. **Conversa com os dados:** o usuário pergunta ("Quanto vendemos em março?") e o modelo decide qual ferramenta chamar. Cada resposta mostra, em "Ferramentas chamadas", qual função foi usada e qual número ela devolveu.

Os números do chat e do painel vêm das **mesmas funções** (`src/metrics.py`), então sempre batem.

## De onde vêm os dados

`data/sales.csv` é uma **base de exemplo gerada por código** (2.060 linhas de pedidos de uma loja, de jan a dez de 2025), criada de propósito com sujeira para exercitar a limpeza: status escritos de 9 jeitos, 60 linhas duplicadas e datas ausentes. Para gerar de novo: `python scripts/gerar_base_exemplo.py`.

Para usar outra base de vendas, troque o `data/sales.csv` e, se os nomes das colunas forem diferentes, ajuste o bloco `COLUNAS` no topo de `src/data_prep.py`.

A limpeza (`src/data_prep.py`) converte as datas, padroniza o status (`Concluído `, `CONCLUÍDO` e `concluido` viram `concluido`), remove duplicados, cria a coluna de receita (quantidade × preço) e salva `data/sales_clean.csv` com `;` como separador e vírgula como decimal. O app lê o arquivo do mesmo jeito.

## Como instalar e rodar

Requer Python 3.10 ou superior.

```bash
# 1. Instale as dependências (de preferência dentro de um ambiente virtual)
pip install -r requirements.txt

# 2. Configure a chave do OpenRouter (só necessária para o chat)
cp .env.example .env        # no Windows: copy .env.example .env
# abra o .env e cole a sua chave em OPENROUTER_API_KEY

# 3. (opcional) gere o arquivo limpo. O app também gera sozinho na 1ª execução
python -m src.data_prep

# 4. Rode o app. Use streamlit run, e não "python app.py"
streamlit run app.py
```

### Configurando o `.env`

1. Crie uma conta em [openrouter.ai](https://openrouter.ai) e uma chave em [openrouter.ai/keys](https://openrouter.ai/keys).
2. Preencha o `.env`:

```
OPENROUTER_API_KEY=sua_chave_aqui
OPENROUTER_MODEL=openrouter/free
```

O `.env` está no `.gitignore`: a chave nunca é versionada, só o `.env.example`. O painel funciona sem chave; só o chat precisa dela.

O modelo gratuito tem limite de uso e velocidade variável, então uma resposta pode falhar às vezes (o app mostra uma mensagem amigável). Se trocar de modelo, confira no OpenRouter se ele suporta **chamada de ferramentas (tools)**.

## Ferramentas que o modelo pode chamar

Cada ferramenta é descrita ao modelo com nome, descrição e parâmetros (`src/tools.py`). O modelo pede uma pelo nome e o código a executa. Todas aceitam os filtros opcionais `categoria`, `data_inicio` e `data_fim` (formato `AAAA-MM-DD`).

| Ferramenta | O que responde |
|---|---|
| `receita_total` | Receita dos pedidos concluídos |
| `total_pedidos` | Quantidade de pedidos concluídos |
| `ticket_medio` | Receita dividida pelo número de pedidos |
| `clientes_unicos` | Clientes diferentes com pedido concluído |
| `taxa_cancelamento` | % de pedidos cancelados sobre todos os pedidos |
| `receita_media_por_cliente` | Receita dividida pelos clientes únicos |
| `receita_por_mes` | Receita de cada mês |
| `receita_por_categoria` | Receita de cada categoria, da maior para a menor |
| `top_cidades` | Cidades que mais vendem (parâmetro extra `n`) |

As métricas consideram apenas **pedidos concluídos**. A taxa de cancelamento é a exceção, porque precisa de todos os pedidos para comparar.

## Melhorias que escolhi

Além de reproduzir as camadas do projeto, fiz as quatro melhorias sugeridas:

- **Métrica nova:** receita média por cliente (card no painel e ferramenta `receita_media_por_cliente`).
- **Gráfico novo:** as 5 cidades que mais vendem.
- **Intenção nova com parâmetro:** perguntas com período de datas, como "Quanto vendemos entre 2025-10-01 e 2025-12-15?" ou "Quantos pedidos em março?". O modelo converte o período em `data_inicio` e `data_fim`, e as ferramentas filtram por essas datas.
- **Portfólio:** este README, testes automatizados e prints.

## Testes

```bash
pytest
```

Os 13 testes cobrem a limpeza, cada métrica (com números fáceis de conferir à mão), os filtros, as ferramentas (incluindo erros devolvidos ao modelo) e o laço do chat, usando um modelo falso, sem internet. Um teste garante que o resultado de cada ferramenta é igual ao da métrica usada no painel.

## Estrutura do projeto

```
data-pilot/
├── app.py                         # app Streamlit (painel + conversa)
├── src/
│   ├── data_prep.py               # limpeza dos dados
│   ├── metrics.py                 # uma função por pergunta de negócio
│   ├── tools.py                   # descrição e execução das ferramentas
│   └── chat.py                    # conversa com o OpenRouter
├── data/
│   ├── sales.csv                  # base de exemplo (bruta)
│   └── sales_clean.csv            # base limpa (; e vírgula decimal)
├── scripts/gerar_base_exemplo.py  # gera a base de exemplo
├── tests/test_datapilot.py
├── images/painel.png
├── .env.example                   # modelo do .env (sem chave)
├── .gitignore
└── requirements.txt
```

## Prints

**Painel:** veja a imagem no topo deste README.

**Conversa respondida:** [ADICIONE AQUI O SEU PRINT: rode o app com a sua chave, faça uma pergunta, salve a imagem como `images/chat.png` e troque esta linha por `![Conversa](images/chat.png)`]
