"""main_gui.py
Interface grafica Tk do jogo Campo Explosivo (AD2).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
import tkinter as tk
from tkinter import messagebox


BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))
os.chdir(BASE_DIR)

from estado import EstadoPersistente
from jogo import Jogo


COLORS = {
    "bg": "#0f172a",
    "panel": "#111827",
    "panel_alt": "#1f2937",
    "border": "#334155",
    "text": "#e2e8f0",
    "muted": "#94a3b8",
    "accent": "#38bdf8",
    "accent_dark": "#0f766e",
    "success": "#16a34a",
    "warning": "#f59e0b",
    "danger": "#ef4444",
    "chip": "#0b1220",
    "board": "#0b1020",
    "ground_a": "#10223a",
    "ground_b": "#0f1c2e",
    "player": "#38bdf8",
    "enemy": "#fb7185",
    "bomb": "#facc15",
    "explosion": "#f97316",
    "wall": "#64748b",
    "destroyable": "#b45309",
    "footer": "#0b1220",
}

TITLE_FONT = ("Segoe UI Semibold", 26)
SUBTITLE_FONT = ("Segoe UI", 11)
SECTION_FONT = ("Segoe UI Semibold", 13)
BODY_FONT = ("Segoe UI", 10)
MONO_FONT = ("Consolas", 10)
BUTTON_FONT = ("Segoe UI Semibold", 10)
CHIP_FONT = ("Segoe UI Semibold", 10)
LOG_FONT = ("Consolas", 10)


class CampoExplosivoApp(tk.Tk):
    """Janela principal da AD2."""

    def __init__(self):
        super().__init__()

        self.title("Campo Explosivo - AD2")
        self.geometry("1280x820")
        self.minsize(1080, 720)
        self.configure(bg=COLORS["bg"])

        self.estado_persistente = EstadoPersistente()
        self.params = self.estado_persistente.calcular_parametros()
        self.jogo: Jogo | None = None

        self.in_game_screen = False
        self.game_paused = False
        self.game_over = False
        self._redraw_after_id = None

        self.menu_summary_var = tk.StringVar()
        self.menu_params_var = tk.StringVar()
        self.menu_note_var = tk.StringVar()

        self.status_var = tk.StringVar(value="Status: em espera")
        self.enemy_var = tk.StringVar(value="Inimigos restantes: -")
        self.turn_var = tk.StringVar(value="Turnos restantes: -")
        self.bomb_var = tk.StringVar(value="Bombas ativas: -")
        self.game_summary_var = tk.StringVar(value="Sem partida ativa.")
        self.game_message_var = tk.StringVar(value="Use o menu para iniciar uma partida.")

        self._build_menu_screen()
        self._build_game_screen()

        self._refresh_menu_text()
        self.show_menu()

        self.bind_all("<KeyPress>", self._on_keypress)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # ------------------------------------------------------------------
    # Construção da interface
    # ------------------------------------------------------------------

    def _panel_card(self, parent, title: str):
        frame = tk.Frame(
            parent,
            bg=COLORS["panel"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
        )
        title_label = tk.Label(
            frame,
            text=title,
            bg=COLORS["panel"],
            fg=COLORS["accent"],
            font=SECTION_FONT,
            anchor="w",
        )
        title_label.pack(fill="x", padx=16, pady=(14, 6))

        body = tk.Frame(frame, bg=COLORS["panel"])
        body.pack(fill="both", expand=True, padx=16, pady=(0, 16))
        return frame, body

    def _make_button(self, parent, text: str, command, bg: str, fg: str = "#ffffff"):
        return tk.Button(
            parent,
            text=text,
            command=command,
            bg=bg,
            fg=fg,
            activebackground=bg,
            activeforeground=fg,
            relief="flat",
            bd=0,
            padx=16,
            pady=10,
            font=BUTTON_FONT,
            cursor="hand2",
        )

    def _make_chip(self, parent, text_variable: tk.StringVar):
        chip = tk.Label(
            parent,
            textvariable=text_variable,
            bg=COLORS["chip"],
            fg=COLORS["text"],
            font=CHIP_FONT,
            padx=12,
            pady=7,
            relief="flat",
            bd=0,
        )
        return chip

    def _build_menu_screen(self):
        self.menu_frame = tk.Frame(self, bg=COLORS["bg"])

        hero = tk.Frame(self.menu_frame, bg=COLORS["bg"])
        hero.pack(fill="x", padx=24, pady=(24, 12))

        tk.Label(
            hero,
            text="Campo Explosivo",
            bg=COLORS["bg"],
            fg=COLORS["text"],
            font=TITLE_FONT,
            anchor="w",
        ).pack(fill="x")
        tk.Label(
            hero,
            text="AD2 em Tkinter, reutilizando a logica da AD1 para menu, controles e mapa interativo.",
            bg=COLORS["bg"],
            fg=COLORS["muted"],
            font=SUBTITLE_FONT,
            anchor="w",
        ).pack(fill="x", pady=(4, 0))

        cards = tk.Frame(self.menu_frame, bg=COLORS["bg"])
        cards.pack(fill="both", expand=True, padx=24, pady=8)
        cards.columnconfigure(0, weight=1)
        cards.columnconfigure(1, weight=1)

        summary_card, summary_body = self._panel_card(cards, "Estado persistente atual")
        params_card, params_body = self._panel_card(cards, "Parametros da proxima partida")
        summary_card.grid(row=0, column=0, sticky="nsew", padx=(0, 10), pady=4)
        params_card.grid(row=0, column=1, sticky="nsew", padx=(10, 0), pady=4)

        tk.Label(
            summary_body,
            textvariable=self.menu_summary_var,
            bg=COLORS["panel"],
            fg=COLORS["text"],
            font=MONO_FONT,
            justify="left",
            anchor="nw",
        ).pack(fill="both", expand=True)

        tk.Label(
            params_body,
            textvariable=self.menu_params_var,
            bg=COLORS["panel"],
            fg=COLORS["text"],
            font=MONO_FONT,
            justify="left",
            anchor="nw",
        ).pack(fill="both", expand=True)

        footer = tk.Frame(self.menu_frame, bg=COLORS["bg"])
        footer.pack(fill="x", padx=24, pady=(8, 24))

        button_row = tk.Frame(footer, bg=COLORS["bg"])
        button_row.pack(fill="x")

        self.menu_start_button = self._make_button(
            button_row,
            "Iniciar nova partida",
            self.start_new_game,
            COLORS["accent"],
            "#082f49",
        )
        self.menu_exit_button = self._make_button(
            button_row,
            "Encerrar aplicacao",
            self._on_close,
            COLORS["danger"],
        )
        self.menu_start_button.pack(side="left", padx=(0, 12))
        self.menu_exit_button.pack(side="left")

        tk.Label(
            footer,
            textvariable=self.menu_note_var,
            bg=COLORS["bg"],
            fg=COLORS["muted"],
            font=SUBTITLE_FONT,
            anchor="w",
            justify="left",
        ).pack(fill="x", pady=(12, 0))

    def _build_game_screen(self):
        self.game_frame = tk.Frame(self, bg=COLORS["bg"])

        header = tk.Frame(
            self.game_frame,
            bg=COLORS["panel"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
        )
        header.pack(fill="x", padx=16, pady=(16, 10))
        header.columnconfigure(0, weight=1)
        header.columnconfigure(1, weight=0)

        title_box = tk.Frame(header, bg=COLORS["panel"])
        title_box.grid(row=0, column=0, sticky="w", padx=16, pady=14)

        tk.Label(
            title_box,
            text="Campo Explosivo",
            bg=COLORS["panel"],
            fg=COLORS["text"],
            font=("Segoe UI Semibold", 20),
            anchor="w",
        ).pack(fill="x")
        tk.Label(
            title_box,
            text="Controle com as setas, pressione B para posicionar bombas e Espaco para pausar/retomar.",
            bg=COLORS["panel"],
            fg=COLORS["muted"],
            font=SUBTITLE_FONT,
            anchor="w",
        ).pack(fill="x", pady=(4, 0))

        controls_box = tk.Frame(header, bg=COLORS["panel"])
        controls_box.grid(row=0, column=1, sticky="e", padx=16, pady=12)

        chips = tk.Frame(controls_box, bg=COLORS["panel"])
        chips.pack(anchor="e")
        self.status_chip = self._make_chip(chips, self.status_var)
        self.enemy_chip = self._make_chip(chips, self.enemy_var)
        self.turn_chip = self._make_chip(chips, self.turn_var)
        self.bomb_chip = self._make_chip(chips, self.bomb_var)
        self.status_chip.pack(side="left", padx=(0, 8))
        self.enemy_chip.pack(side="left", padx=(0, 8))
        self.turn_chip.pack(side="left", padx=(0, 8))
        self.bomb_chip.pack(side="left")

        buttons = tk.Frame(controls_box, bg=COLORS["panel"])
        buttons.pack(anchor="e", pady=(10, 0))

        self.pause_button = self._make_button(
            buttons,
            "Pausar",
            self.toggle_pause,
            COLORS["warning"],
            "#3f2b00",
        )
        self.menu_button = self._make_button(
            buttons,
            "Voltar ao menu",
            self.back_to_menu,
            COLORS["panel_alt"],
        )
        self.exit_button = self._make_button(
            buttons,
            "Encerrar",
            self._on_close,
            COLORS["danger"],
        )
        self.pause_button.pack(side="left", padx=(0, 8))
        self.menu_button.pack(side="left", padx=(0, 8))
        self.exit_button.pack(side="left")

        body = tk.Frame(self.game_frame, bg=COLORS["bg"])
        body.pack(fill="both", expand=True, padx=16, pady=(0, 10))
        body.columnconfigure(0, weight=4, minsize=650)
        body.columnconfigure(1, weight=1, minsize=300)
        body.rowconfigure(0, weight=1)

        board_shell = tk.Frame(
            body,
            bg=COLORS["panel"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
        )
        board_shell.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        self.canvas = tk.Canvas(
            board_shell,
            bg=COLORS["board"],
            highlightthickness=0,
        )
        self.canvas.pack(fill="both", expand=True, padx=12, pady=12)
        self.canvas.bind("<Configure>", self._on_canvas_resize)

        side = tk.Frame(
            body,
            bg=COLORS["bg"],
        )
        side.grid(row=0, column=1, sticky="nsew")
        side.rowconfigure(2, weight=1)
        side.columnconfigure(0, weight=1)

        summary_card, summary_body = self._panel_card(side, "Resumo da partida")
        summary_card.grid(row=0, column=0, sticky="nsew", pady=(0, 10))
        tk.Label(
            summary_body,
            textvariable=self.game_summary_var,
            bg=COLORS["panel"],
            fg=COLORS["text"],
            font=MONO_FONT,
            justify="left",
            anchor="nw",
        ).pack(fill="both", expand=True)

        legend_card, legend_body = self._panel_card(side, "Legenda visual")
        legend_card.grid(row=1, column=0, sticky="nsew", pady=(0, 10))
        self._legend_row(legend_body, COLORS["player"], "@ Jogador", "Azul")
        self._legend_row(legend_body, COLORS["enemy"], "E Inimigo", "Vermelho")
        self._legend_row(legend_body, COLORS["destroyable"], "X Obstaculo destrutivel", "Marrom")
        self._legend_row(legend_body, COLORS["wall"], "# Obstaculo indestrutivel", "Cinza")
        self._legend_row(legend_body, COLORS["bomb"], "B Bomba", "Amarelo")
        self._legend_row(legend_body, COLORS["explosion"], "* Explosao", "Laranja")

        log_card, log_body = self._panel_card(side, "Mensagens e eventos")
        log_card.grid(row=2, column=0, sticky="nsew")
        log_body.columnconfigure(0, weight=1)
        log_body.rowconfigure(0, weight=1)

        log_wrapper = tk.Frame(log_body, bg=COLORS["panel"])
        log_wrapper.grid(row=0, column=0, sticky="nsew")
        log_wrapper.columnconfigure(0, weight=1)
        log_wrapper.rowconfigure(0, weight=1)

        self.log_text = tk.Text(
            log_wrapper,
            bg=COLORS["chip"],
            fg=COLORS["text"],
            insertbackground=COLORS["text"],
            relief="flat",
            highlightthickness=0,
            wrap="word",
            font=LOG_FONT,
            state="disabled",
            padx=10,
            pady=8,
        )
        self.log_text.tag_configure("info", foreground=COLORS["text"])
        self.log_text.tag_configure("warn", foreground=COLORS["warning"])
        self.log_text.tag_configure("error", foreground=COLORS["danger"])
        self.log_text.tag_configure("success", foreground=COLORS["success"])

        scrollbar = tk.Scrollbar(log_wrapper, command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=scrollbar.set)
        self.log_text.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns")

        footer = tk.Frame(self.game_frame, bg=COLORS["footer"])
        footer.pack(fill="x", side="bottom")

        self.game_footer_label = tk.Label(
            footer,
            textvariable=self.game_message_var,
            bg=COLORS["footer"],
            fg=COLORS["text"],
            font=SUBTITLE_FONT,
            anchor="w",
            justify="left",
        )
        self.game_footer_label.pack(fill="x", padx=16, pady=10)

    def _legend_row(self, parent, color: str, title: str, detail: str):
        row = tk.Frame(parent, bg=COLORS["panel"])
        row.pack(fill="x", pady=4)

        swatch = tk.Frame(row, bg=color, width=16, height=16)
        swatch.pack(side="left", padx=(0, 10))
        swatch.pack_propagate(False)

        text_box = tk.Frame(row, bg=COLORS["panel"])
        text_box.pack(side="left", fill="x", expand=True)

        tk.Label(
            text_box,
            text=title,
            bg=COLORS["panel"],
            fg=COLORS["text"],
            font=BODY_FONT,
            anchor="w",
        ).pack(fill="x")
        tk.Label(
            text_box,
            text=detail,
            bg=COLORS["panel"],
            fg=COLORS["muted"],
            font=SUBTITLE_FONT,
            anchor="w",
        ).pack(fill="x")

    # ------------------------------------------------------------------
    # Formatação de dados
    # ------------------------------------------------------------------

    def _format_causes(self, causas: dict) -> str:
        ordem = ("inimigo", "explosao", "sucesso", "desistencia")
        return " | ".join(f"{nome}: {causas.get(nome, 0)}" for nome in ordem)

    def _format_menu_summary(self) -> str:
        causas = self.estado_persistente.causas_termino
        return (
            f"Partidas jogadas      : {self.estado_persistente.total_partidas}\n"
            f"Media de turnos       : {self.estado_persistente.media_turnos:.1f}\n"
            f"Media de bombas       : {self.estado_persistente.media_bombas:.1f}\n"
            f"Turno medio elim.     : {self.estado_persistente.turno_eliminacao:.1f}\n"
            f"Taxa destr. obstac.   : {self.estado_persistente.taxa_destruicao_obs:.2%}\n"
            f"Causas de termino     : {self._format_causes(causas)}"
        )

    def _format_menu_params(self) -> str:
        return (
            f"Alcance da bomba      : {self.params['alcance_bomba']}\n"
            f"Tempo da bomba        : {self.params['tempo_bomba']} turno(s)\n"
            f"Inimigos iniciais     : {self.params['qtd_inimigos_inicial']}\n"
            f"Proporcao destrutivel : {self.params['proporcao_destrutivel']:.0%}\n"
            f"Limite de turnos      : {self.params['limite_turnos']}\n"
            f"Freq. novos inimigos  : a cada {self.params['frequencia_inimigos']} turno(s)"
        )

    def _format_game_summary(self) -> str:
        if not self.jogo:
            return "Sem partida ativa."

        vivos = sum(1 for e in self.jogo.inimigos if e.vivo)
        return (
            f"Turno atual           : {self.jogo.turno}/{self.jogo.limite_turnos}\n"
            f"Turnos restantes      : {max(self.jogo.limite_turnos - self.jogo.turno, 0)}\n"
            f"Inimigos restantes    : {vivos}\n"
            f"Bombas ativas         : {len(self.jogo.bombas)}\n"
            f"Bombas usadas         : {self.jogo.jogador.bombas_usadas}\n"
            f"Alcance da bomba      : {self.jogo.params['alcance_bomba']}\n"
            f"Tempo da bomba        : {self.jogo.params['tempo_bomba']} turno(s)\n"
            f"Estado                : {self._current_status_text()}"
        )

    def _current_status_text(self) -> str:
        if not self.jogo:
            return "Sem partida ativa"
        if self.game_over:
            return "Finalizada"
        if self.game_paused:
            return "Em pausa"
        return "Em execucao"

    def _final_message(self) -> str:
        if not self.jogo:
            return "Partida finalizada."

        causa = self.jogo.causa_termino
        if causa == "sucesso":
            return "Partida finalizada: vitoria!"
        if causa == "inimigo":
            return "Partida finalizada: o jogador foi capturado por um inimigo."
        if causa == "explosao":
            return "Partida finalizada: o jogador foi atingido por uma explosao."
        if causa == "desistencia":
            return "Partida finalizada: o jogador desistiu da partida."
        return "Partida finalizada."

    def _overlay_lines(self) -> list[str]:
        if not self.jogo:
            return []
        if self.game_paused:
            return [
                "PARTIDA EM PAUSA",
                "Pressione Espaco para retomar.",
            ]
        if self.game_over:
            causa = self.jogo.causa_termino
            if causa == "sucesso":
                cabeca = "VITORIA!"
                detalhe = "Voce sobreviveu ate o limite de turnos."
            elif causa == "inimigo":
                cabeca = "DERROTA!"
                detalhe = "Um inimigo alcancou o jogador."
            elif causa == "explosao":
                cabeca = "DERROTA!"
                detalhe = "A explosao atingiu o jogador."
            elif causa == "desistencia":
                cabeca = "PARTIDA ENCERRADA"
                detalhe = "O jogador desistiu da partida."
            else:
                cabeca = "PARTIDA FINALIZADA"
                detalhe = "A partida chegou ao fim."
            return [
                cabeca,
                detalhe,
                f"Turnos sobrevividos: {self.jogo.turno}",
                f"Bombas utilizadas: {self.jogo.jogador.bombas_usadas}",
                f"Obstaculos destruido: {self.jogo.obs_destruidos}",
                "Volte ao menu para iniciar outra partida.",
            ]
        return []

    # ------------------------------------------------------------------
    # Menu
    # ------------------------------------------------------------------

    def _refresh_menu_text(self):
        self.params = self.estado_persistente.calcular_parametros()
        self.menu_summary_var.set(self._format_menu_summary())
        self.menu_params_var.set(self._format_menu_params())
        self.menu_note_var.set(
            "Controles: setas movem, B posiciona bombas e Espaco pausa/retoma."
        )

    def show_menu(self):
        self._cancel_redraw()
        self.in_game_screen = False
        self.game_paused = False
        self.game_over = False
        self.jogo = None

        self._refresh_menu_text()
        self.game_frame.pack_forget()
        self.menu_frame.pack(fill="both", expand=True)

    def start_new_game(self):
        self.params = self.estado_persistente.calcular_parametros()
        self.jogo = Jogo(self.estado_persistente, self.params)
        self.in_game_screen = True
        self.game_paused = False
        self.game_over = False

        self.menu_frame.pack_forget()
        self.game_frame.pack(fill="both", expand=True)

        self._clear_log()
        self._append_log("Nova partida iniciada.", "success")
        self._append_log(
            f"Limite de turnos: {self.jogo.limite_turnos} | Inimigos iniciais: {sum(1 for e in self.jogo.inimigos if e.vivo)}",
            "info",
        )
        self._append_log(
            f"Alcance da bomba: {self.params['alcance_bomba']} | Tempo da bomba: {self.params['tempo_bomba']} turno(s).",
            "info",
        )
        self._append_log(
            "Controles: setas movem, B posiciona bombas e Espaco pausa/retoma.",
            "info",
        )
        self._refresh_game_view()
        self._schedule_redraw()
        self.after_idle(self.canvas.focus_set)

    def back_to_menu(self):
        if self.jogo and not self.game_over:
            if not messagebox.askyesno(
                "Voltar ao menu",
                "Deseja encerrar a partida atual e voltar ao menu?",
            ):
                return
            self._abandon_current_game()
        self.show_menu()

    def _abandon_current_game(self):
        if not self.jogo or self.game_over:
            return
        self.jogo.causa_termino = "desistencia"
        self.jogo.jogador.vivo = False
        self.jogo.turno_elim = self.jogo.turno
        self.jogo._finalizar_partida()
        self.game_over = True
        self.game_paused = False
        self._append_log("Partida encerrada pelo jogador.", "warn")
        self._append_log(self._final_message(), "warn")

    def toggle_pause(self):
        if not self.jogo or self.game_over:
            return
        self.game_paused = not self.game_paused
        if self.game_paused:
            self._append_log("Partida pausada.", "warn")
            self._set_footer("Partida em pausa.", "warn")
        else:
            self._append_log("Partida retomada.", "info")
            self._set_footer("Partida retomada.", "info")
        self._refresh_game_view()
        self._schedule_redraw()

    # ------------------------------------------------------------------
    # Controles
    # ------------------------------------------------------------------

    def _on_keypress(self, event):
        if not self.in_game_screen or not self.jogo:
            return

        key = event.keysym.lower()
        if key in ("space", "p"):
            self.toggle_pause()
            return
        if key == "escape":
            self.back_to_menu()
            return
        if self.game_paused or self.game_over:
            self._set_footer("A partida nao aceita comandos neste estado.", "warn")
            return

        mapping = {
            "up": "w",
            "down": "s",
            "left": "a",
            "right": "d",
            "b": "b",
        }
        action = mapping.get(key)
        if action:
            self._play_turn(action)

    def _play_turn(self, action: str):
        if not self.jogo or self.game_paused or self.game_over:
            return

        resultado = self.jogo.executar_turno(action)
        for mensagem in resultado["mensagens"]:
            nivel = "info"
            texto = mensagem.lower()
            if "bloqueado" in texto or "ja existe" in texto or "já existe" in texto:
                nivel = "warn"
            elif "invalida" in texto or "inválida" in texto:
                nivel = "error"
            elif "encerrada" in texto:
                nivel = "warn"
            self._append_log(mensagem, nivel)

        if resultado["finalizada"]:
            self.game_over = True
            self.game_paused = False
            self._append_log(self._final_message(), "success" if self.jogo.causa_termino == "sucesso" else "error")
            self._append_log(
                f"Turnos sobrevividos: {self.jogo.turno} | Bombas utilizadas: {self.jogo.jogador.bombas_usadas} | Obstaculos destruido: {self.jogo.obs_destruidos}",
                "info",
            )
            self._set_footer(self._final_message(), "success" if self.jogo.causa_termino == "sucesso" else "error")

        self._refresh_game_view()
        self._schedule_redraw()

    # ------------------------------------------------------------------
    # Atualizacao da interface
    # ------------------------------------------------------------------

    def _refresh_game_view(self):
        if not self.jogo:
            self.status_var.set("Status: sem partida ativa")
            self.enemy_var.set("Inimigos restantes: -")
            self.turn_var.set("Turnos restantes: -")
            self.bomb_var.set("Bombas ativas: -")
            self.game_summary_var.set("Sem partida ativa.")
            self.pause_button.configure(state="disabled", text="Pausar")
            self._set_status_badge("inactive")
            return

        status_text = self._current_status_text()
        self.status_var.set(f"Status: {status_text}")
        self.enemy_var.set(
            f"Inimigos restantes: {sum(1 for e in self.jogo.inimigos if e.vivo)}"
        )
        self.turn_var.set(
            f"Turnos restantes: {max(self.jogo.limite_turnos - self.jogo.turno, 0)}"
        )
        self.bomb_var.set(f"Bombas ativas: {len(self.jogo.bombas)}")
        self.game_summary_var.set(self._format_game_summary())

        if self.game_over:
            self.pause_button.configure(state="disabled", text="Pausar")
        else:
            self.pause_button.configure(
                state="normal",
                text="Retomar" if self.game_paused else "Pausar",
            )

        if self.game_over:
            self._set_status_badge("final")
        elif self.game_paused:
            self._set_status_badge("paused")
        else:
            self._set_status_badge("running")

        if self.game_over:
            self._set_footer(self._final_message(), "success" if self.jogo.causa_termino == "sucesso" else "error")
        elif self.game_paused:
            self._set_footer("Partida em pausa. Pressione Espaco para retomar.", "warn")
        else:
            self._set_footer(
                "Movimente-se com as setas e pressione B para posicionar uma bomba.",
                "info",
            )

    def _set_status_badge(self, mode: str):
        if mode == "running":
            bg = COLORS["success"]
            fg = "#052e16"
        elif mode == "paused":
            bg = COLORS["warning"]
            fg = "#3f2b00"
        elif mode == "final":
            bg = COLORS["danger"]
            fg = "#450a0a"
        else:
            bg = COLORS["chip"]
            fg = COLORS["text"]
        self.status_chip.configure(bg=bg, fg=fg)

    def _set_footer(self, text: str, level: str):
        palette = {
            "info": (COLORS["footer"], COLORS["text"]),
            "warn": ("#3f2b00", "#fef3c7"),
            "error": ("#450a0a", "#fee2e2"),
            "success": ("#052e16", "#dcfce7"),
        }
        bg, fg = palette.get(level, palette["info"])
        self.game_message_var.set(text)
        self.game_footer_label.configure(bg=bg, fg=fg)
        self.game_frame.configure(bg=COLORS["bg"])
        self.canvas.configure(bg=COLORS["board"])
        footer = self.game_footer_label.master
        footer.configure(bg=bg)

    def _clear_log(self):
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.configure(state="disabled")

    def _append_log(self, text: str, level: str = "info"):
        if not hasattr(self, "log_text"):
            return
        prefix = {
            "info": "[INFO]",
            "warn": "[AVISO]",
            "error": "[ERRO]",
            "success": "[SUCESSO]",
        }.get(level, "[INFO]")
        self.log_text.configure(state="normal")
        self.log_text.insert("end", f"{prefix} {text}\n", level if level in {"info", "warn", "error", "success"} else "info")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    # ------------------------------------------------------------------
    # Canvas
    # ------------------------------------------------------------------

    def _on_canvas_resize(self, _event):
        self._schedule_redraw()

    def _schedule_redraw(self):
        if not self.in_game_screen or not self.canvas.winfo_exists():
            return
        if self._redraw_after_id is not None:
            try:
                self.after_cancel(self._redraw_after_id)
            except tk.TclError:
                pass
        self._redraw_after_id = self.after_idle(self._draw_board)

    def _cancel_redraw(self):
        if self._redraw_after_id is not None:
            try:
                self.after_cancel(self._redraw_after_id)
            except tk.TclError:
                pass
            self._redraw_after_id = None

    def _board_geometry(self):
        width = max(self.canvas.winfo_width(), 2)
        height = max(self.canvas.winfo_height(), 2)

        linhas = self.jogo.mapa.linhas if self.jogo else 13
        colunas = self.jogo.mapa.colunas if self.jogo else 21
        margem = 18

        cell = min((width - 2 * margem) / colunas, (height - 2 * margem) / linhas)
        cell = max(cell, 8)
        board_w = cell * colunas
        board_h = cell * linhas
        offset_x = (width - board_w) / 2
        offset_y = (height - board_h) / 2
        return offset_x, offset_y, cell, linhas, colunas

    def _draw_board(self):
        self._redraw_after_id = None
        self.canvas.delete("all")
        if not self.jogo:
            self.canvas.create_text(
                self.canvas.winfo_width() / 2,
                self.canvas.winfo_height() / 2,
                text="Inicie uma partida para ver o mapa.",
                fill=COLORS["muted"],
                font=("Segoe UI", 14),
            )
            return

        ox, oy, cell, linhas, colunas = self._board_geometry()
        board_w = cell * colunas
        board_h = cell * linhas
        pad = max(2, int(cell * 0.1))

        self.canvas.create_rectangle(
            ox - 8,
            oy - 8,
            ox + board_w + 8,
            oy + board_h + 8,
            fill=COLORS["panel"],
            outline=COLORS["border"],
            width=2,
        )

        for linha in range(linhas):
            for coluna in range(colunas):
                x1 = ox + coluna * cell
                y1 = oy + linha * cell
                x2 = x1 + cell
                y2 = y1 + cell
                cor = COLORS["ground_a"] if (linha + coluna) % 2 == 0 else COLORS["ground_b"]
                self.canvas.create_rectangle(
                    x1,
                    y1,
                    x2,
                    y2,
                    fill=cor,
                    outline=COLORS["panel_alt"],
                    width=1,
                )

        self._draw_obstacles(ox, oy, cell)
        self._draw_bombs(ox, oy, cell, pad)
        self._draw_enemies(ox, oy, cell, pad)
        self._draw_player(ox, oy, cell, pad)
        self._draw_explosions(ox, oy, cell, pad)

        if self.game_paused or self.game_over:
            self._draw_overlay(ox, oy, cell, linhas, colunas)

    def _cell_rect(self, ox, oy, cell, linha: int, coluna: int):
        x1 = ox + coluna * cell
        y1 = oy + linha * cell
        x2 = x1 + cell
        y2 = y1 + cell
        return x1, y1, x2, y2

    def _draw_obstacles(self, ox, oy, cell):
        if not self.jogo:
            return
        fonte = ("Segoe UI Semibold", max(8, int(cell * 0.28)))
        for obs in self.jogo.mapa.obstaculos:
            x1, y1, x2, y2 = self._cell_rect(ox, oy, cell, obs.linha, obs.coluna)
            cor = COLORS["destroyable"] if obs.destrutivel else COLORS["wall"]
            simbolo = "X" if obs.destrutivel else "#"
            self.canvas.create_rectangle(
                x1 + 2,
                y1 + 2,
                x2 - 2,
                y2 - 2,
                fill=cor,
                outline="#1e293b",
                width=max(1, int(cell * 0.05)),
            )
            self.canvas.create_text(
                (x1 + x2) / 2,
                (y1 + y2) / 2,
                text=simbolo,
                fill="#f8fafc",
                font=fonte,
            )

    def _draw_bombs(self, ox, oy, cell, pad):
        if not self.jogo:
            return
        fonte = ("Segoe UI Semibold", max(8, int(cell * 0.28)))
        mini = ("Segoe UI Semibold", max(7, int(cell * 0.18)))
        for bomba in self.jogo.bombas:
            x1, y1, x2, y2 = self._cell_rect(ox, oy, cell, bomba.linha, bomba.coluna)
            self.canvas.create_oval(
                x1 + pad,
                y1 + pad,
                x2 - pad,
                y2 - pad,
                fill="#020617",
                outline=COLORS["bomb"],
                width=max(1, int(cell * 0.05)),
            )
            self.canvas.create_text(
                (x1 + x2) / 2,
                (y1 + y2) / 2,
                text="B",
                fill=COLORS["bomb"],
                font=fonte,
            )
            self.canvas.create_text(
                x2 - pad * 1.2,
                y2 - pad * 1.1,
                text=str(max(bomba.tempo, 0)),
                fill="#fef3c7",
                font=mini,
            )

    def _draw_enemies(self, ox, oy, cell, pad):
        if not self.jogo:
            return
        fonte = ("Segoe UI Semibold", max(8, int(cell * 0.3)))
        for inimigo in self.jogo.inimigos:
            if not inimigo.vivo:
                continue
            x1, y1, x2, y2 = self._cell_rect(ox, oy, cell, inimigo.linha, inimigo.coluna)
            self.canvas.create_oval(
                x1 + pad,
                y1 + pad,
                x2 - pad,
                y2 - pad,
                fill=COLORS["enemy"],
                outline="#be123c",
                width=max(1, int(cell * 0.05)),
            )
            self.canvas.create_text(
                (x1 + x2) / 2,
                (y1 + y2) / 2,
                text="E",
                fill="#ffffff",
                font=fonte,
            )

    def _draw_player(self, ox, oy, cell, pad):
        if not self.jogo or not self.jogo.jogador.vivo:
            return
        jogador = self.jogo.jogador
        x1, y1, x2, y2 = self._cell_rect(ox, oy, cell, jogador.linha, jogador.coluna)
        self.canvas.create_oval(
            x1 + pad,
            y1 + pad,
            x2 - pad,
            y2 - pad,
            fill=COLORS["player"],
            outline="#0ea5e9",
            width=max(1, int(cell * 0.05)),
        )
        self.canvas.create_text(
            (x1 + x2) / 2,
            (y1 + y2) / 2,
            text="@",
            fill="#082f49",
            font=("Segoe UI Semibold", max(8, int(cell * 0.32))),
        )

    def _draw_explosions(self, ox, oy, cell, pad):
        if not self.jogo:
            return
        fonte = ("Segoe UI Semibold", max(8, int(cell * 0.28)))
        for linha, coluna in self.jogo.explosoes:
            x1, y1, x2, y2 = self._cell_rect(ox, oy, cell, linha, coluna)
            self.canvas.create_rectangle(
                x1 + 1,
                y1 + 1,
                x2 - 1,
                y2 - 1,
                fill=COLORS["explosion"],
                outline="#fed7aa",
                width=max(1, int(cell * 0.05)),
            )
            self.canvas.create_line(
                x1 + pad,
                y1 + pad,
                x2 - pad,
                y2 - pad,
                fill="#fff7ed",
                width=max(1, int(cell * 0.07)),
            )
            self.canvas.create_line(
                x1 + pad,
                y2 - pad,
                x2 - pad,
                y1 + pad,
                fill="#fff7ed",
                width=max(1, int(cell * 0.07)),
            )
            self.canvas.create_text(
                (x1 + x2) / 2,
                (y1 + y2) / 2,
                text="*",
                fill="#fff7ed",
                font=fonte,
            )

    def _draw_overlay(self, ox, oy, cell, linhas, colunas):
        board_w = cell * colunas
        board_h = cell * linhas
        self.canvas.create_rectangle(
            ox,
            oy,
            ox + board_w,
            oy + board_h,
            fill="#020617",
            stipple="gray50",
            outline="",
        )

        lines = self._overlay_lines()
        if not lines:
            return

        if self.game_paused:
            accent = COLORS["warning"]
            fill = COLORS["panel"]
        elif self.game_over and self.jogo and self.jogo.causa_termino == "sucesso":
            accent = COLORS["success"]
            fill = COLORS["panel"]
        else:
            accent = COLORS["danger"]
            fill = COLORS["panel"]

        box_w = min(board_w * 0.78, 760)
        box_h = min(board_h * 0.56, 340)
        box_x1 = ox + (board_w - box_w) / 2
        box_y1 = oy + (board_h - box_h) / 2
        box_x2 = box_x1 + box_w
        box_y2 = box_y1 + box_h

        self.canvas.create_rectangle(
            box_x1,
            box_y1,
            box_x2,
            box_y2,
            fill=fill,
            outline=accent,
            width=max(2, int(cell * 0.08)),
        )

        top = box_y1 + box_h * 0.16
        title_font = ("Segoe UI Semibold", max(14, int(cell * 0.42)))
        body_font = ("Segoe UI", max(10, int(cell * 0.27)))
        for idx, line in enumerate(lines):
            if idx == 0:
                font = title_font
                color = accent
            else:
                font = body_font
                color = COLORS["text"]
            self.canvas.create_text(
                (box_x1 + box_x2) / 2,
                top + idx * (cell * 0.55),
                text=line,
                fill=color,
                font=font,
            )

    # ------------------------------------------------------------------
    # Erro e fechamento
    # ------------------------------------------------------------------

    def _on_close(self):
        if self.jogo and not self.game_over:
            if not messagebox.askyesno(
                "Encerrar aplicacao",
                "Deseja encerrar a partida atual e sair da aplicacao?",
            ):
                return
            self._abandon_current_game()
        self.destroy()


def main():
    try:
        app = CampoExplosivoApp()
        app.mainloop()
    except tk.TclError as exc:
        raise SystemExit(f"Falha ao abrir a interface Tk: {exc}") from exc


if __name__ == "__main__":
    main()
