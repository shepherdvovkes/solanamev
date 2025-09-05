FROM ubuntu:22.04

# Установка зависимостей для работы с большими объемами данных
RUN apt-get update && apt-get install -y \
    curl \
    wget \
    gnupg \
    software-properties-common \
    ca-certificates \
    bc \
    htop \
    iotop \
    rsync \
    lsof \
    python3 \
    python3-pip \
    && rm -rf /var/lib/apt/lists/*

# Установка Solana CLI будет выполнена во время запуска контейнера
# RUN curl -sSfL https://release.solana.com/v1.18.4/install | sh

# Создание директорий для больших объемов данных
RUN mkdir -p /solana/ledger /solana/accounts /solana/config /solana/logs /solana/snapshots

# Копирование конфигурации
COPY solana-config.yml /solana/config/
COPY start-validator.sh /solana/

# Установка прав
RUN chmod +x /solana/start-validator.sh

# Настройка системы для работы с большими файлами
RUN echo "* soft nofile 65536" >> /etc/security/limits.conf && \
    echo "* hard nofile 65536" >> /etc/security/limits.conf && \
    echo "vm.max_map_count=262144" >> /etc/sysctl.conf

# Открытие портов
EXPOSE 8899 8900 9900 8001 8002 8003 8004 8005 8006 8007 8008

# Настройка рабочей директории
WORKDIR /solana

# Создание скрипта для мониторинга дискового пространства
RUN echo '#!/bin/bash\n\
echo "=== Solana Testnet Disk Usage ==="\n\
df -h /solana\n\
echo "=== Ledger Size ==="\n\
du -sh /solana/ledger 2>/dev/null || echo "Ledger not initialized"\n\
echo "=== Accounts Size ==="\n\
du -sh /solana/accounts 2>/dev/null || echo "Accounts not initialized"\n\
echo "=== Logs Size ==="\n\
du -sh /solana/logs 2>/dev/null || echo "Logs not initialized"\n\
' > /solana/check-disk-usage.sh && chmod +x /solana/check-disk-usage.sh

# Healthcheck для мониторинга состояния
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:8899/health || exit 1

CMD ["/solana/start-validator.sh"]
