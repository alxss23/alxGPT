"""
entidades.py
Módulo com as classes de entidades do jogo Campo Explosivo.
"""

import random

# ---------------------------------------------------------------------------
# Obstáculo
# ---------------------------------------------------------------------------

class Obstaculo:
    """Representa um obstáculo no mapa."""

    SIMBOLO_INDESTRUTIVEL = '#'
    SIMBOLO_DESTRUTIVEL   = 'X'

    def __init__(self, linha: int, coluna: int, destrutivel: bool = False):
        self.linha       = linha
        self.coluna      = coluna
        self.destrutivel = destrutivel
        self.simbolo     = self.SIMBOLO_DESTRUTIVEL if destrutivel else self.SIMBOLO_INDESTRUTIVEL

    def __repr__(self):
        tipo = 'destrut.' if self.destrutivel else 'indestrut.'
        return f'Obstaculo({self.linha},{self.coluna},{tipo})'

# ---------------------------------------------------------------------------
# Bomba
# ---------------------------------------------------------------------------

class Bomba:
    """Representa uma bomba posicionada pelo jogador."""

    SIMBOLO = 'B'

    def __init__(self, linha: int, coluna: int, tempo: int, alcance: int):
        self.linha  = linha
        self.coluna = coluna
        self.tempo  = tempo
        self.alcance = alcance

    def tick(self) -> bool:
        """Decrementa o contador. Retorna True se a bomba deve explodir."""
        self.tempo -= 1
        return self.tempo <= 0

    def celulas_afetadas(self, linhas_mapa: int, colunas_mapa: int, obstaculos: list = None) -> list:
        """Retorna lista de (linha, coluna) afetadas pela explosão sem atravessar obstáculos."""
        celulas = [(self.linha, self.coluna)]
        obstaculos = obstaculos or []
        for direcao in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            for passo in range(1, self.alcance + 1):
                nl = self.linha  + direcao[0] * passo
                nc = self.coluna + direcao[1] * passo
                
                if 0 <= nl < linhas_mapa and 0 <= nc < colunas_mapa:
                    celulas.append((nl, nc))
                    
                    # Verifica se a explosão bateu em um obstáculo
                    obs_aqui = next((o for o in obstaculos if o.linha == nl and o.coluna == nc), None)
                    if obs_aqui:
                        break # A explosão atinge este obstáculo, mas não passa dele
                else:
                    break # Saiu dos limites do mapa, para de expandir nesta direção
                    
        return celulas

    def __repr__(self):
        return f'Bomba({self.linha},{self.coluna},t={self.tempo},r={self.alcance})'

# ---------------------------------------------------------------------------
# Jogador
# ---------------------------------------------------------------------------

class Jogador:
    """Representa o jogador humano."""

    SIMBOLO = '@'

    def __init__(self, linha: int, coluna: int):
        self.linha        = linha
        self.coluna       = coluna
        self.vivo         = True
        self.bombas_usadas = 0

    def mover(self, direcao: str, linhas_mapa: int, colunas_mapa: int, posicoes_bloqueadas: set) -> bool:
        """Tenta mover o jogador na direção indicada."""
        delta = {'w': (-1, 0), 's': (1, 0), 'a': (0, -1), 'd': (0, 1)}
        if direcao not in delta:
            return False
        dl, dc = delta[direcao]
        nl, nc = self.linha + dl, self.coluna + dc
        if 0 <= nl < linhas_mapa and 0 <= nc < colunas_mapa:
            if (nl, nc) not in posicoes_bloqueadas:
                self.linha  = nl
                self.coluna = nc
                return True
        return False

    def posicionar_bomba(self, tempo: int, alcance: int) -> 'Bomba':
        """Cria e retorna uma bomba na posição atual do jogador."""
        self.bombas_usadas += 1
        return Bomba(self.linha, self.coluna, tempo, alcance)

    def __repr__(self):
        return f'Jogador({self.linha},{self.coluna},vivo={self.vivo})'

# ---------------------------------------------------------------------------
# Inimigo
# ---------------------------------------------------------------------------

class Inimigo:
    """Representa um inimigo que se move automaticamente."""

    SIMBOLO = 'E'

    def __init__(self, linha: int, coluna: int):
        self.linha  = linha
        self.coluna = coluna
        self.vivo   = True

    def mover(self, linhas_mapa: int, colunas_mapa: int, posicoes_bloqueadas: set):
        """Move o inimigo aleatoriamente para uma célula livre adjacente."""
        direcoes = [(-1, 0), (1, 0), (0, -1), (0, 1)]
        random.shuffle(direcoes)
        for dl, dc in direcoes:
            nl, nc = self.linha + dl, self.coluna + dc
            if 0 <= nl < linhas_mapa and 0 <= nc < colunas_mapa:
                if (nl, nc) not in posicoes_bloqueadas:
                    self.linha  = nl
                    self.coluna = nc
                    return

    def __repr__(self):
        return f'Inimigo({self.linha},{self.coluna},vivo={self.vivo})'
