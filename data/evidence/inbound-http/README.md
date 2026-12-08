# Replay the generated inbound HTTP adapter

Use Java 25 and the Vernac 1.0.0 compiler, runtime and HTTP/JSON runtime
with Spring MVC, Spring Test and their runtime dependencies. The recorded
run used Spring 7.0.10. From the corpus root:

```sh
java -cp "$VERNAC_TEST_CLASSPATH" data/evidence/inbound-http/ReplayHttp.java data/evidence/inbound-http/src/main/vernac /tmp/berth-http-run
```

The runner compiles the generated Java and dispatches three requests via
Spring MockMvc to the actual generated controller and error advice.
