import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.time.Duration;
import java.nio.charset.StandardCharsets;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;
import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;
import org.vernac.runtime.DomainEvent;
import org.vernac.runtime.EventId;
import org.vernac.runtime.authorization.*;
import org.vernac.runtime.events.EventStorage;
import org.vernac.runtime.http.HttpAdapterClient;
import org.vernac.runtime.ports.LocalIntegrationException;
import org.vernac.runtime.tenancy.TenantContext;
import org.vernac.runtime.tenancy.TenantId;
import java.nio.file.Path;
import java.time.Clock;
import java.util.ArrayList;
import java.util.List;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.beans.factory.support.DefaultListableBeanFactory;
import org.springframework.core.env.Environment;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.jdbc.datasource.DriverManagerDataSource;
import org.springframework.mock.env.MockEnvironment;
import org.springframework.transaction.support.TransactionTemplate;
import org.vernac.compiler.persistence.MigrationPlanner;
import org.vernac.compiler.persistence.SchemaBuilder;
import org.vernac.compiler.persistence.SchemaModel;
import org.vernac.compiler.pipeline.VernacCompiler;
import org.vernac.runtime.events.EventHandler;

class PracticeChecks extends RuntimeChecks {
    private static final ObjectProvider<EventHandler> HANDLERS =
            new DefaultListableBeanFactory().getBeanProvider(EventHandler.class);

    static void kit(String id, String ns, int shape, boolean service) throws Exception {
        var kit = domain(ns, "Kit");
        var supplies = domain(ns, "KitSupplies");
        var total = domain(ns, "TotalPieces");
        var entity = kit.getMethod("create", supplies, total).invoke(null,
                supplies.getMethod("empty").invoke(null), value(ns, "TotalPieces", int.class, 0));
        var key = kit.getMethod("id").invoke(entity);
        var contract = domain(ns, "KitRepository");
        var math = domain(ns, "KitMath");
        var packType = useCase(ns, "PackSupply");
        var ops = new ArrayList<String>();
        var pack = packType.getConstructor(ObjectProvider.class, contract, math).newInstance(
                HANDLERS, repository(contract, entity, ops), math.getConstructor().newInstance());
        var code = value(ns, "SupplyCode", String.class, "Wire");
        var execute = packType.getMethod("execute", key.getClass(), code.getClass(), domain(ns, "Amount"));
        var first = execute.invoke(pack, key, code, value(ns, "Amount", int.class, 2));
        var second = execute.invoke(pack, key, code, value(ns, "Amount", int.class, 7));
        require(ops.equals(List.of("byId", "save", "byId", "save")), id + ".load-mutate-save");
        if (service) {
            var expected = new int[]{7, 4, 1}[shape];
            require(second.getClass().getMethod("total").invoke(second)
                    .equals(value(ns, "TotalPieces", int.class, expected)), id + ".service-result");
        } else {
            if (shape == 0) {
                var supplyId = first.getClass().getMethod("supplyId").invoke(first);
                kit.getMethod("unpack", supplyId.getClass()).invoke(entity, supplyId);
            } else if (shape == 1) {
                kit.getMethod("clearKit").invoke(entity);
            } else {
                require(kit.getMethod("supplyCount").invoke(entity).equals(2), id + ".count-not-amount");
            }
            int expected = new int[]{7, 0, 9}[shape];
            require(kit.getMethod("totalPieces").invoke(entity)
                    .equals(value(ns, "TotalPieces", int.class, expected)), id + ".mutation-total");
        }
    }

    static void configuredPort(String id, String ns, int shape, int number) throws Exception {
        var config = new MockEnvironment().withProperty(ns + ".offset", shape == 1 ? "-3000" : "2")
                .withProperty(ns + ".scale", "3");
        var adapter = Class.forName(ns + ".adapter.outbound.CalibratedProbe");
        var sensor = adapter.getConstructor(Clock.class, Environment.class).newInstance(Clock.systemUTC(), config);
        var read = useCase(ns, "ReadProbe");
        var caller = read.getConstructor(ObjectProvider.class, domain(ns, "ReadingProbe")).newInstance(HANDLERS, sensor);
        int base = 132 + shape + number * 3;
        int expected = shape == 0 ? (base * 3 + 2) : shape == 1 ? -999 : base + 2;
        var reading = read.getMethod("execute").invoke(caller);
        require(reading.equals(value(ns, "Reading", int.class, expected)), id + ".configuration-through-use-case");
        if (shape == 1) {
            for (int target : new int[]{-1000, -998}) {
                var boundary = new MockEnvironment().withProperty(ns + ".offset", String.valueOf(target - base));
                var boundarySensor = adapter.getConstructor(Clock.class, Environment.class)
                        .newInstance(Clock.systemUTC(), boundary);
                var boundaryCaller = read.getConstructor(ObjectProvider.class, domain(ns, "ReadingProbe"))
                        .newInstance(HANDLERS, boundarySensor);
                var actual = read.getMethod("execute").invoke(boundaryCaller);
                require(actual.equals(value(ns, "Reading", int.class, Math.max(-999, target))),
                        id + ".offset-boundary-" + target);
            }
        }
        if (shape == 2) {
            var review = useCase(ns, "ReviewReading");
            var identity = Class.forName(ns + ".adapter.outbound.IdentityReview").getConstructor().newInstance();
            var instance = review.getConstructor(ObjectProvider.class, domain(ns, "ReadingReview"))
                    .newInstance(HANDLERS, identity);
            require(reading.equals(review.getMethod("execute", reading.getClass()).invoke(instance, reading)),
                    id + ".native-second-port");
        }
    }

