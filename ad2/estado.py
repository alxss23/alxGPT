"""
estado.py
Módulo responsável pelo estado persistente entre partidas.

O arquivo de estado é salvo em formato JSON e contém:
  - total_partidas         : número total de partidas jogadas
  - media_turnos           : média de turnos sobrevividos
  - media_bombas           : número médio de bombas utilizadas por partida
  - causas_termino         : dicionário com contagem de cada causa de término
  - turno_eliminacao       : turno médio em que o jogador foi eliminado
  - taxa_destruicao_obs    : taxa média de destruição de obstáculos
"""

import json
import os

ARQUIVO_ESTADO = 'estado.json'


class EstadoPersistente:
    """Gerencia o estado global entre partidas.

    Atributos
    ---------
    total_partidas : int
    media_turnos : float
    media_bombas : float
    causas_termino : dict
    turno_eliminacao : float
    taxa_destruicao_obs : float
    """

    def __init__(self, caminho: str = ARQUIVO_ESTADO):
        self.caminho = caminho
        # Valores padrão
        self.total_partidas      = 0
        self.media_turnos        = 0.0
        self.media_bombas        = 0.0
        self.causas_termino      = {
            'inimigo': 0,
            'explosao': 0,
            'sucesso': 0,
            'desistencia': 0,
        }
        self.turno_eliminacao    = 0.0
        self.partidas_com_eliminacao = 0
        self.taxa_destruicao_obs = 0.0
        self._carregar()

    # ------------------------------------------------------------------
    # Persistência
    # ------------------------------------------------------------------

    def _carregar(self):
        """Carrega o estado do arquivo JSON, se existir."""
        if not os.path.exists(self.caminho):
            return

        try:
            if os.path.getsize(self.caminho) == 0:
                return

            with open(self.caminho, 'r', encoding='utf-8') as f:
                dados = json.load(f)
            if not isinstance(dados, dict):
                raise ValueError("O estado persistente deve ser um objeto JSON.")

            causas_padrao = {
                'inimigo': 0,
                'explosao': 0,
                'sucesso': 0,
                'desistencia': 0,
            }
            causas_lidas = dados.get('causas_termino', {})
            if isinstance(causas_lidas, dict):
                causas_padrao.update(causas_lidas)

            self.total_partidas      = dados.get('total_partidas', 0)
            self.media_turnos        = dados.get('media_turnos', 0.0)
            self.media_bombas        = dados.get('media_bombas', 0.0)
            self.causas_termino      = causas_padrao
            self.turno_eliminacao    = dados.get('turno_eliminacao', 0.0)
            self.partidas_com_eliminacao = dados.get(
                'partidas_com_eliminacao',
                self.causas_termino.get('inimigo', 0) + self.causas_termino.get('explosao', 0),
            )
            self.taxa_destruicao_obs = dados.get('taxa_destruicao_obs', 0.0)
        except (json.JSONDecodeError, IOError, ValueError) as e:
            print(f"[AVISO] Não foi possível carregar o estado: {e}. Usando valores padrão.")

    def salvar(self):
        """Salva o estado atual no arquivo JSON."""
        try:
            dados = {
                'total_partidas':      self.total_partidas,
                'media_turnos':        round(self.media_turnos, 2),
                'media_bombas':        round(self.media_bombas, 2),
                'causas_termino':      self.causas_termino,
                'turno_eliminacao':    round(self.turno_eliminacao, 2),
                'partidas_com_eliminacao': self.partidas_com_eliminacao,
                'taxa_destruicao_obs': round(self.taxa_destruicao_obs, 4),
            }
            with open(self.caminho, 'w', encoding='utf-8') as f:
                json.dump(dados, f, indent=2, ensure_ascii=False)
        except IOError as e:
            print(f"[ERRO] Não foi possível salvar o estado: {e}")

    # ------------------------------------------------------------------
    # Atualização após partida
    # ------------------------------------------------------------------

    def atualizar(self, turnos_sobrevividos: int, bombas_usadas: int,
                  causa_termino: str, turno_eliminado: int,
                  obstaculos_destruidos: int, obstaculos_totais: int):
        """Atualiza as estatísticas globais com os dados da partida encerrada.

        Parâmetros
        ----------
        turnos_sobrevividos : int
        bombas_usadas : int
        causa_termino : str
            'inimigo', 'explosao' ou 'sucesso'
        turno_eliminado : int
            Turno em que o jogador foi eliminado (0 se sobreviveu).
        obstaculos_destruidos : int
        obstaculos_totais : int
        """
        n = self.total_partidas  # partidas anteriores

        # Média móvel acumulada
        self.media_turnos = (self.media_turnos * n + turnos_sobrevividos) / (n + 1)
        self.media_bombas = (self.media_bombas * n + bombas_usadas) / (n + 1)

        if causa_termino in ('inimigo', 'explosao') and turno_eliminado > 0:
            eliminacoes_anteriores = self.partidas_com_eliminacao
            self.turno_eliminacao = (
                (self.turno_eliminacao * eliminacoes_anteriores + turno_eliminado)
                / (eliminacoes_anteriores + 1)
            )
            self.partidas_com_eliminacao += 1

        taxa = obstaculos_destruidos / obstaculos_totais if obstaculos_totais > 0 else 0.0
        self.taxa_destruicao_obs = (self.taxa_destruicao_obs * n + taxa) / (n + 1)

        if causa_termino in self.causas_termino:
            self.causas_termino[causa_termino] += 1
        else:
            self.causas_termino[causa_termino] = 1

        self.total_partidas += 1
        self.salvar()

    # ------------------------------------------------------------------
    # Derivação de parâmetros de dificuldade
    # ------------------------------------------------------------------

    def calcular_parametros(self) -> dict:
        """Calcula os parâmetros do jogo com base no estado acumulado.

        Retorna
        -------
        dict com chaves:
            alcance_bomba, tempo_bomba, qtd_inimigos_inicial,
            proporcao_destrutivel, limite_turnos, frequencia_inimigos
        """
        mt = self.media_turnos
        n  = self.total_partidas

        # --- Alcance da bomba ---
        # Começa em 2; a cada 30 turnos médios sobrevividos, aumenta 1 (max 5)
        alcance_bomba = min(2 + int(mt // 30), 5)

        # --- Tempo de ativação da bomba ---
        # Começa em 3 turnos; reduz 1 a cada 50 turnos médios (mín. 1)
        tempo_bomba = max(3 - int(mt // 50), 1)

        # --- Quantidade inicial de inimigos ---
        # Base 2; +1 a cada 20 turnos médios sobrevividos
        qtd_inimigos_inicial = 2 + int(mt // 20)

        # --- Proporção de obstáculos destruíveis ---
        # Começa em 0.5; diminui com a taxa de destruição acumulada (mín. 0.2)
        proporcao_destrutivel = max(0.5 - self.taxa_destruicao_obs * 0.5, 0.2)

        # --- Limite de turnos para vitória ---
        # Base 30; aumenta 5 a cada 10 partidas (máx. 80)
        limite_turnos = min(30 + (n // 10) * 5, 80)

        # --- Frequência de surgimento de inimigos ---
        # A cada N turnos surge um novo inimigo; começa em 10, reduz com partidas
        frequencia_inimigos = max(10 - n // 5, 3)

        return {
            'alcance_bomba':         alcance_bomba,
            'tempo_bomba':           tempo_bomba,
            'qtd_inimigos_inicial':  qtd_inimigos_inicial,
            'proporcao_destrutivel': round(proporcao_destrutivel, 2),
            'limite_turnos':         limite_turnos,
            'frequencia_inimigos':   frequencia_inimigos,
        }

    # ------------------------------------------------------------------
    # Exibição
    # ------------------------------------------------------------------

    def exibir_resumo(self):
        """Imprime o resumo do estado global no terminal."""
        print("=" * 40)
        print("  ESTADO GLOBAL (histórico de partidas)")
        print("=" * 40)
        print(f"  Partidas jogadas      : {self.total_partidas}")
        print(f"  Média de turnos       : {self.media_turnos:.1f}")
        print(f"  Média de bombas/part. : {self.media_bombas:.1f}")
        print(f"  Turno médio elim.     : {self.turno_eliminacao:.1f}")
        print(f"  Taxa destr. obstác.   : {self.taxa_destruicao_obs:.2%}")
        print(f"  Causas de término     : {self.causas_termino}")
        print("=" * 40)
