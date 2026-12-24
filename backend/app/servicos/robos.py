import logging

from app.integracoes.recaptcha import Recaptcha, RecaptchaIndisponivel
from app.servicos.erros import DadosInvalidos, Indisponivel

logger = logging.getLogger(__name__)


class ProtecaoContraRobos:
    def __init__(self, recaptcha: Recaptcha | None) -> None:
        self._recaptcha = recaptcha

    @property
    def chave_do_site(self) -> str | None:
        return self._recaptcha.chave_do_site if self._recaptcha else None

    def conferir(self, resposta: str | None, ip: str | None, *, tolerar_queda: bool) -> None:
        """Recusa quem não passou pelo reCAPTCHA. Sem as chaves, não exige nada."""
        if self._recaptcha is None:
            return
        if not resposta:
            raise DadosInvalidos("Marque a caixa “Não sou um robô”.")
        try:
            aprovado = self._recaptcha.confere(resposta, ip)
        except RecaptchaIndisponivel as erro:
            logger.error("reCAPTCHA indisponível: %s", erro)
            if tolerar_queda:
                return
            raise Indisponivel(
                "Não foi possível fazer a verificação contra robôs. Tente de novo em instantes."
            ) from erro
        if not aprovado:
            raise DadosInvalidos("A verificação contra robôs expirou. Marque a caixa de novo.")
