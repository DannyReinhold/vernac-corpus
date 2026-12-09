import com.sun.net.httpserver.HttpServer;
import java.lang.reflect.Proxy;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.beans.factory.support.DefaultListableBeanFactory;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.jdbc.datasource.DriverManagerDataSource;
import org.springframework.transaction.support.TransactionTemplate;
import org.vernac.runtime.DomainEvent;
import org.vernac.runtime.EventId;
import org.vernac.runtime.authorization.*;
import org.vernac.runtime.events.EventHandler;
import org.vernac.runtime.events.EventStorage;
import org.vernac.runtime.http.HttpAdapterClient;
import org.vernac.runtime.ports.*;
import org.vernac.runtime.tenancy.*;

class ImplementationChecks extends RuntimeChecks {
    private static final ObjectProvider<EventHandler> EVENTS =
            new DefaultListableBeanFactory().getBeanProvider(EventHandler.class);

    static TransactionTemplate transaction(String name) {
        return new TransactionTemplate(new DataSourceTransactionManager(
                new DriverManagerDataSource("jdbc:h2:mem:" + name, "sa", "")));
    }

    static Object amount(String ns, String type, int units) throws Exception {
        return value(ns, type, int.class, units);
    }

    static int units(Object value) throws Exception {
        return (int) value.getClass().getMethod("units").invoke(value);
    }

    static Object placement(String ns, String label, int size) throws Exception {
        var code = value(ns, "PlacementCode", String.class, label);
        var quantity = amount(ns, "Quantity", size);
        return domain(ns, "Placement").getMethod("create", code.getClass(), quantity.getClass())
                .invoke(null, code, quantity);
    }

    static void collection(String id, String ns, String shape, int limit, int cap) throws Exception {
        var plan = domain(ns, "Plan");
        var placements = domain(ns, "Placements");
        var used = domain(ns, "Used");
        var instance = plan.getMethod("create", placements, used)
                .invoke(null, placements.getMethod("empty").invoke(null), amount(ns, "Used", 0));
        var place = plan.getMethod("place", domain(ns, "Placement"));
        int entries = shape.equals("capacity") ? limit : 1;
        int quantity = shape.equals("budget") ? limit : 2;
        var first = placement(ns, "P0", quantity);
        place.invoke(instance, first);
        for (int i = 1; i < entries; i++) place.invoke(instance, placement(ns, "P" + i, quantity));
        Object snapshot = plan.getMethod("placements").invoke(instance);
        int before = units(plan.getMethod("used").invoke(instance));
        require(before == entries * quantity, id + ".initial-total");
        if (cap > 0) {
            var oversized = placement(ns, "Oversized", cap + 1);
            try {
                PracticeChecks.invoke(() -> place.invoke(instance, oversized));
                throw new AssertionError("Expected oversized placement rejection");
            } catch (IllegalStateException failure) {
                require("PlacementTooLarge".equals(failure.getMessage()), id + ".individual-cap");
            }
            require(snapshot == plan.getMethod("placements").invoke(instance)
                    && before == units(plan.getMethod("used").invoke(instance)), id + ".cap-keeps-state");
        }
        String expected = switch (shape) {
            case "capacity" -> "PlanFull";
            case "budget" -> "BudgetExceeded";
            default -> "DuplicatePlacement";
        };
        var rejected = placement(ns, shape.equals("unique") ? (ns.endsWith(".toolstaging") ? "p0" : "P0") : "Extra", 1);
        try {
            PracticeChecks.invoke(() -> place.invoke(instance, rejected));
            throw new AssertionError("Expected rejected placement");
        } catch (IllegalStateException failure) {
            require(expected.equals(failure.getMessage()), id + ".rejects-with-code");
        }
        var actual = plan.getMethod("placements").invoke(instance);
        require(snapshot == actual && before == units(plan.getMethod("used").invoke(instance)),
                id + ".rejection-preserves-state");
        switch (shape) {
            case "capacity" -> {
                var key = first.getClass().getMethod("id").invoke(first);
                plan.getMethod("remove", key.getClass()).invoke(instance, key);
                var remaining = plan.getMethod("placements").invoke(instance);
                require(placements.getMethod("size").invoke(remaining).equals(entries - 1)
                        && units(plan.getMethod("used").invoke(instance)) == before - quantity,
                        id + ".removes-by-id-and-updates-total");
            }
            case "budget" -> {
                plan.getMethod("clear").invoke(instance);
                require(placements.getMethod("size").invoke(plan.getMethod("placements").invoke(instance)).equals(0)
                        && units(plan.getMethod("used").invoke(instance)) == 0, id + ".clear-resets-both");
            }
            default -> require(plan.getMethod("placementCount").invoke(instance).equals(1),
                    id + ".entity-count-distinct-from-amount");
        }
    }

