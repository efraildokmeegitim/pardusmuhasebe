#!/usr/bin/env bash
set -e
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"

# Java binary resolver
JAVA_CMD=""
if [ -x "$DIR/java-8-openjdk-amd64/jre/bin/java" ]; then
    JAVA_CMD="$DIR/java-8-openjdk-amd64/jre/bin/java"
elif [ -x "/opt/ebyn/java-8-openjdk-amd64/jre/bin/java" ]; then
    JAVA_CMD="/opt/ebyn/java-8-openjdk-amd64/jre/bin/java"
elif [ -x "/usr/lib/jvm/java-8-openjdk-amd64/jre/bin/java" ]; then
    JAVA_CMD="/usr/lib/jvm/java-8-openjdk-amd64/jre/bin/java"
elif command -v java >/dev/null 2>&1; then
    JAVA_CMD="java"
else
    echo "Hata: Java bulunamadı. Lütfen Java (JRE) yükleyin." >&2
    exit 1
fi

mkdir -p "$DIR/beyannameler" "$DIR/paketler"

exec "$JAVA_CMD" \
    -Xmx512m \
    -Dcom.cs.uid.renderer.java.runtime.UIBeanClassCache.packageName= \
    -Dcom.cs.uid.renderer.java.runtime.UIBeanClassCache.checkForModification=false \
    -classpath ".:beydef.jar:bdp.jar:csfc.jar:debugger.jar:cs_mdi.jar:lf.jar:JavaRenderer.jar:ice-5_06_3.jar" \
    bdp_mf "$@"
