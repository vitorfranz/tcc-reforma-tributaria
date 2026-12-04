-- 1) Remover FKs que hoje apontam para MUNICIPIO (o nome é descoberto na hora)
SET @fk := (SELECT CONSTRAINT_NAME FROM information_schema.REFERENTIAL_CONSTRAINTS
            WHERE CONSTRAINT_SCHEMA = DATABASE() AND TABLE_NAME = 'cliente'
              AND REFERENCED_TABLE_NAME = 'municipio' LIMIT 1);
SET @sql := IF(@fk IS NULL, 'DO 0', CONCAT('ALTER TABLE cliente DROP FOREIGN KEY `', @fk, '`'));
PREPARE st FROM @sql; EXECUTE st; DEALLOCATE PREPARE st;

SET @fk := (SELECT CONSTRAINT_NAME FROM information_schema.REFERENTIAL_CONSTRAINTS
            WHERE CONSTRAINT_SCHEMA = DATABASE() AND TABLE_NAME = 'empresa'
              AND REFERENCED_TABLE_NAME = 'municipio' LIMIT 1);
SET @sql := IF(@fk IS NULL, 'DO 0', CONCAT('ALTER TABLE empresa DROP FOREIGN KEY `', @fk, '`'));
PREPARE st FROM @sql; EXECUTE st; DEALLOCATE PREPARE st;

-- 2) MUNICIPIO: PK simples e remoção das colunas de alíquota e vigência
ALTER TABLE municipio DROP CHECK chk_municipio_vigencia;
ALTER TABLE municipio DROP PRIMARY KEY, ADD PRIMARY KEY (codigo_ibge);
ALTER TABLE municipio
    DROP COLUMN aliquota_ibs_ref,
    DROP COLUMN vigente_de,
    DROP COLUMN vigente_ate;

-- 3) FKs uniformes para MUNICIPIO (falham se houver código órfão: é o objetivo)
ALTER TABLE cliente
    ADD CONSTRAINT fk_cliente_municipio
        FOREIGN KEY (codigo_ibge) REFERENCES municipio (codigo_ibge);
ALTER TABLE empresa
    ADD CONSTRAINT fk_empresa_municipio
        FOREIGN KEY (codigo_ibge) REFERENCES municipio (codigo_ibge);
ALTER TABLE item_nota_fiscal
    ADD CONSTRAINT fk_item_municipio_destino
        FOREIGN KEY (codigo_ibge_destino) REFERENCES municipio (codigo_ibge);
ALTER TABLE credito_fiscal_ibs
    ADD CONSTRAINT fk_credito_municipio_origem
        FOREIGN KEY (codigo_ibge_origem) REFERENCES municipio (codigo_ibge);
ALTER TABLE aliquota_ibs_municipal
    ADD CONSTRAINT fk_aliq_ibs_municipio
        FOREIGN KEY (codigo_ibge) REFERENCES municipio (codigo_ibge);
