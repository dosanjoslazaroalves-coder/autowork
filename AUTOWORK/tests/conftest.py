"""Respostas de serviços externos para testes de integração locais."""
import pytest
from unittest.mock import patch
import modules.clima.clima as clima

@pytest.fixture
def clima_simulado():
    original = clima.resolver_localidade
    def local(*args, **kwargs):
        resultado = dict(original(*args, **kwargs))
        resultado.update(latitude=-23.0, longitude=-46.0)
        return resultado
    resposta = {"current": {"temperature_2m": 25, "apparent_temperature": 26,
                            "relative_humidity_2m": 60, "weather_code": 0},
                "daily": {"temperature_2m_min": [18, 19], "temperature_2m_max": [27, 28],
                          "precipitation_probability_max": [10, 20], "weather_code": [0, 1]}}
    with patch.object(clima, "resolver_localidade", side_effect=local), patch.object(clima, "_get", return_value=resposta):
        yield
