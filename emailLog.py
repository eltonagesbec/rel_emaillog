import tkinter as tk
from tkinter import ttk, filedialog
from tkcalendar import DateEntry
import requests
from datetime import datetime
import os
import json

# Variáveis globais para diretórios
caminho_cookies = "cookies.json"
diretorio_salvar = os.path.join(os.getcwd(), "relatorios")

# Função para registrar mensagens no log
def adicionar_log(mensagem):
    log_area.insert(tk.END, f"{mensagem}\n")
    log_area.see(tk.END)  # Rolagem automática para a última linha

# Função para carregar cookies de um arquivo JSON
def carregar_cookies(nome_arquivo):
    try:
        with open(nome_arquivo, 'r') as file:
            cookies = json.load(file)
        return {cookie['name']: cookie['value'] for cookie in cookies}
    except Exception as e:
        adicionar_log(f"[Erro] Falha ao carregar cookies: {e}")
        return {}

# Função para selecionar o arquivo de cookies
def selecionar_cookies():
    global caminho_cookies
    caminho_cookies = filedialog.askopenfilename(filetypes=[("Arquivos JSON", "*.json")])
    if caminho_cookies:
        adicionar_log(f"Arquivo de cookies selecionado: {caminho_cookies}")
    else:
        adicionar_log("[Aviso] Nenhum arquivo de cookies selecionado.")

# Função para selecionar o diretório para salvar os relatórios
def selecionar_diretorio():
    global diretorio_salvar
    novo_diretorio = filedialog.askdirectory()
    if novo_diretorio:
        diretorio_salvar = novo_diretorio
        adicionar_log(f"Diretório de salvamento definido para: {diretorio_salvar}")
    else:
        adicionar_log("[Aviso] Nenhum diretório selecionado. Usando padrão.")

# Função para baixar o relatório usando a biblioteca requests
def gerar_relatorio():
    email_usuario = entry_email.get()
    data_inicial = data_inicio.get_date().strftime("%Y-%m-%d")
    data_final = data_fim.get_date().strftime("%Y-%m-%d")

    if not email_usuario:
        adicionar_log("[Erro] O campo de email está vazio.")
        return

    adicionar_log(f"Iniciando geração de relatório para {email_usuario}.")

    # Seleciona o link correto com base na escolha (enviados ou recebidos)
    if var_tipo.get() == "Enviados":
        link = f"https://painel.skymail.net.br/ajax/report/all-sent/messages?page=undefined&sender={email_usuario}&status=all-sent&date_from={data_inicial}&date_upto={data_final}&type=csv"
    else:
        link = f"https://painel.skymail.net.br/ajax/report/all-received/messages?page=undefined&recipient={email_usuario}&status=all-received&date_from={data_inicial}&date_upto={data_final}&type=csv"

    try:
        adicionar_log("Carregando cookies...")
        cookies = carregar_cookies(caminho_cookies)
        if not cookies:
            adicionar_log("[Erro] Nenhum cookie foi carregado. Verifique o arquivo de cookies.")
            return

        adicionar_log("Baixando o relatório...")

        # Cabeçalhos para simular uma requisição de navegador
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
            "Accept": "text/csv,application/json,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
            "Connection": "keep-alive"
        }

        # Realizar a requisição usando cookies
        response = requests.get(link, headers=headers, cookies=cookies)
        response.raise_for_status()  # Levanta uma exceção para códigos de status HTTP ruins

        # Extrair o nome do usuário do email
        nome_usuario = email_usuario.split("@")[0]

        # Define o nome do arquivo e o salva no diretório escolhido
        os.makedirs(diretorio_salvar, exist_ok=True)  # Cria a pasta se não existir
        nome_arquivo = f"relatorio_{nome_usuario}_{var_tipo.get().lower()}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        caminho_arquivo = os.path.join(diretorio_salvar, nome_arquivo)

        with open(caminho_arquivo, "wb") as arquivo:
            arquivo.write(response.content)

        adicionar_log(f"Relatório salvo em: {caminho_arquivo}")

    except requests.RequestException as e:
        adicionar_log(f"[Erro] Falha ao baixar o relatório: {e}")

# Configuração da interface gráfica
janela = tk.Tk()
janela.title("Gerador de Relatórios")
janela.geometry("400x600")

# Label e campo para digitar o email
label_email = tk.Label(janela, text="Email:")
label_email.pack(pady=5)
entry_email = tk.Entry(janela)
entry_email.pack(pady=5)

# Seletor para tipo de relatório (enviados ou recebidos)
var_tipo = tk.StringVar(value="Enviados")
label_tipo = tk.Label(janela, text="Tipo de Relatório:")
label_tipo.pack(pady=5)
radio_enviados = tk.Radiobutton(janela, text="Emails Enviados", variable=var_tipo, value="Enviados")
radio_enviados.pack()
radio_recebidos = tk.Radiobutton(janela, text="Emails Recebidos", variable=var_tipo, value="Recebidos")
radio_recebidos.pack()

# Campos de data com calendário
label_data_inicio = tk.Label(janela, text="Data Inicial:")
label_data_inicio.pack(pady=5)
data_inicio = DateEntry(janela, firstweekday='sunday', showweeknumbers=False, date_pattern="yyyy-mm-dd")
data_inicio.pack(pady=5)

label_data_fim = tk.Label(janela, text="Data Final:")
label_data_fim.pack(pady=5)
data_fim = DateEntry(janela, firstweekday='sunday', showweeknumbers=False, date_pattern="yyyy-mm-dd")
data_fim.pack(pady=5)

# Botão para selecionar arquivo de cookies
botao_cookies = tk.Button(janela, text="Selecionar Cookies", command=selecionar_cookies)
botao_cookies.pack(pady=10)

# Botão para selecionar o diretório de salvamento
botao_diretorio = tk.Button(janela, text="Selecionar Diretório", command=selecionar_diretorio)
botao_diretorio.pack(pady=10)

# Botão para gerar o relatório
botao_relatorio = tk.Button(janela, text="Gerar Relatório", command=gerar_relatorio)
botao_relatorio.pack(pady=20)

# Área de log
label_log = tk.Label(janela, text="Log de Atividades:")
label_log.pack(pady=5)
log_area = tk.Text(janela, height=15, state=tk.NORMAL)
log_area.pack(pady=5, padx=10, fill=tk.BOTH, expand=True)

# Executa a interface
janela.mainloop()
# Salva os cookies no formato JSON