CREATE TABLE classificacao_tributaria (
    codigo        VARCHAR(10)  NOT NULL,
    descricao     VARCHAR(250) NOT NULL,
    artigo_lc214  VARCHAR(20)  NOT NULL,
    tipo_tributo  ENUM('IBS','CBS','IS','IBS_CBS') NOT NULL COMMENT 'IBS_CBS = aplica-se a ambos',
    PRIMARY KEY (codigo)
) ENGINE = InnoDB;