    static void query(String id, String ns, int shape, Path source) throws Exception {
        var db = new DriverManagerDataSource(System.getenv("VERNAC_TEST_JDBC_URL"),
                System.getenv().getOrDefault("VERNAC_TEST_DB_USER", "postgres"),
                System.getenv().getOrDefault("VERNAC_TEST_DB_PASSWORD", ""));
        var jdbc = new NamedParameterJdbcTemplate(db);
        var empty = SchemaModel.empty();
        var schema = new SchemaBuilder(new VernacCompiler().analyzeProject(source), empty).build();
        jdbc.getJdbcTemplate().execute(new MigrationPlanner().plan(empty, schema, MigrationPlanner.Options.safe()).sql());
        var tx = new TransactionTemplate(new DataSourceTransactionManager(db));
        var entry = domain(ns, "DirectoryEntry");
        var phase = domain(ns, "ListingPhase");
        var name = domain(ns, "EntryName");
        var weight = domain(ns, "ListingWeight");
        var repo = Class.forName(ns + ".adapter.outbound.jdbc.JdbcDirectoryRepository")
                .getConstructor(NamedParameterJdbcTemplate.class).newInstance(jdbc);
        var create = entry.getMethod("create", name, name, weight, phase);
        var save = repo.getClass().getMethod("save", entry);
        var minimum = value(ns, "ListingWeight", int.class, 2);
        var maximum = value(ns, "ListingWeight", int.class, 4);
        var a = create.invoke(null, value(ns, "EntryName", String.class, "Atlas"), null, minimum, phase.getField("OPEN").get(null));
        var b = create.invoke(null, value(ns, "EntryName", String.class, "Amber"), value(ns, "EntryName", String.class, "Alias"), maximum, phase.getField("OPEN").get(null));
        var c = create.invoke(null, value(ns, "EntryName", String.class, "Slate"), null, value(ns, "ListingWeight", int.class, 6), phase.getField("OPEN").get(null));
        tx.executeWithoutResult(status -> {
            try {
                for (Object item : List.of(a, b, c)) save.invoke(repo, item);
                if (shape == 0) {
                    var finder = repo.getClass().getMethod("paddedRange", weight, weight);
                    expectRows(finder.invoke(repo, minimum, maximum), List.of(a), id + ".exclusive-ceiling");
                    expectRows(finder.invoke(repo, minimum, null), List.of(a, b, c), id + ".absent-ceiling");
                } else if (shape == 1) {
                    expectRows(repo.getClass().getMethod("activeAlias", String.class).invoke(repo, "A"),
                            List.of(b), id + ".prefix-and-present-alias");
                } else {
                    expectRows(repo.getClass().getMethod("outsideWindow", weight, weight).invoke(repo, minimum, maximum),
                            List.of(c), id + ".excludes-both-boundaries");
                }
            } catch (ReflectiveOperationException error) {
                throw new IllegalStateException(error);
            }
        });
    }

    static void expectRows(Object rows, List<?> expected, String label) throws ReflectiveOperationException {
        require(expected.equals(rows.getClass().getMethod("asList").invoke(rows)), label);
    }

