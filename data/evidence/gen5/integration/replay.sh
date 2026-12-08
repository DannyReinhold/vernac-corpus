#!/usr/bin/env bash
set -euo pipefail
d=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
: "${VERNAC_TEST_CLASSPATH:?Set the Vernac and PostgreSQL JDBC classpath}"
: "${VERNAC_TEST_JDBC_URL:?Set the URL of a fresh disposable PostgreSQL database}"
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
java -cp "$VERNAC_TEST_CLASSPATH" "$d/../../behavior-contracts/Compile.java" "$d/src/main/vernac" "$work/generated"
find "$work/generated" -name '*.java' -print0 | xargs -0 javac --release 25 -proc:none -cp "$VERNAC_TEST_CLASSPATH" -d "$work"
javac --release 25 -proc:none -cp "$work:$VERNAC_TEST_CLASSPATH" -d "$work" "$d/IntegrationChecks.java"
java -cp "$work:$VERNAC_TEST_CLASSPATH" IntegrationChecks "$d/src/main/vernac"
