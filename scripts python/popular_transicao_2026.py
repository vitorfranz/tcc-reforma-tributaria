import argparse
import csv
import datetime as dt
import json
import random
import sys
import urllib.request
from decimal import Decimal
from pathlib import Path

import popular_pre_reforma as base
from popular_pre_reforma import r2, r4, aliquota_icms, chave_acesso, conectar

PRE = "fiscal_pre_reforma"
POS = "fiscal_pos_reforma"
ANO = 2026
ZERO = Decimal("0")

# Alíquotas de teste de 2026 (LC 214/2025): CBS 0,9% e IBS 0,1% (estadual)
ALIQ_CBS = Decimal("0.9000")
ALIQ_IBS_UF = Decimal("0.1000")
ALIQ_IBS_MUN = Decimal("0.0000")
VIGENCIA = (dt.date(2026, 1, 1), dt.date(2026, 12, 31))

N_SAIDAS, N_ENTRADAS = 400, 100
ITENS_ENTRADA = 3                  # 100 entradas x 3 itens = 300 créditos (Quadro 11)
TOTAL_ITENS = 1500
N_SPLIT = 250

# NCMs de bebidas alcoólicas: sujeitas ao Imposto Seletivo (LC 214/2025).
# O IS só começa em 2027 e a alíquota depende de lei ordinária: aliquota_is = 0.
NCM_SUJEITO_IS = {"22030000"}

INSTITUICOES = ["Banco Alfa S.A.", "Banco Boreal S.A.", "Cooperativa Cruzeiro",
                "Instituição de Pagamento Delta"]

COLS_NOTA = ["id_nota_fiscal", "id_empresa", "id_cliente", "numero_nfe", "serie",
             "chave_acesso", "data_emissao", "data_saida", "natureza_operacao",
             "tipo_operacao", "finalidade", "valor_produtos", "valor_servicos",
             "valor_frete", "valor_seguro", "valor_desconto", "valor_ipi", "valor_pis",
             "valor_cofins", "valor_icms", "valor_iss", "valor_total", "status", "criado_em"]
COLS_NOTA_V2 = ["regime_aplicado", "ano_competencia", "valor_ibs", "valor_cbs", "valor_is"]

COLS_ITEM = ["id_item", "id_nota_fiscal", "numero_item", "id_produto", "id_servico",
             "descricao_item", "quantidade", "valor_unitario", "valor_desconto",
             "valor_total", "cst_icms", "aliquota_icms", "valor_icms", "base_calculo_icms",
             "cst_ipi", "aliquota_ipi", "valor_ipi", "cst_pis", "aliquota_pis", "valor_pis",
             "cst_cofins", "aliquota_cofins", "valor_cofins", "aliquota_iss", "valor_iss"]
COLS_ITEM_V2 = ["codigo_class_trib", "cst_ibs", "aliquota_ibs_estado",
                "aliquota_ibs_municipio", "aliquota_ibs_total", "valor_ibs",
                "base_calculo_ibs", "codigo_ibge_destino", "aliquota_cbs", "valor_cbs",
                "base_calculo_cbs", "sujeito_is", "aliquota_is", "valor_is"]

COLS_AP_ICMS = ["id_apuracao", "id_empresa", "competencia", "debitos", "creditos",
                "saldo_anterior", "saldo_periodo", "valor_recolher", "status", "criado_em"]
COLS_AP_PC = ["id_apuracao", "id_empresa", "competencia", "base_pis", "valor_pis",
              "credito_pis", "base_cofins", "valor_cofins", "credito_cofins", "status",
              "criado_em"]



# Utilidades de banco
def consulta(conn, sql, params=None) -> list[dict]:
    cur = conn.cursor(dictionary=True)
    cur.execute(sql, params)
    return cur.fetchall()


def escalar(conn, sql, params=None):
    cur = conn.cursor()
    cur.execute(sql, params)
    return cur.fetchone()[0]


