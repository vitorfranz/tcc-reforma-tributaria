-- 1a) Valores preenchidos nos atributos legados de ITEM_NOTA_FISCAL, por ano
SELECT YEAR(n.data_emissao) AS ano,
       COUNT(*) AS itens,
       SUM( (i.cst_icms          IS NOT NULL) + (i.aliquota_icms   IS NOT NULL)
          + (i.valor_icms        IS NOT NULL) + (i.base_calculo_icms IS NOT NULL)
          + (i.cst_pis           IS NOT NULL) + (i.aliquota_pis    IS NOT NULL)
          + (i.valor_pis         IS NOT NULL) + (i.cst_cofins      IS NOT NULL)
          + (i.aliquota_cofins   IS NOT NULL) + (i.valor_cofins    IS NOT NULL)
          + (i.aliquota_iss      IS NOT NULL) + (i.valor_iss       IS NOT NULL)
          ) AS valores_perdidos
FROM item_nota_fiscal i
JOIN nota_fiscal n ON n.id_nota_fiscal = i.id_nota_fiscal
GROUP BY YEAR(n.data_emissao)
ORDER BY ano;

-- 1b) Valores preenchidos nos atributos legados de NOTA_FISCAL, por ano
SELECT YEAR(data_emissao) AS ano,
       COUNT(*) AS notas,
       SUM( (valor_icms IS NOT NULL) + (valor_pis IS NOT NULL)
          + (valor_cofins IS NOT NULL) + (valor_iss IS NOT NULL)
          ) AS valores_perdidos
FROM nota_fiscal
GROUP BY YEAR(data_emissao)
ORDER BY ano;

-- 1c) Valores preenchidos nos atributos legados de SERVICO
SELECT COUNT(*) AS servicos,
       SUM((codigo_lc116 IS NOT NULL) + (aliquota_iss IS NOT NULL)) AS valores_perdidos
FROM servico;

-- 1d) Registros das tabelas de apuração que serão eliminadas
SELECT 'apuracao_icms' AS tabela, COUNT(*) AS registros, COUNT(*) * 10 AS valores_perdidos
FROM apuracao_icms
UNION ALL
SELECT 'apuracao_pis_cofins', COUNT(*), COUNT(*) * 11
FROM apuracao_pis_cofins;

-- 1e) Tributos do regime anterior, por ano, nas notas de saída autorizadas
SELECT YEAR(data_emissao) AS ano,
       SUM(valor_icms)   AS icms,
       SUM(valor_pis)    AS pis,
       SUM(valor_cofins) AS cofins,
       SUM(valor_iss)    AS iss
FROM nota_fiscal
WHERE status = 'AUTORIZADA' AND tipo_operacao = 'SAIDA'
GROUP BY YEAR(data_emissao)
ORDER BY ano;


--Passo 2: Remoção e substituição
ALTER TABLE item_nota_fiscal
  DROP COLUMN cst_icms,
  DROP COLUMN aliquota_icms,
  DROP COLUMN valor_icms,
  DROP COLUMN base_calculo_icms,
  DROP COLUMN cst_pis,
  DROP COLUMN aliquota_pis,
  DROP COLUMN valor_pis,
  DROP COLUMN cst_cofins,
  DROP COLUMN aliquota_cofins,
  DROP COLUMN valor_cofins,
  DROP COLUMN aliquota_iss,
  DROP COLUMN valor_iss;          -- 12 operações

ALTER TABLE nota_fiscal
  DROP COLUMN valor_icms,
  DROP COLUMN valor_pis,
  DROP COLUMN valor_cofins,
  DROP COLUMN valor_iss;          -- 4 operações

ALTER TABLE servico
  DROP COLUMN codigo_lc116,
  DROP COLUMN aliquota_iss;       -- 2 operaçõeswwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwqwwwwwwwwwwwwqwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwww
wwww
DROP TABLE apuracao_icms;         -- 1 operaçãowwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwww
DROP TABLE apuracao_pis_cofins;   -- 1 operação


-- PASSO 3 — Verificações DEPOIS da remoção
SELECT COUNT(*) AS entidadeswwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwww
FROM information_schema.tables
WHERE table_schema = 'fiscal_substituicao'
  AND table_type = 'BASE TABLE'
  AND table_name <> 'flyway_schema_history';wwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwdwwwwwwwwwwwwwwwwwswwwwwwwwwwwwwwwwwwwwwwwww

SELECT COUNT(*) AS atributos
FROM information_schema.columns
WHERE table_schema = 'fiscal_substituicao'wwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwww
  AND table_name <> 'flyway_schema_history';

SELECT constraint_type, COUNT(*) AS total
FROM information_schema.table_constraints
WHERE table_schema = 'fiscal_substituicao'
  AND table_name <> 'flyway_schema_history'
GROUP BY constraint_type;

-- 3b) Tentativa de registrar o ICMS de uma operação de 2026
START TRANSACTION;
UPDATE item_nota_fiscal
SET valor_icms = 10.00
WHERE id_item = (SELECT id_item FROM (
        SELECT i.id_item
        FROM item_nota_fiscal i
        JOIN nota_fiscal n ON n.id_nota_fiscal = i.id_nota_fiscal
        WHERE YEAR(n.data_emissao) = 2026
        LIMIT 1) AS t);
ROLLBACK;

-- 3c) Os dados de IBS/CBS continuam íntegros
SELECT SUM(valor_cbs) AS cbs, SUM(valor_ibs) AS ibs
FROM nota_fiscal
WHERE YEAR(data_emissao) = 2026
  AND status = 'AUTORIZADA' AND tipo_operacao = 'SAIDA';
