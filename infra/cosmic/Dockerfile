# Imagem do servidor Cosmic para o msidle (tarefa 1.5, ADR-002/003/008).
#
# Diferenças em relação ao Dockerfile do próprio Cosmic:
#   - não copia wz/: os dados do servidor entram por volume somente leitura
#     (data/server-wz -> /opt/server/wz), ver ADR-003;
#   - não copia config.yaml: ele é gerado em data/config/ por
#     scripts/init_local_env.py e montado somente leitura;
#   - roda como usuário sem privilégios, não como root;
#   - runtime só com JRE (imagem menor que o JDK).
#
# Contexto de build: vendor/cosmic (definido no compose.yaml da raiz).

# --- Estágio 1: compila o JAR ---
FROM maven:3.9.6-amazoncorretto-21 AS jar
WORKDIR /opt/cosmic
COPY pom.xml ./pom.xml
COPY src ./src
# Cache do repositório Maven entre builds (só existe no build, não na imagem).
RUN --mount=type=cache,target=/root/.m2 \
    mvn -f ./pom.xml clean package -Dmaven.test.skip -T 1C

# --- Estágio 2: runtime ---
FROM eclipse-temurin:21-jre

RUN useradd --system --uid 10001 --home-dir /opt/server --shell /usr/sbin/nologin cosmic

WORKDIR /opt/server
COPY --from=jar /opt/cosmic/target/Cosmic.jar ./Server.jar
# Scripts de NPC/quest/evento (código AGPL do Cosmic, não são assets proprietários).
COPY scripts ./scripts/
# logs/ é o único lugar onde o servidor escreve; vira volume no compose.
RUN mkdir -p /opt/server/logs /opt/server/wz && chown -R cosmic:cosmic /opt/server/logs

USER cosmic

# Só documentação: o compose não publica estas portas no host.
# 8484 = login; 7575+ = canais (mundo 0, canais 1-3).
EXPOSE 8484 7575 7576 7577

# Opções extras da JVM (ex.: -Xmx) vêm de JDK_JAVA_OPTIONS, lida pelo próprio launcher do Java.
ENTRYPOINT ["java", "-Dwz-path=/opt/server/wz", "-jar", "./Server.jar"]
