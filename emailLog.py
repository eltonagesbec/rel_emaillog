import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from tkcalendar import DateEntry
import requests
from datetime import datetime
from pathlib import Path
import os
import json
import threading
import re
import logging
from logging.handlers import RotatingFileHandler

# Constants / defaults
BASE_URL_SENT = "https://painel.skymail.net.br/ajax/report/all-sent/messages"
BASE_URL_RECEIVED = "https://painel.skymail.net.br/ajax/report/all-received/messages"
DEFAULT_COOKIE_PATH = Path("cookies.json")
DEFAULT_SAVE_DIR = Path.cwd() / "relatorios"
REQUEST_TIMEOUT = 15  # seconds

# Rotating file logging
log_formatter = logging.Formatter("%(asctime)s %(levelname)s: %(message)s")
log_handler = RotatingFileHandler("emailLog.log", maxBytes=1024*1024, backupCount=3, encoding='utf-8')
log_handler.setFormatter(log_formatter)
logger = logging.getLogger()
logger.setLevel(logging.INFO)
logger.addHandler(log_handler)

# Global UI references (initialized in create_ui)
janela = None
entry_email = None
var_tipo = None
data_inicio = None
data_fim = None
log_area = None
botao_relatorio = None
botao_cookies = None
botao_diretorio = None

# state
caminho_cookies = DEFAULT_COOKIE_PATH
diretorio_salvar = DEFAULT_SAVE_DIR


def adicionar_log(mensagem):
    """Append a message to the UI log and to the file log."""
    timestamped = f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {mensagem}"
    try:
        if log_area:
            log_area.configure(state=tk.NORMAL)
            log_area.insert(tk.END, f"{timestamped}\n")
            log_area.see(tk.END)
            log_area.configure(state=tk.DISABLED)
    except Exception:
        pass
    logger.info(mensagem)


def carregar_cookies(nome_arquivo):
    """Load cookies from JSON file. Accepts list of {name,value} or dict."""
    if not nome_arquivo:
        return {}

    path = Path(nome_arquivo)
    if not path.exists():
        adicionar_log(f"[Erro] Arquivo de cookies não encontrado: {path}")
        return {}

    try:
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)

        # If it's a list of cookie objects
        if isinstance(data, list):
            cookies = {c.get("name"): c.get("value") for c in data if c.get("name")}
            return cookies

        # If it's already a dict mapping
        if isinstance(data, dict):
            return data

        adicionar_log("[Erro] Formato de cookies não reconhecido.")
        return {}
    except Exception as e:
        adicionar_log(f"[Erro] Falha ao carregar cookies: {e}")
        return {}


def selecionar_cookies():
    global caminho_cookies
    novo = filedialog.askopenfilename(filetypes=[("Arquivos JSON", "*.json")])
    if novo:
        caminho_cookies = Path(novo)
        adicionar_log(f"Arquivo de cookies selecionado: {caminho_cookies}")
    else:
        adicionar_log("[Aviso] Nenhum arquivo de cookies selecionado.")


def selecionar_diretorio():
    global diretorio_salvar
    novo = filedialog.askdirectory()
    if novo:
        diretorio_salvar = Path(novo)
        adicionar_log(f"Diretório de salvamento definido para: {diretorio_salvar}")
    else:
        adicionar_log("[Aviso] Nenhum diretório selecionado. Usando padrão.")


def _sanitize_filename_part(s: str) -> str:
    s = re.sub(r"[^A-Za-z0-9._-]", "_", s)
    return s[:100]


def _set_buttons_state(state=tk.NORMAL):
    widgets = [botao_relatorio, botao_cookies, botao_diretorio]
    for w in widgets:
        try:
            if w:
                w.configure(state=state)
        except Exception:
            pass
    # control progress bar
    try:
        if state == tk.DISABLED and progress_bar:
            progress_bar.start(10)
        elif progress_bar:
            progress_bar.stop()
    except Exception:
        pass