def inserir(conn, tabela: str, cols: list[str], linhas: list[dict], ignorar=False) -> None:
    if not linhas:
        return
    sql = (f"INSERT {'IGNORE ' if ignorar else ''}INTO {tabela} ({', '.join(cols)}) "
           f"VALUES ({', '.join(['%s'] * len(cols))})")
    conn.cursor().executemany(sql, [tuple(l[c] for c in cols) for l in linhas])


def inserir_ou_atualizar(conn, tabela: str, linhas: list[dict], chave: str) -> None:
    cols = list(linhas[0])
    atualiza = ", ".join(f"{c} = VALUES({c})" for c in cols if c != chave)
    sql = (f"INSERT INTO {tabela} ({', '.join(cols)}) VALUES ({', '.join(['%s'] * len(cols))}) "
           f"ON DUPLICATE KEY UPDATE {atualiza}")
    conn.cursor().executemany(sql, [tuple(l[c] for c in cols) for l in linhas])


def tamanho_coluna(conn, tabela: str, coluna: str) -> int:
    return escalar(conn, "SELECT CHARACTER_MAXIMUM_LENGTH FROM information_schema.COLUMNS "
                         "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = %s "
                         "AND COLUMN_NAME = %s", (tabela, coluna))


# 1. Municípios (API do IBGE) e 2. cClassTrib
URL_IBGE = "https://servicodados.ibge.gov.br/api/v1/localidades/municipios?view=nivelado"


def baixar_municipios(arquivo: str | None = None) -> list[dict]:
    if arquivo:  # JSON salvo pelo navegador a partir da URL_IBGE
        print(f"Lendo municípios de {arquivo}...")
        dados = json.loads(Path(arquivo).read_text(encoding="utf-8-sig"))
    else:
        print("Baixando municípios do IBGE...")
        with urllib.request.urlopen(URL_IBGE, timeout=60) as resp:
            dados = json.load(resp)

    def uf_de(m):  # formato nivelado ou, se a API mudar, o formato aninhado
        if "UF-sigla" in m:
            return m["UF-sigla"]
        reg = m.get("microrregiao") or {}
        if reg:
            return reg["mesorregiao"]["UF"]["sigla"]
        return m["regiao-imediata"]["regiao-intermediaria"]["UF"]["sigla"]

    return [{
        "codigo_ibge": str(m.get("municipio-id", m.get("id"))),
        "nome": m.get("municipio-nome", m.get("nome")),
        "uf": uf_de(m),
        "aliquota_ibs_ref": ALIQ_IBS_UF + ALIQ_IBS_MUN,
        "vigente_de": VIGENCIA[0],
        "vigente_ate": VIGENCIA[1],
    } for m in dados]


def ler_cclasstrib(caminho: str | None) -> list[dict]:
    if not caminho:
        print("AVISO: sem --cclasstrib, cadastrando só o código 000001. "
              "Carregue a tabela oficial (NT 2025.002) para cumprir o Quadro 11.")
        return [{"codigo": "000001",
                 "descricao": "Situações tributadas integralmente pelo IBS e CBS.",
                 "artigo_lc214": "Não informado", "tipo_tributo": "IBS_CBS"}]

    limpa = lambda v: " ".join(str(v).split()) if v is not None else ""
    if caminho.lower().endswith(".xlsx"):
        # Planilha oficial do Portal da NF-e (Informe Técnico 2025.002)
        from openpyxl import load_workbook
        wb = load_workbook(caminho, read_only=True, data_only=True)
        aba = next(ws for ws in wb.worksheets if ws.title.lower().startswith("cclass"))
        linhas = list(aba.iter_rows(values_only=True))
        col = {limpa(n): i for i, n in enumerate(linhas[0]) if n}
        registros = [{"codigo": limpa(r[col["cClassTrib"]]),
                      "descricao": limpa(r[col["Nome cClassTrib"]]),
                      "artigo_lc214": limpa(r[col["LC 214/25"]])}
                     for r in linhas[1:] if r[col["cClassTrib"]]]
        print(f"cClassTrib: {len(registros)} códigos lidos da aba '{aba.title}'")
    else:
        texto = Path(caminho).read_text(encoding="utf-8-sig")
        dialeto = csv.Sniffer().sniff(texto.splitlines()[0], delimiters=";,")
        registros = [{k.strip().lower(): limpa(v) for k, v in r.items()}
                     for r in csv.DictReader(texto.splitlines(), dialect=dialeto)]
        print(f"cClassTrib: {len(registros)} códigos lidos de {caminho}")

    for r in registros:
        # Os códigos cClassTrib valem para IBS e CBS
        r["tipo_tributo"] = (r.get("tipo_tributo") or "IBS_CBS").upper()
        if r["tipo_tributo"] not in {"IBS", "CBS", "IS", "IBS_CBS"}:
            r["tipo_tributo"] = "IBS_CBS"
        # Campo obrigatório; alguns códigos não citam artigo na planilha
        r["artigo_lc214"] = r.get("artigo_lc214") or "Não informado"
    return registros


