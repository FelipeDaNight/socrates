"""Voz do Gemini como padrão (30/11: "pode trocar para a do gemini, quero uma voz mais natural").

O plano grátis do Gemini conta pedidos por dia (relatos de 100 por dia por modelo). Para a voz
natural render: a primeira frase sai sozinha (começa a falar logo) e as seguintes vão duas ou
três por pedido; no limite do dia, o Antonio (Edge) assume até o dia seguinte, sem insistir a
cada frase e avisando uma vez só.
"""

import asyncio
import io
import os
import urllib.error

import pytest

from socrates import config
from socrates.core.narrador import narrar
from socrates.llm.base import ErroCerebro
from socrates.tts import ErroVoz, Voz
from socrates.tts import gemini as g
from socrates.tts.reserva import DESCANSO_SEG, VozComReserva

from test_voz import VozFalsa, _fluxo


class VozQueJunta(VozFalsa):
    agrupar = 280

    def __init__(self, **kw):
        super().__init__(**kw)
        self.pedidos = []

    async def sintetizar(self, texto):
        self.pedidos.append(texto)
        return await super().sintetizar(texto)


FALA = ["O princípio da legalidade exige lei anterior. ",
        "Medida provisória não pode criar crime nem pena, porque a Constituição proíbe. ",
        "Imagine um policial rodoviário diante de uma conduta que nenhuma lei proíbe. ",
        "Ele não pode prender ninguém por isso. ",
        "Por que a medida provisória não serve para criar um novo crime?"]


@pytest.mark.asyncio
async def test_primeira_frase_sozinha_e_as_outras_juntas():
    voz = VozQueJunta()
    await narrar(_fluxo(*FALA), voz)
    assert voz.pedidos[0] == "O princípio da legalidade exige lei anterior."
    assert len(voz.pedidos) == 3                      # 5 frases em 3 pedidos (antes: 5)
    assert " ".join(voz.tocadas) == " ".join(f.strip() for f in FALA)


@pytest.mark.asyncio
async def test_voz_sem_limite_continua_frase_a_frase():
    voz = VozFalsa()
    await narrar(_fluxo(*FALA), voz)
    assert len(voz.tocadas) == 5


@pytest.mark.asyncio
async def test_o_que_ja_chegou_e_falado_antes_do_erro_do_cerebro():
    voz = VozQueJunta()
    with pytest.raises(ErroCerebro):
        await narrar(_fluxo(*FALA[:3], erro=ErroCerebro("caiu a internet")), voz)
    assert " ".join(voz.tocadas) == " ".join(f.strip() for f in FALA[:3])


def _erro_429(corpo):
    def falso_urlopen(req, timeout):
        raise urllib.error.HTTPError(req.full_url, 429, "x", {}, io.BytesIO(corpo.encode()))
    return falso_urlopen


def test_limite_do_dia_do_gemini_descansa_ate_o_dia_seguinte(monkeypatch):
    corpo = ('{"error": {"code": 429, "status": "RESOURCE_EXHAUSTED", "details": [{"violations": '
             '[{"quotaId": "GenerateRequestsPerDayPerProjectPerModel", "quotaValue": "100"}]}]}}')
    monkeypatch.setattr(g.urllib.request, "urlopen", _erro_429(corpo))
    with pytest.raises(ErroVoz, match="limite grátis de hoje") as e:
        g.VozGemini("k")._pedir("Olá")
    assert e.value.descanso == g.DESCANSO_DIA


def test_limite_por_minuto_descansa_um_minuto(monkeypatch):
    monkeypatch.setattr(g.urllib.request, "urlopen",
                        _erro_429('{"error": {"message": "GenerateRequestsPerMinutePerProjectPerModel"}}'))
    with pytest.raises(ErroVoz, match="Limite") as e:
        g.VozGemini("k")._pedir("Olá")
    assert e.value.descanso == g.DESCANSO_MINUTO


class Principal(Voz):
    agrupar = 280

    def __init__(self, erro):
        self.erro, self.pedidos = erro, 0

    async def sintetizar(self, texto):
        self.pedidos += 1
        raise self.erro

    async def tocar(self, audio):
        pass


class Reserva(Voz):
    def __init__(self):
        self.pedidos = 0

    async def sintetizar(self, texto):
        self.pedidos += 1
        return texto

    async def tocar(self, audio):
        pass


@pytest.mark.asyncio
async def test_no_limite_do_dia_a_reserva_assume_sem_insistir_e_avisa_uma_vez():
    avisos = []
    principal = Principal(ErroVoz("A voz do Gemini chegou ao limite grátis de hoje.", descanso=g.DESCANSO_DIA))
    voz = VozComReserva(principal, Reserva(), avisos.append)
    assert voz.agrupar == 280                          # junta frases mesmo com a reserva falando
    for i in range(6):
        await voz.sintetizar(f"frase {i}")
    assert principal.pedidos == 1 and voz.reserva.pedidos == 6
    assert avisos == ["A voz do Gemini chegou ao limite grátis de hoje. Sigo com a voz reserva."]


@pytest.mark.asyncio
async def test_limite_por_minuto_nao_avisa():
    avisos = []
    principal = Principal(ErroVoz("Limite grátis da voz do Gemini atingido.", descanso=60))
    voz = VozComReserva(principal, Reserva(), avisos.append)
    await voz.sintetizar("Oi")
    await voz.sintetizar("Tudo bem?")
    assert principal.pedidos == 1 and avisos == [] and 60 < DESCANSO_SEG


def test_config_do_repositorio_usa_a_voz_do_gemini(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", os.environ.get("GROQ_API_KEY", "g"))
    cfg = config.carregar(config.RAIZ / "config.yaml")
    assert cfg.voz.provedor == "gemini" and cfg.voz.gemini_voz == "Sadaltager"
