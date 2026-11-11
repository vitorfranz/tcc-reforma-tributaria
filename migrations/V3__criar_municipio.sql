CREATE TABLE municipio (
    codigo_ibge       CHAR(7)      NOT NULL,
    nome              VARCHAR(100) NOT NULL,
    uf                CHAR(2)      NOT NULL,
    aliquota_ibs_ref  DECIMAL(7,4) NOT NULL,
    vigente_de        DATE         NOT NULL,
    vigente_ate       DATE         NULL COMMENT 'NULL = vigência indefinida',
    PRIMARY KEY (codigo_ibge, vigente_de),
    CONSTRAINT chk_municipio_vigencia CHECK (vigente_ate IS NULL OR vigente_ate >= vigente_de)
) ENGINE = InnoDB;

-- Dados de referência mínimos: as 27 capitais, necessárias para preencher o
-- codigo_ibge de EMPRESA e CLIENTE nas migrações V5 e V7.
-- Alíquota de 0,1% = alíquota de teste do IBS em 2026 (LC 214/2025).
-- A carga completa dos 5.570 municípios (Quadro 11) é feita depois, como dado.
INSERT INTO municipio (codigo_ibge, nome, uf, aliquota_ibs_ref, vigente_de, vigente_ate) VALUES
    ('1200401', 'Rio Branco',     'AC', 0.1000, '2026-01-01', '2026-12-31'),
    ('2704302', 'Maceió',         'AL', 0.1000, '2026-01-01', '2026-12-31'),
    ('1302603', 'Manaus',         'AM', 0.1000, '2026-01-01', '2026-12-31'),
    ('1600303', 'Macapá',         'AP', 0.1000, '2026-01-01', '2026-12-31'),
    ('2927408', 'Salvador',       'BA', 0.1000, '2026-01-01', '2026-12-31'),
    ('2304400', 'Fortaleza',      'CE', 0.1000, '2026-01-01', '2026-12-31'),
    ('5300108', 'Brasília',       'DF', 0.1000, '2026-01-01', '2026-12-31'),
    ('3205309', 'Vitória',        'ES', 0.1000, '2026-01-01', '2026-12-31'),
    ('5208707', 'Goiânia',        'GO', 0.1000, '2026-01-01', '2026-12-31'),
    ('2111300', 'São Luís',       'MA', 0.1000, '2026-01-01', '2026-12-31'),
    ('3106200', 'Belo Horizonte', 'MG', 0.1000, '2026-01-01', '2026-12-31'),
    ('5002704', 'Campo Grande',   'MS', 0.1000, '2026-01-01', '2026-12-31'),
    ('5103403', 'Cuiabá',         'MT', 0.1000, '2026-01-01', '2026-12-31'),
    ('1501402', 'Belém',          'PA', 0.1000, '2026-01-01', '2026-12-31'),
    ('2507507', 'João Pessoa',    'PB', 0.1000, '2026-01-01', '2026-12-31'),
    ('2611606', 'Recife',         'PE', 0.1000, '2026-01-01', '2026-12-31'),
    ('2211001', 'Teresina',       'PI', 0.1000, '2026-01-01', '2026-12-31'),
    ('4106902', 'Curitiba',       'PR', 0.1000, '2026-01-01', '2026-12-31'),
    ('3304557', 'Rio de Janeiro', 'RJ', 0.1000, '2026-01-01', '2026-12-31'),
    ('2408102', 'Natal',          'RN', 0.1000, '2026-01-01', '2026-12-31'),
    ('1100205', 'Porto Velho',    'RO', 0.1000, '2026-01-01', '2026-12-31'),
    ('1400100', 'Boa Vista',      'RR', 0.1000, '2026-01-01', '2026-12-31'),
    ('4314902', 'Porto Alegre',   'RS', 0.1000, '2026-01-01', '2026-12-31'),
    ('4205407', 'Florianópolis',  'SC', 0.1000, '2026-01-01', '2026-12-31'),
    ('2800308', 'Aracaju',        'SE', 0.1000, '2026-01-01', '2026-12-31'),
    ('3550308', 'São Paulo',      'SP', 0.1000, '2026-01-01', '2026-12-31'),
    ('1721000', 'Palmas',         'TO', 0.1000, '2026-01-01', '2026-12-31');
