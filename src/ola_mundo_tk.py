"""Exemplo basico de uma janela "Ola, Mundo!" usando tkinter."""

import tkinter as tk


# Criamos a janela principal da aplicacao.
janela = tk.Tk()
janela.title("Ola, Mundo!")
janela.geometry("300x120")

# Adicionamos um texto simples no centro da janela.
rotulo = tk.Label(
    janela,
    text="Ola, Mundo!",
    font=("Arial", 30),
)
rotulo.pack(expand=True)

# Iniciamos o loop da interface grafica.
janela.mainloop()
