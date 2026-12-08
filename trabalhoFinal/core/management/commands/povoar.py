"""Povoa o banco com dados de demonstração coerentes entre si.

Uso:
    python manage.py povoar            # banco sem produtos cadastrados
    python manage.py povoar --limpar   # apaga cadastros e movimentações antes
    python manage.py povoar --se-vazio # povoa só se o banco estiver vazio (usado no Docker)

Usuários: um único administrador, admin@sgfarm.com, e funcionários
<nome>@gmail.com (ex.: carlos@gmail.com), todos com a senha "admin". Outros
perfis de Admin que existirem são removidos (com --limpar, que apaga o histórico deles).

As compras e vendas são registradas pelos métodos de negócio
(`Compra.registrarCompra` e `Venda.registrarVenda`), dia a dia, nos últimos
meses. Assim o estoque, o custo médio e o caixa ficam consistentes, como se o
sistema tivesse sido usado de verdade.
"""

import random
from datetime import datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from caixa.models import MovimentacaoCaixa
from clientes.models import Cliente
from compras.models import Compra, ItemCompra
from fornecedores.models import Fornecedor
from produtos.models import Categoria, Produto
from usuarios.models import Admin, Funcionario
from usuarios.permissions import EMAIL_ADMIN, SENHA_ADMIN_PADRAO
from vendas.models import ItemVenda, Venda

SENHA = "admin"
CENTAVO = Decimal("0.01")

# Funcionários fixos: (nome, ativo). O e-mail é <primeiro nome>@gmail.com.
# O administrador é único (EMAIL_ADMIN) e não entra nesta lista.
USUARIOS = (
    ("Daniel Oliveira", True),
    ("Mariana Costa", True),
    ("Carlos Souza", True),
    ("Juliana Santos", True),
    ("Rafael Lima", True),
    ("Beatriz Almeida", True),
    ("Lucas Pereira", False),
)

CATEGORIAS = {
    "Analgésicos e antitérmicos": "Alívio de dores e febre.",
    "Antialérgicos": "Tratamento de alergias e rinites.",
    "Antibióticos": "Venda com retenção de receita.",
    "Anti-inflamatórios": "Tratamento de inflamações e dores musculares.",
    "Gastrointestinais": "Antiácidos, antieméticos e protetores gástricos.",
    "Vitaminas e suplementos": "Complementos vitamínicos e minerais.",
    "Dermocosméticos": "Cuidados com a pele.",
    "Higiene pessoal": "Higiene bucal, corporal e íntima.",
    "Infantil": "Produtos para bebês e crianças.",
    "Primeiros socorros": "Curativos, antissépticos e materiais.",
    "Cardiovasculares": "Uso contínuo, com receita.",
    "Antigripais": "Sintomas de gripes e resfriados.",
}

# (nome, cidade/endereço)
FORNECEDORES = (
    ("Distribuidora Bahia Farma", "Av. Tancredo Neves, 1500, Salvador - BA"),
    ("Medfarma Distribuidora", "Rua Chile, 220, Salvador - BA"),
    ("Profarma Nordeste", "Av. Luís Viana Filho, 8000, Salvador - BA"),
    ("Santa Cruz Medicamentos", "Rod. BR-324, km 12, Simões Filho - BA"),
    ("Panpharma Distribuidora", "Av. Getúlio Vargas, 900, Feira de Santana - BA"),
    ("Dermaclin Cosméticos", "Rua do Comércio, 45, Senhor do Bonfim - BA"),
    ("Higiplus Atacado", "Av. ACM, 3200, Salvador - BA"),
    ("Vita Suplementos Ltda.", "Rua das Palmeiras, 77, Juazeiro - BA"),
    ("Baby Care Distribuidora", "Rua Sete de Setembro, 310, Vitória da Conquista - BA"),
    ("Cirúrgica São Francisco", "Av. Presidente Dutra, 560, Petrolina - PE"),
    ("Genéricos do Brasil", "Rua Barão de Cotegipe, 18, Senhor do Bonfim - BA"),
    ("Nordeste Hospitalar", "Av. Paralela, 4100, Salvador - BA"),
)

