# SGFarm

Sistema de gestão de farmácia desenvolvido em Django como trabalho final da disciplina de Linguagem de Programação para Web I (LPW I). O SGFarm controla usuários e permissões, o cadastro de produtos, categorias, fornecedores e clientes, as compras e vendas, e o estoque, com alerta de produtos abaixo do estoque mínimo.

O diagrama de classes está em [docs/diagrama-classes.png](docs/diagrama-classes.png).

## Integrantes

| Integrante | Responsabilidade |
| --- | --- |
| Jeovana Miranda Souza | Produtos, categorias, fornecedores e estoque |
| Daniel Oliveira | Clientes, compras e vendas |
| Lívia Alkimim dos Santos | Usuários e permissões |

## Módulos

| Módulo | Endereço | Observação |
| --- | --- | --- |
| Produtos | `/produtos/` | Pesquisa por nome ou código e filtros de categoria, fornecedor e situação |
| Categorias | `/categorias/` | Pesquisa por nome |
| Fornecedores | `/fornecedores/` | Pesquisa por nome ou CNPJ/CPF |
| Estoque | `/estoque/` | Quantidade atual e mínima, com destaque dos produtos que precisam de reposição |
| Caixa | `/caixa/` | Gastos com fornecedores, faturamento, lucro bruto e saldo, somente para o administrador |

Registros não são apagados quando têm vínculos: inative-os. Inativar, reativar e excluir são permitidos somente ao administrador. O módulo de compras (registrar, consultar e cancelar compras de fornecedores) também é exclusivo do administrador: o funcionário atende no balcão, com cadastros e vendas. Depois do cadastro, a quantidade em estoque de um produto só muda por compras e vendas.

## Ambiente de desenvolvimento

O `uv` gerencia as dependências pelo `trabalhoFinal/pyproject.toml`. O Docker usa as mesmas versões registradas em `trabalhoFinal/uv.lock`.

Se o `.env` ainda não existir, copie `.env.example` para `.env` na raiz do repositório. Gere uma chave com `uv run --project trabalhoFinal python -c 'from secrets import token_urlsafe; print(token_urlsafe(48))'` e preencha `DJANGO_SECRET_KEY`. O `.env` é ignorado pelo Git.

Com o Docker e o Docker Compose disponíveis, execute na raiz do repositório:

```bash
docker compose up --build
```

