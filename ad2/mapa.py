"""
mapa.py
Módulo responsável pela geração e renderização do mapa do jogo.
"""

import random
from entidades import Obstaculo, Jogador, Inimigo, Bomba

class Mapa:
    """Representa o campo bidimensional do jogo."""

    VAZIO = '.'

    def __init__(self, linhas: int = 13, colunas: int = 21,
                 proporcao_destrutivel: float = 0.5,
                 densidade_obstaculos: float = 0.20):
        self.linhas   = linhas
        self.colunas  = colunas
        self.proporcao_destrutivel = proporcao_destrutivel
        self.densidade_obstaculos  = densidade_obstaculos
        self.obstaculos: list[Obstaculo] = []
        self._gerar_obstaculos()

    def _gerar_obstaculos(self):
        """Gera obstáculos aleatórios, respeitando as bordas e proporções."""
        self.obstaculos = []
        for c in range(self.colunas):
            self.obstaculos.append(Obstaculo(0, c, False))
            self.obstaculos.append(Obstaculo(self.linhas - 1, c, False))
        for l in range(1, self.linhas - 1):
            self.obstaculos.append(Obstaculo(l, 0, False))
            self.obstaculos.append(Obstaculo(l, self.colunas - 1, False))

        internas = [
            (l, c)
            for l in range(1, self.linhas - 1)
            for c in range(1, self.colunas - 1)
        ]
        total_internos = len(internas)
        qtd_obstaculos = int(total_internos * self.densidade_obstaculos)

        candidatos = random.sample(internas, qtd_obstaculos)
        qtd_dest = int(qtd_obstaculos * self.proporcao_destrutivel)

        for i, (l, c) in enumerate(candidatos):
            destrutivel = i < qtd_dest
            self.obstaculos.append(Obstaculo(l, c, destrutivel))

    def posicoes_obstaculos(self) -> set:
        """Retorna conjunto de (linha, coluna) de todos os obstáculos."""
        return {(o.linha, o.coluna) for o in self.obstaculos}

    def posicao_livre_aleatoria(self, excluir: set = None) -> tuple:
        """Retorna uma posição interna livre aleatória."""
        bloqueadas = self.posicoes_obstaculos()
        if excluir:
            bloqueadas = bloqueadas | excluir
        livres = [
            (l, c)
            for l in range(1, self.linhas - 1)
            for c in range(1, self.colunas - 1)
            if (l, c) not in bloqueadas
        ]
        if not livres:
            raise RuntimeError("Não há posições livres no mapa.")
        return random.choice(livres)

    def jogador_tem_saida(self, jogador: Jogador, bloqueadas_extra: set = None) -> bool:
        """Verifica se o jogador possui ao menos uma ação possível para não nascer preso."""
        bloqueadas = self.posicoes_obstaculos()
        if bloqueadas_extra:
            bloqueadas = bloqueadas | bloqueadas_extra
            
        for dl, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            nl, nc = jogador.linha + dl, jogador.coluna + dc
            if 0 <= nl < self.linhas and 0 <= nc < self.colunas:
                if (nl, nc) not in bloqueadas:
                    return True
                
                obs = next((o for o in self.obstaculos if o.linha == nl and o.coluna == nc), None)
                if obs and obs.destrutivel:
                    return True 
                    
        return False

    def posicao_inicial_jogador(self) -> tuple:
        """Encontra uma posição inicial segura para o jogador."""
        for _ in range(1000):
            pos = self.posicao_livre_aleatoria()
            jogador_temp = Jogador(pos[0], pos[1])
            if self.jogador_tem_saida(jogador_temp):
                return pos
        return self.posicao_livre_aleatoria()

    def renderizar(self, jogador: Jogador, inimigos: list, bombas: list, explosoes: set = None) -> str:
        """Gera a string de representação visual do mapa."""
        grade = [[self.VAZIO] * self.colunas for _ in range(self.linhas)]

        for obs in self.obstaculos:
            grade[obs.linha][obs.coluna] = obs.simbolo

        if explosoes:
            for (l, c) in explosoes:
                if 0 <= l < self.linhas and 0 <= c < self.colunas:
                    grade[l][c] = '*'

        for bomba in bombas:
            if 0 <= bomba.linha < self.linhas and 0 <= bomba.coluna < self.colunas:
                grade[bomba.linha][bomba.coluna] = Bomba.SIMBOLO

        for inimigo in inimigos:
            if inimigo.vivo:
                grade[inimigo.linha][inimigo.coluna] = Inimigo.SIMBOLO

        if jogador.vivo:
            grade[jogador.linha][jogador.coluna] = Jogador.SIMBOLO

        linhas_str = [''.join(linha) for linha in grade]
        return '\n'.join(linhas_str)

    def remover_obstaculo(self, linha: int, coluna: int):
        """Remove o obstáculo na posição indicada, se existir."""
        self.obstaculos = [
            o for o in self.obstaculos
            if not (o.linha == linha and o.coluna == coluna)
        ]

    def contagem_obstaculos(self) -> dict:
        """Retorna dicionário com contagens de obstáculos por tipo."""
        total       = len(self.obstaculos)
        destrutivel = sum(1 for o in self.obstaculos if o.destrutivel)
        return {
            'total': total,
            'destrutivel': destrutivel,
            'indestrutivel': total - destrutivel,
        }