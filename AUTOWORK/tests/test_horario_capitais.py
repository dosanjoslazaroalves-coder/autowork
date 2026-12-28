import unittest
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from dispatcher import dispatch
from interpretador import interpretar
from modules.localizacao import resolver_localidade, LocalizacaoError
from modules.tempo import consultar_horario, converter_horario


class TestHorarioCapitais(unittest.TestCase):
    AGORA = datetime(2026, 9, 28, 12, 0, tzinfo=timezone.utc)

    CAPITAIS = {
        "Brasil": ("Brasília", "America/Sao_Paulo"),
        "Estados Unidos": ("Washington, D.C.", "America/New_York"),
        "Canadá": ("Ottawa", "America/Toronto"),
        "México": ("Cidade do México", "America/Mexico_City"),
        "Argentina": ("Buenos Aires", "America/Argentina/Buenos_Aires"),
        "Reino Unido": ("Londres", "Europe/London"),
        "França": ("Paris", "Europe/Paris"),
        "Alemanha": ("Berlim", "Europe/Berlin"),
        "Itália": ("Roma", "Europe/Rome"),
        "Espanha": ("Madri", "Europe/Madrid"),
        "Portugal": ("Lisboa", "Europe/Lisbon"),
        "Rússia": ("Moscou", "Europe/Moscow"),
        "China": ("Pequim", "Asia/Shanghai"),
        "Japão": ("Tóquio", "Asia/Tokyo"),
        "Coreia do Sul": ("Seul", "Asia/Seoul"),
        "Índia": ("Nova Délhi", "Asia/Kolkata"),
        "Austrália": ("Canberra", "Australia/Sydney"),
        "Egito": ("Cairo", "Africa/Cairo"),
        "África do Sul": ("Pretória", "Africa/Johannesburg"),
        "Arábia Saudita": ("Riad", "Asia/Riyadh"),
        "Turquia": ("Ancara", "Europe/Istanbul"),
    }

    def test_paises_resolvem_capital_e_fuso(self):
        for pais, (capital, timezone_iana) in self.CAPITAIS.items():
            with self.subTest(pais=pais):
                local = resolver_localidade(pais)
                self.assertEqual(local["nome"], capital)
                self.assertEqual(local["pais"], pais)
                self.assertEqual(local["timezone"], timezone_iana)

    def test_comandos_naturais_por_capital_e_pais(self):
        casos = {
            "Que horas são em Tóquio?": ("Tóquio", "Asia/Tokyo"),
            "Que horas são no Japão?": ("Tóquio", "Asia/Tokyo"),
            "Que horas são na capital do Japão?": ("Tóquio", "Asia/Tokyo"),
            "Qual é o horário de Paris?": ("Paris", "Europe/Paris"),
            "Que horas são na Inglaterra?": ("Londres", "Europe/London"),
            "Que horas são nos Estados Unidos?": ("Washington, D.C.", "America/New_York"),
            "Que horas são na China?": ("Pequim", "Asia/Shanghai"),
            "Que horas são em Nova Délhi?": ("Nova Délhi", "Asia/Kolkata"),
        }

        for texto, (capital, timezone_iana) in casos.items():
            with self.subTest(texto=texto):
                intencao = interpretar(texto)
                resultado = dispatch(intencao)
                self.assertTrue(resultado["sucesso"])
                self.assertEqual(resultado["dados"]["local"]["nome"], capital)
                self.assertEqual(resultado["dados"]["timezone"], timezone_iana)

    def test_calculo_usa_transicao_real_do_zoneinfo(self):
        for local in ("Tóquio", "Londres", "Washington", "Paris", "Brasília"):
            with self.subTest(local=local):
                resolvido = resolver_localidade(local)
                resultado = consultar_horario(local, agora=self.AGORA)
                esperado = self.AGORA.astimezone(ZoneInfo(resolvido["timezone"]))
                self.assertEqual(resultado["dados"]["horario"], esperado.isoformat())

    def test_localidade_desconhecida_nao_inventa_fuso(self):
        with self.assertRaises(LocalizacaoError):
            resolver_localidade("Nárnia")

        resultado = consultar_horario("Nárnia", agora=self.AGORA)
        self.assertFalse(resultado["sucesso"])
        self.assertEqual(resultado["erro"], "localidade_invalida")

    def test_conversao_sem_data_usa_dia_local_da_origem(self):
        agora = datetime(2026, 12, 29, 1, tzinfo=timezone.utc)
        resultado = converter_horario("15", "São Paulo", "Tóquio", agora=agora)
        self.assertTrue(resultado["sucesso"])
        self.assertEqual(resultado["dados"]["data_origem"], "2026-12-28")
        self.assertEqual(resultado["dados"]["convertido"], "03:00")
        self.assertEqual(resultado["dados"]["data_destino"], "2026-12-29")

    def test_conversao_respeita_o_horario_de_verao_na_data_informada(self):
        for data, hora_destino in (("28/01/2026", "18:00"), ("28/07/2026", "19:00")):
            with self.subTest(data=data):
                resultado = converter_horario("15", "São Paulo", "Londres", data=data)
                self.assertTrue(resultado["sucesso"])
                self.assertEqual(resultado["dados"]["convertido"], hora_destino)

    def test_conversao_rejeita_hora_inexistente_ou_repetida_na_origem(self):
        for data, hora, mensagem in (
            ("08/03/2026", "02:30", "não existe"),
            ("01/11/2026", "01:30", "ocorre duas vezes"),
        ):
            with self.subTest(data=data):
                resultado = converter_horario(hora, "America/New_York", "Tóquio", data=data)
                self.assertFalse(resultado["sucesso"])
                self.assertIn(mensagem, resultado["mensagem"])

    def test_conversao_rejeita_data_impossivel_e_localidade_invalida(self):
        data_invalida = converter_horario("15", "São Paulo", "Tóquio", data="31/02/2026")
        self.assertFalse(data_invalida["sucesso"])
        self.assertIn("Data inválida", data_invalida["mensagem"])

        local_invalido = converter_horario("15", "São Paulo", "Nárnia", data="28/12/2026")
        self.assertFalse(local_invalido["sucesso"])
        self.assertIn("Nárnia", local_invalido["mensagem"])


if __name__ == "__main__":
    unittest.main()
