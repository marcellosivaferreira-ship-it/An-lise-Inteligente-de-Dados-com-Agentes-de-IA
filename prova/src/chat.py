"""Etapa 4: conversa com os dados via OpenRouter.

Fluxo (sem framework de agentes):
1. Enviamos a pergunta e a lista de ferramentas ao modelo.
2. Se o modelo pedir uma ferramenta, executamos pelo nome com o Python.
3. Devolvemos o resultado ao modelo, que só então escreve a resposta.
O modelo nunca calcula nada: ele escolhe a ferramenta e explica o número.
"""
import json
import os

from dotenv import load_dotenv

from . import tools

load_dotenv()

OPENROUTER_URL = "https://openrouter.ai/api/v1"
MODELO_PADRAO = "openrouter/free"
MAX_VOLTAS = 5  # evita laço infinito de pedidos de ferramenta


class ErroChat(Exception):
    """Erro com mensagem amigável para mostrar ao usuário."""


def modelo_configurado() -> str:
    return os.getenv("OPENROUTER_MODEL", MODELO_PADRAO)


def chave_configurada() -> bool:
    chave = os.getenv("OPENROUTER_API_KEY", "")
    return bool(chave) and not chave.startswith("sua_")


def criar_cliente():
    """Cliente da biblioteca openai apontando para o OpenRouter."""
    if not chave_configurada():
        raise ErroChat(
            "Chave do OpenRouter não encontrada. Copie o .env.example para .env "
            "e preencha OPENROUTER_API_KEY."
        )
    from openai import OpenAI
    return OpenAI(base_url=OPENROUTER_URL, api_key=os.getenv("OPENROUTER_API_KEY"))


def prompt_do_sistema(df) -> str:
    inicio, fim = tools.periodo_dos_dados(df)
    categorias = ", ".join(tools.categorias_disponiveis(df))
    return (
        "Você é o Data Pilot, um assistente de análise de vendas. Responda sempre em português do Brasil, "
        "de forma curta e clara.\n"
        "REGRA PRINCIPAL: nunca invente nem calcule números de cabeça. Para qualquer valor, quantidade ou "
        "ranking, chame a ferramenta adequada e use exatamente o resultado dela. Valores em reais, no "
        "formato R$ 1.234,56.\n"
        "Se a pergunta não puder ser respondida com as ferramentas, diga isso com honestidade.\n"
        f"Os dados vão de {inicio} a {fim}. Categorias existentes: {categorias}.\n"
        "Para pedir um mês ou período, converta para data_inicio e data_fim no formato AAAA-MM-DD "
        "(por exemplo, 'março' vira o primeiro e o último dia de março do ano dos dados)."
    )


def _traduzir_erro(e: Exception) -> ErroChat:
    nome = type(e).__name__
    texto = str(e)
    if nome == "RateLimitError" or "429" in texto:
        return ErroChat("O modelo gratuito atingiu o limite de uso. Espere um pouco e tente de novo.")
    if nome == "AuthenticationError" or "401" in texto:
        return ErroChat("A chave do OpenRouter foi recusada. Confira a OPENROUTER_API_KEY no .env.")
    if "tool" in texto.lower() and ("support" in texto.lower() or "404" in texto):
        return ErroChat(
            "Esse modelo não aceita chamada de ferramentas. Escolha outro no OpenRouter "
            "que suporte 'tools' ou volte para openrouter/free."
        )
    return ErroChat(f"Não consegui falar com o modelo agora ({nome}). Tente novamente em instantes.")


def responder(pergunta: str, historico: list[dict], df, cliente=None, modelo: str | None = None):
    """Responde a uma pergunta. Devolve (texto, chamadas).

    historico: lista de {"role": "user"|"assistant", "content": str} das voltas anteriores.
    chamadas: lista de {"ferramenta", "argumentos", "resultado"} executadas nesta resposta.
    """
    cliente = cliente or criar_cliente()
    modelo = modelo or modelo_configurado()
    schemas = tools.construir_schemas(tools.categorias_disponiveis(df))

    mensagens = [{"role": "system", "content": prompt_do_sistema(df)}]
    mensagens += [{"role": m["role"], "content": m["content"]} for m in historico]
    mensagens.append({"role": "user", "content": pergunta})

    chamadas = []
    for _ in range(MAX_VOLTAS):
        try:
            resposta = cliente.chat.completions.create(
                model=modelo, messages=mensagens, tools=schemas, tool_choice="auto"
            )
        except Exception as e:  # noqa: BLE001 - traduzimos para uma mensagem amigável
            raise _traduzir_erro(e) from e

        mensagem = resposta.choices[0].message
        pedidos = mensagem.tool_calls or []

        if not pedidos:  # o modelo terminou e escreveu a resposta final
            texto = (mensagem.content or "").strip()
            return (texto or "O modelo não devolveu texto. Tente reformular a pergunta."), chamadas

        # Guarda o pedido do modelo e executa cada ferramenta pelo nome
        mensagens.append({
            "role": "assistant",
            "content": mensagem.content or "",
            "tool_calls": [
                {"id": p.id, "type": "function",
                 "function": {"name": p.function.name, "arguments": p.function.arguments or "{}"}}
                for p in pedidos
            ],
        })
        for p in pedidos:
            try:
                argumentos = json.loads(p.function.arguments or "{}")
            except json.JSONDecodeError:
                argumentos = {}
            resultado = tools.executar(p.function.name, argumentos, df)
            chamadas.append({"ferramenta": p.function.name, "argumentos": argumentos, "resultado": resultado})
            mensagens.append({
                "role": "tool",
                "tool_call_id": p.id,
                "content": json.dumps(resultado, ensure_ascii=False),
            })

    return "Não consegui concluir a resposta. Tente uma pergunta mais direta.", chamadas