    static void placementFlow(String id, String ns, String action, int limit) throws Exception {
        var plan = domain(ns, "Plan");
        var placements = domain(ns, "Placements");
        var placement = domain(ns, "Placement");
        var used = domain(ns, "Used");
        var store = plan.getMethod("create", placements, used)
                .invoke(null, placements.getMethod("empty").invoke(null), amount(ns, "Used", 0));
        var key = plan.getMethod("id").invoke(store);
        var place = plan.getMethod("place", placement);
        var untouched = placement(ns, "Untouched", 2);
        var targeted = placement(ns, "Target", 4);
        place.invoke(store, untouched);
        if (!action.equals("book")) place.invoke(store, targeted);
        var untouchedId = placement.getMethod("id").invoke(untouched);
        var targetedId = placement.getMethod("id").invoke(targeted);
        var operations = new ArrayList<String>();
        var repo = domain(ns, "PlanRepository");
        var binding = Proxy.newProxyInstance(repo.getClassLoader(), new Class<?>[]{repo}, (proxy, method, args) -> {
            operations.add(method.getName());
            return switch (method.getName()) {
                case "byId" -> {
                    if (!key.equals(args[0])) throw new AssertionError("Wrong aggregate ID");
                    yield store;
                }
                case "save" -> {
                    if (args[0] != store) throw new AssertionError("Wrong plan saved");
                    yield null;
                }
                default -> throw new AssertionError(method.getName());
            };
        });
        String operation = switch (action) {
            case "read" -> "LocatePlacement";
            case "remove" -> "Unplace";
            default -> "BookPlacement";
        };
        var task = useCase(ns, operation);
        var agent = task.getConstructor(ObjectProvider.class, repo).newInstance(EVENTS, binding);
        var field = plan.getMethod("placements");
        var find = placements.getMethod("by", targetedId.getClass());
        if (action.equals("book")) {
            var code = value(ns, "PlacementCode", String.class, "Next");
            var quantity = amount(ns, "Quantity", 4);
            var execute = task.getMethod("execute", key.getClass(), code.getClass(), quantity.getClass());
            var result = execute.invoke(agent, key, code, quantity);
            var addedId = result.getClass().getMethod("bookedId").invoke(result);
            require(((Optional<?>) find.invoke(field.invoke(store), addedId)).isPresent()
                    && units(result.getClass().getMethod("total").invoke(result)) == 6, id + ".typed-booking-result");
            require(operations.equals(List.of("byId", "save")), id + ".booking-saves-once");
            for (int i = 2; i < limit; i++) place.invoke(store, placement(ns, "Fill" + i, 1));
            var before = field.invoke(store);
            operations.clear();
            try {
                PracticeChecks.invoke(() -> execute.invoke(agent, key, code, quantity));
                throw new AssertionError("Expected capacity rejection");
            } catch (IllegalStateException failure) {
                require("PlanFull".equals(failure.getMessage()), id + ".booking-rejects-over-capacity");
            }
            require(before == field.invoke(store) && operations.equals(List.of("byId")), id + ".denied-booking-no-write");
        } else {
            var execute = task.getMethod("execute", key.getClass(), targetedId.getClass());
            var result = execute.invoke(agent, key, targetedId);
            if (action.equals("read")) {
                require(units(result) == 4 && operations.equals(List.of("byId")), id + ".reads-target-without-saving");
            } else {
                require(targetedId.equals(result.getClass().getMethod("removedId").invoke(result))
                        && units(result.getClass().getMethod("remaining").invoke(result)) == 2,
                        id + ".typed-removal-result");
                require(((Optional<?>) find.invoke(field.invoke(store), targetedId)).isEmpty()
                        && operations.equals(List.of("byId", "save")), id + ".removes-only-target-and-saves");
            }
            require(((Optional<?>) find.invoke(field.invoke(store), untouchedId)).orElseThrow() == untouched,
                    id + ".other-entity-unchanged");
            var before = field.invoke(store);
            var unknown = targetedId.getClass().getMethod("create").invoke(null);
            operations.clear();
            try {
                PracticeChecks.invoke(() -> execute.invoke(agent, key, unknown));
                throw new AssertionError("Expected missing entity rejection");
            } catch (IllegalStateException failure) {
                require("PlacementNotFound".equals(failure.getMessage()), id + ".rejects-unknown-entity");
            }
            require(before == field.invoke(store) && operations.equals(List.of("byId")), id + ".missing-entity-no-write");
        }
    }

