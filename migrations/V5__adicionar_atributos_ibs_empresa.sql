ALTER TABLE empresa
    ADD COLUMN inscricao_ibs VARCHAR(30) NULL AFTER inscricao_municipal,
    ADD COLUMN codigo_ibge   CHAR(7)     NULL AFTER uf;

UPDATE empresa e
   SET e.codigo_ibge = (SELECT MIN(m.codigo_ibge)
                          FROM municipio m
                         WHERE m.nome = e.cidade AND m.uf = e.uf)
 WHERE e.codigo_ibge IS NULL;

ALTER TABLE empresa
    MODIFY COLUMN codigo_ibge CHAR(7) NOT NULL;
