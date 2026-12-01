"""Contratos restritos para respostas operacionais."""
INTENCAO = {"type": "object", "additionalProperties": False,
    "properties": {"intencao": {"type": "string"}, "alvo": {"type": "string"},
                   "confianca": {"type": "number"}},
    "required": ["intencao", "alvo", "confianca"]}
PLANO = {"type": "object", "additionalProperties": False,
    "properties": {"etapas": {"type": "array", "items": {"type": "object", "additionalProperties": False,
        "properties": {"acao": {"type": "string"}, "alvo": {"type": "string"},
                       "dependencias": {"type": "array", "items": {"type": "integer"}}},
        "required": ["acao", "alvo", "dependencias"]}}}, "required": ["etapas"]}
