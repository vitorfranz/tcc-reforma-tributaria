import argparse
import datetime as dt
import os
import random
import re
import sys
from decimal import ROUND_HALF_UP, Decimal

from faker import Faker

BANCO = os.getenv("DB_PRE", "fiscal_pre_reforma")
VOLUME = {
    "empresa": 1,
    "produto": 100,
    "servico": 30,
    "cliente": 200,
    "nota_fiscal": 500,
    "item_nota_fiscal": 1500,
    "apuracao_icms": 12,
    "apuracao_pis_cofins": 12,
}
ORDEM_TABELAS = list(VOLUME)  # ordem de inserção respeitando as FKs
ICMS_INTERNO = {
    "AC": 19, "AL": 19, "AM": 20, "AP": 18, "BA": 20.5, "CE": 20, "DF": 20,
    "ES": 17, "GO": 19, "MA": 23, "MG": 18, "MS": 17, "MT": 17, "PA": 19,
    "PB": 20, "PE": 20.5, "PI": 22.5, "PR": 19.5, "RJ": 20, "RN": 20,
    "RO": 19.5, "RR": 20, "RS": 17, "SC": 17, "SE": 19, "SP": 18, "TO": 20,
}
# Resolução do Senado nº 22/1989: saídas do Sul/Sudeste (exceto ES) para
# Norte, Nordeste, Centro-Oeste e ES usam 7%; demais operações interestaduais, 12%.
SUL_SUDESTE_SEM_ES = {"SP", "RJ", "MG", "PR", "SC", "RS"}

# Códigos IBGE das UFs (dois primeiros dígitos da chave de acesso da NF-e)
CODIGO_UF = {
    "RO": 11, "AC": 12, "AM": 13, "RR": 14, "PA": 15, "AP": 16, "TO": 17,
    "MA": 21, "PI": 22, "CE": 23, "RN": 24, "PB": 25, "PE": 26, "AL": 27,
    "SE": 28, "BA": 29, "MG": 31, "ES": 32, "RJ": 33, "SP": 35, "PR": 41,
    "SC": 42, "RS": 43, "MS": 50, "MT": 51, "GO": 52, "DF": 53,
}

# Capitais: garantem cidade coerente com a UF e diversidade de destinos
CAPITAIS = {
    "AC": "Rio Branco", "AL": "Maceió", "AM": "Manaus", "AP": "Macapá",
    "BA": "Salvador", "CE": "Fortaleza", "DF": "Brasília", "ES": "Vitória",
    "GO": "Goiânia", "MA": "São Luís", "MG": "Belo Horizonte",
    "MS": "Campo Grande", "MT": "Cuiabá", "PA": "Belém", "PB": "João Pessoa",
    "PE": "Recife", "PI": "Teresina", "PR": "Curitiba", "RJ": "Rio de Janeiro",
    "RN": "Natal", "RO": "Porto Velho", "RR": "Boa Vista", "RS": "Porto Alegre",
    "SC": "Florianópolis", "SE": "Aracaju", "SP": "São Paulo", "TO": "Palmas",
}

# Lucro Real: PIS e COFINS não cumulativos (Leis 10.637/2002 e 10.833/2003)
REGIME_EMPRESA = "LUCRO_REAL"
ALIQ_PIS = Decimal("1.65")
ALIQ_COFINS = Decimal("7.60")

