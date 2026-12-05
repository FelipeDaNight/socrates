"""O jeito fácil de abrir o Sócrates (05/12: "tem como deixar um jeito mais fácil de abrir?").

  - ícone na Área de Trabalho (clique duplo);
  - "Sócrates" no menu Iniciar (tecla Windows e digite "Sócrates");
  - Ctrl+Alt+S de qualquer lugar.

O terminal abre minimizado: quem aparece é o visor. Se o Sócrates já estiver aberto, o visor
vem para a frente em vez de abrir outro. Se não der para abrir (chave faltando, erro), aparece
uma janela com o motivo, já que o terminal está minimizado.

O atalho é criado sozinho uma vez, na primeira vez que esta versão abre no Windows. Para
criar de novo (se você apagar o ícone): python main.py --atalho
"""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path
from typing import Callable

log = logging.getLogger("socrates.atalho")

RAIZ = Path(__file__).resolve().parent.parent
ICONE = RAIZ / "docs" / "socrates.ico"
NOME = "Sócrates"
TECLA = "CTRL+ALT+S"
MINIMIZADO = 7             # WindowStyle do atalho: o terminal começa minimizado
VERSAO = 2                 # mudou o atalho (ícone, tecla, terminal)? ele é refeito uma vez
MARCA = "atalho.json"      # na pasta de dados: guarda que o atalho já foi feito
LUGARES = (("Desktop", ""), ("Programs", TECLA))   # a tecla fica no do menu Iniciar


def python_do_socrates(raiz: Path = RAIZ) -> Path:
    exe = raiz / ".venv" / "Scripts" / "python.exe"
    return exe if exe.exists() else Path(sys.executable)


def script(raiz: Path, python: Path, icone: Path | None) -> str:
    """PowerShell que cria (ou refaz) os dois atalhos e escreve onde ficaram."""
    from .ferramentas.janelas import _literal
    linhas = ["$ws = New-Object -ComObject WScript.Shell", "$feitos = @()"]
    for pasta, tecla in LUGARES:
        linhas += [f"$destino = Join-Path ([Environment]::GetFolderPath('{pasta}')) '{NOME}.lnk'",
                   "$a = $ws.CreateShortcut($destino)",
                   f"$a.TargetPath = {_literal(str(python))}",
                   "$a.Arguments = 'main.py --janela'",
                   f"$a.WorkingDirectory = {_literal(str(raiz))}",
                   "$a.Description = 'Sócrates, assistente de estudo'",
                   f"$a.WindowStyle = {MINIMIZADO}"]
        if icone is not None:
            linhas.append(f"$a.IconLocation = {_literal(f'{icone},0')}")
        if tecla:
            linhas.append(f"$a.Hotkey = '{tecla}'")
        linhas += ["$a.Save()", "$feitos += $destino"]
    linhas.append("Write-Output ($feitos -join [Environment]::NewLine)")
    return "\n".join(linhas)


def criar(raiz: Path = RAIZ, executar: Callable[[str], str] | None = None) -> list[str]:
    """Cria o atalho na Área de Trabalho e no menu Iniciar. Devolve onde ficaram."""
    if executar is None:
        from .ferramentas.janelas import _powershell as executar
    icone = ICONE if ICONE.exists() else None
    saida = executar(script(raiz, python_do_socrates(raiz), icone))
    return [linha.strip() for linha in saida.splitlines() if linha.strip()]


def criar_uma_vez(pasta: Path, executar: Callable[[str], str] | None = None,
                  windows: bool | None = None) -> str | None:
    """Na primeira vez que esta versão abre no Windows, faz o atalho sozinho. Devolve o que
    dizer, ou None (já tinha, não é Windows, deu erro)."""
    if windows is None:
        windows = sys.platform == "win32"
    if not windows:
        return None
    marca = pasta / MARCA
    try:
        if json.loads(marca.read_text(encoding="utf-8")).get("versao", 0) >= VERSAO:
            return None
    except (OSError, ValueError, AttributeError):
        pass
    try:
        feitos, erro = criar(executar=executar), ""
    except OSError as e:          # não insiste a cada abertura: dá para fazer com --atalho
        feitos, erro = [], str(e)
        log.warning("não consegui criar o atalho: %s", e)
    try:
        pasta.mkdir(parents=True, exist_ok=True)
        marca.write_text(json.dumps({"versao": VERSAO, "feitos": feitos, "erro": erro},
                                    ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError:
        pass
    if not feitos:
        return None
    log.info("atalho criado: %s", ", ".join(feitos))
    return ("Criei o atalho do Sócrates na Área de Trabalho e no menu Iniciar. "
            "Ctrl+Alt+S também abre.")


def caixa_de_erro(texto: str) -> None:
    """Janela de erro do Windows: aberto pelo atalho, o terminal está minimizado."""
    print(texto)
    if sys.platform != "win32":
        return
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, texto, NOME, 0x10)   # MB_ICONERROR
    except (OSError, AttributeError):
        pass
