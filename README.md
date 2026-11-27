# Clínica Veterinária em Microsserviços

**Centro Universitário SATC**
**Disciplina:** Arquitetura de Software
**Professora:** Kajiana Nuernberg Sartor Vidotto
**Integrantes:** Davi Steiner Freitas, Elian Dalmolin e Gabriel Dalmolin

Back-end de uma clínica veterinária construído em arquitetura de microsserviços com Python, Flask, Flask-SQLAlchemy e SQLite. São quatro serviços independentes, cada um com sua pasta, sua porta e seu próprio banco, conversando entre si apenas por HTTP/JSON.

---

## 1. Documento de requisitos

### 1.1 Propósito do sistema

Organizar o atendimento de uma clínica veterinária: cadastro dos tutores e de seus animais, cadastro da equipe de veterinários e agendamento das consultas. Ao agendar uma consulta o sistema confere se o pet e o veterinário podem ser atendidos e já lança o valor na conta do tutor. Pagamentos e cancelamentos atualizam esse saldo automaticamente, de forma que a recepção sempre sabe quanto cada tutor deve.

### 1.2 Usuários

- **Recepcionista:** cadastra tutores e pets, agenda, remarca, cancela e registra o pagamento das consultas.
- **Veterinário:** consulta a agenda e marca a consulta como realizada, com observações do atendimento.
- **Administrador da clínica:** mantém o cadastro dos veterinários (especialidade, valor da consulta, se está atendendo) e acompanha o saldo devedor dos tutores.

### 1.3 Requisitos funcionais

| Código | Requisito |
|---|---|
| RF01 | Cadastrar, listar, consultar, alterar e remover tutores. |
| RF02 | Impedir CPF duplicado entre tutores. |
| RF03 | Manter o saldo devedor de cada tutor e o extrato de lançamentos (cobranças, pagamentos e estornos). |
| RF04 | Impedir a remoção de tutor com saldo devedor em aberto. |
| RF05 | Cadastrar, listar, consultar, alterar e remover pets, sempre vinculados a um tutor. |
| RF06 | Ao cadastrar ou transferir um pet, verificar no serviço de tutores se o tutor existe e está ativo. |
| RF07 | Ao consultar um pet, exibir também os dados do tutor responsável. |
| RF08 | Cadastrar, listar, consultar, alterar e remover veterinários, com especialidade e valor da consulta. |
| RF09 | Agendar consulta informando pet, veterinário, data/hora e motivo. |
| RF10 | Ao agendar, verificar se o pet existe e está ativo e se o veterinário existe e está atendendo. |
| RF11 | Impedir dois agendamentos no mesmo horário para o mesmo veterinário ou para o mesmo pet. |
| RF12 | Ao agendar, lançar o valor da consulta no saldo devedor do tutor; se esse lançamento falhar, desfazer o agendamento. |
| RF13 | Remarcar consulta agendada e marcar consulta como realizada. |
| RF14 | Registrar o pagamento de uma consulta, abatendo o valor do saldo do tutor. |
| RF15 | Cancelar uma consulta agendada, estornando o valor no saldo do tutor. |
| RF16 | Se o serviço de tutores estiver fora do ar no pagamento ou cancelamento, guardar o ajuste em uma fila e reenviar automaticamente quando ele voltar. |
| RF17 | Exibir os detalhes da consulta com os dados do pet e do veterinário. |

---

## 2. Descritivo técnico

### 2.1 Microsserviços

| Serviço | Pasta | Porta | Banco | Função |
|---|---|---|---|---|
| Tutores | `servico_tutores` | 5001 | `tutores.db` | Cadastro dos tutores, saldo devedor e extrato de lançamentos. Recebe as alterações de saldo vindas de Consultas. |
| Pets | `servico_pets` | 5002 | `pets.db` | Cadastro dos animais. Guarda apenas o `tutor_id` e consulta Tutores para validar e exibir o responsável. |
| Veterinários | `servico_veterinarios` | 5003 | `veterinarios.db` | Cadastro da equipe, especialidade, valor da consulta e situação (atendendo ou não). |
| Consultas | `servico_consultas` | 5004 | `consultas.db` | Agenda da clínica. Orquestra as integrações: busca o pet, busca o veterinário e altera o saldo do tutor. Mantém também a fila de eventos pendentes. |

