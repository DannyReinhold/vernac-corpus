#!/usr/bin/env bash
set -euo pipefail

directory=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
: "${VERNAC_TEST_CLASSPATH:?Set the Vernac 1.0.0, Spring MVC and Spring Test classpath}"
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
mkdir "$work/classes"
families=(service port event patch http)

for family in "${families[@]}"; do
    java -cp "$VERNAC_TEST_CLASSPATH" "$directory/Compile.java" \
        "$directory/$family/src/main/vernac" "$work/generated/$family"
done
find "$work/generated" -name '*.java' -print0 | \
    xargs -0 javac --release 25 -proc:none -cp "$VERNAC_TEST_CLASSPATH" -d "$work/classes"
javac --release 25 -proc:none -cp "$work/classes:$VERNAC_TEST_CLASSPATH" \
    -d "$work/classes" "$directory/BehaviorChecks.java"
for family in "${families[@]}"; do
    java -cp "$work/classes:$VERNAC_TEST_CLASSPATH" BehaviorChecks "$family"
done