# (nome, categoria, preço de venda, estoque mínimo, índice do fornecedor)
PRODUTOS = (
    ("Dipirona Sódica 500mg 10 comprimidos", "Analgésicos e antitérmicos", "6.90", 30, 0),
    ("Dipirona Gotas 500mg/ml 20ml", "Analgésicos e antitérmicos", "8.49", 20, 0),
    ("Paracetamol 750mg 20 comprimidos", "Analgésicos e antitérmicos", "12.90", 30, 10),
    ("Paracetamol Gotas 200mg/ml 15ml", "Analgésicos e antitérmicos", "9.80", 15, 10),
    ("Ácido Acetilsalicílico 500mg 20 comprimidos", "Analgésicos e antitérmicos", "7.50", 15, 1),
    ("Dorflex 36 comprimidos", "Analgésicos e antitérmicos", "24.90", 20, 2),
    ("Neosaldina 30 drágeas", "Analgésicos e antitérmicos", "27.50", 12, 2),
    ("Loratadina 10mg 12 comprimidos", "Antialérgicos", "14.90", 15, 10),
    ("Desloratadina 5mg 10 comprimidos", "Antialérgicos", "29.90", 10, 3),
    ("Allegra 120mg 10 comprimidos", "Antialérgicos", "42.90", 8, 3),
    ("Dexclorfeniramina Xarope 120ml", "Antialérgicos", "16.40", 8, 1),
    ("Amoxicilina 500mg 21 cápsulas", "Antibióticos", "32.90", 10, 4),
    ("Azitromicina 500mg 3 comprimidos", "Antibióticos", "26.80", 10, 4),
    ("Cefalexina 500mg 8 cápsulas", "Antibióticos", "24.50", 8, 10),
    ("Ciprofloxacino 500mg 14 comprimidos", "Antibióticos", "38.70", 6, 11),
    ("Ibuprofeno 600mg 20 comprimidos", "Anti-inflamatórios", "18.90", 20, 10),
    ("Nimesulida 100mg 12 comprimidos", "Anti-inflamatórios", "11.50", 20, 10),
    ("Diclofenaco Potássico 50mg 20 comprimidos", "Anti-inflamatórios", "13.90", 15, 0),
    ("Cataflam Emulgel 60g", "Anti-inflamatórios", "39.90", 8, 2),
    ("Omeprazol 20mg 28 cápsulas", "Gastrointestinais", "19.90", 20, 10),
    ("Pantoprazol 40mg 28 comprimidos", "Gastrointestinais", "34.90", 10, 4),
    ("Buscopan Composto 20 comprimidos", "Gastrointestinais", "22.90", 15, 2),
    ("Eno Sal de Frutas 5g 2 envelopes", "Gastrointestinais", "4.50", 40, 6),
    ("Dramin B6 10 comprimidos", "Gastrointestinais", "15.90", 10, 1),
    ("Simeticona 75mg/ml Gotas 10ml", "Gastrointestinais", "11.90", 10, 0),
    ("Vitamina C 1g 10 comprimidos efervescentes", "Vitaminas e suplementos", "17.90", 20, 7),
    ("Vitamina D3 2000UI 30 cápsulas", "Vitaminas e suplementos", "39.90", 10, 7),
    ("Complexo B 30 drágeas", "Vitaminas e suplementos", "14.50", 10, 7),
    ("Ômega 3 1000mg 60 cápsulas", "Vitaminas e suplementos", "49.90", 8, 7),
    ("Polivitamínico A-Z 30 comprimidos", "Vitaminas e suplementos", "44.90", 8, 7),
    ("Sulfato Ferroso 40mg 30 comprimidos", "Vitaminas e suplementos", "9.90", 10, 10),
    ("Protetor Solar FPS 50 200ml", "Dermocosméticos", "69.90", 8, 5),
    ("Hidratante Corporal 400ml", "Dermocosméticos", "34.90", 8, 5),
    ("Sabonete Facial Antioleosidade 150ml", "Dermocosméticos", "42.90", 6, 5),
    ("Creme para Assaduras 45g", "Dermocosméticos", "21.90", 10, 8),
    ("Creme Dental 90g", "Higiene pessoal", "5.90", 40, 6),
    ("Escova Dental Macia", "Higiene pessoal", "8.90", 30, 6),
    ("Fio Dental 50m", "Higiene pessoal", "7.40", 20, 6),
    ("Enxaguante Bucal 500ml", "Higiene pessoal", "19.90", 15, 6),
    ("Desodorante Aerosol 150ml", "Higiene pessoal", "16.90", 20, 6),
    ("Absorvente com Abas 16 unidades", "Higiene pessoal", "12.90", 20, 6),
    ("Álcool em Gel 70% 500ml", "Higiene pessoal", "14.90", 15, 6),
    ("Fralda Infantil M 30 unidades", "Infantil", "54.90", 10, 8),
    ("Fralda Infantil G 28 unidades", "Infantil", "54.90", 10, 8),
    ("Lenço Umedecido 50 unidades", "Infantil", "11.90", 20, 8),
    ("Soro Fisiológico 0,9% 500ml", "Infantil", "8.90", 20, 9),
    ("Paracetamol Infantil Suspensão 60ml", "Infantil", "13.90", 10, 10),
    ("Curativo Adesivo 40 unidades", "Primeiros socorros", "9.90", 20, 9),
    ("Gaze Estéril 10 unidades", "Primeiros socorros", "6.50", 20, 9),
    ("Esparadrapo 10cm x 4,5m", "Primeiros socorros", "10.90", 10, 9),
    ("Água Oxigenada 10 volumes 100ml", "Primeiros socorros", "4.90", 15, 9),
    ("Álcool 70% Líquido 1L", "Primeiros socorros", "12.50", 15, 9),
    ("Termômetro Digital", "Primeiros socorros", "24.90", 5, 11),
    ("Losartana Potássica 50mg 30 comprimidos", "Cardiovasculares", "15.90", 25, 10),
    ("Atenolol 25mg 30 comprimidos", "Cardiovasculares", "9.90", 15, 10),
    ("Sinvastatina 20mg 30 comprimidos", "Cardiovasculares", "18.90", 15, 10),
    ("Hidroclorotiazida 25mg 30 comprimidos", "Cardiovasculares", "7.90", 15, 10),
    ("AAS Infantil 100mg 30 comprimidos", "Cardiovasculares", "6.90", 15, 1),
    ("Benegrip 20 comprimidos", "Antigripais", "19.90", 15, 3),
    ("Cimegripe 20 cápsulas", "Antigripais", "18.50", 15, 3),
    ("Xarope Expectorante 120ml", "Antigripais", "24.90", 10, 1),
    ("Pastilha para Garganta 12 unidades", "Antigripais", "11.90", 15, 3),
    ("Descongestionante Nasal 15ml", "Antigripais", "13.90", 12, 1),
)

