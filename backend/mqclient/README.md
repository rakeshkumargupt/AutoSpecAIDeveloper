# IBM MQ Redistributable Client

Place the IBM MQ redistributable client tarball here as `mqclient.tar.gz`.

## Download

```bash
wget "https://public.dhe.ibm.com/ibmdl/export/pub/software/websphere/messaging/mqdev/redist/9.3.0.0-IBM-MQC-Redist-LinuxX64.tar.gz" \
     -O backend/mqclient/mqclient.tar.gz
```

## Why it's bundled

The Docker build uses `COPY backend/mqclient/mqclient.tar.gz` to avoid
any network dependency during `docker compose build`. The tarball provides
the MQ headers (`inc/cmqc.h`) and shared libraries (`lib64/libmqic_r.so`)
needed to compile and run `pymqi`.

## Version

Currently using: **9.3.0.0-IBM-MQC-Redist-LinuxX64**  
Compatible with: `ibmcom/mq:latest` (9.2.x / 9.3.x server)