# 4–7. Geração das transações de 2026
def gerar(seed: int, ctx: dict) -> dict:
    rnd = random.Random(seed)
    emp = ctx["empresa"]
    clientes = ctx["clientes"]
    fornecedores = [c for c in clientes if c["tipo_pessoa"] == "J"]
    produtos, servicos = ctx["produtos"], ctx["servicos"]
    class_prod = ctx["class_produto"]

    # Datas e tipo de cada nota, em ordem cronológica
    inicio, fim = dt.datetime(ANO, 1, 2, 8), dt.datetime(ANO, 12, 30, 18)
    seg = int((fim - inicio).total_seconds())
    tipos = ["SAIDA"] * N_SAIDAS + ["ENTRADA"] * N_ENTRADAS
    rnd.shuffle(tipos)
    datas = sorted(inicio + dt.timedelta(seconds=rnd.randrange(seg)) for _ in tipos)

    # Itens das saídas: (1.500 - 300) distribuídos em média 3 por nota, de 1 a 6
    qtd_saida = [3] * N_SAIDAS
    for _ in range(500):
        a, b = rnd.randrange(N_SAIDAS), rnd.randrange(N_SAIDAS)
        if qtd_saida[a] > 1 and qtd_saida[b] < 6:
            qtd_saida[a] -= 1
            qtd_saida[b] += 1
    qtd_saida = iter(qtd_saida)

    notas, itens, creditos = [], [], []
    id_nota, id_item, numero = ctx["max_nota"], ctx["max_item"], ctx["max_numero"]

    for tipo, emissao in zip(tipos, datas):
        id_nota += 1
        numero += 1
        entrada = tipo == "ENTRADA"
        parceiro = rnd.choice(fornecedores if entrada else clientes)
        de_servico = not entrada and rnd.random() < 0.2
        uf_origem, uf_destino = ((parceiro["uf"], emp["uf"]) if entrada
                                 else (emp["uf"], parceiro["uf"]))
        aliq_icms = aliquota_icms(uf_origem, uf_destino)
        n_itens = ITENS_ENTRADA if entrada else next(qtd_saida)

        tot = {k: ZERO for k in ("produtos", "servicos", "desconto", "ipi", "pis", "cofins",
                                 "icms", "iss", "ibs", "cbs", "is")}
        for n_item, ref in enumerate(rnd.sample(servicos if de_servico else produtos, n_itens), 1):
            id_item += 1
            if de_servico:
                qtd, unit = Decimal(rnd.randint(1, 40)), ref["preco_unitario"]
            elif entrada:
                qtd, unit = Decimal(rnd.randint(8, 30)), ref["preco_custo"]
            else:
                qtd, unit = Decimal(rnd.randint(1, 20)), ref["preco_venda"]
            bruto = r2(qtd * unit)
            desconto = r2(bruto * Decimal(rnd.choice([0, 0, 0, 2, 5, 10])) / 100)
            liquido = bruto - desconto

            it = {"id_item": id_item, "id_nota_fiscal": id_nota, "numero_item": n_item,
                  "id_produto": None if de_servico else ref["id_produto"],
                  "id_servico": ref["id_servico"] if de_servico else None,
                  "descricao_item": ref["descricao"], "quantidade": r4(qtd),
                  "valor_unitario": r4(unit), "valor_desconto": desconto,
                  "valor_total": liquido,
                  "cst_icms": "041", "aliquota_icms": ZERO, "valor_icms": ZERO,
                  "base_calculo_icms": ZERO, "cst_ipi": None, "aliquota_ipi": ZERO,
                  "valor_ipi": ZERO, "aliquota_iss": ZERO, "valor_iss": ZERO}

            if de_servico:
                it["aliquota_iss"] = ref["aliquota_iss"]
                it["valor_iss"] = r2(liquido * ref["aliquota_iss"] / 100)
            else:
                ipi = r2(liquido * ref["aliquota_ipi"] / 100)
                # IPI entra na base do ICMS só na venda a consumidor final
                base_icms = liquido + (ipi if not entrada and parceiro["consumidor_final"] else 0)
                it.update({"cst_icms": "000", "aliquota_icms": r4(aliq_icms),
                           "base_calculo_icms": r2(base_icms),
                           "valor_icms": r2(base_icms * aliq_icms / 100),
                           "cst_ipi": "50" if ref["aliquota_ipi"] > 0 else "51",
                           "aliquota_ipi": r4(ref["aliquota_ipi"]), "valor_ipi": ipi})

            base_pc = liquido - it["valor_icms"]
            it.update({"cst_pis": "01", "aliquota_pis": r4(base.ALIQ_PIS),
                       "valor_pis": r2(base_pc * base.ALIQ_PIS / 100),
                       "cst_cofins": "01", "aliquota_cofins": r4(base.ALIQ_COFINS),
                       "valor_cofins": r2(base_pc * base.ALIQ_COFINS / 100)})

            # ---- Grupo UB (só existe na Versão 2)
            # Base de IBS/CBS: valor da operação sem os tributos antigos
            # (simplificação da regra de transição; confira o art. 12 da LC 214/2025)
            base_ibs = (liquido - it["valor_icms"] - it["valor_pis"]
                        - it["valor_cofins"] - it["valor_iss"])
            aliq_ibs = ALIQ_IBS_UF + ALIQ_IBS_MUN
            sujeito_is = 0 if de_servico else ref["sujeito_is"]
            it.update({
                "codigo_class_trib": (ctx["class_servico"] if de_servico
                                      else class_prod[ref["id_produto"]]),
                "cst_ibs": "000",
                "aliquota_ibs_estado": r4(ALIQ_IBS_UF),
                "aliquota_ibs_municipio": r4(ALIQ_IBS_MUN),
                "aliquota_ibs_total": r4(aliq_ibs),
                "base_calculo_ibs": r2(base_ibs),
                "valor_ibs": r2(base_ibs * aliq_ibs / 100),
                # princípio do destino: na saída, município do cliente; na entrada, o da empresa
                "codigo_ibge_destino": emp["codigo_ibge"] if entrada else parceiro["codigo_ibge"],
                "aliquota_cbs": r4(ALIQ_CBS),
                "base_calculo_cbs": r2(base_ibs),
                "valor_cbs": r2(base_ibs * ALIQ_CBS / 100),
                "sujeito_is": sujeito_is, "aliquota_is": ZERO, "valor_is": ZERO,
            })
            itens.append(it)

            tot["servicos" if de_servico else "produtos"] += bruto
            tot["desconto"] += desconto
            for k in ("ipi", "pis", "cofins", "icms", "iss", "ibs", "cbs", "is"):
                tot[k] += it[f"valor_{k}"]

            if entrada:  # compra gera crédito de IBS (não cumulatividade)
                creditos.append({"id_item": id_item, "id_nota_fiscal": id_nota,
                                 "valor_credito": it["valor_ibs"],
                                 "codigo_ibge_origem": parceiro["codigo_ibge"],
                                 "emissao": emissao})

        status = "AUTORIZADA" if entrada or rnd.random() >= 0.02 else "CANCELADA"
        notas.append({
            "id_nota_fiscal": id_nota, "id_empresa": emp["id_empresa"],
            "id_cliente": parceiro["id_cliente"], "numero_nfe": numero, "serie": 1,
            "chave_acesso": chave_acesso(emp["uf"], emissao, emp["cnpj"], 1, numero,
                                         rnd.randint(10**7, 10**8 - 1)),
            "data_emissao": emissao,
            "data_saida": None if de_servico else emissao + dt.timedelta(hours=rnd.randint(1, 48)),
            "natureza_operacao": ("Compra para comercialização" if entrada
                                  else "Prestação de serviço" if de_servico
                                  else "Venda de mercadoria"),
            "tipo_operacao": tipo, "finalidade": "NORMAL",
            "valor_produtos": tot["produtos"], "valor_servicos": tot["servicos"],
            "valor_frete": ZERO, "valor_seguro": ZERO, "valor_desconto": tot["desconto"],
            "valor_ipi": tot["ipi"], "valor_pis": tot["pis"], "valor_cofins": tot["cofins"],
            "valor_icms": tot["icms"], "valor_iss": tot["iss"],
            "valor_total": tot["produtos"] + tot["servicos"] - tot["desconto"] + tot["ipi"],
            "status": status, "criado_em": emissao,
            "regime_aplicado": "TRANSICAO", "ano_competencia": ANO,
            "valor_ibs": tot["ibs"], "valor_cbs": tot["cbs"], "valor_is": tot["is"],
        })

    assert len(itens) == TOTAL_ITENS, len(itens)
    autorizadas = {n["id_nota_fiscal"]: n for n in notas if n["status"] == "AUTORIZADA"}

    # ---- APURAÇÕES MENSAIS (créditos vêm das notas de entrada do mês)
    ap_icms, ap_pc, ap_ibs = [], [], []
    saldo_credor = ctx["saldo_credor_icms"]
    for mes in range(1, 13):
        comp = f"{ANO}{mes:02d}"
        do_mes = [n for n in autorizadas.values() if n["data_emissao"].month == mes]
        sai = [n for n in do_mes if n["tipo_operacao"] == "SAIDA"]
        ent = [n for n in do_mes if n["tipo_operacao"] == "ENTRADA"]
        ids_sai = {n["id_nota_fiscal"] for n in sai}
        soma = lambda notas_, campo: sum((n[campo] for n in notas_), ZERO)
        status = "FECHADA" if mes == 12 else "TRANSMITIDA"
        criado = dt.datetime(ANO, mes, 28, 10)

        deb, cred = soma(sai, "valor_icms"), soma(ent, "valor_icms")
        saldo = deb - cred - saldo_credor
        ap_icms.append({"id_apuracao": ctx["max_ap_icms"] + mes, "id_empresa": emp["id_empresa"],
                        "competencia": comp, "debitos": deb, "creditos": cred,
                        "saldo_anterior": saldo_credor, "saldo_periodo": saldo,
                        "valor_recolher": max(saldo, ZERO), "status": status,
                        "criado_em": criado})
        saldo_credor = max(-saldo, ZERO)

        base_pc = sum((i["valor_total"] - i["valor_icms"] for i in itens
                       if i["id_nota_fiscal"] in ids_sai), ZERO)
        ap_pc.append({"id_apuracao": ctx["max_ap_pc"] + mes, "id_empresa": emp["id_empresa"],
                      "competencia": comp, "base_pis": base_pc,
                      "valor_pis": soma(sai, "valor_pis"), "credito_pis": soma(ent, "valor_pis"),
                      "base_cofins": base_pc, "valor_cofins": soma(sai, "valor_cofins"),
                      "credito_cofins": soma(ent, "valor_cofins"), "status": status,
                      "criado_em": criado})

        d_ibs, c_ibs = soma(sai, "valor_ibs"), soma(ent, "valor_ibs")
        d_cbs, c_cbs = soma(sai, "valor_cbs"), soma(ent, "valor_cbs")
        ap_ibs.append({"id_apuracao": mes, "id_empresa": emp["id_empresa"], "competencia": comp,
                       "debitos_ibs": d_ibs, "creditos_ibs": c_ibs, "saldo_ibs": d_ibs - c_ibs,
                       "valor_recolher_ibs": max(d_ibs - c_ibs, ZERO),
                       "debitos_cbs": d_cbs, "creditos_cbs": c_cbs, "saldo_cbs": d_cbs - c_cbs,
                       "valor_recolher_cbs": max(d_cbs - c_cbs, ZERO),
                       "status": status, "criado_em": criado})

    # ---- CRÉDITOS DE IBS: usados na apuração do mês, exceto os de dezembro
    cred_rows = []
    for i, c in enumerate(creditos, 1):
        e = c["emissao"]
        usado = e.month < 12
        cred_rows.append({
            "id_credito": i, "id_empresa": emp["id_empresa"],
            "id_nota_fiscal": c["id_nota_fiscal"], "id_item": c["id_item"],
            "competencia": f"{e:%Y%m}", "valor_credito": c["valor_credito"],
            "codigo_ibge_origem": c["codigo_ibge_origem"],
            "status": "UTILIZADO" if usado else "DISPONIVEL",
            "data_utilizacao": dt.date(ANO, e.month, 28) if usado else None,
            "criado_em": e})

    # ---- SPLIT PAYMENT: 250 vendas pagas por meio eletrônico, retenção integral
    pagas = rnd.sample(sorted(n for n, x in autorizadas.items() if x["tipo_operacao"] == "SAIDA"),
                       N_SPLIT)
    splits = []
    for i, id_n in enumerate(sorted(pagas), 1):
        n = autorizadas[id_n]
        pagamento = min(n["data_emissao"] + dt.timedelta(days=rnd.randint(0, 30)),
                        dt.datetime(ANO, 12, 31, 23, 59))
        splits.append({"id_split": i, "id_nota_fiscal": id_n, "data_pagamento": pagamento,
                       "valor_pago": n["valor_total"], "valor_ibs_retido": n["valor_ibs"],
                       "valor_cbs_retido": n["valor_cbs"],
                       "instituicao": rnd.choice(INSTITUICOES),
                       "protocolo": f"SPL{ANO}{i:06d}{rnd.randint(1000, 9999)}",
                       "criado_em": pagamento})

    return {"notas": notas, "itens": itens, "ap_icms": ap_icms, "ap_pc": ap_pc,
            "ap_ibs": ap_ibs, "creditos": cred_rows, "splits": splits}


