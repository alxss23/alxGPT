"""
jogo.py
Módulo principal do jogo Campo Explosivo.
"""

import os
import sys
import random

from entidades import Jogador, Inimigo, Bomba
from mapa     import Mapa
from estado   import EstadoPersistente

# ---------------------------------------------------------------------------
# Utilitários de terminal
# ---------------------------------------------------------------------------

def limpar_tela():
    """Limpa o terminal de forma compatível com Linux e Windows."""
    os.system('cls' if os.name == 'nt' else 'clear')

def cabecalho(turno: int, limite: int, params: dict, jogador: Jogador, inimigos: list, bombas: list):
    """Imprime o cabeçalho de informações acima do mapa."""
    vivos = sum(1 for e in inimigos if e.vivo)
    print(f"  Turno: {turno}/{limite}  |  Inimigos: {vivos}  |  "
          f"Bombas usadas: {jogador.bombas_usadas}  |  "
          f"Bombas ativas: {len(bombas)}  |  "
          f"Alcance: {params['alcance_bomba']}  |  "
          f"Tempo bomba: {params['tempo_bomba']}")

def legenda():
    """Imprime a legenda de símbolos."""
    print()
    print("  Legenda: @ Jogador  E Inimigo  B Bomba  * Explosão")
    print("           # Parede   X Caixa    . Vazio")
    print()
    print("  Controles: W/A/S/D = mover  |  B = bomba  |  Q = desistir")
    print()

# ---------------------------------------------------------------------------
# Classe principal do jogo
# ---------------------------------------------------------------------------

