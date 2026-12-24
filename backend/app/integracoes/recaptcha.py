"""reCAPTCHA v2, a caixa "Não sou um robô"."""

import logging

import httpx2

from app.config import Config

logger = logging.getLogger(__name__)

URL = "https://www.google.com/recaptcha/api/siteverify"
# Falhas de configuração, que não são culpa de quem está usando o site
ERROS_DA_CHAVE = {"missing-input-secret", "invalid-input-secret"}


class RecaptchaIndisponivel(Exception):
    pass


class Recaptcha:
    def __init__(self, http: httpx2.Client, chave_do_site: str, chave_secreta: str) -> None:
        self.chave_do_site = chave_do_site
        self._http = http
        self._chave_secreta = chave_secreta

    def confere(self, resposta: str, ip: str | None) -> bool:
        """Cada resposta vale por 2 minutos e só pode ser conferida uma vez."""
        campos = {"secret": self._chave_secreta, "response": resposta}
        if ip:
            campos["remoteip"] = ip
        try:
            retorno = self._http.post(URL, data=campos)
            retorno.raise_for_status()
            dados = retorno.json()
            aprovado = dados["success"] is True
            erros = set(dados.get("error-codes", []))
        except (httpx2.HTTPError, AttributeError, KeyError, TypeError, ValueError) as erro:
            raise RecaptchaIndisponivel(type(erro).__name__) from erro
        if erros & ERROS_DA_CHAVE:
            raise RecaptchaIndisponivel("chave secreta recusada")
        return aprovado


def criar_recaptcha(config: Config, http: httpx2.Client) -> Recaptcha | None:
    """Devolve None quando as duas chaves não estão configuradas."""
    publica, secreta = config.recaptcha_chave_do_site, config.recaptcha_chave_secreta
    if publica and secreta:
        return Recaptcha(http, publica, secreta.get_secret_value())
    if publica or secreta:
        logger.warning("reCAPTCHA desligado: só uma das duas chaves foi configurada")
    return None
