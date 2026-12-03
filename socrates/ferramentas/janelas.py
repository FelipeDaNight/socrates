"""Janelas, área de transferência e bloco de notas — pelo próprio Windows.

Usa o PowerShell que já vem no Windows. O script vai em -EncodedCommand e todo
texto vindo de fora entra como literal entre aspas simples (com as aspas
dobradas), então um título de janela ou um texto copiado nunca vira comando.
"""

from __future__ import annotations

import base64
import json
import subprocess
import sys
import unicodedata
from datetime import datetime
from pathlib import Path

from . import ferramenta

WINDOWS = sys.platform == "win32"

# Nunca fechar: o terminal onde o Sócrates roda, o próprio Sócrates e o Windows
PROTEGIDOS = {"powershell", "pwsh", "windowsterminal", "cmd", "conhost", "python", "pythonw",
              "py", "explorer", "claude", "dwm", "winlogon", "csrss", "taskmgr"}
TITULOS_PROTEGIDOS = ("socrates", "powershell", "prompt de comando", "terminal")

APELIDOS = {
    "navegador": ["chrome", "msedge", "firefox", "opera", "brave"],
    "chrome": ["chrome"], "google chrome": ["chrome"], "edge": ["msedge"],
    "bloco de notas": ["notepad"], "word": ["winword"], "excel": ["excel"],
    "powerpoint": ["powerpnt"], "calculadora": ["calculatorapp", "calculator"],
    "vscode": ["code"], "vs code": ["code"], "spotify": ["spotify"], "whatsapp": ["whatsapp"],
}


def _norm(t: str) -> str:
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower().strip(" .!?")
    for artigo in ("o ", "a ", "os ", "as "):
        if t.startswith(artigo):
            t = t[len(artigo):]
    return t


def _literal(texto: str) -> str:
    """Texto como literal do PowerShell: aspas simples, sem interpretação nenhuma."""
    return "'" + texto.replace("'", "''") + "'"


def _powershell(script: str, timeout: float = 15) -> str:
    if not WINDOWS:
        raise OSError("isso só funciona no Windows")
    script = "[Console]::OutputEncoding = [Text.Encoding]::UTF8\n" + script
    codificado = base64.b64encode(script.encode("utf-16-le")).decode()
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", codificado],
                       capture_output=True, timeout=timeout,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if r.returncode != 0:
        raise OSError(r.stderr.decode("utf-8", "ignore").strip()[:300] or "erro no PowerShell")
    return r.stdout.decode("utf-8", "ignore").strip()


# ---------------- janelas ----------------

def listar_janelas() -> list[dict]:
    """[{processo, titulo, id}] das janelas abertas (visíveis)."""
    saida = _powershell(
        "Get-Process | Where-Object { $_.MainWindowTitle } | "
        "Select-Object @{n='processo';e={$_.ProcessName}}, @{n='titulo';e={$_.MainWindowTitle}}, "
        "@{n='id';e={$_.Id}} | ConvertTo-Json -Compress")
    if not saida:
        return []
    dados = json.loads(saida)
    return dados if isinstance(dados, list) else [dados]


def _protegida(janela: dict) -> bool:
    titulo = _norm(janela.get("titulo", ""))
    return (janela.get("processo", "").lower() in PROTEGIDOS
            or any(t in titulo for t in TITULOS_PROTEGIDOS))


def achar_janelas(nome: str, janelas: list[dict]) -> list[dict]:
    """Janelas cujo processo ou título combinam com o nome falado."""
    chave = _norm(nome)
    processos = APELIDOS.get(chave, [chave.replace(" ", "")])
    achadas = [j for j in janelas
               if j.get("processo", "").lower() in processos or chave in _norm(j.get("titulo", ""))]
    return [j for j in achadas if not _protegida(j)]


@ferramenta("Lista as janelas abertas no PC (rápido, sem print).")
def janelas_abertas() -> str:
    janelas = [j for j in listar_janelas() if not _protegida(j)]
    if not janelas:
        return "Não há janelas abertas além do Sócrates e do terminal."
    linhas = [f"- {j['titulo']} ({j['processo']})" for j in janelas[:25]]
    return "Janelas abertas:\n" + "\n".join(linhas)