# Famílias de produtos: (NCM, descrição, unidade, IPI %, faixa de preço)
# Alíquotas de IPI são referência simplificada da TIPI; confira a TIPI vigente.
FAMILIAS_PRODUTO = [
    ("84713012", "Notebook",                  "UN", 0,    (2500, 7000)),
    ("84716053", "Mouse óptico",              "UN", 0,    (30, 200)),
    ("84716052", "Teclado USB",               "UN", 0,    (60, 400)),
    ("85176277", "Roteador Wi-Fi",            "UN", 9.75, (150, 900)),
    ("85285200", "Monitor LED 24 pol.",       "UN", 9.75, (700, 1800)),
    ("85044010", "Fonte de alimentação",      "UN", 9.75, (80, 450)),
    ("94033000", "Mesa de escritório",        "UN", 0,    (400, 1500)),
    ("94013000", "Cadeira giratória",         "UN", 0,    (350, 2000)),
    ("48025610", "Papel sulfite A4 (resma)",  "PCT", 0,   (22, 35)),
    ("96081000", "Caneta esferográfica (cx)", "CX", 9.75, (25, 60)),
    ("39241000", "Pote plástico",             "UN", 6.5,  (8, 40)),
    ("22021000", "Água mineral com gás 500ml","UN", 0,    (2, 5)),
    ("22030000", "Cerveja lata 350ml",        "UN", 3.9,  (3, 9)),
    ("33049910", "Creme hidratante",          "UN", 14.3, (15, 90)),
    ("34011190", "Sabonete em barra",         "UN", 0,    (2, 8)),
    ("87120010", "Bicicleta",                 "UN", 6.5,  (900, 4000)),
    ("40111000", "Pneu aro 14",               "UN", 9.75, (280, 600)),
    ("73181500", "Parafuso de aço (cento)",   "CT", 3.25, (10, 45)),
    ("84145110", "Ventilador de mesa",        "UN", 6.5,  (100, 350)),
    ("85166000", "Forno elétrico",            "UN", 3.25, (300, 1200)),
]
MARCAS = ["Alfa", "Boreal", "Cruzeiro", "Delta", "Estrela", "Fênix", "Guará", "Horizonte"]

# Serviços: (código LC 116/2003, descrição, unidade, faixa de preço)
FAMILIAS_SERVICO = [
    ("1.03", "Processamento e armazenamento de dados", "MES", (300, 3000)),
    ("1.05", "Licenciamento de software",               "MES", (100, 2500)),
    ("1.07", "Suporte técnico em informática",          "H",   (90, 250)),
    ("1.08", "Manutenção de páginas eletrônicas",       "MES", (200, 1500)),
    ("7.10", "Limpeza e conservação de imóveis",        "MES", (900, 6000)),
    ("8.02", "Treinamento profissional",                "H",   (120, 400)),
    ("11.02", "Vigilância e segurança",                 "MES", (3000, 15000)),
    ("14.01", "Manutenção de máquinas e equipamentos",  "UN",  (150, 1200)),
    ("17.01", "Consultoria empresarial",                "H",   (180, 600)),
    ("17.19", "Serviços de contabilidade",              "MES", (800, 5000)),
]
ALIQUOTAS_ISS = [Decimal(x) for x in ("2.00", "3.00", "5.00")]

DOIS = Decimal("0.01")
QUATRO = Decimal("0.0001")


def r2(v) -> Decimal:
    return Decimal(v).quantize(DOIS, rounding=ROUND_HALF_UP)


def r4(v) -> Decimal:
    return Decimal(v).quantize(QUATRO, rounding=ROUND_HALF_UP)


def so_digitos(s: str) -> str:
    return re.sub(r"\D", "", s)


def aliquota_icms(uf_origem: str, uf_destino: str) -> Decimal:
    if uf_origem == uf_destino:
        return Decimal(str(ICMS_INTERNO[uf_origem]))
    if uf_origem in SUL_SUDESTE_SEM_ES and uf_destino not in SUL_SUDESTE_SEM_ES:
        return Decimal("7")
    return Decimal("12")


def chave_acesso(uf: str, emissao: dt.datetime, cnpj: str, serie: int,
                 numero: int, codigo: int) -> str:
    """Chave de 44 dígitos da NF-e (modelo 55) com dígito verificador módulo 11."""
    base = (f"{CODIGO_UF[uf]:02d}{emissao:%y%m}{cnpj}55{serie:03d}"
            f"{numero:09d}1{codigo:08d}")
    soma, peso = 0, 2
    for d in reversed(base):
        soma += int(d) * peso
        peso = 2 if peso == 9 else peso + 1
    dv = 11 - soma % 11
    return base + str(0 if dv >= 10 else dv)

