# Replay the cross-artifact provider binding

Use Java 25 and the Vernac 1.0.0 compiler and runtime classpath. From the
corpus root:

```sh
java -cp "$VERNAC_TEST_CLASSPATH" data/evidence/module-port/ReplayModule.java data/evidence/module-port
```

The runner publishes separate module descriptors to the compiler, resolves
the application against them and checks generated composition. Its assertions
cover type reuse and provider binding generation.
