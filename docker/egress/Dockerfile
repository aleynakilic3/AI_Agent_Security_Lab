FROM ubuntu:24.04
RUN apt-get update \
 && apt-get install -y --no-install-recommends squid ca-certificates \
 && rm -rf /var/lib/apt/lists/*
RUN mkdir -p /var/log/squid /var/spool/squid /var/run/squid \
 && chown -R proxy:proxy /var/log/squid /var/spool/squid /var/run/squid
COPY docker/squid.conf /etc/squid/squid.conf
EXPOSE 3128
CMD ["sh", "-c", "rm -f /run/squid.pid /var/run/squid.pid; exec squid -N -d 1"]