    static void rating(String id, String ns, int expected, boolean compound) throws Exception {
        var type = domain(ns, "Batch");
        var bag = domain(ns, "Parcels");
        var batch = type.getMethod("create", bag).invoke(null, bag.getMethod("empty").invoke(null));
        var batchId = type.getMethod("id").invoke(batch);
        var repo = domain(ns, "BatchRepository");
        var rating = domain(ns, "BatchRating");
        var service = useCase(ns, "RateBatch");
        var operations = new ArrayList<String>();
        var rate = service.getConstructor(ObjectProvider.class, repo, rating)
                .newInstance(EVENTS, repository(repo, batch, operations), rating.getConstructor().newInstance());
        var execute = service.getMethod("execute", batchId.getClass());
        require(score(execute.invoke(rate, batchId), batchId, compound) == 0, id + ".empty-batch");
        var parcel = domain(ns, "Parcel");
        var create = parcel.getMethod("create", domain(ns, "Quantity"), domain(ns, "Weight"));
        for (int[] inputs : new int[][]{{2, 5}, {5, 3}, {4, 1}}) {
            var item = create.invoke(null, amount(ns, "Quantity", inputs[0]), amount(ns, "Weight", inputs[1]));
            type.getMethod("append", parcel).invoke(batch, item);
        }
        require(score(execute.invoke(rate, batchId), batchId, compound) == expected, id + ".mixed-parcel-score");
        require(operations.equals(List.of("byId", "byId")), id + ".loads-without-saving");
    }

    static int score(Object result, Object batchId, boolean compound) throws Exception {
        if (!compound) return units(result);
        if (!batchId.equals(result.getClass().getMethod("assessedId").invoke(result)))
            throw new AssertionError("Wrong batch ID in compound result");
        return units(result.getClass().getMethod("score").invoke(result));
    }

    static void nonRestPort(String id, String ns, int base, String mode) throws Exception {
        var configType = org.springframework.core.env.Environment.class;
        var adapterType = Class.forName(ns + ".adapter.outbound.ConfiguredProbe");
        var port = domain(ns, "ReadingProbe");
        var useCase = useCase(ns, "ReadConfigured");
        for (int offset : new int[]{0, 7, mode.equals("bounded") ? -150 : -5}) {
            var config = new org.springframework.mock.env.MockEnvironment().withProperty(ns + ".offset", "" + offset);
            var adapter = adapterType.getConstructor(configType).newInstance(config);
            var handler = useCase.getConstructor(ObjectProvider.class, port).newInstance(EVENTS, adapter);
            int raw = base + (mode.equals("scaled") ? offset * 2 : offset);
            var result = useCase.getMethod("execute").invoke(handler);
            require((mode.equals("bounded") ? Math.max(-99, raw) : raw)
                    == (int) result.getClass().getMethod("tenths").invoke(result), id + ".configured-offset-" + offset);
        }
    }

