ALTER TABLE nota_fiscal
    ADD COLUMN regime_aplicado ENUM('PRE_REFORMA','TRANSICAO','POS_REFORMA') NULL AFTER finalidade,
    ADD COLUMN ano_competencia SMALLINT UNSIGNED NULL AFTER regime_aplicado,
    ADD COLUMN valor_ibs DECIMAL(15,2) NOT NULL DEFAULT 0 AFTER valor_iss,
    ADD COLUMN valor_cbs DECIMAL(15,2) NOT NULL DEFAULT 0 AFTER valor_ibs,
    ADD COLUMN valor_is  DECIMAL(15,2) NOT NULL DEFAULT 0 AFTER valor_cbs;

UPDATE nota_fiscal
   SET ano_competencia = YEAR(data_emissao),
       regime_aplicado = CASE
           WHEN YEAR(data_emissao) < 2026 THEN 'PRE_REFORMA'
           WHEN YEAR(data_emissao) < 2033 THEN 'TRANSICAO'
           ELSE 'POS_REFORMA'
       END
 WHERE ano_competencia IS NULL;

ALTER TABLE nota_fiscal
    MODIFY COLUMN regime_aplicado ENUM('PRE_REFORMA','TRANSICAO','POS_REFORMA') NOT NULL,
    MODIFY COLUMN ano_competencia SMALLINT UNSIGNED NOT NULL;