Os bancos são criados automaticamente na pasta `instance/` de cada serviço na primeira execução. Tutores, Pets e Veterinários já sobem com dados de exemplo, o que é importante no Render, onde o disco é apagado a cada reinício.

### 2.2 Integrações

```
                 GET /tutores/{id}
   ┌──────────┐ ─────────────────────▶ ┌──────────┐
   │   Pets   │                        │ Tutores  │
   │  :5002   │                        │  :5001   │
   └──────────┘                        └──────────┘
        ▲                                   ▲
        │ GET /pets/{id}                    │ PATCH /tutores/{id}/saldo
        │                                   │
   ┌──────────┐  GET /veterinarios/{id} ┌──────────────┐
   │Consultas │ ──────────────────────▶ │ Veterinários │
   │  :5004   │                         │    :5003     │
   └──────────┘                         └──────────────┘
```

| # | Tipo | Origem → Destino | Quando acontece |
|---|---|---|---|
| 1 | Busca (GET) | Pets → Tutores | Em `GET /pets/{id}` o pet é devolvido junto com os dados do tutor. No cadastro do pet o tutor é validado (precisa existir e estar ativo). |
| 2 | Busca (GET) | Consultas → Pets e Consultas → Veterinários | Em `POST /consultas` o serviço confere se o pet está ativo e se o veterinário está atendendo, e pega o `tutor_id` do pet e o valor da consulta do veterinário. |
| 3 | Alteração (PATCH) | Consultas → Tutores | Ao agendar, o valor é cobrado no saldo do tutor. Ao pagar, o valor é abatido. Ao cancelar, é estornado. |

Regras seguidas em todas as integrações:

- Nenhum serviço acessa o banco de outro. Só se guarda o id do outro serviço (`tutor_id`, `pet_id`, `veterinario_id`), sem chave estrangeira entre bancos.
- Os endereços dos outros serviços vêm de variáveis de ambiente (`TUTORES_URL`, `PETS_URL`, `VETERINARIOS_URL`) com padrão `http://127.0.0.1:<porta>`.
- Toda chamada usa `requests` com tempo limite (`TEMPO_LIMITE`, padrão 5 s). Se o outro serviço não responder, a resposta é um erro 503 com mensagem clara, sem derrubar o programa.

### 2.3 Tratamento de falhas

- **Nova tentativa:** os módulos de integração (`tutores_helper.py` em Pets e `integracao.py` em Consultas) tentam de novo até 3 vezes, com espera crescente, quando há falha de conexão, tempo esgotado ou erro 5xx.
- **Compensação no agendamento:** a consulta é gravada e em seguida o tutor é cobrado. Se a cobrança falhar (Tutores fora do ar ou tutor inativo), a consulta gravada é apagada e o usuário recebe a explicação do motivo.
- **Fila de eventos (comunicação assíncrona):** pagamento e cancelamento geram um evento de ajuste de saldo na tabela `eventos` do serviço de Consultas. O envio é tentado na hora; se Tutores estiver fora, o evento fica `pendente` e uma thread de fundo reenvia a cada 15 s (`INTERVALO_FILA`) até conseguir. Eventos recusados por regra de negócio ficam com status `falhou` e o motivo guardado. A fila pode ser vista em `GET /eventos` e processada na hora em `POST /eventos/processar`.
- **Idempotência:** cada lançamento enviado para Tutores leva uma `referencia` única (código da consulta + tipo). Se a mesma requisição chegar duas vezes por causa de uma nova tentativa, Tutores reconhece a referência e não lança o valor de novo.
- **Degradação na busca:** se Tutores estiver fora quando alguém consulta um pet, o pet é devolvido mesmo assim, com `"tutor": null` e um campo `aviso` explicando o problema.