    static void nativeBindings(String id, String ns, String begin, String end, int good, int bad) throws Exception {
        var type = domain(ns, "Control");
        var stage = domain(ns, "Stage");
        var load = domain(ns, "Load");
        var initial = stage.getField(begin).get(null);
        var target = stage.getField(end).get(null);
        var control = type.getMethod("create", stage, load).invoke(null, initial, amount(ns, "Load", 5));
        var apply = type.getMethod("transition", load);
        Object wrong = amount(ns, "Load", bad);
        try {
            PracticeChecks.invoke(() -> apply.invoke(control, wrong));
            throw new AssertionError("Expected bad load rejection");
        } catch (org.vernac.runtime.VernacDomainException rejected) {
            require(rejected.getMessage().contains("InvalidLoad")
                    && initial.equals(type.getMethod("stage").invoke(control)), id + ".local-and-self-preserve-state");
        }
        apply.invoke(control, amount(ns, "Load", good));
        require(target.equals(type.getMethod("stage").invoke(control)), id + ".qualified-enum-transition");
        Object right = amount(ns, "Load", good);
        try {
            PracticeChecks.invoke(() -> apply.invoke(control, right));
            throw new AssertionError("Expected already transitioned rejection");
        } catch (org.vernac.runtime.VernacDomainException rejected) {
            require(rejected.getMessage().contains("InvalidStage")
                    && target.equals(type.getMethod("stage").invoke(control)), id + ".rejects-wrong-enum-state");
        }
    }

    static void event(String id, String ns, boolean recorded, int start, List<Integer> emitted, int increment) throws Exception {
        var beans = new DefaultListableBeanFactory();
        var handlers = beans.getBeanProvider(EventHandler.class);
        var eventType = domain(ns, "ReadingRegistered");
        var storage = new ArrayList<Object>();
        if (recorded) {
            beans.registerSingleton("storage", new EventStorage() {
                public String eventType() { return eventType.getName(); }
                public String listenerId() { return "test-storage"; }
                @SuppressWarnings("unchecked")
                public Class<? extends DomainEvent> eventClass() { return (Class<? extends DomainEvent>) eventType; }
                public void persist(DomainEvent event, List<String> listeners) { storage.add(event); }
                public DomainEvent load(EventId key) { throw new UnsupportedOperationException(); }
            });
        }
        var tracker = domain(ns, "Tracker");
        var count = domain(ns, "ReadingCount");
        var entity = tracker.getMethod("create", count).invoke(null, amount(ns, "ReadingCount", start));
        var key = tracker.getMethod("id").invoke(entity);
        var calls = new ArrayList<String>();
        var delivered = new ArrayList<List<Object>>();
        var journal = domain(ns, "ReadingJournal");
        var sink = Proxy.newProxyInstance(journal.getClassLoader(), new Class<?>[]{journal},
                (proxy, method, args) -> { delivered.add(List.of(args[0], args[1])); return null; });
        var listener = Class.forName(ns + ".adapter.inbound.event.WriteReading");
        beans.registerSingleton("listener", listener.getConstructor(ObjectProvider.class, journal).newInstance(handlers, sink));
        var repo = domain(ns, "TrackerRepository");
        var register = useCase(ns, "RegisterReading");
        var handler = register.getConstructor(ObjectProvider.class, repo)
                .newInstance(handlers, repository(repo, entity, calls));
        var execute = register.getMethod("execute", key.getClass());
        var tx = transaction("event");
        for (int i = 1; i <= 3; i++)
            require(units(tx.execute(status -> PracticeChecks.invoke(() -> execute.invoke(handler, key)))) == start + i * increment,
                    id + ".post-update-" + i);
        require(calls.equals(List.of("byId", "save", "byId", "save", "byId", "save")), id + ".register-saves");
        var expected = new ArrayList<List<Object>>();
        for (int step : emitted) expected.add(List.of(key, amount(ns, "ReadingCount", start + step * increment)));
        require(delivered.equals(expected), id + ".listener-delivery-and-payload");
        if (recorded) {
            var payloads = new ArrayList<List<Object>>();
            for (var item : storage)
                payloads.add(List.of(eventType.getMethod("trackerId").invoke(item), eventType.getMethod("count").invoke(item)));
            require(payloads.equals(expected), id + ".recorded-payload");
        }
    }