    static void authorization(String id, String ns, int shape) throws Exception {
        var item = domain(ns, "ReviewItem");
        var code = value(ns, "ReviewCode", String.class, "Approved");
        var phase = domain(ns, "ReviewPhase");
        var entity = item.getMethod("create", code.getClass(), phase)
                .invoke(null, code, phase.getField("DRAFT").get(null));
        var key = item.getMethod("id").invoke(entity);
        var contract = domain(ns, "ReviewRepository");
        var calls = new ArrayList<String>();
        var resource = new AtomicReference<>(key);
        var grants = new AtomicReference<>(List.of("VIEW"));
        var actor = new VerifiedActor("practice", "reviewer", VerifiedActor.Kind.HUMAN);
        var guard = new AuthorizationGuard(() -> Optional.of(actor), request ->
                request.resource().value().equals(resource.get()) && grants.get().stream().anyMatch(
                    grant -> request.permission().qualifiedName().endsWith("." + grant))
                    ? PermissionDecision.ALLOW : PermissionDecision.DENY);
        var type = useCase(ns, new String[]{"ViewReview", "ArchiveReview", "InspectReview"}[shape]);
        var instance = shape == 1
                ? type.getConstructor(ObjectProvider.class, AuthorizationGuard.class).newInstance(HANDLERS, guard)
                : type.getConstructor(ObjectProvider.class, contract, AuthorizationGuard.class)
                    .newInstance(HANDLERS, repository(contract, entity, calls), guard);
        var method = type.getMethod("execute", key.getClass());
        var tx = new TransactionTemplate(new DataSourceTransactionManager(
                new DriverManagerDataSource("jdbc:h2:mem:auth", "sa", "")));
        try (var scope = TenantContext.openVerified(TenantId.of(UUID.randomUUID()))) {
            Object expected = shape == 1 ? key : code;
            if (shape == 1) {
                deny(tx, () -> method.invoke(instance, key), id + ".requires-both");
                grants.set(List.of("VIEW", "ARCHIVE"));
            } else if (shape == 2) {
                grants.set(List.of("EXPORT"));
            }
            require(expected.equals(tx.execute(status -> invoke(() -> method.invoke(instance, key)))),
                    id + ".correct-grant-and-resource");
            resource.set(key.getClass().getMethod("create").invoke(null));
            deny(tx, () -> method.invoke(instance, key), id + ".denies-other-resource");
        }
    }

    interface Call { Object run() throws ReflectiveOperationException; }

    static Object invoke(Call call) {
        try {
            return call.run();
        } catch (InvocationTargetException error) {
            if (error.getCause() instanceof RuntimeException runtime) throw runtime;
            throw new IllegalStateException(error.getCause());
        } catch (ReflectiveOperationException error) {
            throw new IllegalStateException(error);
        }
    }

    static void deny(TransactionTemplate tx, Call call, String label) {
        try {
            tx.execute(status -> invoke(call));
            throw new AssertionError("Unexpected permission grant");
        } catch (AuthorizationException denied) {
            require(denied.code() == AuthorizationException.Code.ACCESS_DENIED, label);
        }
    }

    static void event(String id, String ns, int shape) throws Exception {
        var beans = new DefaultListableBeanFactory();
        var handlers = beans.getBeanProvider(EventHandler.class);
        var recorded = new AtomicInteger(0);
        var eventType = domain(ns, shape == 0 ? "ReceiptIssued" : "SpecimenTagged");
        if (shape != 2) {
            beans.registerSingleton("storage", new EventStorage() {
                public String eventType() { return eventType.getName(); }
                public String listenerId() { return "test-storage"; }
                @SuppressWarnings("unchecked")
                public Class<? extends DomainEvent> eventClass() { return (Class<? extends DomainEvent>) eventType; }
                public void persist(DomainEvent event, List<String> listeners) { recorded.incrementAndGet(); }
                public DomainEvent load(EventId key) { throw new UnsupportedOperationException(); }
            });
        }
        var tx = new TransactionTemplate(new DataSourceTransactionManager(
                new DriverManagerDataSource("jdbc:h2:mem:event", "sa", "")));
        if (shape == 0) {
            var text = value(ns, "ReceiptText", String.class, "R-1");
            var delivered = new ArrayList<>();
            var port = domain(ns, "ReceiptBook");
            var book = Proxy.newProxyInstance(port.getClassLoader(), new Class<?>[]{port},
                    (proxy, method, args) -> { delivered.add(args[0]); return null; });
            var listener = Class.forName(ns + ".adapter.inbound.event.WriteReceipt");
            beans.registerSingleton("listener", listener.getConstructor(ObjectProvider.class, port).newInstance(handlers, book));
            var issueType = useCase(ns, "IssueReceipt");
            var issue = issueType.getConstructor(ObjectProvider.class).newInstance(handlers);
            var execute = issueType.getMethod("execute", text.getClass());
            require(text.equals(tx.execute(status -> invoke(() -> execute.invoke(issue, text))))
                    && delivered.equals(List.of(text)) && recorded.get() == 1, id + ".receipt-through-listener");
        } else {
            var type = domain(ns, "Specimen");
            var station = value(ns, "StationTag", String.class, "Bench");
            var zero = value(ns, "ScanCount", int.class, 0);
            var entity = type.getMethod("create", station.getClass(), zero.getClass()).invoke(null, station, zero);
            var key = type.getMethod("id").invoke(entity);
            var contract = domain(ns, "SpecimenRepository");
            var calls = new ArrayList<String>();
            var repo = repository(contract, entity, calls);
            var listener = Class.forName(ns + ".adapter.inbound.event.ConfirmTag");
            beans.registerSingleton("listener", listener.getConstructor(ObjectProvider.class, contract).newInstance(handlers, repo));
            var tagType = useCase(ns, "TagSpecimen");
            var tag = tagType.getConstructor(ObjectProvider.class, contract).newInstance(handlers, repo);
            var execute = tagType.getMethod("execute", key.getClass(), station.getClass());
            for (int i = 0; i < 2; i++)
                require(key.equals(tx.execute(status -> invoke(() -> execute.invoke(tag, key, station)))),
                        id + ".tag-return-" + i);
            int expected = shape == 1 ? 1 : 0;
            require(recorded.get() == expected && calls.size() == (shape == 1 ? 6 : 8),
                    id + ".emission-and-listener-saves");
        }
    }

