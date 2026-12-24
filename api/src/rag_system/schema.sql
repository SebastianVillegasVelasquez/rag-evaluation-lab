CREATE EXTENSION IF NOT EXISTS vector;

-- What is indexed. The fingerprint changes with the chunks or the model.
CREATE TABLE IF NOT EXISTS indexed_documents (
    configuration text NOT NULL,
    document text NOT NULL,
    fingerprint text NOT NULL,
    indexed_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (configuration, document)
);

-- Without a vector index: with a few thousand chunks an exact search is fast, and
-- an approximate one would add its own errors to the comparison.
CREATE TABLE IF NOT EXISTS chunks (
    configuration text NOT NULL,
    document text NOT NULL,
    start_index integer NOT NULL,
    end_index integer NOT NULL,
    content text NOT NULL,
    embedding vector(384) NOT NULL,
    PRIMARY KEY (configuration, document, start_index),
    FOREIGN KEY (configuration, document)
        REFERENCES indexed_documents ON DELETE CASCADE
);
