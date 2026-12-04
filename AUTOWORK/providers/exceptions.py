class ProviderError(Exception):
    """Provedor indisponível ou resposta inválida."""

    def __init__(self, mensagem="O provedor está indisponível.", *, codigo="provedor_indisponivel",
                 http_status=None, temporario=False, tentativas=1):
        super().__init__(mensagem)
        self.codigo = codigo
        self.http_status = http_status
        self.temporario = temporario
        self.tentativas = tentativas

    def dados_publicos(self):
        """Somente metadados definidos pelo aplicativo, sem corpo HTTP/credenciais."""
        return {"codigo": self.codigo, "http_status": self.http_status,
                "temporario": self.temporario, "tentativas": self.tentativas}