    static void authorization(String id, String ns, String mode, boolean writes) throws Exception {
        var work = domain(ns, "Work");
        var phase = domain(ns, "WorkPhase");
        var code = value(ns, "WorkCode", String.class, "D-4");
        var item = work.getMethod("create", code.getClass(), phase)
                .invoke(null, code, phase.getField("DRAFT").get(null));
        var key = work.getMethod("id").invoke(item);
        var resource = new AtomicReference<>(key);
        var grants = new AtomicReference<>(List.<String>of());
        var calls = new ArrayList<String>();
        var guard = new AuthorizationGuard(() -> Optional.of(
                new VerifiedActor("workshop", "probe", VerifiedActor.Kind.HUMAN)), request ->
                request.resource().value().equals(resource.get()) && grants.get().stream().anyMatch(
                    grant -> request.permission().qualifiedName().endsWith("." + grant))
                    ? PermissionDecision.ALLOW : PermissionDecision.DENY);
        var repo = domain(ns, "WorkRepository");
        var useCase = useCase(ns, "HandleWork");
        var handler = useCase.getConstructor(ObjectProvider.class, repo, AuthorizationGuard.class)
                .newInstance(EVENTS, repository(repo, item, calls), guard);
        var execute = useCase.getMethod("execute", key.getClass());
        var tx = transaction("authorization");
        try (var scope = TenantContext.openVerified(TenantId.of(UUID.randomUUID()))) {
            PracticeChecks.deny(tx, () -> execute.invoke(handler, key), id + ".denies-no-grants");
            if (mode.equals("all")) {
                grants.set(List.of("READ"));
                PracticeChecks.deny(tx, () -> execute.invoke(handler, key), id + ".denies-partial-all");
            }
            grants.set(switch (mode) {
                case "all" -> List.of("READ", "RELEASE");
                case "any" -> List.of("RELEASE");
                default -> List.of("READ");
            });
            resource.set(key.getClass().getMethod("create").invoke(null));
            PracticeChecks.deny(tx, () -> execute.invoke(handler, key), id + ".denies-wrong-resource");
            require(calls.isEmpty(), id + ".denied-before-repository");
            resource.set(key);
            require(code.equals(tx.execute(status -> PracticeChecks.invoke(() -> execute.invoke(handler, key)))),
                    id + ".returns-code-with-permission");
            require(calls.equals(writes ? List.of("byId", "save") : List.of("byId"))
                    && work.getMethod("phase").invoke(item).toString().equals(writes ? "RELEASED" : "DRAFT"),
                    id + ".authorized-side-effects");
        }
    }

