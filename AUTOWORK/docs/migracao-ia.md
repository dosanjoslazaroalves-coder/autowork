# Migração de IA: estado atual

A migração ainda não está concluída e a execução de automações não deve ser considerada validada para uso geral. O caminho determinístico continua prioritário. Quando necessário, a interpretação operacional usa GroqCloud; o chatbot e a apresentação usam Gemini, bloqueado por padrão. Não há fallback automático para modelos locais. O acesso a clima e localização continua independente desses provedores.

## Configuração

Instale as dependências com `.venv\Scripts\python.exe -m pip install -r requirements.txt`. Defina variáveis de ambiente no processo: `CHAVE_API_INTERPRETADOR`, `GROQ_MODEL` (padrão `openai/gpt-oss-120b`), `GEMINI_API_KEY`, `GEMINI_MODEL` (padrão `gemini-3.1-flash-lite`). O arquivo `.env.example` é um modelo: o código não o carrega automaticamente. Não coloque chaves em commits ou no chat.

O Gemini só permite chamadas quando `AUTOWORK_GEMINI_ELEGIVEL=true` e uma chave está presente. Essa configuração representa a confirmação pelo operador, não uma verificação automática de elegibilidade ou de faturamento. Consulte os termos e a situação da conta antes de ativar; não foram feitas chamadas reais nesta migração. O conteúdo enviado no nível gratuito pode ser usado pelo Google para melhorar seus produtos.

## Contratos e limites

O resolvedor e os planos Groq solicitam JSON Schema estrito e verificam campos, tipos, catálogo e dependências em Python. Isso não prova a intenção do usuário nem protege completamente contra instruções adversárias. A proteção determinística atual rejeita conservadoramente frases com negação, inclusive correções e comandos mistos válidos; uma confirmação completa para ações de alto impacto ainda não foi implementada. Revisão de segurança, intencionalidade, métricas, documentação histórica e testes reais dos provedores permanecem pendentes.

## Testes

Execute `.venv\Scripts\python.exe -m pytest -v`. Os testes de clima e localização usam respostas simuladas. A suíte de 100 casos de intencionalidade usa combinações determinísticas e não mede a precisão de um LLM real. Não ativa serviços de IA reais.
