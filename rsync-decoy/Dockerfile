FROM ubuntu:22.04

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && \
    apt-get install -y \
        build-essential \
        wget \
        ca-certificates \
        xinetd \
        tcpdump \
        net-tools \
        procps \
        vim \
        && \
    rm -rf /var/lib/apt/lists/*

# Build rsync 2.6.7 from source
WORKDIR /tmp

RUN wget https://download.samba.org/pub/rsync/src/rsync-2.6.7.tar.gz && \
    tar -xzf rsync-2.6.7.tar.gz && \
    cd rsync-2.6.7 && \
    ./configure --prefix=/usr/local && \
    make -j"$(nproc)" && \
    make install && \
    cd / && \
    rm -rf /tmp/rsync-2.6.7*

RUN useradd -r -s /usr/sbin/nologin rsync

RUN mkdir -p /var/log/rsync \
             /srv/rsync/share/backup \
             /srv/rsync/share/documents

COPY rsyncd.conf /etc/rsyncd.conf
COPY entrypoint.sh /entrypoint.sh

RUN chmod +x /entrypoint.sh && \
    chown -R rsync:rsync /srv/rsync

EXPOSE 873

ENTRYPOINT ["/entrypoint.sh"]