# Leitura do estado atual e gravação
def contexto(pre, pos, cclass: list[dict]) -> dict:
    for conn, nome in ((pre, PRE), (pos, POS)):
        if escalar(conn, "SELECT COUNT(*) FROM nota_fiscal WHERE YEAR(data_emissao) < %s", (ANO,)) == 0:
            sys.exit(f"{nome} não tem as notas de 2025. Rode o popular_pre_reforma.py antes.")
    n_pre = escalar(pre, "SELECT COUNT(*) FROM nota_fiscal")
    n_pos = escalar(pos, "SELECT COUNT(*) FROM nota_fiscal")
    if n_pre != n_pos:
        sys.exit(f"As bases têm quantidades diferentes de notas ({n_pre} x {n_pos}). "
                 "Os dados precisam ser equivalentes antes desta carga.")

    produtos = consulta(pos, "SELECT * FROM produto ORDER BY id_produto")
    codigos = [c["codigo"] for c in cclass]
    # Mercadorias e serviços comuns: tributação integral (CST 000, cClassTrib 000001)
    padrao = "000001" if "000001" in codigos else codigos[0]
    class_produto = {p["id_produto"]: padrao for p in produtos}
    for p in produtos:
        p["sujeito_is"] = 1 if p["ncm"] in NCM_SUJEITO_IS else 0

    dez = consulta(pre, "SELECT saldo_periodo FROM apuracao_icms "
                        "WHERE competencia = %s", (f"{ANO - 1}12",))
    return {
        "empresa": consulta(pos, "SELECT * FROM empresa ORDER BY id_empresa LIMIT 1")[0],
        "clientes": consulta(pos, "SELECT * FROM cliente ORDER BY id_cliente"),
        "produtos": produtos,
        "servicos": consulta(pos, "SELECT * FROM servico ORDER BY id_servico"),
        "class_produto": class_produto,
        "class_servico": padrao,
        "max_nota": escalar(pre, "SELECT MAX(id_nota_fiscal) FROM nota_fiscal"),
        "max_item": escalar(pre, "SELECT MAX(id_item) FROM item_nota_fiscal"),
        "max_numero": escalar(pre, "SELECT MAX(numero_nfe) FROM nota_fiscal"),
        "max_ap_icms": escalar(pre, "SELECT COALESCE(MAX(id_apuracao), 0) FROM apuracao_icms"),
        "max_ap_pc": escalar(pre, "SELECT COALESCE(MAX(id_apuracao), 0) FROM apuracao_pis_cofins"),
        "saldo_credor_icms": max(-dez[0]["saldo_periodo"], ZERO) if dez else ZERO,
    }