PRENOMES = (
    "Ana", "Bruno", "Camila", "Diego", "Eduarda", "Felipe", "Gabriela", "Henrique", "Isabela",
    "João", "Karina", "Leonardo", "Larissa", "Marcos", "Natália", "Otávio", "Patrícia", "Pedro",
    "Renata", "Samuel", "Tatiane", "Thiago", "Vanessa", "Vinícius", "Yasmin", "Antônio",
    "Fernanda", "Gustavo", "Helena", "Igor", "Letícia", "Matheus", "Priscila", "Rodrigo", "Sabrina",
)
SOBRENOMES = (
    "Silva", "Santos", "Oliveira", "Souza", "Rodrigues", "Ferreira", "Alves", "Pereira", "Lima",
    "Gomes", "Costa", "Ribeiro", "Martins", "Carvalho", "Araújo", "Barbosa", "Rocha", "Nascimento",
)
# Combinados para gerar fornecedores além da lista fixa (--fornecedores).
TIPOS_FORNECEDOR = ("Distribuidora", "Comercial Farmacêutica", "Atacado", "Drogaria Distribuidora")
REGIOES = (
    "Vale do São Francisco", "Chapada Diamantina", "Recôncavo", "Sertão", "Litoral Norte",
    "Piemonte", "Jacobina", "Sul Baiano", "Oeste Baiano", "Sisal", "Itapicuru", "Paraguaçu",
)
CIDADES = ("Senhor do Bonfim", "Juazeiro", "Feira de Santana", "Salvador", "Jacobina", "Petrolina")

RUAS = (
    "Rua do Rosário", "Av. Antônio Carlos Magalhães", "Rua da Conceição", "Travessa São José",
    "Rua Coronel Cabral", "Av. Jorge Amado", "Rua das Mangueiras", "Rua Rui Barbosa",
)


