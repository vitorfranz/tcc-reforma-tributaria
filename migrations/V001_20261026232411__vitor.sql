CREATE TABLE empresa (
    id_empresa          INT UNSIGNED  NOT NULL AUTO_INCREMENT,
    cnpj                CHAR(14)      NOT NULL,
    razao_social        VARCHAR(150)  NOT NULL,
    nome_fantasia       VARCHAR(150)  NULL,
    regime_tributario   ENUM('SIMPLES_NACIONAL','LUCRO_PRESUMIDO','LUCRO_REAL') NOT NULL,
    inscricao_estadual  VARCHAR(20)   NULL,
    inscricao_municipal VARCHAR(20)   NULL,
    cep                 CHAR(8)       NOT NULL,
    logradouro          VARCHAR(200)  NOT NULL,
    numero              VARCHAR(10)   NOT NULL,
    complemento         VARCHAR(100)  NULL,
    bairro              VARCHAR(100)  NOT NULL,
    cidade              VARCHAR(100)  NOT NULL,
    uf                  CHAR(2)       NOT NULL,
    ativo               TINYINT(1)    NOT NULL DEFAULT 1,
    criado_em           DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    atualizado_em       DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id_empresa),
    UNIQUE KEY uk_empresa_cnpj (cnpj)
) ENGINE = InnoDB;

CREATE TABLE produto (
    id_produto      INT UNSIGNED  NOT NULL AUTO_INCREMENT,
    codigo_interno  VARCHAR(50)   NOT NULL,
    descricao       VARCHAR(250)  NOT NULL,
    ncm             CHAR(8)       NOT NULL,
    cest            CHAR(7)       NULL,
    unidade_medida  VARCHAR(10)   NOT NULL,
    preco_custo     DECIMAL(15,4) NOT NULL DEFAULT 0,
    preco_venda     DECIMAL(15,4) NOT NULL DEFAULT 0,
    aliquota_ipi    DECIMAL(7,4)  NOT NULL DEFAULT 0,
    ativo           TINYINT(1)    NOT NULL DEFAULT 1,
    criado_em       DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id_produto),
    UNIQUE KEY uk_produto_codigo (codigo_interno)
) ENGINE = InnoDB;

CREATE TABLE servico (
    id_servico      INT UNSIGNED  NOT NULL AUTO_INCREMENT,
    codigo_interno  VARCHAR(50)   NOT NULL,
    descricao       VARCHAR(250)  NOT NULL,
    codigo_lc116    VARCHAR(10)   NOT NULL,
    unidade_medida  VARCHAR(10)   NOT NULL,
    preco_unitario  DECIMAL(15,4) NOT NULL DEFAULT 0,
    aliquota_iss    DECIMAL(7,4)  NOT NULL DEFAULT 0,
    ativo           TINYINT(1)    NOT NULL DEFAULT 1,
    criado_em       DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id_servico),
    UNIQUE KEY uk_servico_codigo (codigo_interno)
) ENGINE = InnoDB;

CREATE TABLE cliente (
    id_cliente          INT UNSIGNED  NOT NULL AUTO_INCREMENT,
    tipo_pessoa         ENUM('F','J') NOT NULL COMMENT 'F = física, J = jurídica',
    cpf_cnpj            VARCHAR(14)   NOT NULL,
    nome_razao          VARCHAR(150)  NOT NULL,
    inscricao_estadual  VARCHAR(20)   NULL,
    consumidor_final    TINYINT(1)    NOT NULL DEFAULT 1,
    cep                 CHAR(8)       NOT NULL,
    logradouro          VARCHAR(200)  NOT NULL,
    numero              VARCHAR(10)   NOT NULL,
    complemento         VARCHAR(100)  NULL,
    bairro              VARCHAR(100)  NOT NULL,
    cidade              VARCHAR(100)  NOT NULL,
    uf                  CHAR(2)       NOT NULL,
    ativo               TINYINT(1)    NOT NULL DEFAULT 1,
    criado_em           DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id_cliente),
    UNIQUE KEY uk_cliente_cpf_cnpj (cpf_cnpj)
) ENGINE = InnoDB;

