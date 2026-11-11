ALTER TABLE servico
    MODIFY COLUMN codigo_lc116 VARCHAR(10) NULL;

ALTER TABLE item_nota_fiscal
    MODIFY COLUMN cst_icms   CHAR(3) NULL,
    MODIFY COLUMN cst_pis    CHAR(2) NULL,
    MODIFY COLUMN cst_cofins CHAR(2) NULL;
