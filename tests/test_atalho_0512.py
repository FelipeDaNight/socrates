"""O jeito fácil de abrir (05/12: "tem como deixar um jeito mais fácil de abrir o Sócrates?").

Ícone na Área de Trabalho e no menu Iniciar, Ctrl+Alt+S, terminal minimizado, criado sozinho
uma vez; clicar de novo com ele aberto traz o visor para a frente; erro ao abrir aparece numa
janela (o terminal está minimizado).
"""

import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path, PureWindowsPath
from threading import Thread

import pytest

import main
from socrates import atalho
from socrates.visor import hud, tamanho as tam

from test_registro_2611 import JANELAS, WindowsFalso

RAIZ = PureWindowsPath(r"C:\Users\fefel\Documents\socrates")
PYTHON = RAIZ / ".venv" / "Scripts" / "python.exe"


def test_script_faz_os_dois_atalhos_com_icone_tecla_e_terminal_minimizado():
    s = atalho.script(RAIZ, PYTHON, RAIZ / "docs" / "socrates.ico")
    assert "GetFolderPath('Desktop')" in s and "GetFolderPath('Programs')" in s
    assert s.count("'Sócrates.lnk'") == 2 and s.count("$a.Save()") == 2
    assert s.count("$a.WindowStyle = 7") == 2 and s.count("$a.Arguments = 'main.py --janela'") == 2
    assert s.count("$a.Hotkey = 'CTRL+ALT+S'") == 1          # uma tecla só (no menu Iniciar)
    assert r"$a.IconLocation = 'C:\Users\fefel\Documents\socrates\docs\socrates.ico,0'" in s
    assert rf"$a.TargetPath = '{PYTHON}'" in s and rf"$a.WorkingDirectory = '{RAIZ}'" in s
    assert "IconLocation" not in atalho.script(RAIZ, PYTHON, None)


def test_o_icone_existe_em_todos_os_tamanhos():
    from PIL import Image
    icone = Image.open(atalho.ICONE)
    assert icone.format == "ICO" and {(16, 16), (32, 32), (48, 48), (256, 256)} <= set(icone.info["sizes"])


def test_cria_uma_vez_so(tmp_path):
    scripts = []

    def powershell(s):
        scripts.append(s)
        return r"C:\Users\fefel\Desktop\Sócrates.lnk" + "\r\n" + r"C:\Users\fefel\AppData\Sócrates.lnk"

    msg = atalho.criar_uma_vez(tmp_path, executar=powershell, windows=True)
    assert msg.startswith("Criei o atalho do Sócrates") and "Ctrl+Alt+S" in msg
    dados = json.loads((tmp_path / "atalho.json").read_text(encoding="utf-8"))
    assert dados["versao"] == atalho.VERSAO and len(dados["feitos"]) == 2
    assert atalho.criar_uma_vez(tmp_path, executar=powershell, windows=True) is None   # já tem
    assert len(scripts) == 1


def test_atalho_antigo_e_refeito_e_erro_nao_insiste(tmp_path):
    (tmp_path / "atalho.json").write_text('{"versao": 1}', encoding="utf-8")
    vezes = []

    def falha(s):
        vezes.append(1)
        raise OSError("PowerShell bloqueado")

    assert atalho.criar_uma_vez(tmp_path, executar=falha, windows=True) is None
    assert atalho.criar_uma_vez(tmp_path, executar=falha, windows=True) is None
    assert len(vezes) == 1                                    # não tenta a cada abertura
    assert "bloqueado" in json.loads((tmp_path / "atalho.json").read_text(encoding="utf-8"))["erro"]
    assert atalho.criar_uma_vez(tmp_path, executar=falha, windows=False) is None


def test_main_atalho_usa_o_novo(monkeypatch):
    import socrates.ferramentas.janelas as janelas
    monkeypatch.setattr(janelas, "WINDOWS", True)
    monkeypatch.setattr(atalho, "criar", lambda: [r"C:\Users\fefel\Desktop\Sócrates.lnk"])
    assert main.criar_atalho().startswith("Pronto! Atalhos criados (Ctrl+Alt+S também abre)")


# ---------------------------------------------------------------- já aberto: traz para a frente

class Estado(BaseHTTPRequestHandler):
    resposta = {"visual": "esperando", "nivel": 0.0, "encerrado": False}

    def do_GET(self):
        corpo = json.dumps(self.resposta).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(corpo)

    def log_message(self, *a):
        pass


@pytest.fixture
def socrates_aberto():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Estado)
    Thread(target=srv.serve_forever, daemon=True).start()
    yield srv.server_address[1]
    srv.shutdown()


def test_ja_aberto_reconhece_o_visor_do_socrates(socrates_aberto):
    assert hud.ja_aberto(socrates_aberto)
    Estado.resposta = {"visual": "esperando", "encerrado": True}
    try:
        assert not hud.ja_aberto(socrates_aberto)              # fechando: pode abrir outro
    finally:
        Estado.resposta = {"visual": "esperando", "nivel": 0.0, "encerrado": False}


def test_ninguem_na_porta_nao_e_aberto():
    import socket
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    porta = s.getsockname()[1]
    s.close()
    assert not hud.ja_aberto(porta, espera=0.3)


def test_trazer_para_frente_desminimiza_sem_desfazer_o_grande():
    w = WindowsFalso(JANELAS)
    w.minimizada = lambda h: False
    assert tam.trazer_para_frente(api=w) and w.feito == [("frente", 13)]      # grande continua grande
    w.feito.clear()
    w.minimizada = lambda h: True
    assert tam.trazer_para_frente(api=w) and w.feito == [("restaurar", 13), ("frente", 13)]
    assert not tam.trazer_para_frente(api=WindowsFalso([]))


def test_clicar_de_novo_nao_abre_outro_socrates(monkeypatch):
    from socrates import config
    trouxe, abriu = [], []
    monkeypatch.setattr(hud, "ja_aberto", lambda: True)
    monkeypatch.setattr(tam, "trazer_para_frente", lambda: trouxe.append(1) or True)
    monkeypatch.setattr(hud, "abrir", lambda *a, **k: abriu.append(1))
    cfg = config.Config.__new__(config.Config)
    cfg.visor = config.ConfigVisor()
    main.rodar_maos_livres(cfg, com_visor=True)
    assert trouxe == [1] and abriu == []


def test_icone_do_visor_na_barra_de_tarefas():
    from socrates.visor.painel import Painel
    import urllib.request
    h = hud.Hud(Painel(), porta=0)
    h.iniciar()
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(f"{h.url}favicon.ico") as r:
            assert r.headers["Content-Type"] == "image/x-icon" and r.read() == atalho.ICONE.read_bytes()
    finally:
        h.parar()
    assert '<link rel="icon" href="/favicon.ico">' in (Path(hud.__file__).parent / "hud" / "index.html").read_text(encoding="utf-8")


# ---------------------------------------------------------------- erro ao abrir pelo atalho

def test_pelo_atalho_erro_de_configuracao_aparece_numa_janela(monkeypatch):
    from socrates import config
    caixas = []
    monkeypatch.setattr(atalho, "caixa_de_erro", caixas.append)
    monkeypatch.setattr(sys, "argv", ["main.py", "--janela"])

    def sem_chave(*a, **k):
        raise config.ErroConfig("Falta a GROQ_API_KEY no .env.")

    monkeypatch.setattr(config, "carregar", sem_chave)
    with pytest.raises(SystemExit) as fim:
        main.main()
    assert fim.value.code == 1 and caixas == ["O Sócrates não abriu:\n\nFalta a GROQ_API_KEY no .env."]
