ALTER TABLE cliente
    ADD COLUMN codigo_ibge CHAR(7) NULL AFTER uf;

UPDATE cliente c
   SET c.codigo_ibge = (SELECT MIN(m.codigo_ibge)
                          FROM municipio m
                         WHERE m.nome = c.cidade AND m.uf = c.uf)
 WHERE c.codigo_ibge IS NULL;

ALTER TABLE cliente
    MODIFY COLUMN codigo_ibge CHAR(7) NOT NULL,
    ADD CONSTRAINT fk_cliente_municipio
        FOREIGN KEY (codigo_ibge) REFERENCES municipio (codigo_ibge);