CREATE TABLE nota_fiscal (
    id_nota_fiscal     INT UNSIGNED      NOT NULL AUTO_INCREMENT,
    id_empresa         INT UNSIGNED      NOT NULL,
    id_cliente         INT UNSIGNED      NOT NULL,
    numero_nfe         INT UNSIGNED      NOT NULL,
    serie              SMALLINT UNSIGNED NOT NULL,
    chave_acesso       CHAR(44)          NOT NULL,
    data_emissao       DATETIME          NOT NULL,
    data_saida         DATETIME          NULL,
    natureza_operacao  VARCHAR(100)      NOT NULL,
    tipo_operacao      ENUM('ENTRADA','SAIDA') NOT NULL,
    finalidade         ENUM('NORMAL','COMPLEMENTAR','AJUSTE','DEVOLUCAO') NOT NULL DEFAULT 'NORMAL',
    valor_produtos     DECIMAL(15,2)     NOT NULL DEFAULT 0,
    valor_servicos     DECIMAL(15,2)     NOT NULL DEFAULT 0,
    valor_frete        DECIMAL(15,2)     NOT NULL DEFAULT 0,
    valor_seguro       DECIMAL(15,2)     NOT NULL DEFAULT 0,
    valor_desconto     DECIMAL(15,2)     NOT NULL DEFAULT 0,
    valor_ipi          DECIMAL(15,2)     NOT NULL DEFAULT 0,
    valor_pis          DECIMAL(15,2)     NOT NULL DEFAULT 0,
    valor_cofins       DECIMAL(15,2)     NOT NULL DEFAULT 0,
    valor_icms         DECIMAL(15,2)     NOT NULL DEFAULT 0,
    valor_iss          DECIMAL(15,2)     NOT NULL DEFAULT 0,
    valor_total        DECIMAL(15,2)     NOT NULL DEFAULT 0,
    status             ENUM('AUTORIZADA','CANCELADA','DENEGADA') NOT NULL DEFAULT 'AUTORIZADA',
    criado_em          DATETIME          NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id_nota_fiscal),
    UNIQUE KEY uk_nota_chave_acesso (chave_acesso),
    UNIQUE KEY uk_nota_numero (id_empresa, serie, numero_nfe),
    KEY idx_nota_cliente (id_cliente),
    CONSTRAINT fk_nota_fiscal_empresa
        FOREIGN KEY (id_empresa) REFERENCES empresa (id_empresa)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_nota_fiscal_cliente
        FOREIGN KEY (id_cliente) REFERENCES cliente (id_cliente)
        ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE = InnoDB;

