# ADR-002 — Java 21 (e não Java 8) para o Cosmic

- **Status:** Aceita
- **Data:** 2026-12-09

## Problema

O pedido inicial cita "Java 8". O Cosmic declara `<java.version>21` (`pom.xml:47`), compila e roda com `maven:3.9.6-amazoncorretto-21` e `amazoncorretto:21` (`Dockerfile:7,30`), usa `record` (`net/ChannelDependencies.java:8`), e o CI usa JDK 21. Ele não compila em Java 8. O host não tem Java nem Maven.

## Alternativas

1. **Java 21 (Amazon Corretto 21) só dentro de containers.**
2. Fazer backport do Cosmic para Java 8.
3. Usar um servidor v83 antigo compatível com Java 8 (HeavenMS original, OdinMS).
4. Instalar JDK 21 + Maven no Windows.

## Comparação

| Critério | 1. Java 21 em container | 2. Backport 8 | 3. Servidor antigo | 4. JDK no host |
|---|---|---|---|---|
| Complexidade | Baixa: o Dockerfile upstream já faz isso | Alta: records, APIs novas, dependências (Netty 4.2, Hikari 6, Liquibase 4.32 exigem Java ≥ 11/17) | Média, com perda de correções do Cosmic | Baixa, mas duplica o ambiente |
| Manutenção | Igual ao upstream | Fork divergente permanente | Código sem manutenção | Duas fontes de verdade |
| Custo | Zero | Alto | Alto (bugs antigos) | Baixo |
| Segurança | Java 21 é LTS com patches | Java 8 em fim de suporte público em várias distros, dependências velhas | Pior | Igual a (1) |

## Decisão

**Java 21 LTS (Amazon Corretto 21), usado apenas em containers** (build multi-stage com Maven 3.9.x). A premissa "Java 8" está **corrigida** e não deve voltar a ser usada.

## Consequências

- O usuário não instala Java nem Maven. O IDE pode usar um JDK 21 opcional só para navegar no código, sem impacto no build.
- Imagens fixadas por digest a partir da Fase 2.
- Heap definido explicitamente (`JAVA_TOOL_OPTIONS=-Xmx1536m` na VPS de 4 GB), porque o Dockerfile upstream não define `-Xmx`.
