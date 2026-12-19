FROM localhost/base-builder:dev

LABEL io.k8s.description="S2I builder image for Java (Maven/Gradle)"

ENV JAVA_VERSION=25 \
    GRADLE_VERSION=9.8.2 \
    MAVEN_VERSION=3.10.3

ENV JAVA_HOME=/usr/lib/jvm/java-${JAVA_VERSION}-openjdk
ENV PATH="/opt/maven/bin:/opt/gradle/bin:${JAVA_HOME}/bin:${PATH}"

COPY --chown=1001:0 ./s2i/bin/ /usr/libexec/s2i

RUN microdnf install -y --nodocs --setopt=install_weak_deps=0 \
        java-${JAVA_VERSION}-openjdk-devel && \
    microdnf clean all && \
    mkdir -p /opt/maven && \
    curl -fsSL "https://downloads.apache.org/maven/maven-3/${MAVEN_VERSION}/binaries/apache-maven-${MAVEN_VERSION}-bin.tar.gz" -o /tmp/maven.tar.gz && \
    curl -fsSL "https://downloads.apache.org/maven/maven-3/${MAVEN_VERSION}/binaries/apache-maven-${MAVEN_VERSION}-bin.tar.gz.sha512" -o /tmp/maven.tar.gz.sha512 && \
    echo "$(cut -d' ' -f1 /tmp/maven.tar.gz.sha512)  /tmp/maven.tar.gz" | sha512sum -c - && \
    tar -xzf /tmp/maven.tar.gz --strip-components=1 -C /opt/maven && \
    rm -f /tmp/maven.tar.gz /tmp/maven.tar.gz.sha512 && \
    curl -fsSL "https://services.gradle.org/distributions/gradle-${GRADLE_VERSION}-bin.zip" -o /tmp/gradle.zip && \
    unzip -q /tmp/gradle.zip -d /opt && \
    mv "/opt/gradle-${GRADLE_VERSION}" /opt/gradle && \
    rm -f /tmp/gradle.zip && \
    chmod +x /usr/libexec/s2i/*

USER 1001
