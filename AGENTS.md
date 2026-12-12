# Harmonia Courts System

## Propósito
Dar visibilidade, a quem ainda não chegou ao Sociedade Harmonia de Tênis, de quem está jogando em cada quadra, a lista de espera do revezamento diurno, o tempo estimado de espera, as aulas e as reservas.

Duas frentes:
1. **Fila (piloto funcional):** tela do associado, só consulta, e tela do responsável, que registra entradas e fila. Hoje esse registro é feito em papel.
2. **Proposta visual:** telas que mostram um novo padrão visual para o app do clube. Só visual, sem código de produção.

**Contexto interno:** leia `NOTAS-INTERNAS.md` (fora do Git) para as fontes das regras, a estratégia e as perguntas de integração. Nada desse arquivo deve ser copiado para arquivos versionados.

## Estrutura atual
- `src/harmonia/rules.py`: regra da fila em Python (saída prevista, liberação das quadras, espera por posição e de quem chega agora). Funções puras.
- `src/harmonia/store.py`: estado em memória (quadras e fila), alterado só pelo responsável. Lock para requisições simultâneas.
- `src/harmonia/status.py`: monta o que o associado vê, a partir do estado e da regra.
- `src/harmonia/api.py`: FastAPI. `GET /api/status` (público no piloto); `/api/staff/...` exige o cabeçalho `X-Staff-Token` igual à variável `STAFF_TOKEN`. Serve `/` (associado), `/staff` (responsável) e `/static/sistema` (tokens).
- `src/harmonia/web/`: `member.html` e `staff.html`, em HTML e JS puros, sem build.
- `tests/test_rules.py` (37) e `tests/test_api.py` (16): pytest.
- `README.md` (inglês, público) e `.env.example`.
- `pyproject.toml`: configuração do projeto, do pytest e do ruff.
- `requirements.txt`: produção, fastapi 0.167.0 e uvicorn 0.56.0 (aprovadas pela Giu).
- `requirements-dev.txt`: ferramentas de desenvolvimento com versão fixada.
- `scr/espera.py`: primeira regra de espera (Python), escrita pela Giu. A pasta deveria se chamar `src`; o nome ainda não foi corrigido.
- `design/sistema/tokens.css`: sistema de design (cores, tipografia, espaços, modo claro/escuro, letra grande).
- `design/prototipo-fila/index.html`: protótipo estático que originou a tela do associado. Fica como referência de design e ainda usa uma cópia antiga da regra em JavaScript; a tela real é `src/harmonia/web/member.html`.
- `design/opcoes-visuais.html`: quatro direções visuais exploradas (A–D). A D originou o sistema atual.
- Prints do Meu Harmonia e referências (`IMG_*.png`, `image*.png`): fora do Git, porque contêm dados pessoais.
- `NOTAS-INTERNAS.md` e documentos do clube (`NP*.pdf`): só locais, fora do Git.
- `.venv/`: ambiente virtual local, fora do Git.
- Git: repositório público `courts-system` no GitHub. Trabalho do passo 2 na branch `feat/queue-api`. Commits com o e-mail noreply do GitHub (configuração local do repositório).

## Comandos
- Preparar o ambiente (uma vez): `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt -r requirements-dev.txt`
- Rodar o app: `STAFF_TOKEN=um-codigo .venv/bin/uvicorn harmonia.api:app --app-dir src --reload` → http://127.0.0.1:8000 e /staff
- Testes: `.venv/bin/pytest`
- Lint e formatação: `.venv/bin/ruff check . && .venv/bin/ruff format --check .`
- Regra antiga da Giu: `python3 scr/espera.py`
- Ver o protótipo: abrir `design/prototipo-fila/index.html` no navegador.
- Sem etapa de build: as telas são HTML servidas pela API.