# "Fecha tudo", "todos os aplicativos": todas as janelas, menos o Sócrates e o terminal
_TUDO = {"tudo", "todos", "todas", "tudo aberto", "todos os programas", "todos os aplicativos",
         "todos os apps", "todas as janelas", "todos programas", "todos aplicativos"}


@ferramenta("Fecha um programa aberto, do jeito normal. Com nome 'tudo' fecha todas as janelas "
            "(menos você e o terminal).",
            params={"nome": "Programa ou título, ou 'tudo'. Ex.: bloco de notas, chrome, tudo"})
def fechar_programa(nome: str) -> str:
    janelas = listar_janelas()
    if _norm(nome) in _TUDO:
        alvos = [j for j in janelas if not _protegida(j)]
        if not alvos:
            return "Não há janelas abertas além do Sócrates e do terminal."
    else:
        alvos = achar_janelas(nome, janelas)
    if not alvos:
        return f"Não encontrei nenhuma janela aberta de '{nome}'."
    ids = ",".join(str(int(j["id"])) for j in alvos)
    _powershell(f"foreach ($i in @({ids})) {{ (Get-Process -Id $i -ErrorAction SilentlyContinue)"
                ".CloseMainWindow() | Out-Null }")
    titulos = "; ".join(j["titulo"] for j in alvos[:6])
    resto = f" e mais {len(alvos) - 6}" if len(alvos) > 6 else ""
    return f"Pedi para fechar: {titulos}{resto}."


@ferramenta("Traz uma janela aberta para a frente.", params={"nome": "Programa ou título"})
def mostrar_janela(nome: str) -> str:
    alvos = achar_janelas(nome, listar_janelas())
    if not alvos:
        return f"Não encontrei nenhuma janela aberta de '{nome}'."
    j = alvos[0]
    _powershell(f"(New-Object -ComObject WScript.Shell).AppActivate({int(j['id'])}) | Out-Null")
    return f"Coloquei na frente: {j['titulo']}."


# ---------------- área de transferência ----------------

@ferramenta("Lê o texto que o aluno copiou (Ctrl+C).")
def ler_area_de_transferencia() -> str:
    texto = _powershell("Get-Clipboard -Raw")
    if not texto:
        return "A área de transferência está vazia (ou tem uma imagem, não texto)."
    return "Texto copiado pelo aluno:\n" + texto[:6000]


@ferramenta("Copia um texto para o aluno colar.", params={"texto": "O texto"})
def copiar_texto(texto: str) -> str:
    _powershell(f"Set-Clipboard -Value {_literal(texto)}")
    return "Copiei. É só colar com Ctrl+V."


# ---------------- bloco de notas ----------------

PASTA_NOTAS = Path.home() / "Documents" / "Socrates" / "notas"


@ferramenta("Escreve um texto e abre no Bloco de Notas.",
            params={"texto": "Texto completo", "titulo": "Nome curto do arquivo"})
def escrever_no_bloco_de_notas(texto: str, titulo: str = "") -> str:
    PASTA_NOTAS.mkdir(parents=True, exist_ok=True)
    nome = "".join(c for c in (titulo or "nota") if c.isalnum() or c in " -_").strip()[:50] or "nota"
    arquivo = PASTA_NOTAS / f"{datetime.now():%Y-%m-%d %H-%M} {nome}.txt"
    arquivo.write_text(texto.strip() + "\n", encoding="utf-8")
    abrir_no_bloco_de_notas(arquivo)
    return f"Escrevi e abri no Bloco de Notas ({arquivo.name})."


def abrir_no_bloco_de_notas(arquivo: Path) -> None:
    if WINDOWS:
        subprocess.Popen(["notepad.exe", str(arquivo)])
    else:
        subprocess.Popen(["xdg-open", str(arquivo)])
