# Cadê meu ônibus Rio

Aplicativo web local em Python para localizar ônibus comuns e BRT do município do Rio de Janeiro pelo número da linha.

## Fontes de dados

- Ônibus comum/SPPO: `https://dados.mobilidade.rio/gps/sppo`
- BRT: `https://dados.mobilidade.rio/gps/brt`

As fontes são publicadas pela SMTR/Data.Rio e informam atualização operacional a cada 20 segundos.

## Como rodar no Windows

O comando `python` desta máquina aponta para o alias da Microsoft Store. Use um Python instalado de verdade ou o Python do runtime local do Codex.

### Opção usando o Python do Codex

```powershell
cd "C:\Users\alxss\OneDrive\Documentos\Playground\onibus-rio-tempo-real"
& "C:\Users\alxss\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe" -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Depois abra o endereço mostrado pelo Streamlit, normalmente `http://localhost:8501`.

### Opção usando Python instalado no sistema

Instale Python 3.12 ou superior em `https://www.python.org/downloads/`, marque a opção de adicionar ao PATH e rode:

```powershell
cd "C:\Users\alxss\OneDrive\Documentos\Playground\onibus-rio-tempo-real"
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

## Uso

Digite a linha, escolha `Todos`, `Onibus comum` ou `BRT`, e clique em `Buscar onibus`.

Exemplos:

- `799`
- `SV669`
- `51`
- `70`

## Observações

- A primeira versão mostra a posição atual dos veículos; não calcula previsão de chegada ao ponto.
- Veículos sem linha operacional (`linha = 0`) no BRT são escondidos.
- Registros muito antigos são ignorados para evitar mostrar posição desatualizada como se fosse tempo real.
