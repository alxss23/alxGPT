"""
testes.py
Testes automatizados para validação dos requisitos do jogo Campo Explosivo.
"""

import sys
import os
import json
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from entidades import Obstaculo, Bomba, Jogador, Inimigo
from mapa      import Mapa
from estado    import EstadoPersistente


def ok(msg):
    print(f"  [OK] {msg}")

def falha(msg):
    print(f"  [FALHA] {msg}")
    sys.exit(1)


# ---------------------------------------------------------------------------
# Testes de Obstáculo
# ---------------------------------------------------------------------------

def testar_obstaculo():
    o1 = Obstaculo(2, 3, False)
    o2 = Obstaculo(4, 5, True)
    assert o1.simbolo == '#', "Símbolo indestruível incorreto"
    assert o2.simbolo == 'X', "Símbolo destruível incorreto"
    ok("Obstáculos criados corretamente")

# ---------------------------------------------------------------------------
# Testes de Bomba
# ---------------------------------------------------------------------------

def testar_bomba():
    b = Bomba(5, 5, tempo=3, alcance=2)
    assert not b.tick(), "Bomba não deveria explodir no tick 1"
    assert not b.tick(), "Bomba não deveria explodir no tick 2"
    assert b.tick(),     "Bomba deveria explodir no tick 3"
    ok("Contagem regressiva da bomba funciona")

    b2 = Bomba(5, 5, tempo=1, alcance=2)
    celulas = b2.celulas_afetadas(13, 21)
    assert (5, 5) in celulas,  "Centro deve estar nas células afetadas"
    assert (3, 5) in celulas,  "Cima (alcance 2) deve estar nas células afetadas"
    assert (7, 5) in celulas,  "Baixo (alcance 2) deve estar nas células afetadas"
    assert (5, 3) in celulas,  "Esquerda (alcance 2) deve estar nas células afetadas"
    assert (5, 7) in celulas,  "Direita (alcance 2) deve estar nas células afetadas"
    ok("Células afetadas pela bomba calculadas corretamente")

# ---------------------------------------------------------------------------
# Testes de Jogador
# ---------------------------------------------------------------------------

def testar_jogador():
    j = Jogador(5, 5)
    assert Jogador.SIMBOLO == '@', "Símbolo do jogador incorreto"

    bloqueadas = {(4, 5)}  # bloqueia cima
    moveu = j.mover('w', 13, 21, bloqueadas)
    assert not moveu, "Jogador não deveria mover para posição bloqueada"
    assert j.linha == 5, "Linha não deveria ter mudado"

    moveu = j.mover('s', 13, 21, set())
    assert moveu, "Jogador deveria mover para baixo"
    assert j.linha == 6, "Linha deveria ser 6"

    ok("Movimentação do jogador funciona corretamente")

    j2 = Jogador(3, 3)
    bomba = j2.posicionar_bomba(tempo=3, alcance=2)
    assert isinstance(bomba, Bomba), "posicionar_bomba deve retornar Bomba"
    assert j2.bombas_usadas == 1, "Contador de bombas deve ser 1"
    assert bomba.linha == 3 and bomba.coluna == 3, "Bomba deve estar na posição do jogador"
    ok("Posicionamento de bomba pelo jogador funciona")

# ---------------------------------------------------------------------------
# Testes de Inimigo
# ---------------------------------------------------------------------------

def testar_inimigo():
    e = Inimigo(6, 6)
    assert Inimigo.SIMBOLO == 'E', "Símbolo do inimigo incorreto"
    pos_antes = (e.linha, e.coluna)
    e.mover(13, 21, set())
    pos_depois = (e.linha, e.coluna)
    # Deve ter movido para uma célula adjacente
    dist = abs(pos_depois[0] - pos_antes[0]) + abs(pos_depois[1] - pos_antes[1])
    assert dist == 1, f"Inimigo deve mover exatamente 1 célula, moveu {dist}"
    ok("Movimentação do inimigo funciona")

# ---------------------------------------------------------------------------
# Testes de Mapa
# ---------------------------------------------------------------------------

def testar_mapa():
    mapa = Mapa(linhas=11, colunas=15, proporcao_destrutivel=0.5)
    # Bordas devem ser indestrutiveis
    bordas = [o for o in mapa.obstaculos if o.linha == 0 or o.linha == 10
              or o.coluna == 0 or o.coluna == 14]
    assert all(not o.destrutivel for o in bordas), "Bordas devem ser indestrutiveis"
    ok("Bordas do mapa são indestrutiveis")

    pos = mapa.posicao_livre_aleatoria()
    assert pos not in mapa.posicoes_obstaculos(), "Posição livre não deve ser obstáculo"
    ok("Posição livre aleatória funciona")

    # Renderização deve conter o símbolo do jogador
    j = Jogador(pos[0], pos[1])
    render = mapa.renderizar(j, [], [])
    assert '@' in render, "Mapa renderizado deve conter o jogador"
    ok("Renderização do mapa funciona")

    # Remoção de obstáculo
    dest = next((o for o in mapa.obstaculos if o.destrutivel), None)
    if dest:
        qtd_antes = len(mapa.obstaculos)
        mapa.remover_obstaculo(dest.linha, dest.coluna)
        assert len(mapa.obstaculos) == qtd_antes - 1, "Obstáculo deve ter sido removido"
        ok("Remoção de obstáculo funciona")

