"""
main.py
Ponto de entrada do jogo Campo Explosivo.

Disciplina: Programação com Interfaces Gráficas (EAD05030)
AD1 - 1º semestre de 2026
Aluno: Alexsandro Santos
"""

import sys
import os

# Garante que o diretório do script está no path (para importações relativas)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from estado import EstadoPersistente
from jogo   import Jogo, limpar_tela


BANNER = r"""
  ╔══════════════════════════════════════╗
  ║        C A M P O  E X P L O S I V O ║
  ╚══════════════════════════════════════╝

  Sobreviva o maior número de turnos possível!
  Evite inimigos e explosões.
  Use bombas para eliminar inimigos e obstáculos.
"""


def menu_principal(estado: EstadoPersistente, params: dict) -> str:
    """Exibe o menu principal e retorna a opção escolhida."""
    limpar_tela()
    print(BANNER)
    estado.exibir_resumo()
    print()
    print("  Parâmetros desta partida:")
    print(f"    Alcance da bomba      : {params['alcance_bomba']}")
    print(f"    Tempo de ativação     : {params['tempo_bomba']} turno(s)")
    print(f"    Inimigos iniciais     : {params['qtd_inimigos_inicial']}")
    print(f"    Prop. destruíveis     : {params['proporcao_destrutivel']:.0%}")
    print(f"    Limite de turnos      : {params['limite_turnos']}")
    print(f"    Freq. novos inimigos  : a cada {params['frequencia_inimigos']} turno(s)")
    print()
    print("  [1] Jogar nova partida")
    print("  [2] Ver histórico")
    print("  [3] Sair")
    print()
    while True:
        try:
            opcao = input("  Escolha: ").strip()
            if opcao in ('1', '2', '3'):
                return opcao
            print("  Opção inválida.")
        except (EOFError, KeyboardInterrupt):
            return '3'


def exibir_historico(estado: EstadoPersistente):
    """Exibe o histórico detalhado de partidas."""
    limpar_tela()
    print()
    estado.exibir_resumo()
    print()
    input("  Pressione Enter para voltar ao menu...")


def main():
    """Função principal do programa."""
    # Muda o diretório de trabalho para o diretório do script,
    # garantindo que o arquivo de estado seja salvo corretamente.
    os.chdir(os.path.dirname(os.path.abspath(__file__)))

    estado = EstadoPersistente()

    while True:
        params = estado.calcular_parametros()
        opcao  = menu_principal(estado, params)

        if opcao == '1':
            jogo = Jogo(estado, params)
            jogo.executar()
            print()
            input("  Pressione Enter para continuar...")

        elif opcao == '2':
            exibir_historico(estado)

        elif opcao == '3':
            limpar_tela()
            print("\n  Até a próxima!\n")
            sys.exit(0)


if __name__ == '__main__':
    main()