## Decisões duráveis
- Regras do clube: Fila Única só de manhã. Dias úteis das 6h30 às 12h, quadras 1–9. Fins de semana e feriados das 7h30 às 14h, quadras 1–7, última entrada às 13h. Tempo de quadra: 1h nos dias úteis; no fim de semana, 1h simples e 1h30 duplas. Das 12h às 18h vale a ordem de chegada (sem estimativa; a tela mostra só a ocupação). À noite, reserva pelo Meu Harmonia. Quadra interditada (chuva ou raios) fica fora da estimativa.
- Entrar na fila exige presença física: o app nunca coloca ninguém na fila. O responsável registra; os associados só consultam.
- Limitações conhecidas da regra (em `rules.py`): reserva futura não bloqueia a quadra que libera antes; restrição de idade (quadra 1 só para adultos, 10–14 anos não jogam com adultos) não modelada; última entrada nos dias úteis assumida às 12h; tolerância de 5 min não modelada.
- Repositório público: nada de nomes ou números de documentos internos, estratégia ou dados pessoais em arquivos versionados. Esse contexto fica em `NOTAS-INTERNAS.md`.
- Regra da fila: o n-ésimo grupo fica com a n-ésima quadra a liberar, e a quadra volta a liberar depois do tempo de jogo daquele grupo (1h ou 1h30). Média não serve, porque o dado de cada quadra é exato. Espera arredondada para cima; quadra atrasada é ocupada a partir de agora; sem estimativa (None) quando a vez cairia depois da última entrada ou todas as quadras da fila estão interditadas.
- Decisões de modelagem a confirmar com a Giu ou o clube: simples ou duplas definido pelo número de pessoas registradas no grupo (2 ou 4); feriados e emendas informados como lista, porque a data sozinha não diz.
- Acesso só para associados, dentro do sistema do clube. As reservas noturnas ficam no app do clube. Blocos noturnos: dias úteis 18h–19h, 19h–20h30 e 20h30–22h; fins de semana 18h–19h30. A integração com o app do clube ainda está em aberto.
- Público mais velho: texto mínimo de cerca de 16px, contraste mínimo de 4,5:1 (medido), status escrito (não só cor), botão Normal/Grande, segue o tema e o tamanho de texto do celular.
- Paleta institucional do site (verde #24563f, creme, terracota), não o azul e ouro do app atual. Fonte Jost, a confirmar.
- Qualquer mudança de aparência ou tipografia precisa de autorização da Giu.
- Linguagem: Python para lógica e backend. Hospedagem proposta para o piloto: Render (app) + Neon (Postgres), ainda não aprovada.
- Nenhuma dependência de produção sem confirmação.

## Idioma
- Conversa, textos da tela e documentos para o clube: português. O clube é tratado no masculino ("o Sociedade", "ao Sociedade Harmonia"), como os associados falam.
- Nomes no código, commits e README técnico: inglês, a partir do backend. `scr/espera.py` fica em português, como registro do aprendizado.
- Glossário (domínio → código):

| Clube | Código |
|---|---|
| fila / lista de espera | `queue` / `waitlist` |
| revezamento | `court_rotation` |
| quadra | `court` |
| grupo (dupla ou quarteto na fila) | `group` |
| responsável | `staff_operator` |
| associado | `member` |
| saída prevista | `expected_exit` |
| tempo de espera | `wait_minutes` |
| aula | `lesson` |
| reserva | `reservation` |

## Convenções
- Commits curtos no imperativo, em branch; push só com autorização.
- Sem segredos no repositório; variáveis em `.env.example`.

## Última verificação (2026-12-11)
- `pytest`: 53 passed (37 regra + 16 API). `ruff check` e `ruff format --check`: sem problemas. Aviso conhecido: o Starlette marca o uso do `httpx` no TestClient como obsoleto; não afeta os testes.
- Ponta a ponta com o servidor real (uvicorn): 401 sem código, 201 ao criar, 422 para grupo de 3, 409 para quadra ocupada, 404 para quadra 10. Telas do associado e do responsável testadas a 390px: login, "Colocar na quadra" tirando o grupo da fila e aviso de interdição.
- Testes de mutação manuais: remover "quadra atrasada é ocupada agora", trocar duplas de fim de semana para 1h e desligar a última entrada fazem falhar exatamente os testes correspondentes.
- Protótipo da fila testado num celular simulado (390px): esperas 5/10/20/30 min e 40 min para quem chega agora; modo claro, modo escuro e letra grande sem estouro de largura; nenhum erro no console.
- Contraste de todos os pares de texto no claro e no escuro: ≥ 4,5:1.

## Próximo passo
- Passo 2 concluído na branch `feat/queue-api` (API, tela do associado ligada à API, painel do responsável, dados em memória).
- Passo 3: banco Postgres (Neon) e deploy (Render), que precisam de contas e OK; login de associado depende da integração com o app do clube.
- Em paralelo: telas da proposta visual (Início, Agendar, Fila) usando `design/sistema/tokens.css`.

## Tooling
- `python3 -m venv` + pip; pytest 9.2.0 e ruff 0.17.7 (desenvolvimento, em `requirements-dev.txt`).
- Playwright (MCP) para capturas de tela e verificação visual.
- `pdftotext` (Homebrew) para ler PDFs.
