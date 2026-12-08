import com.sun.net.httpserver.HttpServer;
import java.lang.reflect.Proxy;
import java.lang.reflect.InvocationTargetException;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicReference;

import org.springframework.beans.factory.ObjectProvider;
import org.springframework.beans.factory.support.DefaultListableBeanFactory;
import org.springframework.core.env.Environment;
import org.springframework.mock.env.MockEnvironment;
import org.vernac.runtime.events.EventHandler;
import org.vernac.runtime.http.HttpAdapterClient;
import org.vernac.runtime.ports.LocalIntegrationException;
import org.vernac.runtime.ports.PortRejectedException;
import org.vernac.runtime.ports.RemoteIntegrationException;

class RuntimeChecks {
    private static final ObjectProvider<EventHandler> EVENTS =
            new DefaultListableBeanFactory().getBeanProvider(EventHandler.class);

    static void require(boolean passed, String label) {
        if (!passed) throw new AssertionError(label);
        System.out.println("PASS: " + label);
    }

    static Class<?> domain(String namespace, String name) throws Exception {
        return Class.forName(namespace + ".domain." + name);
    }

    static Class<?> useCase(String namespace, String name) throws Exception {
        return Class.forName(namespace + ".usecase." + name);
    }

    static Object value(String namespace, String name, Class<?> component, Object value) throws Exception {
        return domain(namespace, name).getMethod("of", component).invoke(null, value);
    }

    static Object repository(Class<?> contract, Object entity, List<String> operations) {
        return Proxy.newProxyInstance(contract.getClassLoader(), new Class<?>[]{contract}, (proxy, method, args) -> {
            operations.add(method.getName());
            return switch (method.getName()) {
                case "byId" -> entity;
                case "save" -> {
                    if (args[0] != entity) throw new AssertionError("Unexpected aggregate saved");
                    yield null;
                }
                default -> throw new AssertionError("Unplanned repository call " + method.getName());
            };
        });
    }

    static void collection(String id, String namespace, int offset) throws Exception {
        var kit = domain(namespace, "Kit");
        var supplies = domain(namespace, "KitSupplies");
        var empty = supplies.getMethod("empty").invoke(null);
        var total = value(namespace, "TotalPieces", int.class, 0);
        var entity = kit.getMethod("create", supplies, total.getClass()).invoke(null, empty, total);
        var kitId = kit.getMethod("id").invoke(entity);
        var contract = domain(namespace, "KitRepository");
        var operations = new ArrayList<String>();
        var math = domain(namespace, "KitMath");
        var packType = useCase(namespace, "PackSupply");
        var pack = packType.getConstructor(ObjectProvider.class, contract, math)
                .newInstance(EVENTS, repository(contract, entity, operations), math.getConstructor().newInstance());
        var code = value(namespace, "SupplyCode", String.class, "Wire");
        var execute = packType.getMethod("execute", kitId.getClass(), code.getClass(), domain(namespace, "Amount"));
        Object result = null;
        for (int n : new int[]{offset, offset + 1}) {
            result = execute.invoke(pack, kitId, code, value(namespace, "Amount", int.class, n));
            if (result.getClass().getMethod("supplyId").invoke(result) == null)
                throw new AssertionError("Missing new entity id");
        }
        var actual = result.getClass().getMethod("total").invoke(result);
        require(actual.equals(value(namespace, "TotalPieces", int.class, offset * 2 + 1)), id + ".computed-result");
        require(operations.equals(List.of("byId", "save", "byId", "save")), id + ".load-mutate-save");
    }

    static void query(String id, String namespace, int offset) throws Exception {
        var entry = domain(namespace, "DirectoryEntry");
        var name = value(namespace, "EntryName", String.class, "Loom");
        var weight = value(namespace, "ListingWeight", int.class, offset);
        var phase = domain(namespace, "ListingPhase");
        var draft = phase.getField("DRAFT").get(null);
        var entity = entry.getMethod("create", name.getClass(), weight.getClass(), phase)
                .invoke(null, name, weight, draft);
        var entryId = entry.getMethod("id").invoke(entity);
        var contract = domain(namespace, "DirectoryRepository");
        var policy = domain(namespace, "DirectoryPolicy");
        var operations = new ArrayList<String>();
        var useCase = useCase(namespace, "PublishEntry");
        var publish = useCase.getConstructor(ObjectProvider.class, contract, policy)
                .newInstance(EVENTS, repository(contract, entity, operations), policy.getConstructor().newInstance());
        require(useCase.getMethod("execute", entryId.getClass()).invoke(publish, entryId).toString().equals("LISTED"),
                id + ".publish-policy-result");
        require(operations.equals(List.of("byId", "save")), id + ".publication-saved");
    }