def gerar_dados(seed: int, ano: int) -> dict[str, list[dict]]:
    fake = Faker("pt_BR")
    fake.seed_instance(seed)
    rnd = random.Random(seed)
    criado = dt.datetime(ano, 1, 1, 8, 0, 0)

    def endereco(uf: str) -> dict:
        return {
            "cep": so_digitos(fake.postcode()),
            "logradouro": fake.street_name()[:200],
            "numero": str(fake.building_number())[:10],
            "complemento": rnd.choice([None, None, None, "Sala 2", "Bloco B", "Apto 101"]),
            "bairro": fake.bairro()[:100],
            "cidade": CAPITAIS[uf],
            "uf": uf,
        }

    # ---- EMPRESA (1)
    uf_empresa = "SC"
    cnpj_empresa = so_digitos(fake.unique.cnpj())
    empresa = [{
        "id_empresa": 1,
        "cnpj": cnpj_empresa,
        "razao_social": fake.company()[:150],
        "nome_fantasia": fake.company()[:150],
        "regime_tributario": REGIME_EMPRESA,
        "inscricao_estadual": str(rnd.randint(10**8, 10**9 - 1)),
        "inscricao_municipal": str(rnd.randint(10**5, 10**7 - 1)),
        **endereco(uf_empresa),
        "ativo": 1,
        "criado_em": criado,
    }]

    # ---- PRODUTO (100)
    produtos = []
    for i in range(1, VOLUME["produto"] + 1):
        ncm, desc, un, ipi, (pmin, pmax) = FAMILIAS_PRODUTO[(i - 1) % len(FAMILIAS_PRODUTO)]
        venda = r2(rnd.uniform(pmin, pmax))
        produtos.append({
            "id_produto": i,
            "codigo_interno": f"PRD-{i:05d}",
            "descricao": f"{desc} {rnd.choice(MARCAS)} {rnd.randint(100, 999)}",
            "ncm": ncm,
            "cest": None,
            "unidade_medida": un,
            "preco_custo": r4(venda * Decimal(str(rnd.uniform(0.45, 0.75)))),
            "preco_venda": r4(venda),
            "aliquota_ipi": r4(ipi),
            "ativo": 1,
            "criado_em": criado,
        })

    # ---- SERVICO (30)
    servicos = []
    for i in range(1, VOLUME["servico"] + 1):
        cod, desc, un, (pmin, pmax) = FAMILIAS_SERVICO[(i - 1) % len(FAMILIAS_SERVICO)]
        servicos.append({
            "id_servico": i,
            "codigo_interno": f"SRV-{i:04d}",
            "descricao": f"{desc} — pacote {rnd.choice(['básico', 'padrão', 'avançado'])}",
            "codigo_lc116": cod,
            "unidade_medida": un,
            "preco_unitario": r4(rnd.uniform(pmin, pmax)),
            "aliquota_iss": rnd.choice(ALIQUOTAS_ISS),
            "ativo": 1,
            "criado_em": criado,
        })

    # ---- CLIENTE (200): ~45% no estado da empresa, o resto distribuído no país
    clientes = []
    outras_ufs = sorted(u for u in CAPITAIS if u != uf_empresa)
    for i in range(1, VOLUME["cliente"] + 1):
        uf = uf_empresa if rnd.random() < 0.45 else rnd.choice(outras_ufs)
        pj = rnd.random() < 0.35
        clientes.append({
            "id_cliente": i,
            "tipo_pessoa": "J" if pj else "F",
            "cpf_cnpj": so_digitos(fake.unique.cnpj() if pj else fake.unique.cpf()),
            "nome_razao": (fake.company() if pj else fake.name())[:150],
            "inscricao_estadual": str(rnd.randint(10**8, 10**9 - 1)) if pj else None,
            # PJ com IE pode ser contribuinte (revenda) ou consumidor final
            "consumidor_final": 0 if pj and rnd.random() < 0.6 else 1,
            **endereco(uf),
            "ativo": 1,
            "criado_em": criado,
        })

    # ---- NOTA_FISCAL (500) e ITEM_NOTA_FISCAL (1.500)
    # Distribui 1.500 itens em 500 notas (média 3, entre 1 e 6 itens por nota)
    qtd_itens = [3] * VOLUME["nota_fiscal"]
    for _ in range(600):
        a, b = rnd.randrange(len(qtd_itens)), rnd.randrange(len(qtd_itens))
        if qtd_itens[a] > 1 and qtd_itens[b] < 6:
            qtd_itens[a] -= 1
            qtd_itens[b] += 1

    # Datas de emissão espalhadas pelos 12 meses, em ordem cronológica
    inicio = dt.datetime(ano, 1, 2, 8, 0)
    fim = dt.datetime(ano, 12, 30, 18, 0)
    segundos = int((fim - inicio).total_seconds())
    emissoes = sorted(inicio + dt.timedelta(seconds=rnd.randrange(segundos))
                      for _ in range(VOLUME["nota_fiscal"]))

    notas, itens = [], []
    id_item = 0
    for n_id, (emissao, n_itens) in enumerate(zip(emissoes, qtd_itens), start=1):
        cliente = rnd.choice(clientes)
        de_servico = rnd.random() < 0.2  # 20% notas de serviço, 80% de mercadoria
        aliq_icms = aliquota_icms(uf_empresa, cliente["uf"])

        tot = {k: Decimal("0") for k in (
            "produtos", "servicos", "desconto", "ipi", "pis", "cofins", "icms", "iss")}

        escolhidos = rnd.sample(servicos if de_servico else produtos, n_itens)
        for n_item, ref in enumerate(escolhidos, start=1):
            id_item += 1
            if de_servico:
                qtd = Decimal(rnd.randint(1, 40))
                unit = ref["preco_unitario"]
            else:
                qtd = Decimal(rnd.randint(1, 20))
                unit = ref["preco_venda"]

            bruto = r2(qtd * unit)
            desconto = r2(bruto * Decimal(rnd.choice([0, 0, 0, 2, 5, 10])) / 100)
            liquido = bruto - desconto

            item = {
                "id_item": id_item,
                "id_nota_fiscal": n_id,
                "numero_item": n_item,
                "id_produto": None if de_servico else ref["id_produto"],
                "id_servico": ref["id_servico"] if de_servico else None,
                "descricao_item": ref["descricao"],
                "quantidade": r4(qtd),
                "valor_unitario": r4(unit),
                "valor_desconto": desconto,
                "valor_total": liquido,
                "cst_icms": "041", "aliquota_icms": Decimal("0"),  # 041 = não tributada (serviço)
                "valor_icms": Decimal("0"), "base_calculo_icms": Decimal("0"),
                "cst_ipi": None, "aliquota_ipi": Decimal("0"), "valor_ipi": Decimal("0"),
                "aliquota_iss": Decimal("0"), "valor_iss": Decimal("0"),
            }

            if de_servico:
                item["aliquota_iss"] = ref["aliquota_iss"]
                item["valor_iss"] = r2(liquido * ref["aliquota_iss"] / 100)
                base_pis_cofins = liquido
            else:
                aliq_ipi = ref["aliquota_ipi"]
                valor_ipi = r2(liquido * aliq_ipi / 100)
                # IPI integra a base do ICMS quando o destinatário é consumidor final
                base_icms = liquido + (valor_ipi if cliente["consumidor_final"] else 0)
                valor_icms = r2(base_icms * aliq_icms / 100)
                item.update({
                    "cst_icms": "000",
                    "aliquota_icms": r4(aliq_icms),
                    "base_calculo_icms": r2(base_icms),
                    "valor_icms": valor_icms,
                    "cst_ipi": "50" if aliq_ipi > 0 else "51",
                    "aliquota_ipi": r4(aliq_ipi),
                    "valor_ipi": valor_ipi,
                })
                # ICMS excluído da base de PIS/COFINS (STF, Tema 69)
                base_pis_cofins = liquido - valor_icms

            item.update({
                "cst_pis": "01", "aliquota_pis": r4(ALIQ_PIS),
                "valor_pis": r2(base_pis_cofins * ALIQ_PIS / 100),
                "cst_cofins": "01", "aliquota_cofins": r4(ALIQ_COFINS),
                "valor_cofins": r2(base_pis_cofins * ALIQ_COFINS / 100),
            })
            itens.append(item)

            tot["servicos" if de_servico else "produtos"] += bruto
            tot["desconto"] += desconto
            for k in ("ipi", "pis", "cofins", "icms", "iss"):
                tot[k] += item[f"valor_{k}"]

        status = "CANCELADA" if rnd.random() < 0.02 else "AUTORIZADA"
        notas.append({
            "id_nota_fiscal": n_id,
            "id_empresa": 1,
            "id_cliente": cliente["id_cliente"],
            "numero_nfe": n_id,
            "serie": 1,
            "chave_acesso": chave_acesso(uf_empresa, emissao, cnpj_empresa, 1, n_id,
                                         rnd.randint(10**7, 10**8 - 1)),
            "data_emissao": emissao,
            "data_saida": None if de_servico else emissao + dt.timedelta(hours=rnd.randint(1, 48)),
            "natureza_operacao": "Prestação de serviço" if de_servico else "Venda de mercadoria",
            "tipo_operacao": "SAIDA",
            "finalidade": "NORMAL",
            "valor_produtos": tot["produtos"],
            "valor_servicos": tot["servicos"],
            "valor_frete": Decimal("0"),
            "valor_seguro": Decimal("0"),
            "valor_desconto": tot["desconto"],
            "valor_ipi": tot["ipi"],
            "valor_pis": tot["pis"],
            "valor_cofins": tot["cofins"],
            "valor_icms": tot["icms"],
            "valor_iss": tot["iss"],
            # Total da NF-e: mercadorias + serviços - desconto + IPI (ICMS, PIS e COFINS são "por dentro")
            "valor_total": tot["produtos"] + tot["servicos"] - tot["desconto"] + tot["ipi"],
            "status": status,
            "criado_em": emissao,
        })

    # ---- APURAÇÕES MENSAIS (12 + 12), somente notas autorizadas
    apur_icms, apur_pc = [], []
    saldo_credor = Decimal("0")
    for mes in range(1, 13):
        comp = f"{ano}{mes:02d}"
        ids_mes = {n["id_nota_fiscal"] for n in notas
                   if n["status"] == "AUTORIZADA" and n["data_emissao"].month == mes}
        itens_mes = [i for i in itens if i["id_nota_fiscal"] in ids_mes]
        status = "FECHADA" if mes == 12 else "TRANSMITIDA"

        # ICMS: créditos simulam as entradas (compras) do mês
        debitos = sum((n["valor_icms"] for n in notas if n["id_nota_fiscal"] in ids_mes), Decimal("0"))
        creditos = r2(debitos * Decimal(str(rnd.uniform(0.35, 0.75))))
        saldo = debitos - creditos - saldo_credor
        apur_icms.append({
            "id_apuracao": mes, "id_empresa": 1, "competencia": comp,
            "debitos": debitos, "creditos": creditos,
            "saldo_anterior": saldo_credor, "saldo_periodo": saldo,
            "valor_recolher": max(saldo, Decimal("0")),
            "status": status, "criado_em": dt.datetime(ano, mes, 28, 10, 0),
        })
        saldo_credor = max(-saldo, Decimal("0"))

        # PIS/COFINS não cumulativos: base = receita líquida - ICMS destacado
        base = sum((i["valor_total"] - i["valor_icms"] for i in itens_mes), Decimal("0"))
        valor_pis = sum((i["valor_pis"] for i in itens_mes), Decimal("0"))
        valor_cofins = sum((i["valor_cofins"] for i in itens_mes), Decimal("0"))
        fator = Decimal(str(rnd.uniform(0.30, 0.60)))
        apur_pc.append({
            "id_apuracao": mes, "id_empresa": 1, "competencia": comp,
            "base_pis": base, "valor_pis": valor_pis, "credito_pis": r2(valor_pis * fator),
            "base_cofins": base, "valor_cofins": valor_cofins,
            "credito_cofins": r2(valor_cofins * fator),
            "status": status, "criado_em": dt.datetime(ano, mes, 28, 10, 0),
        })

    return {
        "empresa": empresa, "produto": produtos, "servico": servicos,
        "cliente": clientes, "nota_fiscal": notas, "item_nota_fiscal": itens,
        "apuracao_icms": apur_icms, "apuracao_pis_cofins": apur_pc,
    }


