# The course warehouse as a small image: the start-up scripts and the data are copied in when the image is built,
# so Docker Desktop never has to share a folder from your laptop with the container. This avoids the macOS
# "operation not permitted" error for folders under Documents or Desktop, and Windows folder-sharing prompts.
FROM pgvector/pgvector:pg17
COPY init/ /docker-entrypoint-initdb.d/
COPY data/ /warehouse-data/