CREATE TABLE item_nota_fiscal (
    id_item            INT UNSIGNED      NOT NULL AUTO_INCREMENT,
    id_nota_fiscal     INT UNSIGNED      NOT NULL,
    numero_item        SMALLINT UNSIGNED NOT NULL,
    id_produto         INT UNSIGNED      NULL,
    id_servico         INT UNSIGNED      NULL,
    descricao_item     VARCHAR(250)      NOT NULL,
    quantidade         DECIMAL(15,4)     NOT NULL,
    valor_unitario     DECIMAL(15,4)     NOT NULL,
    valor_desconto     DECIMAL(15,2)     NOT NULL DEFAULT 0,
    valor_total        DECIMAL(15,2)     NOT NULL,
    cst_icms           CHAR(3)           NOT NULL,
    aliquota_icms      DECIMAL(7,4)      NOT NULL DEFAULT 0,
    valor_icms         DECIMAL(15,2)     NOT NULL DEFAULT 0,
    base_calculo_icms  DECIMAL(15,2)     NOT NULL DEFAULT 0,
    cst_ipi            CHAR(2)           NULL,
    aliquota_ipi       DECIMAL(7,4)      NOT NULL DEFAULT 0,
    valor_ipi          DECIMAL(15,2)     NOT NULL DEFAULT 0,
    cst_pis            CHAR(2)           NOT NULL,
    aliquota_pis       DECIMAL(7,4)      NOT NULL DEFAULT 0,
    valor_pis          DECIMAL(15,2)     NOT NULL DEFAULT 0,
    cst_cofins         CHAR(2)           NOT NULL,
    aliquota_cofins    DECIMAL(7,4)      NOT NULL DEFAULT 0,
    valor_cofins       DECIMAL(15,2)     NOT NULL DEFAULT 0,
    aliquota_iss       DECIMAL(7,4)      NOT NULL DEFAULT 0,
    valor_iss          DECIMAL(15,2)     NOT NULL DEFAULT 0,
    PRIMARY KEY (id_item),
    UNIQUE KEY uk_item_nota_numero (id_nota_fiscal, numero_item),
    KEY idx_item_produto (id_produto),
    KEY idx_item_servico (id_servico),
    CONSTRAINT fk_item_nota_fiscal
        FOREIGN KEY (id_nota_fiscal) REFERENCES nota_fiscal (id_nota_fiscal)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_item_produto
        FOREIGN KEY (id_produto) REFERENCES produto (id_produto)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT fk_item_servico
        FOREIGN KEY (id_servico) REFERENCES servico (id_servico)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT chk_item_produto_ou_servico
        CHECK ((id_produto IS NULL) <> (id_servico IS NULL))
) ENGINE = InnoDB;

CREATE TABLE apuracao_icms (
    id_apuracao     INT UNSIGNED  NOT NULL AUTO_INCREMENT,
    id_empresa      INT UNSIGNED  NOT NULL,
    competencia     CHAR(6)       NOT NULL COMMENT 'Formato AAAAMM',
    debitos         DECIMAL(15,2) NOT NULL DEFAULT 0,
    creditos        DECIMAL(15,2) NOT NULL DEFAULT 0,
    saldo_anterior  DECIMAL(15,2) NOT NULL DEFAULT 0,
    saldo_periodo   DECIMAL(15,2) NOT NULL DEFAULT 0,
    valor_recolher  DECIMAL(15,2) NOT NULL DEFAULT 0,
    status          ENUM('ABERTA','FECHADA','TRANSMITIDA') NOT NULL DEFAULT 'ABERTA',
    criado_em       DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id_apuracao),
    UNIQUE KEY uk_apuracao_icms_competencia (id_empresa, competencia),
    CONSTRAINT fk_apuracao_icms_empresa
        FOREIGN KEY (id_empresa) REFERENCES empresa (id_empresa)
        ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE = InnoDB;

CREATE TABLE apuracao_pis_cofins (
    id_apuracao     INT UNSIGNED  NOT NULL AUTO_INCREMENT,
    id_empresa      INT UNSIGNED  NOT NULL,
    competencia     CHAR(6)       NOT NULL COMMENT 'Formato AAAAMM',
    base_pis        DECIMAL(15,2) NOT NULL DEFAULT 0,
    valor_pis       DECIMAL(15,2) NOT NULL DEFAULT 0,
    credito_pis     DECIMAL(15,2) NOT NULL DEFAULT 0,
    base_cofins     DECIMAL(15,2) NOT NULL DEFAULT 0,
    valor_cofins    DECIMAL(15,2) NOT NULL DEFAULT 0,
    credito_cofins  DECIMAL(15,2) NOT NULL DEFAULT 0,
    status          ENUM('ABERTA','FECHADA','TRANSMITIDA') NOT NULL DEFAULT 'ABERTA',
    criado_em       DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id_apuracao),
    UNIQUE KEY uk_apuracao_pis_cofins_competencia (id_empresa, competencia),
    CONSTRAINT fk_apuracao_pis_cofins_empresa
        FOREIGN KEY (id_empresa) REFERENCES empresa (id_empresa)
        ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE = InnoDB;