### 2.4 Observabilidade

Todos os serviços usam o mesmo formato de log:

```
2026-11-27 11:21:06 | INFO    | consultas | Integração -> PATCH http://127.0.0.1:5001/tutores/3/saldo (tentativa 1/3)
2026-11-27 11:21:06 | WARNING | consultas | Compensação executada: consulta 1 desfeita porque a cobrança falhou (...)
2026-11-27 11:21:06 | INFO    | consultas | POST /consultas -> 422 (61.4 ms)
```

Cada requisição recebida é registrada com método, rota, status e tempo de resposta. Chamadas a outros serviços, novas tentativas, compensações e processamento da fila também aparecem no log.

### 2.5 Estrutura do repositório

```
clinica-veterinaria-microsservicos/
├── servico_tutores/        (porta 5001)
│   ├── app.py
│   ├── models.py
│   ├── regras.py
│   └── rotas.py
├── servico_pets/           (porta 5002)
│   ├── app.py
│   ├── models.py
│   ├── regras.py
│   ├── rotas.py
│   └── tutores_helper.py
├── servico_veterinarios/   (porta 5003)
│   ├── app.py
│   ├── models.py
│   ├── regras.py
│   └── rotas.py
├── servico_consultas/      (porta 5004)
│   ├── app.py
│   ├── models.py
│   ├── regras.py
│   ├── rotas.py
│   ├── integracao.py
│   ├── pets_helper.py
│   ├── veterinarios_helper.py
│   ├── tutores_helper.py
│   └── fila.py
├── thunder/                (coleção e ambientes do Thunder Client)
├── render.yaml
├── requirements.txt
└── README.md
```

Cada serviço também tem um `requirements.txt` próprio, usado pelo Render.

### 2.6 Endpoints

**Tutores (5001)**

| Método | Rota | Descrição |
|---|---|---|
| GET | `/tutores` | Lista tutores (filtro `?ativo=true`) |
| GET | `/tutores/{id}` | Consulta um tutor |
| POST | `/tutores` | Cadastra (`nome`, `cpf`, `telefone`, `email`) |
| PUT | `/tutores/{id}` | Altera dados ou ativa/desativa |
| DELETE | `/tutores/{id}` | Remove (somente sem saldo devedor) |
| PATCH | `/tutores/{id}/saldo` | Lança valor no saldo (`valor`, `descricao`, `referencia`) |
| GET | `/tutores/{id}/lancamentos` | Extrato do tutor |

**Pets (5002)**

| Método | Rota | Descrição |
|---|---|---|
| GET | `/pets` | Lista pets (filtros `?tutor_id=` e `?ativo=`) |
| GET | `/pets/{id}` | Pet com os dados do tutor (`?incluir_tutor=false` devolve só o pet) |
| POST | `/pets` | Cadastra (`nome`, `especie`, `tutor_id`, `raca`, `data_nascimento`, `peso_kg`) |
| PUT | `/pets/{id}` | Altera |
| DELETE | `/pets/{id}` | Remove |

Espécies aceitas: cachorro, gato, ave, roedor, réptil, outro.

**Veterinários (5003)**

| Método | Rota | Descrição |
|---|---|---|
| GET | `/veterinarios` | Lista (filtros `?ativo=` e `?especialidade=`) |
| GET | `/veterinarios/{id}` | Consulta um veterinário |
| POST | `/veterinarios` | Cadastra (`nome`, `crmv`, `especialidade`, `valor_consulta`) |
| PUT | `/veterinarios/{id}` | Altera |
| DELETE | `/veterinarios/{id}` | Remove |

**Consultas (5004)**

