CREATE TABLE documents (
    digest VARCHAR PRIMARY KEY, analysed TIMESTAMPTZ, bytes BIGINT,
    words BIGINT, sentences BIGINT, mean_len DOUBLE,
    median_len DOUBLE, deviation DOUBLE
);
CREATE TABLE terms (
    digest VARCHAR, series VARCHAR, position SMALLINT, term VARCHAR, freq BIGINT,
    PRIMARY KEY (digest, series, position)
);