    static void rest(String id, String ns, int rejected, String code, int error, String category, boolean local, boolean nested, int attempts, boolean absent)
            throws Exception {
        var status = new AtomicInteger(200);
        var json = new AtomicReference<>("{\"bin\":\"A-2\"}");
        var requestPath = new AtomicReference<String>();
        var server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/stock/", exchange -> {
            try (exchange) {
                requestPath.set(exchange.getRequestURI().getPath());
                var content = json.get().getBytes(StandardCharsets.UTF_8);
                exchange.getResponseHeaders().set("Content-Type", "application/json");
                exchange.sendResponseHeaders(status.get(), content.length);
                exchange.getResponseBody().write(content);
            }
        });
        server.start();
        try {
            var adapter = Class.forName(ns + ".adapter.outbound.StockHttp")
                    .getConstructor(HttpAdapterClient.class, URI.class)
                    .newInstance(new HttpAdapterClient(HttpClient.newHttpClient(), Duration.ofSeconds(5), 8192),
                            URI.create("http://127.0.0.1:" + server.getAddress().getPort()));
            var locate = useCase(ns, "LocateStock");
            var handler = locate.getConstructor(ObjectProvider.class, domain(ns, "StockLookup"))
                    .newInstance(EVENTS, adapter);
            var key = domain(ns, "StockId");
            var arg = key.getMethod("create").invoke(null);
            var execute = locate.getMethod("execute", key);
            require(Optional.of(value(ns, "BinCode", String.class, "A-2")).equals(execute.invoke(handler, arg))
                    && requestPath.get().equals("/stock/" + key.getMethod("value").invoke(arg)), id + ".payload-and-path");
            status.set(404);
            require(Optional.empty().equals(execute.invoke(handler, arg)), id + ".absent-not-error");
            status.set(rejected);
            String matching = nested ? "{\"meta\":{\"code\":\"" + code + "\"}}" : "{\"code\":\"" + code + "\"}";
            String missing = nested ? "{\"meta\":{}}" : "{}";
            json.set(absent ? missing : matching);
            try {
                PracticeChecks.invoke(() -> execute.invoke(handler, arg));
                throw new AssertionError("Expected domain rejection");
            } catch (PortRejectedException failure) {
                require(failure.code().name().equals("BLOCKED"), id + ".domain-rejection");
            }
            json.set(absent ? matching : missing);
            try {
                PracticeChecks.invoke(() -> execute.invoke(handler, arg));
                throw new AssertionError("Expected default integration error for a nonmatching reason");
            } catch (PortInvocationException failure) {
                require(failure.getClass() == PortInvocationException.class, id + (absent ? ".nonmatching-reason-uses-default" : ".missing-reason-uses-default"));
            }
            status.set(error);
            if (attempts > 0) {
                json.set("{\"attempts\":" + (attempts - 1) + "}");
                try {
                    PracticeChecks.invoke(() -> execute.invoke(handler, arg));
                    throw new AssertionError("Expected default integration error below threshold");
                } catch (PortInvocationException failure) {
                    require(failure.getClass() == PortInvocationException.class, id + ".below-threshold-default");
                }
            }
            json.set(attempts == 0 ? "{}" : "{\"attempts\":" + attempts + "}");
            try {
                PracticeChecks.invoke(() -> execute.invoke(handler, arg));
                throw new AssertionError("Expected integration exception");
            } catch (LocalIntegrationException failure) {
                require(local && failure.category().name().equals(category), id + ".integration-classification");
            } catch (RemoteIntegrationException failure) {
                require(!local && failure.category().name().equals(category), id + ".integration-classification");
            }
        } finally {
            server.stop(0);
        }
    }

    static void invariant(String id, String ns, int lower, int upper, boolean exact) throws Exception {
        var load = domain(ns, "Load");
        var trial = domain(ns, "Trial");
        var limit = amount(ns, "Load", lower + 2);
        var instance = trial.getMethod("create", load, load)
                .invoke(null, limit, amount(ns, "Load", lower));
        var accept = trial.getMethod("accept", load);
        accept.invoke(instance, limit);
        require(units(trial.getMethod("accepted").invoke(instance)) == lower + 2, id + ".accepts-at-limit");
        Object denied = amount(ns, "Load", exact ? lower + 1 : upper);
        try {
            PracticeChecks.invoke(() -> accept.invoke(instance, denied));
            throw new AssertionError("Expected OutsideLimit");
        } catch (org.vernac.runtime.VernacDomainException failure) {
            require(failure.getMessage().contains("OutsideLimit"), id + ".rejects-with-code");
        }
        require(units(trial.getMethod("accepted").invoke(instance)) == lower + 2, id + ".unchanged-after-rejection");
    }

    public static void main(String[] args) throws Exception {
        String id = args[0], ns = args[1];
        switch (args[2]) {
            case "entity" -> {
                if (args[3].equals("flow")) placementFlow(id, ns, args[4], Integer.parseInt(args[5]));
                else collection(id, ns, args[3], Integer.parseInt(args[4]), args.length > 5 ? Integer.parseInt(args[5]) : 0);
            }
            case "service" -> rating(id, ns, Integer.parseInt(args[3]), args.length > 4 && args[4].equals("compound"));
            case "port" -> nonRestPort(id, ns, Integer.parseInt(args[3]), args[4]);
            case "native" -> nativeBindings(id, ns, args[3], args[4], Integer.parseInt(args[5]), Integer.parseInt(args[6]));
            case "event" -> event(id, ns, Boolean.parseBoolean(args[3]), Integer.parseInt(args[4]),
                    java.util.Arrays.stream(args[5].split(",")).map(Integer::parseInt).toList(), args.length > 6 ? Integer.parseInt(args[6]) : 1);
            case "authorization" -> authorization(id, ns, args[3], Boolean.parseBoolean(args[4]));
            case "rest" -> rest(id, ns, Integer.parseInt(args[3]), args[4], Integer.parseInt(args[5]),
                    args[6], Boolean.parseBoolean(args[7]), Boolean.parseBoolean(args[8]), args.length > 9 ? Integer.parseInt(args[9]) : 0, args.length > 10 && args[10].equals("absent"));
            case "invariant" -> invariant(id, ns, Integer.parseInt(args[3]), Integer.parseInt(args[4]),
                    Boolean.parseBoolean(args[5]));
            default -> throw new IllegalArgumentException(args[2]);
        }
    }
}