def _download_thread(email_usuario, dt_inicio, dt_fim, tipo):
    try:
        adicionar_log(f"Iniciando geração de relatório para {email_usuario}.")

        # build URL
        params = {
            "page": "undefined",
            "status": "all-sent" if tipo == "Enviados" else "all-received",
            "date_from": dt_inicio,
            "date_upto": dt_fim,
            "type": "csv",
        }

        if tipo == "Enviados":
            url = f"{BASE_URL_SENT}?sender={email_usuario}&page=undefined&status=all-sent&date_from={dt_inicio}&date_upto={dt_fim}&type=csv"
        else:
            url = f"{BASE_URL_RECEIVED}?recipient={email_usuario}&page=undefined&status=all-received&date_from={dt_inicio}&date_upto={dt_fim}&type=csv"

        adicionar_log("Carregando cookies...")
        cookies = carregar_cookies(caminho_cookies)
        if not cookies:
            adicionar_log("[Erro] Nenhum cookie foi carregado. Verifique o arquivo de cookies.")
            messagebox.showerror("Erro", "Nenhum cookie foi carregado. Verifique o arquivo de cookies.")
            return

        adicionar_log("Baixando o relatório...")

        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
            "Accept": "text/csv,application/json,application/xml;q=0.9,*/*;q=0.8",
        }

        with requests.Session() as session:
            response = session.get(url, headers=headers, cookies=cookies, timeout=REQUEST_TIMEOUT)
            response.raise_for_status()

        nome_usuario = _sanitize_filename_part(email_usuario.split("@")[0])
        tipo_safe = _sanitize_filename_part(tipo.lower())
        diretorio_salvar.mkdir(parents=True, exist_ok=True)
        nome_arquivo = f"relatorio_{nome_usuario}_{tipo_safe}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        caminho_arquivo = diretorio_salvar / nome_arquivo

        with caminho_arquivo.open("wb") as f:
            f.write(response.content)

        adicionar_log(f"Relatório salvo em: {caminho_arquivo}")
        messagebox.showinfo("Sucesso", f"Relatório salvo em: {caminho_arquivo}")

    except requests.Timeout:
        adicionar_log("[Erro] Tempo esgotado ao conectar ao servidor.")
        messagebox.showerror("Erro", "Tempo esgotado ao conectar ao servidor.")
    except requests.HTTPError as e:
        adicionar_log(f"[Erro] Resposta HTTP inválida: {e}")
        messagebox.showerror("Erro", f"Resposta HTTP inválida: {e}")
    except requests.RequestException as e:
        adicionar_log(f"[Erro] Falha ao baixar o relatório: {e}")
        messagebox.showerror("Erro", f"Falha ao baixar o relatório: {e}")
    except Exception as e:
        adicionar_log(f"[Erro] Erro inesperado: {e}")
        messagebox.showerror("Erro", f"Erro inesperado: {e}")
    finally:
        _set_buttons_state(tk.NORMAL)


def gerar_relatorio():
    email_usuario = entry_email.get().strip()
    try:
        dt_inicio_str = data_inicio.get_date().strftime("%Y-%m-%d")
        dt_fim_str = data_fim.get_date().strftime("%Y-%m-%d")
    except Exception:
        adicionar_log("[Erro] Datas inválidas.")
        messagebox.showerror("Erro", "Datas inválidas.")
        return

    if not email_usuario:
        adicionar_log("[Erro] O campo de email está vazio.")
        messagebox.showerror("Erro", "O campo de email está vazio.")
        return

    # validate date range
    dt_inicio_obj = data_inicio.get_date()
    dt_fim_obj = data_fim.get_date()
    if dt_inicio_obj > dt_fim_obj:
        adicionar_log("[Erro] A data inicial é posterior à data final.")
        messagebox.showerror("Erro", "A data inicial é posterior à data final.")
        return

    tipo = var_tipo.get()

    # disable buttons and start background thread
    _set_buttons_state(tk.DISABLED)
    thread = threading.Thread(target=_download_thread, args=(email_usuario, dt_inicio_str, dt_fim_str, tipo), daemon=True)
    thread.start()


def create_ui():
    global janela, entry_email, var_tipo, data_inicio, data_fim, log_area
    global botao_relatorio, botao_cookies, botao_diretorio

    janela = tk.Tk()
    janela.title("Gerador de Relatórios")
    janela.geometry("450x650")

    label_email = tk.Label(janela, text="Email:")
    label_email.pack(pady=5)
    entry_email = tk.Entry(janela, width=50)
    entry_email.pack(pady=5)

    var_tipo = tk.StringVar(value="Enviados")
    label_tipo = tk.Label(janela, text="Tipo de Relatório:")
    label_tipo.pack(pady=5)
    radio_enviados = tk.Radiobutton(janela, text="Emails Enviados", variable=var_tipo, value="Enviados")
    radio_enviados.pack()
    radio_recebidos = tk.Radiobutton(janela, text="Emails Recebidos", variable=var_tipo, value="Recebidos")
    radio_recebidos.pack()

    label_data_inicio = tk.Label(janela, text="Data Inicial:")
    label_data_inicio.pack(pady=5)
    data_inicio = DateEntry(janela, firstweekday='sunday', showweeknumbers=False, date_pattern="yyyy-mm-dd")
    data_inicio.pack(pady=5)

    label_data_fim = tk.Label(janela, text="Data Final:")
    label_data_fim.pack(pady=5)
    data_fim = DateEntry(janela, firstweekday='sunday', showweeknumbers=False, date_pattern="yyyy-mm-dd")
    data_fim.pack(pady=5)

    botao_cookies = tk.Button(janela, text="Selecionar Cookies", command=selecionar_cookies)
    botao_cookies.pack(pady=10)

    botao_diretorio = tk.Button(janela, text="Selecionar Diretório", command=selecionar_diretorio)
    botao_diretorio.pack(pady=10)

    botao_relatorio = tk.Button(janela, text="Gerar Relatório", command=gerar_relatorio)
    botao_relatorio.pack(pady=20)

    label_log = tk.Label(janela, text="Log de Atividades:")
    label_log.pack(pady=5)
    # progress bar / spinner
    global progress_bar
    progress_bar = ttk.Progressbar(janela, mode='indeterminate')
    progress_bar.pack(fill=tk.X, padx=10, pady=(0, 5))

    log_area = tk.Text(janela, height=15, state=tk.DISABLED)
    log_area.pack(pady=5, padx=10, fill=tk.BOTH, expand=True)


def main():
    create_ui()
    janela.mainloop()


if __name__ == "__main__":
    main()