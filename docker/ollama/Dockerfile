# Match Windows Ollama for the comparison; no host ROCm installation.
FROM ollama/ollama:0.40.16-rocm@sha256:85b3c895222b1ddc9d63c40b20fc74f37a37593dcbbdfbf28910a925e43ead00
ADD --checksum=sha256:28ded1254811192ebace1f76c0227580184af7b27ab2475fb9728295a702d541 https://github.com/ROCm/librocdxg/releases/download/v1.2.2/rocdxg-roct_1.2.2_amd64.deb /tmp/rocdxg.deb
RUN dpkg-deb -x /tmp/rocdxg.deb / && \
    cp /opt/rocm/lib/librocdxg.so /usr/lib/librocdxg.so && \
    mkdir -p /usr/share/rocdxg && \
    cp /opt/rocm/share/rocdxg/dids.conf /usr/share/rocdxg/dids.conf
ENV HSA_ENABLE_DXG_DETECTION=1

COPY --chmod=755 start.sh /usr/local/bin/start-ollama
ENTRYPOINT ["/usr/local/bin/start-ollama"]
CMD ["serve"]
