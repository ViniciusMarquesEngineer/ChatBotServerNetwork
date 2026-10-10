# Chat — Servidor

Servidor TCP do Projeto 1 (Redes de Computadores). Cuida do registro e login, roteia
mensagens em tempo real, mantém presença e "digitando…" e guarda no MySQL a fila de
mensagens para quem está offline. **Não tem interface gráfica.**

## Como executar (passo a passo)

### 1. Instalar os requisitos
- **Python 3.10 ou mais novo** (https://www.python.org/downloads/). No Windows, marque
  *Add python.exe to PATH* durante a instalação.
- **MySQL Community Server** (https://dev.mysql.com/downloads/mysql/). Durante a instalação:
  - defina uma **senha para o usuário `root`** e anote-a (você vai usá-la no passo 4);
  - deixe o MySQL iniciar como **serviço** do Windows;
  - na tela de *Sample databases* **não** crie nenhum (o chat cria o próprio banco);
  - na tela *Apply Configuration* clique em **Execute** e depois em **Finish**.
- Confirme que o MySQL está rodando: `Win + R` → `services.msc` → o serviço **MySQL80**
  deve estar como *Em execução*.

### 2. Instalar a dependência do projeto
Abra um terminal na pasta `servidor` (a que contém `principal.py`) e rode:

```bash
pip install -r requirements.txt
```

### 3. Ter certeza de que a porta 5000 está livre
O servidor escuta na porta `5000`. Se ela estiver ocupada por outro programa, defina outra
com `CHAT_PORTA` (passo 4) e use a mesma porta no cliente.

### 4. Informar a senha do MySQL e iniciar o servidor
O servidor lê a configuração de **variáveis de ambiente**. Elas só valem no terminal (ou na
configuração do PyCharm) em que foram definidas, então defina e execute **no mesmo lugar**.

**PowerShell (Windows)**
```powershell
cd "C:\caminho\para\servidor"
$env:CHAT_BD_USUARIO="root"
$env:CHAT_BD_SENHA="a_senha_do_root"
python principal.py
```

**CMD (Windows)** — sem aspas nos valores
```bat
cd C:\caminho\para\servidor
set CHAT_BD_USUARIO=root
set CHAT_BD_SENHA=a_senha_do_root
python principal.py
```

**Linux / macOS**
```bash
cd /caminho/para/servidor
export CHAT_BD_USUARIO=root
export CHAT_BD_SENHA=a_senha_do_root
python3 principal.py
```

**PyCharm**
1. Clique com o botão direito em `principal.py` → **Run 'principal'** (cria a configuração
   com o caminho certo).
2. Clique no nome da configuração, ao lado do ▶ → **Edit Configurations...**
3. Confira que **Script path** termina em `principal.py` e que **Working directory** é a
   pasta `servidor`.
4. Em **Environment variables**, escreva (sem aspas):
   `CHAT_BD_USUARIO=root;CHAT_BD_SENHA=a_senha_do_root`
5. **Apply** → **OK** → ▶.

### 5. Conferir que deu certo
Devem aparecer estas linhas no terminal (as linhas `INFO mysql.connector` são só
informativas):

```
... Banco 'chat' pronto
... Servidor escutando em 0.0.0.0:5000
```

Na primeira execução o servidor cria sozinho o banco `chat` e as tabelas (`esquema.sql`),
então o usuário do MySQL precisa ter permissão de `CREATE`. **Deixe essa janela aberta
enquanto usa o chat**; para parar, `Ctrl+C`.

### Problemas comuns

| Mensagem | Causa e solução |
|---|---|
| `Errno 10061` / `Can't connect to MySQL server` | O MySQL não está rodando (ou não está instalado). Inicie o serviço em `services.msc`. |
| `1045 Access denied ... (using password: NO)` | A senha **não chegou** ao programa: as variáveis foram definidas em outro terminal ou na configuração errada do PyCharm. Defina e execute no mesmo lugar. |
| `1045 Access denied ... (using password: YES)` | A senha chegou, mas está errada. Teste-a no *MySQL Command Line Client*. |
| `can't find '__main__' module in '...\\servidor'` | O Python foi mandado rodar a **pasta**. Rode o arquivo `principal.py` (no PyCharm, **Script path** deve terminar em `principal.py`). |
| `ModuleNotFoundError: No module named 'mysql'` | Falta o passo 2: `pip install -r requirements.txt`. |
| `Address already in use` / `WinError 10048` | A porta 5000 está ocupada. Use `CHAT_PORTA` com outro número. |

### Variáveis de configuração

| Variável | Padrão | Para quê |
|---|---|---|
| `CHAT_HOST` | `0.0.0.0` | Interface onde o servidor escuta |
| `CHAT_PORTA` | `5000` | Porta TCP |
| `CHAT_BD_HOST` / `CHAT_BD_PORTA` | `127.0.0.1` / `3306` | Onde está o MySQL |
| `CHAT_BD_USUARIO` / `CHAT_BD_SENHA` | `root` / vazio | Credenciais do MySQL |
| `CHAT_BD_NOME` | `chat` | Nome do banco |

> **Não escreva a senha dentro do código** (por exemplo em `configuracao.py`): o repositório
> é compartilhado e a senha ficaria no histórico do Git. Use sempre as variáveis de ambiente.

Depois de iniciar o servidor, abra o cliente (veja o README do repositório do cliente).

## Arquitetura

Duas camadas, como na seção 7.1 da especificação. As dependências vão **só de cima para baixo**:
o serviço usa a rede e a persistência; elas não conhecem o serviço, nem uma à outra.

```
┌─────────────────────────── DOMÍNIO ────────────────────────────┐
│ Serviço: contas, autenticação, roteamento, presença, fila       │
│          offline  (dominio/)                                    │
└───────────────┬──────────────────────────────┬──────────────────┘
                │ usa                          │ usa
┌───────────────▼─────────── INFRAESTRUTURA ───▼──────────────────┐
│ Rede e protocolo               │ Persistência                    │
│ sockets, uma thread por cliente│ usuários e mensagens pendentes  │
│ (infraestrutura/rede/)         │ (infraestrutura/persistencia/)  │
└────────────────────────────────┴─────────────────────────────────┘
```

```
servidor/
├── principal.py                      # monta as peças e liga tudo
├── esquema.sql                       # tabelas do MySQL
└── chat_servidor/
    ├── configuracao.py               # lê as variáveis CHAT_*
    ├── dominio/                      # AS REGRAS (o "backend" lógico)
    │   ├── servico_chat.py           # login, roteamento, presença, digitação, fila offline
    │   ├── servico_contas.py         # registro e autenticação
    │   └── senhas.py                 # hash PBKDF2 das senhas
    └── infraestrutura/
        ├── rede/                     # fala TCP, não conhece regras nem banco
        │   ├── protocolo.py          # formato dos pacotes (único lugar!)
        │   ├── conexao_cliente.py    # thread que atende UM cliente
        │   └── servidor_tcp.py       # thread de escuta: aceita conexões
        └── persistencia/             # fala SQL, não conhece rede nem regras
            ├── banco_de_dados.py     # conexão/pool do MySQL e criação das tabelas
            ├── repositorio_usuarios.py
            └── repositorio_mensagens.py
```

**Onde fica cada coisa?** O *banco de dados* (o MySQL em si) roda fora do código;
o que está em `persistencia/` é o código que conversa com ele. O *backend* é o servidor
inteiro: as regras ficam em `dominio/`, e `rede/` e `persistencia/` são as duas pontas
de que as regras dependem.

**Como a rede chega ao serviço sem importá-lo?** O `principal.py` entrega ao `ServidorTCP`
dois callbacks do serviço (`tratar_pacote` e `ao_desconectar`). A rede só chama esses
callbacks; quem decide o que fazer é o serviço.

### Concorrência

- 1 thread de **escuta** aceita conexões (`servidor_tcp.py`).
- 1 thread **por cliente** lê o socket dele (`conexao_cliente.py`); escritas no socket
  usam uma trava, então duas threads nunca se misturam no mesmo cliente.
- O serviço protege a tabela de "quem está online" com uma trava. Ela também garante que
  "entregar na hora ou guardar na fila" nunca corra junto com o login de quem reconecta
  (senão uma mensagem poderia ficar presa na fila).

## Protocolo

Cada pacote é um JSON em uma linha: `{"tipo": "...", "dados": {...}}`. Definido em
`protocolo.py` (o cliente tem uma cópia idêntica).

| Evento | Quem envia | Dados |
|---|---|---|
| `registro` | Cliente | `usuario`, `senha` |
| `resposta_registro` | Servidor | `sucesso`, `mensagem` |
| `pedido_acesso` | Cliente | `usuario`, `senha` |
| `resposta_acesso` | Servidor | `sucesso`, `mensagem` |
| `lista_contatos` | Servidor | `contatos`: lista de `{usuario, online}` |
| `mensagem` | Cliente | `remetente`, `destinatario`, `timestamp`, `texto` |
| `entrega_mensagem` | Servidor | o mesmo pacote, ao destinatário |
| `inicio_digitacao` / `fim_digitacao` | Cliente | `destinatario` |
| `aviso_digitacao` | Servidor | `usuario`, `digitando` |
| `mudanca_presenca` | Servidor | `usuario`, `online` |
| `fila_offline` | Servidor | `mensagens`: lista de pacotes de mensagem |
| `erro` | Servidor | `mensagem` (extra, para falhas gerais) |

`timestamp` = milissegundos desde 1970.

## Decisões de projeto

- **Senhas** nunca ficam em texto puro: sal aleatório + PBKDF2-SHA256.
- O **remetente** de cada mensagem vem da sessão autenticada, não do pacote — ninguém
  consegue se passar por outro usuário.
- A fila offline só é **apagada depois** que o envio ao cliente deu certo.
- Um mesmo usuário só pode estar online em um lugar por vez.
- Erros de conexão: a thread do cliente captura a queda, remove o usuário dos online e
  avisa os demais; um erro inesperado ao tratar um pacote é registrado no log e não
  derruba o servidor.