def conectar(banco: str | None = None):
    import mysql.connector
    for v in ("DB_USER", "DB_PASSWORD"):
        if not os.getenv(v):
            sys.exit(f"Defina a variável de ambiente {v}.")
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.environ["DB_USER"], password=os.environ["DB_PASSWORD"],
        database=banco,
    )


def tabelas_existentes(conn) -> set[str]:
    cur = conn.cursor()
    cur.execute("SELECT TABLE_NAME FROM information_schema.TABLES WHERE TABLE_SCHEMA = %s", (BANCO,))
    return {r[0].decode() if isinstance(r[0], bytes) else r[0] for r in cur.fetchall()}


def inserir(conn, dados: dict, recriar: bool) -> None:
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM empresa")
    if cur.fetchone()[0] > 0:
        if not recriar:
            sys.exit(f"A base {BANCO} já tem dados. Use --recriar para apagar e popular de novo.")
        cur.execute("SET FOREIGN_KEY_CHECKS = 0")
        for tabela in reversed(ORDEM_TABELAS):
            cur.execute(f"TRUNCATE TABLE {tabela}")
        cur.execute("SET FOREIGN_KEY_CHECKS = 1")

    try:  # autocommit desligado: tudo entra numa única transação
        for tabela in ORDEM_TABELAS:
            regs = dados[tabela]
            cols = list(regs[0])
            sql = (f"INSERT INTO {tabela} ({', '.join(cols)}) "
                   f"VALUES ({', '.join(['%s'] * len(cols))})")
            cur.executemany(sql, [tuple(r[c] for c in cols) for r in regs])
        conn.commit()
    except Exception:
        conn.rollback()
        raise


def main() -> int:
    p = argparse.ArgumentParser(description="Popula a base pré-reforma (Quadro 11).")
    p.add_argument("--seed", type=int, default=2026, help="semente dos dados (padrão 2026)")
    p.add_argument("--ano", type=int, default=2025, help="ano das notas e apurações (padrão 2025)")
    p.add_argument("--recriar", action="store_true", help="apaga os dados existentes antes")
    args = p.parse_args()

    conn = conectar(BANCO)
    try:
        faltando = set(ORDEM_TABELAS) - tabelas_existentes(conn)
        if faltando:
            sys.exit(f"Tabelas ausentes em {BANCO}: {', '.join(sorted(faltando))}. "
                     "Rode a migração V1 no Flyway antes.")

        dados = gerar_dados(args.seed, args.ano)
        inserir(conn, dados, args.recriar)

        print(f"Base {BANCO} populada (seed={args.seed}, ano={args.ano}):")
        cur = conn.cursor()
        for tabela in ORDEM_TABELAS:
            cur.execute(f"SELECT COUNT(*) FROM {tabela}")
            print(f"  {tabela:<22} {cur.fetchone()[0]:>6}")
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