class Jogo:
    """Controla o fluxo de uma partida completa."""

    def __init__(self, estado: EstadoPersistente, params: dict):
        self.estado = estado
        self.params = params

        self.mapa = Mapa(
            linhas=13,
            colunas=21,
            proporcao_destrutivel=params['proporcao_destrutivel'],
            densidade_obstaculos=0.22,
        )

        pos_j = self.mapa.posicao_inicial_jogador()
        self.jogador = Jogador(pos_j[0], pos_j[1])

        # Inicialize as bombas e explosões ANTES dos inimigos
        self.bombas:    list[Bomba] = []
        self.explosoes: set         = set()

        self.inimigos: list[Inimigo] = []
        self._spawnar_inimigos(params['qtd_inimigos_inicial'])

        self.turno         = 0
        self.limite_turnos = params['limite_turnos']
        self.causa_termino = ''
        self.turno_elim    = 0
        self._estado_registrado = False

        self.obs_dest_inicial = sum(1 for o in self.mapa.obstaculos if o.destrutivel)
        self.obs_destruidos = 0

    def _spawnar_inimigos(self, quantidade: int):
        """Adiciona 'quantidade' novos inimigos em posições livres."""
        ocupadas = self.mapa.posicoes_obstaculos()
        ocupadas.add((self.jogador.linha, self.jogador.coluna))
        
        for inimigo in self.inimigos:
            if inimigo.vivo:
                ocupadas.add((inimigo.linha, inimigo.coluna))
                
        # Inimigos não podem nascer em cima de bombas
        for bomba in self.bombas:
            ocupadas.add((bomba.linha, bomba.coluna))

        adicionados = 0
        tentativas  = 0
        while adicionados < quantidade and tentativas < 500:
            tentativas += 1
            try:
                pos = self.mapa.posicao_livre_aleatoria(excluir=ocupadas)
                dist = abs(pos[0] - self.jogador.linha) + abs(pos[1] - self.jogador.coluna)
                if dist < 4:
                    continue
                novo = Inimigo(pos[0], pos[1])
                self.inimigos.append(novo)
                ocupadas.add(pos)
                adicionados += 1
            except RuntimeError:
                break

    def _posicoes_bloqueadas_movimento(self) -> set:
        """Retorna posições que bloqueiam movimento (obstáculos + inimigos vivos + bombas)."""
        bloqueadas = self.mapa.posicoes_obstaculos()
        for inimigo in self.inimigos:
            if inimigo.vivo:
                bloqueadas.add((inimigo.linha, inimigo.coluna))
                
        # Bombas atuam como obstáculos sólidos
        for bomba in self.bombas:
            bloqueadas.add((bomba.linha, bomba.coluna))
            
        return bloqueadas

    def _processar_explosoes(self):
        """Processa bombas que explodiram, remove obstáculos e inimigos atingidos."""
        self.explosoes = set()
        bombas_restantes = []

        for bomba in self.bombas:
            if bomba.tick():
                # Nova chamada passando os obstáculos
                celulas = bomba.celulas_afetadas(self.mapa.linhas, self.mapa.colunas, self.mapa.obstaculos)
                self.explosoes.update(celulas)

                for (l, c) in celulas:
                    obs = next(
                        (o for o in self.mapa.obstaculos
                         if o.linha == l and o.coluna == c and o.destrutivel),
                        None
                    )
                    if obs:
                        self.mapa.remover_obstaculo(l, c)
                        self.obs_destruidos += 1

                for inimigo in self.inimigos:
                    if inimigo.vivo and (inimigo.linha, inimigo.coluna) in self.explosoes:
                        inimigo.vivo = False

                if (self.jogador.linha, self.jogador.coluna) in self.explosoes:
                    self.jogador.vivo  = False
                    self.causa_termino = 'explosao'
                    self.turno_elim    = self.turno
            else:
                bombas_restantes.append(bomba)

        self.bombas = bombas_restantes

    def _mover_inimigos(self):
        """Move todos os inimigos vivos e verifica colisão com o jogador."""
        bloqueadas = self.mapa.posicoes_obstaculos()
        for inimigo in self.inimigos:
            if inimigo.vivo:
                bloqueadas.add((inimigo.linha, inimigo.coluna))

        for inimigo in self.inimigos:
            if not inimigo.vivo:
                continue
            bloqueadas.discard((inimigo.linha, inimigo.coluna))
            inimigo.mover(self.mapa.linhas, self.mapa.colunas, bloqueadas)
            bloqueadas.add((inimigo.linha, inimigo.coluna))

            if (inimigo.linha == self.jogador.linha and
                    inimigo.coluna == self.jogador.coluna and
                    self.jogador.vivo):
                self.jogador.vivo  = False
                self.causa_termino = 'inimigo'
                self.turno_elim    = self.turno

    def _spawnar_turno(self):
        """Verifica se deve surgir novo inimigo neste turno."""
        freq = self.params['frequencia_inimigos']
        if self.turno > 0 and self.turno % freq == 0:
            self._spawnar_inimigos(1)

    def status_partida(self) -> str:
        """Retorna o estado textual da partida para a interface."""
        if not self.jogador.vivo:
            return 'Finalizada'
        if self.turno >= self.limite_turnos:
            return 'Finalizada'
        return 'Em execução'

    def resumo_partida(self) -> dict:
        """Resume os principais dados da partida em andamento."""
        return {
            'turno': self.turno,
            'limite_turnos': self.limite_turnos,
            'turnos_restantes': max(self.limite_turnos - self.turno, 0),
            'inimigos_restantes': sum(1 for e in self.inimigos if e.vivo),
            'bombas_ativas': len(self.bombas),
            'bombas_usadas': self.jogador.bombas_usadas,
            'causa_termino': self.causa_termino,
            'jogador_vivo': self.jogador.vivo,
            'status': self.status_partida(),
            'alcance_bomba': self.params['alcance_bomba'],
            'tempo_bomba': self.params['tempo_bomba'],
            'obstaculos_destruidos': self.obs_destruidos,
            'obstaculos_totais': self.obs_dest_inicial,
            'explosoes': set(self.explosoes),
        }

    def executar_turno(self, acao: str) -> dict:
        """Executa um turno completo e devolve um resumo para a interface."""
        if not self.jogador.vivo or self.turno >= self.limite_turnos:
            resultado = self.resumo_partida()
            resultado.update({'mensagens': [], 'finalizada': True})
            return resultado

        acao = str(acao or '').strip().lower()
        if acao not in ('w', 'a', 's', 'd', 'b', 'q'):
            resultado = self.resumo_partida()
            resultado.update({'mensagens': ['Ação inválida.'], 'finalizada': False})
            return resultado

        self.turno += 1
        self.explosoes = set()
        mensagens = self._executar_acao(acao)

        if self.jogador.vivo:
            self._processar_explosoes()

        if self.jogador.vivo:
            self._mover_inimigos()

        if self.jogador.vivo:
            self._spawnar_turno()

        if self.jogador.vivo and self.turno >= self.limite_turnos:
            self.causa_termino = 'sucesso'

        finalizada = (not self.jogador.vivo) or self.turno >= self.limite_turnos
        if finalizada:
            self._finalizar_partida()

        resultado = self.resumo_partida()
        resultado.update({
            'mensagens': mensagens,
            'finalizada': finalizada,
        })
        return resultado

    def _finalizar_partida(self):
        """Garante que o estado persistente seja salvo apenas uma vez."""
        if self._estado_registrado:
            return
        self._registrar_estado()
        self._estado_registrado = True

    def _ler_acao(self) -> str:
        """Lê e retorna a ação do jogador via stdin."""
        while True:
            try:
                acao = input("  Ação (W/A/S/D/B/Q): ").strip().lower()
                if acao in ('w', 'a', 's', 'd', 'b', 'q'):
                    return acao
                print("  Ação inválida. Use W, A, S, D, B ou Q.")
            except (EOFError, KeyboardInterrupt):
                return 'q'

    def _executar_acao(self, acao: str, mensagens: list[str] | None = None):
        """Executa a ação escolhida pelo jogador e registra mensagens de feedback."""
        mensagens = [] if mensagens is None else mensagens

        if acao in ('w', 'a', 's', 'd'):
            bloqueadas = self._posicoes_bloqueadas_movimento()
            moveu = self.jogador.mover(acao, self.mapa.linhas, self.mapa.colunas, bloqueadas)
            if not moveu:
                mensagens.append("Movimento bloqueado!")

            for inimigo in self.inimigos:
                if (inimigo.vivo and
                        inimigo.linha == self.jogador.linha and
                        inimigo.coluna == self.jogador.coluna):
                    self.jogador.vivo  = False
                    self.causa_termino = 'inimigo'
                    self.turno_elim    = self.turno

        elif acao == 'b':
            pos_atual = (self.jogador.linha, self.jogador.coluna)
            ja_tem = any(
                b.linha == pos_atual[0] and b.coluna == pos_atual[1]
                for b in self.bombas
            )
            if ja_tem:
                mensagens.append("Já existe uma bomba aqui!")
            else:
                bomba = self.jogador.posicionar_bomba(
                    self.params['tempo_bomba'],
                    self.params['alcance_bomba']
                )
                self.bombas.append(bomba)
                mensagens.append(
                    f"Bomba posicionada! Explode em {self.params['tempo_bomba']} turno(s)."
                )

        elif acao == 'q':
            self.jogador.vivo  = False
            self.causa_termino = 'desistencia'
            self.turno_elim    = self.turno

            mensagens.append("Partida encerrada pelo jogador.")

        else:
            mensagens.append("Ação inválida.")

        return mensagens

    def executar(self):
        """Executa o loop completo da partida. Retorna a causa de término."""
        while self.jogador.vivo and self.turno < self.limite_turnos:
            self.turno += 1
            self.explosoes = set()

            limpar_tela()
            print()
            cabecalho(self.turno, self.limite_turnos, self.params,
                      self.jogador, self.inimigos, self.bombas)
            print()
            print(self.mapa.renderizar(self.jogador, self.inimigos,
                                       self.bombas, self.explosoes))
            legenda()

            acao = self._ler_acao()
            mensagens = self._executar_acao(acao)
            for mensagem in mensagens:
                print(f"  {mensagem}")

            if not self.jogador.vivo:
                break

            self._processar_explosoes()

            if not self.jogador.vivo:
                break

            self._mover_inimigos()

            if not self.jogador.vivo:
                break

            self._spawnar_turno()

            if self.explosoes:
                limpar_tela()
                print()
                cabecalho(self.turno, self.limite_turnos, self.params,
                          self.jogador, self.inimigos, self.bombas)
                print()
                print(self.mapa.renderizar(self.jogador, self.inimigos,
                                           self.bombas, self.explosoes))
                legenda()
                try:
                    import time
                    time.sleep(0.6)
                except Exception:
                    pass

        if self.jogador.vivo and self.turno >= self.limite_turnos:
            self.causa_termino = 'sucesso'

        self._exibir_resultado()
        self._finalizar_partida()
        return self.causa_termino

    def _exibir_resultado(self):
        """Exibe o resultado final da partida."""
        limpar_tela()
        print()
        print(self.mapa.renderizar(self.jogador, self.inimigos,
                                   self.bombas, self.explosoes))
        print()
        print("=" * 40)
        if self.causa_termino == 'sucesso':
            print("  PARABÉNS! Você sobreviveu!")
        elif self.causa_termino == 'inimigo':
            print("  GAME OVER! Você foi capturado por um inimigo.")
        elif self.causa_termino == 'explosao':
            print("  GAME OVER! Você foi atingido por uma explosão.")
        else:
            print("  Partida encerrada.")
        print(f"  Turnos sobrevividos : {self.turno}")
        print(f"  Bombas utilizadas   : {self.jogador.bombas_usadas}")
        print(f"  Obstáculos destruídos: {self.obs_destruidos}")
        print("=" * 40)

    def _registrar_estado(self):
        """Atualiza e salva o estado persistente."""
        self.estado.atualizar(
            turnos_sobrevividos=self.turno,
            bombas_usadas=self.jogador.bombas_usadas,
            causa_termino=self.causa_termino,
            turno_eliminado=self.turno_elim,
            obstaculos_destruidos=self.obs_destruidos,
            obstaculos_totais=self.obs_dest_inicial,
        )
