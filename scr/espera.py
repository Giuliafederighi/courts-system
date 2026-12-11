"""Cálculo inicial da espera para liberação de uma quadra.

Regras e contexto informados pelo clube:
- O clube tem 9 quadras.
- Cada grupo pode ocupar uma quadra por 1 hora de jogo.
- A saída prevista de cada grupo é o horário de início do jogo + 1 hora.
- Hoje, o associado chega ao clube e o responsável registra seu nome de forma manual.

Objetivo do aplicativo: disponibilizar os nomes da lista e a previsão de
liberação das quadras para consulta também por quem está fora do clube.
A forma de levar o registro do responsável ao aplicativo ainda será definida.

Este arquivo, por enquanto, só calcula a espera do primeiro da fila a partir
de saídas previstas já fornecidas. Não cadastra nomes, não acompanha as
9 quadras e não calcula os horários de saída a partir do início dos jogos.
"""

from datetime import datetime


def espera_do_primeiro(agora, saidas_previstas):
    """Retorna os minutos até a liberação mais próxima, com mínimo de zero."""
    # 1. Qual é a saída mais próxima?
    # 2. Quantos minutos faltam até ela?
    # 3. E se esse horário já passou?
    proxima_saida = min(saidas_previstas)
    falta = proxima_saida - agora
    minutos = falta.total_seconds() / 60
    if minutos < 0:
        minutos = 0
    return minutos


agora = datetime(2026, 12, 10, 10, 0)
saidas = [
    datetime(2026, 12, 10, 9, 50),
]
print(espera_do_primeiro(agora, saidas))  # esperado: 0

