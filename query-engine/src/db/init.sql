CREATE DATABASE IF NOT EXISTS genome_viz;

USE genome_viz;

CREATE TABLE IF NOT EXISTS variants (
    id String,
    sample_id String,
    chromosome String,
    position UInt32,
    ref String,
    alt String,
    quality Float32,
    filter String,
    variant_type Enum('SNP', 'INDEL', 'SV'),
    consequence LowCardinality(String),
    impact LowCardinality(String),
    gene_id String,
    gene_symbol String,
    transcript_id String,
    protein_change String,
    af Float32,
    ac UInt16,
    an UInt16,
    dp UInt32,
    mq Float32,
    qd Float32,
    fs Float32,
    sor Float32,
    mqranksum Float32,
    readposranksum Float32,
    gt Array(Int8),
    gq Array(Int8),
    dp_sample Array(UInt16),
    ad Array(UInt16),
    pl Array(UInt16),
    created_at DateTime DEFAULT now()
)
ENGINE = MergeTree()
PARTITION BY (sample_id, chromosome)
ORDER BY (sample_id, chromosome, position, id)
SETTINGS index_granularity = 8192;

ALTER TABLE variants ADD INDEX IF NOT EXISTS idx_chromosome_position (chromosome, position) TYPE minmax GRANULARITY 1;
ALTER TABLE variants ADD INDEX IF NOT EXISTS idx_gene_id (gene_id) TYPE set(0) GRANULARITY 1;
ALTER TABLE variants ADD INDEX IF NOT EXISTS idx_variant_type (variant_type) TYPE set(0) GRANULARITY 1;
ALTER TABLE variants ADD INDEX IF NOT EXISTS idx_consequence (consequence) TYPE set(0) GRANULARITY 1;

CREATE TABLE IF NOT EXISTS variant_density (
    sample_id String,
    chromosome String,
    window_size UInt32,
    start_pos UInt32,
    end_pos UInt32,
    snp_count UInt32,
    indel_count UInt32,
    sv_count UInt32,
    total_count UInt32,
    created_at DateTime DEFAULT now()
)
ENGINE = SummingMergeTree()
PARTITION BY (sample_id, chromosome)
ORDER BY (sample_id, chromosome, window_size, start_pos)
SETTINGS index_granularity = 1024;

CREATE TABLE IF NOT EXISTS samples (
    id String,
    name String,
    description String,
    file_name String,
    file_size UInt64,
    variant_count UInt64,
    status Enum('uploading', 'parsing', 'indexing', 'completed', 'failed'),
    error_message String,
    upload_progress UInt8 DEFAULT 0,
    parse_progress UInt8 DEFAULT 0,
    created_at DateTime DEFAULT now(),
    updated_at DateTime DEFAULT now()
)
ENGINE = ReplacingMergeTree(updated_at)
ORDER BY id
SETTINGS index_granularity = 16;

CREATE TABLE IF NOT EXISTS genes (
    id String,
    symbol String,
    name String,
    chromosome String,
    start_pos UInt32,
    end_pos UInt32,
    strand Int8,
    biotype String,
    description String,
    created_at DateTime DEFAULT now()
)
ENGINE = MergeTree()
ORDER BY (chromosome, start_pos, id)
SETTINGS index_granularity = 256;

ALTER TABLE genes ADD INDEX IF NOT EXISTS idx_gene_symbol (symbol) TYPE bloom_filter GRANULARITY 1;