| Método | Rota | Descrição |
|---|---|---|
| GET | `/consultas` | Lista (filtros `?status=`, `?pet_id=`, `?tutor_id=`, `?veterinario_id=`) |
| GET | `/consultas/{id}` | Consulta com dados do pet e do veterinário |
| POST | `/consultas` | Agenda (`pet_id`, `veterinario_id`, `data_hora` no formato `AAAA-MM-DDTHH:MM`, `motivo`) |
| PUT | `/consultas/{id}` | Remarca ou altera motivo/observações (somente agendadas) |
| PATCH | `/consultas/{id}/realizar` | Marca como realizada |
| PATCH | `/consultas/{id}/pagar` | Registra pagamento e abate o saldo do tutor |
| PATCH | `/consultas/{id}/cancelar` | Cancela e estorna o saldo do tutor |
| GET | `/eventos` | Lista a fila de eventos (filtro `?status=pendente`) |
| POST | `/eventos/processar` | Reprocessa os eventos pendentes na hora |

Todos os serviços respondem `GET /health`.

Ciclo de vida da consulta: `agendada` → `realizada` → `paga`, ou `agendada` → `paga`, ou `agendada` → `cancelada`.

---

## 3. Como executar

Pré-requisito: Python 3.10 ou superior.

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Abra quatro terminais no VS Code (com o ambiente virtual ativo) e rode um serviço em cada:

```bash
cd servico_tutores && python app.py
cd servico_pets && python app.py
cd servico_veterinarios && python app.py
cd servico_consultas && python app.py
```

Variáveis de ambiente opcionais:

| Variável | Padrão | Uso |
|---|---|---|
| `PORT` | 5001 a 5004 | Porta do serviço |
| `TUTORES_URL` | `http://127.0.0.1:5001` | Endereço do serviço de tutores |
| `PETS_URL` | `http://127.0.0.1:5002` | Endereço do serviço de pets |
| `VETERINARIOS_URL` | `http://127.0.0.1:5003` | Endereço do serviço de veterinários |
| `TEMPO_LIMITE` | 5 | Tempo limite, em segundos, das chamadas entre serviços |
| `TENTATIVAS` | 3 | Quantidade de tentativas por chamada |
| `INTERVALO_FILA` | 15 | Intervalo, em segundos, do processamento da fila |
| `BANCO_URL` | `sqlite:///<servico>.db` | Caminho do banco SQLite |

## 4. Como testar (Thunder Client)

1. No Thunder Client, importe `thunder/thunder-collection_Clinica.json` em **Collections → Import**.
2. Em **Env → Import**, importe `thunder/thunder-environment_Local.json` (ou o de Render) e marque-o como ativo.
3. Rode as pastas na ordem em que aparecem. A pasta **4 - Integrações** demonstra as duas buscas, a alteração de saldo, a compensação e o conflito de horário.

Para ver a fila assíncrona funcionando: pare o serviço de tutores, pague ou cancele uma consulta (a resposta mostra `"saldo_tutor": "pendente na fila"`), suba o serviço de tutores de novo e, em alguns segundos, `GET /eventos` mostra o evento como `processado`.

## 5. Publicação no Render

O arquivo `render.yaml` descreve os quatro serviços (Blueprint). Também é possível criar cada um manualmente como **Web Service**:

- **Root Directory:** a pasta do serviço (ex.: `servico_pets`)
- **Build Command:** `pip install -r requirements.txt`
- **Start Command:** `gunicorn app:app --workers 1 --threads 4 --bind 0.0.0.0:$PORT`

Depois de criados, preencha nas variáveis de ambiente de Pets e de Consultas as URLs públicas dos outros serviços (ex.: `TUTORES_URL=https://clinica-tutores.onrender.com`) e atualize o ambiente Render do Thunder Client com essas mesmas URLs. No plano gratuito os serviços hibernam, então antes de demonstrar acesse o `/health` de cada um para acordá-los. Por isso `TEMPO_LIMITE` está em 30 s no `render.yaml`.