def _sem_acento(texto):
    tabela = str.maketrans("áàâãéêíóôõúüç", "aaaaeeiooouuc")
    return texto.lower().translate(tabela)


def gerar_cpf(rng):
    while True:
        digitos = [rng.randint(0, 9) for _ in range(9)]
        if len(set(digitos)) > 1:
            break
    for posicao in (9, 10):
        soma = sum(d * p for d, p in zip(digitos, range(posicao + 1, 1, -1)))
        digito = soma * 10 % 11
        digitos.append(0 if digito == 10 else digito)
    return "".join(map(str, digitos))


def gerar_cnpj(rng):
    digitos = [rng.randint(0, 9) for _ in range(8)] + [0, 0, 0, 1]
    pesos = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    for _ in range(2):
        resto = sum(d * p for d, p in zip(digitos, pesos[-len(digitos):])) % 11
        digitos.append(0 if resto < 2 else 11 - resto)
        pesos = [6] + pesos
    return "".join(map(str, digitos))


def gerar_telefone(rng):
    return f"(7{rng.randint(1, 7)}) 9{rng.randint(8000, 9999)}-{rng.randint(0, 9999):04d}"


class Command(BaseCommand):
    help = "Povoa o banco com usuários, cadastros e meses de compras e vendas de demonstração."

    def add_arguments(self, parser):
        parser.add_argument(
            "--limpar",
            action="store_true",
            help="Apaga produtos, categorias, fornecedores, clientes, compras, vendas e caixa antes.",
        )
        parser.add_argument(
            "--se-vazio",
            action="store_true",
            help="Povoa somente se o banco ainda não tiver produtos nem vendas; senão, não faz nada.",
        )
        parser.add_argument("--dias", type=int, default=180, help="Dias de movimentação (padrão: 180).")
        parser.add_argument("--clientes", type=int, default=80, help="Clientes cadastrados (padrão: 80).")
        parser.add_argument(
            "--usuarios",
            type=int,
            default=len(USUARIOS),
            help=f"Funcionários, além do administrador único (padrão: {len(USUARIOS)}).",
        )
        parser.add_argument(
            "--produtos", type=int, default=len(PRODUTOS), help=f"Produtos (padrão: {len(PRODUTOS)})."
        )
        parser.add_argument(
            "--fornecedores",
            type=int,
            default=len(FORNECEDORES),
            help=f"Fornecedores (padrão: {len(FORNECEDORES)}).",
        )
        parser.add_argument("--semente", type=int, default=2026, help="Semente aleatória (padrão: 2026).")

    def handle(self, *args, **opcoes):
        tem_dados = Produto.objects.exists() or Venda.objects.exists()
        if opcoes["se_vazio"]:
            # Na inicialização automática, nunca impede o servidor de subir.
            if tem_dados:
                self.stdout.write("Banco já povoado: nada a fazer.")
                return
            if not settings.DEBUG:
                self.stdout.write("DEBUG=False: povoamento automático ignorado.")
                return
            opcoes["limpar"] = False
        if not settings.DEBUG:
            raise CommandError("Este comando só pode ser executado com DEBUG=True.")
        for opcao in ("dias", "clientes", "usuarios", "produtos", "fornecedores"):
            if opcoes[opcao] < 1:
                raise CommandError(f"Informe --{opcao} maior que zero.")
        if not opcoes["limpar"] and tem_dados:
            raise CommandError(
                "O banco já tem cadastros. Use --limpar para apagá-los e povoar novamente."
            )

        self.rng = random.Random(opcoes["semente"])
        with transaction.atomic():
            if opcoes["limpar"]:
                self._limpar()
            self.admin = self._admin_unico()
            self.usuarios = [self.admin] + self._usuarios(opcoes["usuarios"])
            self.categorias = self._categorias()
            self.fornecedores = self._fornecedores(opcoes["fornecedores"])
            self.produtos = self._produtos(opcoes["produtos"])
            self.clientes = self._clientes(opcoes["clientes"])
            compras, vendas, canceladas = self._movimentar(opcoes["dias"])
            self._inativar_alguns()

        self.stdout.write(self.style.SUCCESS("Banco povoado com sucesso."))
        self.stdout.write(
            f"  {len(self.usuarios)} usuários · {len(self.categorias)} categorias · "
            f"{len(self.fornecedores)} fornecedores · {len(self.produtos)} produtos · "
            f"{len(self.clientes)} clientes\n"
            f"  {compras} compras · {vendas} vendas ({canceladas} canceladas) em {opcoes['dias']} dias"
        )
        self.stdout.write(
            f"  Acesso: {EMAIL_ADMIN} (único Admin) ou carlos@gmail.com (Funcionário), senha: admin"
        )

    # Cadastros -----------------------------------------------------------------

    def _limpar(self):
        MovimentacaoCaixa.objects.all().delete()  # QuerySet.delete não passa pelo bloqueio do model
        ItemVenda.objects.all().delete()
        Venda.objects.all().delete()
        ItemCompra.objects.all().delete()
        Compra.objects.all().delete()
        Produto.objects.all().delete()
        Categoria.objects.all().delete()
        Fornecedor.objects.all().delete()
        Cliente.objects.all().delete()
        self.stdout.write("Cadastros e movimentações anteriores apagados.")

    def _admin_unico(self):
        """Garante o administrador único e remove qualquer outro perfil de Admin."""
        outros = Admin.objects.exclude(email=EMAIL_ADMIN)
        if Venda.objects.filter(usuario__in=outros).exists() or Compra.objects.filter(usuario__in=outros).exists():
            raise CommandError(
                "Há outros administradores com vendas ou compras registradas. Use --limpar para recriar os dados."
            )
        removidos = [a.email for a in outros]
        outros.delete()  # apaga também o registro em Usuario (herança multi-tabela)
        if removidos:
            self.stdout.write(f"Perfis de Admin removidos: {', '.join(removidos)}.")
        admin = Admin.objects.filter(email=EMAIL_ADMIN).first() or Admin(
            email=EMAIL_ADMIN, nome="Administrador", cpf=gerar_cpf(self.rng)
        )
        admin.status = True
        admin.senha = SENHA_ADMIN_PADRAO  # Usuario.save() guarda somente o hash
        admin.save()
        return admin

    def _lista_usuarios(self, quantidade):
        """Os funcionários fixos e, se pedido, outros gerados (alguns inativos)."""
        lista = [(nome, ativo, _sem_acento(nome.split()[0])) for nome, ativo in USUARIOS[:quantidade]]
        usados = {apelido for *_, apelido in lista} | {EMAIL_ADMIN.split("@")[0]}
        while len(lista) < quantidade:
            prenome, sobrenome = self.rng.choice(PRENOMES), self.rng.choice(SOBRENOMES)
            for apelido in (_sem_acento(prenome), _sem_acento(prenome + sobrenome)):
                if apelido not in usados:
                    break
            else:
                continue
            usados.add(apelido)
            lista.append((f"{prenome} {sobrenome}", self.rng.random() > 0.1, apelido))
        return lista

    def _usuarios(self, quantidade):
        usuarios = []
        for nome, ativo, apelido in self._lista_usuarios(quantidade):
            email = f"{apelido}@gmail.com"
            usuario = Funcionario.objects.filter(email=email).first() or Funcionario(email=email)
            usuario.nome = nome
            usuario.status = ativo
            usuario.senha = SENHA  # Usuario.save() guarda somente o hash
            if not usuario.cpf:
                usuario.cpf = gerar_cpf(self.rng)
            usuario.save()
            usuarios.append(usuario)
        return usuarios

    def _categorias(self):
        return {
            nome: Categoria.objects.create(nome=nome, descricao=descricao)
            for nome, descricao in CATEGORIAS.items()
        }

    def _lista_fornecedores(self, quantidade):
        lista, nomes = list(FORNECEDORES[:quantidade]), {nome for nome, _ in FORNECEDORES}
        while len(lista) < quantidade:
            nome = f"{self.rng.choice(TIPOS_FORNECEDOR)} {self.rng.choice(REGIOES)}"
            if nome in nomes:
                continue
            nomes.add(nome)
            endereco = f"{self.rng.choice(RUAS)}, {self.rng.randint(1, 2000)}, {self.rng.choice(CIDADES)} - BA"
            lista.append((nome, endereco))
        return lista

    def _fornecedores(self, quantidade):
        fornecedores = []
        for nome, endereco in self._lista_fornecedores(quantidade):
            dominio = "".join(c for c in _sem_acento(nome) if c.isalnum())
            fornecedor = Fornecedor(
                nome=nome,
                cnpj_cpf=gerar_cnpj(self.rng),
                telefone=gerar_telefone(self.rng),
                email=f"{dominio}@gmail.com",
                endereco=endereco,
            )
            fornecedor.full_clean()
            fornecedor.save()
            fornecedores.append(fornecedor)
        return fornecedores

    def _lista_produtos(self, quantidade):
        """Os produtos fixos e, além deles, versões genéricas e similares mais baratas."""
        lista = list(PRODUTOS[:quantidade])
        variacoes = (("Genérico", Decimal("0.72")), ("Similar", Decimal("0.85")))
        rodada = 0
        while len(lista) < quantidade:
            sufixo, fator = variacoes[rodada // len(PRODUTOS) % len(variacoes)]
            nome, categoria, preco, minimo, _ = PRODUTOS[rodada % len(PRODUTOS)]
            if rodada >= len(PRODUTOS) * len(variacoes):
                sufixo = f"{sufixo} {rodada // (len(PRODUTOS) * len(variacoes)) + 1}"
            preco = str((Decimal(preco) * fator).quantize(CENTAVO, rounding=ROUND_HALF_UP))
            # As variações vêm dos fornecedores além dos fixos, quando houver.
            fornecedor = len(FORNECEDORES) + rodada if len(self.fornecedores) > len(FORNECEDORES) else 10
            lista.append((f"{nome} {sufixo}", categoria, preco, max(minimo // 2, 5), fornecedor))
            rodada += 1
        return lista

    def _produtos(self, quantidade):
        produtos = []
        lista = self._lista_produtos(quantidade)
        for indice, (nome, categoria, preco, minimo, fornecedor) in enumerate(lista, start=1):
            produto = Produto(
                nome=nome,
                codigo=f"789{indice:010d}",
                descricao=f"{nome}. Produto de demonstração.",
                preco_venda=Decimal(preco),
                quantidade_estoque=0,  # o estoque entra pelas compras
                estoque_minimo=minimo,
                categoria=self.categorias[categoria],
                fornecedor=self._fornecedor_por_indice(fornecedor),
            )
            produto.full_clean()
            produto.save()
            # Margem de 35% a 55% sobre o custo, e popularidade variada.
            produto.custo = (produto.preco_venda / Decimal(str(self.rng.uniform(1.35, 1.55)))).quantize(
                CENTAVO, rounding=ROUND_HALF_UP
            )
            produto.peso = self.rng.paretovariate(1.6)
            produtos.append(produto)
        return produtos

    def _fornecedor_por_indice(self, indice):
        if indice < len(FORNECEDORES):
            return self.fornecedores[indice % len(self.fornecedores)]
        extras = self.fornecedores[len(FORNECEDORES):]
        return extras[(indice - len(FORNECEDORES)) % len(extras)]

    def _clientes(self, quantidade):
        clientes, emails = [], set()
        while len(clientes) < quantidade:
            prenome = self.rng.choice(PRENOMES)
            sobrenome = self.rng.choice(SOBRENOMES)
            base = _sem_acento(f"{prenome}.{sobrenome}")
            email, sufixo = f"{base}@gmail.com", 2
            while email in emails:
                email, sufixo = f"{base}{sufixo}@gmail.com", sufixo + 1
            emails.add(email)
            cliente = Cliente(
                nome=f"{prenome} {sobrenome}",
                cpf=gerar_cpf(self.rng),
                email=email,
                telefone=gerar_telefone(self.rng),
                endereco=f"{self.rng.choice(RUAS)}, {self.rng.randint(1, 999)}, Senhor do Bonfim - BA",
            )
            try:
                cliente.full_clean()
            except ValidationError:
                continue  # CPF repetido, gera outro
            cliente.save()
            clientes.append(cliente)
        return clientes

    # Movimentações -------------------------------------------------------------

    def _lancar_no_caixa_em(self, origem, registro, data):
        """O caixa registra o momento da operação; aqui ele recebe a data simulada."""
        momento = timezone.make_aware(
            datetime.combine(data, time(self.rng.randint(8, 20), self.rng.randint(0, 59)))
        )
        MovimentacaoCaixa.objects.filter(origem=origem, origem_id=registro.pk).update(data=momento)

    def _comprar(self, fornecedor, produtos, data):
        itens = [
            ItemCompra(
                produto=produto,
                quantidade=max(produto.estoque_minimo * self.rng.randint(2, 3), 10),
                valor_unitario=produto.custo,
            )
            for produto in produtos
        ]
        compra = self.rng.choice(self.compradores).registrarCompra(fornecedor, data, itens)
        self._lancar_no_caixa_em(MovimentacaoCaixa.Origem.COMPRA, compra, data)
        for item in itens:
            item.produto.quantidade_estoque += item.quantidade
        return compra

    def _vender(self, data):
        disponiveis = [p for p in self.produtos if p.quantidade_estoque > 0]
        if not disponiveis:
            return None
        escolhidos = set()
        for _ in range(self.rng.choices((1, 2, 3, 4), weights=(45, 30, 17, 8))[0]):
            escolhidos.add(self.rng.choices(disponiveis, weights=[p.peso for p in disponiveis])[0])
        itens = [
            ItemVenda(produto=p, quantidade=min(p.quantidade_estoque, self.rng.choices((1, 2, 3), (70, 22, 8))[0]))
            for p in escolhidos
        ]
        # Cerca de 40% das vendas são para clientes cadastrados (com desconto).
        cliente = self.rng.choice(self.clientes) if self.rng.random() < 0.4 else None
        venda = Venda.registrarVenda(self.rng.choice(self.ativos), cliente, data, itens)
        self._lancar_no_caixa_em(MovimentacaoCaixa.Origem.VENDA, venda, data)
        for item in itens:
            item.produto.quantidade_estoque -= item.quantidade
        return venda

    def _movimentar(self, dias):
        self.ativos = [u for u in self.usuarios if u.status]
        # Compras são exclusivas do administrador único; as vendas, de qualquer usuário ativo.
        self.compradores = [self.admin]
        hoje = timezone.localdate()
        inicio = hoje - timedelta(days=dias)
        por_fornecedor = {}
        for produto in self.produtos:
            por_fornecedor.setdefault(produto.fornecedor, []).append(produto)

        compras = [
            self._comprar(fornecedor, produtos, inicio) for fornecedor, produtos in por_fornecedor.items()
        ]
        vendas = []
        # Nos últimos dias, os produtos mais procurados de alguns fornecedores ficam sem
        # reposição, para que o alerta de estoque baixo tenha o que mostrar.
        populares = sorted(self.produtos, key=lambda p: p.peso, reverse=True)
        sem_reposicao = set(populares[: max(1, len(self.produtos) // 6)])
        for dia in range(dias + 1):
            data = inicio + timedelta(days=dia)
            final = dias - dia < 45
            for fornecedor, produtos in por_fornecedor.items():
                repor = [
                    p for p in produtos
                    if p.quantidade_estoque <= p.estoque_minimo and not (final and p in sem_reposicao)
                ]
                if repor and self.rng.random() < 0.5:  # a entrega não chega no mesmo dia
                    compras.append(self._comprar(fornecedor, repor, data))
            movimento = (8, 16) if data.weekday() < 5 else (4, 10)
            for _ in range(self.rng.randint(*movimento)):
                venda = self._vender(data)
                if venda:
                    vendas.append(venda)

        canceladas = 0
        for venda in self.rng.sample(vendas, k=len(vendas) // 40):
            venda.cancelar()  # devolve o estoque e estorna o caixa
            self._lancar_no_caixa_em(MovimentacaoCaixa.Origem.ESTORNO_VENDA, venda, venda.data)
            canceladas += 1
        return len(compras), len(vendas), canceladas

    def _inativar_alguns(self):
        for cliente in self.rng.sample(self.clientes, k=max(1, len(self.clientes) // 20)):
            cliente.inativar()
        for produto in self.rng.sample(self.produtos, k=2):
            produto.inativar()
        Categoria.objects.create(nome="Ortopédicos", descricao="Linha descontinuada.", status=False)
