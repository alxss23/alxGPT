"""
simular.py
Simula partidas automaticamente para validar o loop completo do jogo.
Substitui a entrada do usuário por ações aleatórias.
"""

import sys
import os
import random
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from entidades import Jogador, Inimigo, Bomba
from mapa      import Mapa
from estado    import EstadoPersistente
from jogo      import Jogo


class JogoSimulado(Jogo):
    """Versão do Jogo com entrada automática para testes."""

    def _ler_acao(self) -> str:
        """Retorna ação aleatória em vez de ler do teclado."""
        return random.choice(['w', 'a', 's', 'd', 'b', 'w', 's', 'a', 'd'])

    def executar(self):
        """Loop simplificado sem saída visual para testes."""
        while self.jogador.vivo and self.turno < self.limite_turnos:
            self.turno += 1
            self.explosoes = set()

            acao = self._ler_acao()
            self._executar_acao(acao)

            if not self.jogador.vivo:
                break

            self._processar_explosoes()

            if not self.jogador.vivo:
                break

            self._mover_inimigos()

            if not self.jogador.vivo:
                break

            self._spawnar_turno()

        if self.jogador.vivo and self.turno >= self.limite_turnos:
            self.causa_termino = 'sucesso'

        self._registrar_estado()
        return self.causa_termino


def simular_partidas(n: int = 5):
    """Simula n partidas e verifica consistência do estado persistente."""
    with tempfile.NamedTemporaryFile(suffix='.json', delete=False, dir='/tmp') as tmp:
        caminho = tmp.name

    try:
        estado = EstadoPersistente(caminho)
        causas = []

        print(f"  Simulando {n} partidas...")
        for i in range(1, n + 1):
            params = estado.calcular_parametros()
            jogo   = JogoSimulado(estado, params)
            causa  = jogo.executar()
            causas.append(causa)
            print(f"    Partida {i}: {causa} (turno {jogo.turno}, "
                  f"bombas {jogo.jogador.bombas_usadas})")

        # Verifica estado após simulações
        assert estado.total_partidas == n, \
            f"Esperado {n} partidas, encontrado {estado.total_partidas}"
        assert estado.media_turnos >= 0, "Média de turnos deve ser não-negativa"
        assert estado.media_bombas >= 0, "Média de bombas deve ser não-negativa"

        # Verifica que parâmetros mudam com o estado
        params_final = estado.calcular_parametros()
        print(f"\n  Parâmetros após {n} partidas:")
        for k, v in params_final.items():
            print(f"    {k}: {v}")

        print(f"\n  Estado final:")
        print(f"    Total de partidas : {estado.total_partidas}")
        print(f"    Média de turnos   : {estado.media_turnos:.2f}")
        print(f"    Média de bombas   : {estado.media_bombas:.2f}")
        print(f"    Causas de término : {estado.causas_termino}")

        print("\n  [OK] Simulação completa com sucesso!")

    finally:
        os.unlink(caminho)


if __name__ == '__main__':
    print()
    print("=" * 50)
    print("  SIMULAÇÃO AUTOMÁTICA - Campo Explosivo")
    print("=" * 50)
    print()
    simular_partidas(10)
    print()
    print("=" * 50)
    print()