# ---------------------------------------------------------------------------
# Testes de Estado Persistente
# ---------------------------------------------------------------------------

def testar_estado():
    with tempfile.NamedTemporaryFile(suffix='.json', delete=False) as tmp:
        caminho = tmp.name

    try:
        estado = EstadoPersistente(caminho)
        assert estado.total_partidas == 0, "Estado inicial deve ter 0 partidas"

        estado.atualizar(
            turnos_sobrevividos=25,
            bombas_usadas=3,
            causa_termino='inimigo',
            turno_eliminado=25,
            obstaculos_destruidos=2,
            obstaculos_totais=10,
        )
        assert estado.total_partidas == 1, "Deve ter 1 partida após atualização"
        assert estado.media_turnos == 25.0, "Média de turnos deve ser 25"
        assert estado.media_bombas == 3.0, "Média de bombas deve ser 3"
        assert estado.causas_termino['inimigo'] == 1, "Causa inimigo deve ser 1"
        ok("Atualização do estado funciona")

        # Verifica persistência no arquivo
        estado2 = EstadoPersistente(caminho)
        assert estado2.total_partidas == 1, "Estado deve persistir entre instâncias"
        assert estado2.media_turnos == 25.0, "Média de turnos deve persistir"
        ok("Persistência em arquivo funciona")

        # Parâmetros calculados
        params = estado.calcular_parametros()
        assert 'alcance_bomba'        in params, "Parâmetro alcance_bomba ausente"
        assert 'tempo_bomba'          in params, "Parâmetro tempo_bomba ausente"
        assert 'qtd_inimigos_inicial' in params, "Parâmetro qtd_inimigos_inicial ausente"
        assert 'proporcao_destrutivel' in params, "Parâmetro proporcao_destrutivel ausente"
        assert 'limite_turnos'        in params, "Parâmetro limite_turnos ausente"
        assert 'frequencia_inimigos'  in params, "Parâmetro frequencia_inimigos ausente"
        ok("Cálculo de parâmetros de dificuldade funciona")

    finally:
        os.unlink(caminho)

def testar_estado_invalido_com_formato_json_valido():
    with tempfile.NamedTemporaryFile(suffix='.json', delete=False, mode='w', encoding='utf-8') as tmp:
        caminho = tmp.name
        json.dump([], tmp)

    try:
        estado = EstadoPersistente(caminho)
        assert estado.total_partidas == 0, "Estado inválido deve voltar ao padrão"
        assert estado.causas_termino.get('inimigo', 0) == 0, "Causas devem voltar ao padrão"
        ok("Estado com JSON válido, mas formato incorreto, volta ao padrão")
    finally:
        os.unlink(caminho)

def testar_turno_medio_eliminacao():
    with tempfile.NamedTemporaryFile(suffix='.json', delete=False) as tmp:
        caminho = tmp.name

    try:
        estado = EstadoPersistente(caminho)

        estado.atualizar(
            turnos_sobrevividos=30,
            bombas_usadas=0,
            causa_termino='sucesso',
            turno_eliminado=0,
            obstaculos_destruidos=0,
            obstaculos_totais=10,
        )
        estado.atualizar(
            turnos_sobrevividos=10,
            bombas_usadas=1,
            causa_termino='inimigo',
            turno_eliminado=10,
            obstaculos_destruidos=0,
            obstaculos_totais=10,
        )
        estado.atualizar(
            turnos_sobrevividos=12,
            bombas_usadas=1,
            causa_termino='desistencia',
            turno_eliminado=12,
            obstaculos_destruidos=0,
            obstaculos_totais=10,
        )

        assert estado.turno_eliminacao == 10.0, (
            "Turno médio de eliminação deve considerar apenas eliminações reais"
        )
        ok("Turno médio de eliminação considera apenas partidas com eliminação")
    finally:
        os.unlink(caminho)

def testar_agendamento_redraw_gui():
    from main_gui import CampoExplosivoApp

    class CanvasFalso:
        def winfo_exists(self):
            return True

    class AppFalso:
        _schedule_redraw = CampoExplosivoApp._schedule_redraw

        def __init__(self):
            self.in_game_screen = True
            self.canvas = CanvasFalso()
            self._redraw_after_id = None
            self.callback_agendado = None

        def after_cancel(self, _callback_id):
            return None

        def after_idle(self, callback):
            self.callback_agendado = callback
            return "idle#1"

        def _draw_board(self):
            return None

    app = AppFalso()
    app._schedule_redraw()
    assert app.callback_agendado.__func__ is AppFalso._draw_board, (
        "O redraw deve agendar o método _draw_board"
    )
    ok("Agendamento de redraw da GUI aponta para o método correto")

# ---------------------------------------------------------------------------
# Execução dos testes
# ---------------------------------------------------------------------------

if __name__ == '__main__':
    print()
    print("=" * 50)
    print("  TESTES AUTOMATIZADOS - Campo Explosivo")
    print("=" * 50)
    print()

    testar_obstaculo()
    testar_bomba()
    testar_jogador()
    testar_inimigo()
    testar_mapa()
    testar_estado()
    testar_estado_invalido_com_formato_json_valido()
    testar_turno_medio_eliminacao()
    testar_agendamento_redraw_gui()

    print()
    print("  Todos os testes passaram com sucesso!")
    print("=" * 50)
    print()
