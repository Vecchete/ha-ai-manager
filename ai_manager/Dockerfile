FROM ghcr.io/home-assistant/base-debian:trixie

ARG BUILD_ARCH=amd64
ARG BUILD_VERSION=0.9.0
ARG TTYD_VERSION=1.7.7
ARG GH_VERSION=2.107.0

SHELL ["/bin/bash", "-o", "pipefail", "-c"]

# The base, the shell and the services
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ca-certificates curl wget gnupg2 git jq bash bash-completion build-essential pkg-config \
        sudo procps psmisc file less nano vim tmux screen unzip zip xz-utils bzip2 locales tzdata \
        ugrep fd-find bat tree ncdu htop man-db lrzsz \
        nginx openssl python3 python3-yaml python3-venv python3-cryptography \
    && ln -s /usr/bin/batcat /usr/local/bin/bat \
    && ln -s /usr/bin/fdfind /usr/local/bin/fd \
    && rm -rf /var/lib/apt/lists/* \
    && rm -f /etc/nginx/sites-enabled/default

# The network toolbox
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        openssh-client sshpass rsync iproute2 net-tools iputils-ping iputils-arping iputils-tracepath \
        traceroute mtr-tiny tcpdump tshark nmap arp-scan ndisc6 dnsutils ldnsutils whois ipcalc sipcalc \
        netcat-openbsd socat telnet snmp iperf3 ethtool bridge-utils vlan httpie lsof strace wakeonlan \
        avahi-utils adb conntrack iptables nftables fping tcptraceroute bind9-host knot-dnsutils \
        netdiscover hping3 ngrep iftop nload vnstat sslscan mosquitto-clients \
        bmon iptraf-ng termshark masscan speedtest-cli \
        python3-scapy inetutils-telnet moreutils bubblewrap \
        sqlite3 yamllint shellcheck shfmt gettext-base patch diffutils colordiff dos2unix \
    && rm -rf /var/lib/apt/lists/*

# What the servers and the terminal need from the system and AI Manager does not install itself: a browser and
# the libraries it loads (kindly-web-search drives an installed Chromium, crawl4ai and Playwright can use it too),
# the fonts it draws with, the libraries paddleocr loads, the libraries GenieACS's MongoDB loads (the engine downloads
# mongod, which links libcurl, libssl and liblzma), and the media, document and share tools the
# agents use. The runtimes (Node.js, uv, Python, ripgrep, pandoc), Typst for PDF files and the other
# tools of the servers' definitions are not here: AI Manager installs and updates them itself, in /data or with
# sudo.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        chromium fonts-liberation fonts-noto-color-emoji fonts-noto-cjk \
        ffmpeg imagemagick exiftool poppler-utils qpdf ghostscript graphviz csvkit \
        mariadb-client smbclient cifs-utils nfs-common \
        libnss3 libgbm1 libasound2t64 libatk1.0-0t64 libatk-bridge2.0-0t64 libcups2t64 libxkbcommon0 \
        libxcomposite1 libxdamage1 libxfixes3 libxrandr2 libpango-1.0-0 libcairo2 \
        libgomp1 libgl1 libglib2.0-0t64 libsm6 libxext6 libxrender1 \
        libcurl4t64 libssl3t64 liblzma5 \
        libcap2-bin \
    && rm -rf /var/lib/apt/lists/*

# Packet capture for the agent user, which is not root. Only the raw socket: a program that asks for a
# capability the container lacks, such as net_admin, does not start at all.
RUN setcap cap_net_raw+eip /usr/bin/dumpcap \
    && setcap cap_net_raw+eip "$(command -v tcpdump)"

# ttyd from its GitHub release (Debian does not package it), checked against SHA256SUMS
RUN case "${BUILD_ARCH}" in amd64) arch=x86_64 ;; aarch64) arch=aarch64 ;; *) exit 1 ;; esac \
    && cd /tmp \
    && curl -fsSLO "https://github.com/tsl0922/ttyd/releases/download/${TTYD_VERSION}/ttyd.${arch}" \
    && curl -fsSL "https://github.com/tsl0922/ttyd/releases/download/${TTYD_VERSION}/SHA256SUMS" \
        | grep " ttyd.${arch}\$" | sha256sum -c - \
    && install -m 0755 "ttyd.${arch}" /usr/local/bin/ttyd \
    && rm "ttyd.${arch}" \
    && ttyd --version

# gh, GitHub's command line, from its GitHub release, checked against the release's checksums. It serves the first
# minutes of a new install: after that AI Manager runs a copy of its own in /data, kept at the newest release. Either one
# gets the token of the github MCP server from AI Manager at every call.
RUN case "${BUILD_ARCH}" in amd64) arch=amd64 ;; aarch64) arch=arm64 ;; *) exit 1 ;; esac \
    && file="gh_${GH_VERSION}_linux_${arch}.tar.gz" \
    && cd /tmp \
    && curl -fsSLO "https://github.com/cli/cli/releases/download/v${GH_VERSION}/${file}" \
    && curl -fsSL "https://github.com/cli/cli/releases/download/v${GH_VERSION}/gh_${GH_VERSION}_checksums.txt" \
        | grep " ${file}\$" | sha256sum -c - \
    && tar -xzf "${file}" --strip-components=2 -C /usr/local/bin "gh_${GH_VERSION}_linux_${arch}/bin/gh" \
    && rm "${file}" \
    && gh --version

# The copy of AI Manager the app starts with: a git bundle of its main branch. The deploy puts one in the build
# context, so its image carries the exact commit it was built with. Any other build, Home Assistant's from this
# repository or CI's, has none and makes it from GitHub. config.yaml comes along because a COPY needs one file that
# is there, and a new version of the app then takes a new copy. At the first start the boot step clones the bundle
# into /data/app/ai-manager, which then updates itself from GitHub.
COPY config.yaml service.bundle* /usr/lib/ai-manager/
RUN cd /usr/lib/ai-manager \
    && if [ ! -f service.bundle ]; then \
        git clone --quiet --bare --single-branch --branch main \
            https://github.com/Vecchete/ai-manager-service.git /tmp/service \
        && git -C /tmp/service bundle create "${PWD}/service.bundle" main \
        && rm -rf /tmp/service; \
    fi \
    && git bundle list-heads service.bundle | grep -q ' refs/heads/main$'

# The agent user: the agents, their terminal and the MCP servers run as it, since Claude Code refuses full
# access as root. Its home is in the app's data, so it survives updates. The daemon stays root.
RUN useradd --uid 1000 --user-group --home-dir /data/home --no-create-home --shell /bin/bash agent \
    && usermod -aG adm,dialout,plugdev agent \
    && printf 'agent ALL=(ALL) NOPASSWD:ALL\n' > /etc/sudoers.d/agent \
    && chmod 0440 /etc/sudoers.d/agent \
    && visudo -cf /etc/sudoers.d/agent

COPY rootfs /

RUN chmod 0755 /usr/bin/ai-manager /etc/s6-overlay/s6-rc.d/*/run \
    && python3 /usr/lib/ai-manager-boot/aim_boot.py --help > /dev/null

# The container's command: what Home Assistant sends to the app's standard input, passed on to AI Manager.
CMD ["/usr/bin/python3", "/usr/lib/ai-manager-boot/aim_stdin.py"]

LABEL \
    io.hass.type="app" \
    io.hass.version="${BUILD_VERSION}" \
    io.hass.arch="${BUILD_ARCH}" \
    org.opencontainers.image.title="AI Manager" \
    org.opencontainers.image.source="https://github.com/Vecchete/ha-ai-manager" \
    org.opencontainers.image.licenses="MIT"
