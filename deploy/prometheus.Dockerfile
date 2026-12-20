FROM prom/prometheus:v3.5.0
COPY prometheus.yml /etc/prometheus/prometheus.yml
COPY rules.yml /etc/prometheus/support-rules.yml