O Django aguarda o PostgreSQL aceitar conexões e aplica as migrações antes de iniciar. Acesse [http://localhost:8000](http://localhost:8000). As alterações em `trabalhoFinal/` são refletidas automaticamente no servidor de desenvolvimento.

Para criar um usuário para o painel em `/admin/`, execute em outro terminal:

```bash
docker compose exec web uv run --no-sync python manage.py createsuperuser
```

Para executar o mesmo comando com `uv` no seu computador, inicie o banco e entre na pasta do Django:

```bash
docker compose up -d --wait db
cd trabalhoFinal
uv run --locked --env-file ../.env python manage.py migrate
uv run --locked --env-file ../.env python manage.py createsuperuser
```

O Django conecta ao banco `sgfarm` em `127.0.0.1:5433` ao rodar com `uv`, ou em `db:5432` dentro do Compose. O usuário e a senha padrão do PostgreSQL são `admin`. O comando `createsuperuser` solicita credenciais próprias para entrar no painel do Django.

O Compose carrega o `.env` da raiz automaticamente. No comando local, `--env-file ../.env` carrega o mesmo arquivo. Para alterar login e senha em um banco já inicializado, atualize também a conta no PostgreSQL. O volume `postgres_data` preserva os dados após `docker compose down`.

## Usuários de teste

Estas credenciais são apenas para desenvolvimento. O comando recusa execução quando `DEBUG=False`.

| Perfil | Email | Senha | Status |
| --- | --- | --- | --- |
| Admin | `admin@sgfarm.com` | `123456` | Ativo |
| Funcionário | `funcionario@sgfarm.com` | `123456` | Ativo |
| Funcionário inativo (RN10) | `inativo@sgfarm.com` | `123456` | Inativo |

Na raiz do repositório, com o serviço web em execução, crie ou atualize esses usuários com:

```bash
docker compose exec web uv run --no-sync python manage.py criar_usuarios_teste
```

Para rodar localmente, entre em `trabalhoFinal` e use `uv run --locked --env-file ../.env python manage.py criar_usuarios_teste`. O comando é idempotente: pode ser executado novamente sem duplicar usuários. A tentativa de login do funcionário inativo deve retornar a mensagem genérica **“Credenciais inválidas.”**

## Povoamento do banco (demonstração)

O comando `povoar` cria usuários, categorias, fornecedores, produtos, clientes e cerca de seis meses de compras e vendas, registradas pelos próprios métodos de negócio. Assim, estoque, custo médio e caixa ficam consistentes. Ele só roda com `DEBUG=True` e recusa um banco que já tenha produtos ou vendas, a menos que se use `--limpar`, que apaga cadastros e movimentações antes de povoar (os usuários são mantidos e atualizados).

```bash
docker compose exec web uv run --no-sync python manage.py povoar            # banco vazio
docker compose exec web uv run --no-sync python manage.py povoar --limpar   # recria os dados
```

Opções: `--dias` (padrão 180), `--clientes` (padrão 80), `--usuarios` (padrão 7), `--produtos` (padrão 63; acima disso são criadas versões genéricas e similares), `--fornecedores` (padrão 12) e `--semente` (padrão 2026, para repetir os mesmos dados). Exemplo: `povoar --usuarios 50 --produtos 75 --fornecedores 20 --clientes 150`.

| Perfil | Email | Senha |
| --- | --- | --- |
| Admin | `daniel@gmail.com`, `mariana@gmail.com` | `admin` |
| Funcionário | `carlos@gmail.com`, `juliana@gmail.com`, `rafael@gmail.com`, `beatriz@gmail.com` | `admin` |
| Funcionário inativo | `lucas@gmail.com` | `admin` |

## Vendas no balcão e desconto de cliente cadastrado

A venda é feita no balcão ao consumidor final: o cliente é opcional. Quando a venda é para um cliente cadastrado, ela recebe o desconto definido em `vendas.models.DESCONTO_CLIENTE_CADASTRADO` (5%). O percentual é gravado na venda, para preservar o histórico, e o desconto e o total continuam sempre calculados. As vendas anteriores a esta regra ficam com 0% de desconto.

## Cadastro rápido nas telas de compra, venda e produto

Os campos de fornecedor, cliente, produto e categoria oferecem a opção **“+ Cadastrar novo…”**. Ela abre a tela de cadastro e, ao salvar, volta para a tela de origem com o que já tinha sido preenchido e com o novo registro selecionado (`core/cadastro_rapido.py` e `core/static/core/js/cadastro_rapido.js`).

## Integração do caixa com compras e vendas

O caixa não recebe lançamentos manuais: cada compra e cada venda registradas no sistema devem gerar um lançamento em `caixa.models.MovimentacaoCaixa`, na mesma transação da operação. Os lançamentos não podem ser alterados nem excluídos.

```python
from django.db import transaction
from caixa.models import MovimentacaoCaixa

with transaction.atomic():
    # ... salva a compra e chama produto.adicionarEstoque(...) para cada item
    MovimentacaoCaixa.registrar_compra(compra, valor=total_pago)

with transaction.atomic():
    # ... salva a venda e chama produto.removerEstoque(...) para cada item
    MovimentacaoCaixa.registrar_venda(venda, valor=total_vendido, custo=custo_dos_itens_vendidos)
```

- `valor` é o total da operação e precisa ser maior que zero.
- `custo` é o custo de aquisição dos produtos efetivamente vendidos. O lucro bruto é calculado como faturamento menos esse custo, e não como faturamento menos o total gasto em compras.
- Cada compra ou venda só pode ser lançada uma vez.

## Ambiente virtual com pip (sem Docker para o Django)

Use esta opção se preferir não usar o `uv`. É necessário o Python 3.14 e o PostgreSQL do Compose. Na raiz do repositório, com o `.env` preenchido:

```bash
docker compose up -d --wait db
cd trabalhoFinal
python3.14 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
set -a; . ../.env; set +a          # carrega as variáveis do .env no terminal
python manage.py migrate
python manage.py criar_usuarios_teste
python manage.py runserver
```

Acesse [http://localhost:8000](http://localhost:8000) e entre com um dos usuários de teste. O `requirements.txt` é gerado a partir do `uv.lock` com `uv export --locked --format requirements-txt --no-hashes --no-dev --no-emit-project -o requirements.txt`; atualize-o sempre que mudar as dependências.

## Testes

Com o ambiente ativo, dentro de `trabalhoFinal`:

```bash
python manage.py test
python manage.py check
python manage.py makemigrations --check --dry-run
```

Com Docker: `docker compose exec web uv run --no-sync python manage.py test`.

