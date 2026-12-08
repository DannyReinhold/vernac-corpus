# Vernac 1.0.0 behavior checks

Five BARE reference models exercise generated behavior.

| Family | What the replay checks |
| --- | --- |
| Service | A use case reaches the injected policy, accepts an ordinary code and rejects a reserved code. |
| Port | The actual generated adapter reads typed Spring configuration and returns different results for positive and negative offsets through the use case. |
| Event | A generated use case emits inside an H2-backed Spring transaction. The real runtime routes to the generated synchronous listener and calls the recording contract. The index and event storage are test doubles. |
| PATCH | The generated parser, mapping and serializer preserve set, clear and unchanged. |
| HTTP | MockMvc dispatches to the generated endpoint and verifies status, UUID, response JSON, malformed input and a domain rejection. |

Use Java 25. Set `VERNAC_TEST_CLASSPATH` to the Vernac 1.0.0 compiler and
runtimes, Spring MVC and Spring Test 7.0.10 and their dependencies, Servlet
6.1 and H2 2.4.240. Then run from the corpus root.

```sh
bash data/evidence/behavior-contracts/replay.sh
python3 data/evidence/behavior-contracts/replay-langcover.py
```

The second replay also compiles the exact 14 previously model-check-only
PATCH and inbound HTTP answers straight from the corpus. It verifies all
three tri-state cases for each PATCH answer and successful JSON mapping plus
malformed JSON for each HTTP answer.