    static void restVariant(String id, String ns, int shape) throws Exception {
        var response = new AtomicInteger(200);
        var verb = new AtomicReference<String>();
        var server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/", exchange -> {
            try (exchange) {
                verb.set(exchange.getRequestMethod());
                String body = shape == 0 ? "{\"shelfMark\":\"A-31\",\"sourceName\":\"Local\"}" : "{\"shelfMark\":\"A-31\"}";
                byte[] json = body.getBytes(StandardCharsets.UTF_8);
                exchange.getResponseHeaders().set("Content-Type", "application/json");
                exchange.sendResponseHeaders(response.get(), json.length);
                exchange.getResponseBody().write(json);
            }
        });
        server.start();
        try {
            var client = new HttpAdapterClient(HttpClient.newHttpClient(), Duration.ofSeconds(5), 8192);
            var adapter = Class.forName(ns + ".adapter.outbound.CatalogHttp")
                    .getConstructor(HttpAdapterClient.class, URI.class)
                    .newInstance(client, URI.create("http://127.0.0.1:" + server.getAddress().getPort()));
            var locate = useCase(ns, "LocateEntry");
            var contract = domain(ns, "CatalogGateway");
            var instance = locate.getConstructor(ObjectProvider.class, contract).newInstance(HANDLERS, adapter);
            var key = domain(ns, "CatalogId");
            var arg = key.getMethod("create").invoke(null);
            var execute = locate.getMethod("execute", key);
            require(Optional.of(value(ns, "LocationTag", String.class, "A-31")).equals(execute.invoke(instance, arg)),
                    id + ".response-mapping");
            response.set(404);
            require(Optional.empty().equals(execute.invoke(instance, arg)), id + ".absence-status");
            if (shape == 1) {
                response.set(410);
                try {
                    invoke(() -> execute.invoke(instance, arg));
                    throw new AssertionError("Expected remote removed-entry error");
                } catch (org.vernac.runtime.ports.RemoteIntegrationException expected) {
                    require(expected.category().name().equals("UNEXPECTED_STATUS"), id + ".removed-is-error");
                }
            }
            if (shape == 2) {
                response.set(403);
                try {
                    invoke(() -> execute.invoke(instance, arg));
                    throw new AssertionError("Expected authentication failure");
                } catch (LocalIntegrationException expected) {
                    require(expected.category().name().equals("AUTHENTICATION"), id + ".forbidden-classification");
                }
                response.set(200);
                var purge = useCase(ns, "PurgeCatalog");
                var worker = purge.getConstructor(ObjectProvider.class, contract).newInstance(HANDLERS, adapter);
                purge.getMethod("execute").invoke(worker);
                require("DELETE".equals(verb.get()), id + ".delete-through-use-case");
            }
        } finally {
            server.stop(0);
        }
    }

    public static void main(String[] args) throws Exception {
        var id = args[0];
        var ns = args[1];
        int shape = Integer.parseInt(args[2]);
        int number = Integer.parseInt(args[3]);
        switch (args[4]) {
            case "entity", "service" -> kit(id, ns, shape, args[4].equals("service"));
            case "port" -> configuredPort(id, ns, shape, number);
            case "query" -> query(id, ns, shape, Path.of(args[5]));
            case "authorization" -> authorization(id, ns, shape);
            case "event" -> event(id, ns, shape);
            case "rest" -> restVariant(id, ns, shape);
            default -> throw new IllegalArgumentException(args[4]);
        }
    }
}
