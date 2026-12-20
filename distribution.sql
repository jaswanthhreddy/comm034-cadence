SELECT left(digest,10) AS code, words, sentences,
       round(mean_len,2) AS mean, round(deviation,2) AS deviation
FROM documents ORDER BY words DESC, digest LIMIT 40