def apagar_2026(conn, pos: bool) -> None:
    cur = conn.cursor()
    filtro = f"SELECT id_nota_fiscal FROM nota_fiscal WHERE YEAR(data_emissao) = {ANO}"
    if pos:
        cur.execute("DELETE FROM split_payment")
        cur.execute("DELETE FROM credito_fiscal_ibs")
        cur.execute("DELETE FROM apuracao_ibs_cbs")
    cur.execute(f"DELETE FROM item_nota_fiscal WHERE id_nota_fiscal IN ({filtro})")
    cur.execute(f"DELETE FROM nota_fiscal WHERE YEAR(data_emissao) = {ANO}")
    cur.execute(f"DELETE FROM apuracao_icms WHERE competencia LIKE '{ANO}%'")
    cur.execute(f"DELETE FROM apuracao_pis_cofins WHERE competencia LIKE '{ANO}%'")


def main() -> int:
    p = argparse.ArgumentParser(description="Carga do período de transição (2026).")
    p.add_argument("--cclasstrib", help="CSV com a tabela cClassTrib oficial")
    p.add_argument("--seed", type=int, default=2027)
    p.add_argument("--recriar", action="store_true", help="apaga os dados de 2026 antes")
    p.add_argument("--sem-ibge", action="store_true", help="não baixar municípios (só capitais)")
    p.add_argument("--municipios", help="arquivo JSON do IBGE salvo pelo navegador")
    args = p.parse_args()

    cclass = ler_cclasstrib(args.cclasstrib)
    municipios = []
    if not args.sem_ibge:
        try:
            municipios = baixar_municipios(args.municipios)
            print(f"Municípios: {len(municipios)} lidos.")
        except Exception as e:  # sem internet, a carga segue só com as 27 capitais
            print(f"AVISO: não foi possível obter os municípios ({e}). Seguindo só com as capitais.")
            print(f"  Alternativa: abra {URL_IBGE} no navegador, salve como municipios.json")
            print("  e rode de novo com --recriar --municipios municipios.json")

    pre, pos = conectar(PRE), conectar(POS)
    try:
        if escalar(pos, "SELECT COUNT(*) FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=%s "
                        "AND TABLE_NAME='item_nota_fiscal' AND COLUMN_NAME='valor_cbs'", (POS,)) == 0:
            sys.exit(f"{POS} ainda não tem as migrações da Versão 2.")

        ja_tem = escalar(pos, "SELECT COUNT(*) FROM nota_fiscal WHERE YEAR(data_emissao) = %s", (ANO,))
        if ja_tem and not args.recriar:
            sys.exit(f"Já existem {ja_tem} notas de {ANO}. Use --recriar para gerar de novo.")
        if args.recriar:
            apagar_2026(pre, pos=False)
            apagar_2026(pos, pos=True)

        # Tabelas de referência e cadastros (só pós)
        inserir(pos, "municipio", ["codigo_ibge", "nome", "uf", "aliquota_ibs_ref",
                                   "vigente_de", "vigente_ate"], municipios, ignorar=True)
        maior = max(len(c["artigo_lc214"]) for c in cclass)
        limite = tamanho_coluna(pos, "classificacao_tributaria", "artigo_lc214")
        if maior > limite:
            sys.exit(f"artigo_lc214 comporta {limite} caracteres, mas a tabela oficial tem "
                     f"referências com até {maior}. Aplique a migração V14 no Flyway antes.")
        inserir_ou_atualizar(pos, "classificacao_tributaria", cclass, chave="codigo")

        ctx = contexto(pre, pos, cclass)
        cur = pos.cursor()
        cur.executemany("UPDATE produto SET codigo_class_trib=%s, sujeito_is=%s, aliquota_is=0 "
                        "WHERE id_produto=%s",
                        [(ctx["class_produto"][x["id_produto"]], x["sujeito_is"], x["id_produto"])
                         for x in ctx["produtos"]])
        cur.execute("UPDATE servico SET codigo_class_trib=%s", (ctx["class_servico"],))

        d = gerar(args.seed, ctx)

        # Mesmas transações nas duas bases; a pós recebe também os campos novos
        inserir(pre, "nota_fiscal", COLS_NOTA, d["notas"])
        inserir(pre, "item_nota_fiscal", COLS_ITEM, d["itens"])
        inserir(pre, "apuracao_icms", COLS_AP_ICMS, d["ap_icms"])
        inserir(pre, "apuracao_pis_cofins", COLS_AP_PC, d["ap_pc"])

        inserir(pos, "nota_fiscal", COLS_NOTA + COLS_NOTA_V2, d["notas"])
        inserir(pos, "item_nota_fiscal", COLS_ITEM + COLS_ITEM_V2, d["itens"])
        inserir(pos, "apuracao_icms", COLS_AP_ICMS, d["ap_icms"])
        inserir(pos, "apuracao_pis_cofins", COLS_AP_PC, d["ap_pc"])
        inserir(pos, "apuracao_ibs_cbs", list(d["ap_ibs"][0]), d["ap_ibs"])
        inserir(pos, "credito_fiscal_ibs", list(d["creditos"][0]), d["creditos"])
        inserir(pos, "split_payment", list(d["splits"][0]), d["splits"])

        pre.commit()
        pos.commit()
    except Exception:
        pre.rollback()
        pos.rollback()
        raise

    print(f"\nCarga de {ANO} concluída. Registros por tabela:")
    print(f"  {'tabela':<26}{'pré':>8}{'pós':>8}")
    for t in ["empresa", "produto", "servico", "cliente", "nota_fiscal", "item_nota_fiscal",
              "apuracao_icms", "apuracao_pis_cofins", "municipio", "classificacao_tributaria",
              "aliquota_cbs", "credito_fiscal_ibs", "apuracao_ibs_cbs", "split_payment"]:
        n_pre = "-"
        if escalar(pre, "SELECT COUNT(*) FROM information_schema.TABLES "
                        "WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s", (PRE, t)):
            n_pre = escalar(pre, f"SELECT COUNT(*) FROM {t}")
        print(f"  {t:<26}{n_pre:>8}{escalar(pos, f'SELECT COUNT(*) FROM {t}'):>8}")
    pre.close()
    pos.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