    static void port(String id, String namespace, int offset) throws Exception {
        var config = new MockEnvironment();
        var adapterType = Class.forName(namespace + ".adapter.outbound.CalibratedProbe");
        var contract = domain(namespace, "ReadingProbe");
        var classifyType = useCase(namespace, "ClassifyProbe");
        var policy = domain(namespace, "ReadoutPolicy");
        var constructor = classifyType.getConstructor(ObjectProvider.class, contract, policy);
        for (int adjustment : new int[]{1, -130 - offset}) {
            config.setProperty(namespace + ".offset", Integer.toString(adjustment));
            var probe = adapterType.getConstructor(Clock.class, Environment.class).newInstance(Clock.systemUTC(), config);
            var readType = useCase(namespace, "ReadProbe");
            var read = readType.getConstructor(ObjectProvider.class, contract).newInstance(EVENTS, probe);
            require(readType.getMethod("execute").invoke(read)
                    .equals(value(namespace, "Reading", int.class, 130 + offset + adjustment)),
                    id + ".configured-reading-" + adjustment);
            var classify = constructor.newInstance(EVENTS, probe, policy.getConstructor().newInstance());
            require(classifyType.getMethod("execute").invoke(classify).toString()
                            .equals(adjustment > 0 ? "ABOVE_FREEZING" : "NOT_ABOVE_FREEZING"),
                    id + ".computed-band-" + adjustment);
        }
    }

    record Reply(int status, String body) {}

    static void rest(String id, String namespace, int offset) throws Exception {
        var reply = new AtomicReference<>(new Reply(200, "{\"shelfMark\":\"A-31\"}"));
        var receivedMethod = new AtomicReference<String>();
        var receivedPath = new AtomicReference<String>();
        var server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/", exchange -> {
            try (exchange) {
                receivedMethod.set(exchange.getRequestMethod());
                receivedPath.set(exchange.getRequestURI().getPath());
                var output = reply.get();
                byte[] bytes = output.body().getBytes(StandardCharsets.UTF_8);
                exchange.getResponseHeaders().set("Content-Type", "application/json");
                exchange.sendResponseHeaders(output.status(), bytes.length);
                exchange.getResponseBody().write(bytes);
            }
        });
        server.start();
        try {
            var uri = URI.create("http://127.0.0.1:" + server.getAddress().getPort());
            var client = new HttpAdapterClient(HttpClient.newHttpClient(), Duration.ofSeconds(5), 8192);
            var adapter = Class.forName(namespace + ".adapter.outbound.CatalogHttp")
                    .getConstructor(HttpAdapterClient.class, URI.class).newInstance(client, uri);
            var useCase = useCase(namespace, "LocateEntry");
            var locate = useCase.getConstructor(ObjectProvider.class, domain(namespace, "CatalogGateway"))
                    .newInstance(EVENTS, adapter);
            var key = domain(namespace, "CatalogId");
            var catalogId = key.getMethod("create").invoke(null);
            var expectedPath = "/entries/" + key.getMethod("value").invoke(catalogId);
            var execute = useCase.getMethod("execute", key);
            var result = (Optional<?>) execute.invoke(locate, catalogId);
            require(result.get().equals(value(namespace, "LocationTag", String.class, "A-31"))
                    && "GET".equals(receivedMethod.get()) && expectedPath.equals(receivedPath.get()),
                    id + ".path-and-response-mapping");
            reply.set(new Reply(404, "{}"));
            require(((Optional<?>) execute.invoke(locate, catalogId)).isEmpty(), id + ".404-absent");
            for (var entry : new Reply[]{new Reply(422, "{\"code\":\"SEALED\"}"), new Reply(409, "{\"meta\":{}}")}) {
                reply.set(entry);
                try {
                    execute.invoke(locate, catalogId);
                    throw new AssertionError("Expected port rejection");
                } catch (InvocationTargetException failed) {
                    var expected = entry.status() == 422 ? "LOCKED_ENTRY" : "MISSING_REASON";
                    require(failed.getCause() instanceof PortRejectedException rejected
                            && rejected.code().name().equals(expected), id + "." + expected);
                }
            }
            reply.set(new Reply(429, "{\"attempts\":" + offset + "}"));
            try {
                execute.invoke(locate, catalogId);
                throw new AssertionError("Expected remote integration failure");
            } catch (InvocationTargetException failed) {
                require(failed.getCause() instanceof RemoteIntegrationException remote
                        && remote.category().name().equals("RATE_LIMITED"), id + ".remote-rate-limit");
            }
            reply.set(new Reply(409, "{}"));
            try {
                adapter.getClass().getMethod("purge").invoke(adapter);
                throw new AssertionError("Expected purge conflict");
            } catch (InvocationTargetException failed) {
                var expected = offset % 2 == 0 ? RemoteIntegrationException.class : LocalIntegrationException.class;
                require(expected.isInstance(failed.getCause()) && "DELETE".equals(receivedMethod.get()),
                        id + ".purge-error-classification");
            }
        } finally {
            server.stop(0);
        }
    }

    public static void main(String[] args) throws Exception {
        int offset = Integer.parseInt(args[3]);
        switch (args[0]) {
            case "port" -> port(args[1], args[2], offset);
            case "collection" -> collection(args[1], args[2], offset);
            case "query" -> query(args[1], args[2], offset);
            case "rest" -> rest(args[1], args[2], offset);
            default -> throw new IllegalArgumentException(args[0]);
        }
    }
}
