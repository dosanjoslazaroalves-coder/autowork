"""Real bundled capabilities. Entries are policy groups, never downloaded code."""
PLUGINS = [
    {"id": "information", "name": "Informações locais", "description": "Data, horário, fusos e localização pelo dispatcher.",
     "permissions": ["relógio", "rede somente para clima/localização"], "actions": ["consultar_data", "consultar_horario", "converter_horario", "diferenca_horario", "consultar_clima", "consultar_localizacao", "apresentar"]},
    {"id": "conversation", "name": "Conversa Gemini", "description": "Conversa sujeita à elegibilidade e às credenciais existentes.",
     "permissions": ["transmitir mensagens ao Gemini quando habilitado"], "actions": ["chat"]},
    {"id": "applications", "name": "Aplicativos e sites", "description": "Catálogo validado do sistema_toke e verificação do resultado.",
     "permissions": ["abrir aplicativos", "abrir navegador"], "actions": ["abrir_app", "abrir_site"]},
    {"id": "automation", "name": "Automação e sequências", "description": "Executor oficial e comandos complexos; confirmações preservadas.",
     "permissions": ["teclado e mouse", "execução de sequências autorizadas"], "actions": []},
]

SUGGESTIONS = [
    {"name": "Horário local", "command": "que horas são", "plugin": "information"},
    {"name": "Data de hoje", "command": "que dia é hoje", "plugin": "information"},
    {"name": "Horário em Tóquio", "command": "que horas são em Tóquio", "plugin": "information"},
    {"name": "Abrir Calculadora", "command": "abrir calculadora", "plugin": "applications"},
    {"name": "Abrir Bloco de Notas", "command": "abrir bloco de notas", "plugin": "applications"},
]


def required_plugin(action):
    return next((p["id"] for p in PLUGINS if action in p["actions"]), "automation")


def allowed_intention(store, intention):
    if intention.get("tipo") == "desconhecido":
        return True
    if intention.get("tipo") == "comando_complexo":
        def permitted(value):
            if isinstance(value, list):
                return all(permitted(item) for item in value)
            if isinstance(value, dict):
                if value.get("acao") and not store.plugin_enabled(required_plugin(value["acao"])):
                    return False
                return all(permitted(item) for item in value.values())
            return True
        return store.plugin_enabled("automation") and permitted(intention)
    return store.plugin_enabled(required_plugin(intention.get("acao")))


def catalog(store):
    return [{**{k: v for k, v in item.items() if k != "actions"},
             "version": "0.5.0", "compatibility": "núcleo 0.5 / protocolo 1",
             "builtin": True, "enabled": store.plugin_enabled(item["id"])} for item in PLUGINS]
