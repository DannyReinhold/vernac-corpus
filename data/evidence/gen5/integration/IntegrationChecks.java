import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.beans.factory.support.DefaultListableBeanFactory;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.jdbc.datasource.DriverManagerDataSource;
import org.springframework.transaction.support.TransactionTemplate;
import org.vernac.compiler.persistence.MigrationPlanner;
import org.vernac.compiler.persistence.SchemaBuilder;
import org.vernac.compiler.persistence.SchemaModel;
import org.vernac.compiler.pipeline.VernacCompiler;
import org.vernac.runtime.EventId;
import org.vernac.runtime.authorization.*;
import org.vernac.runtime.events.EventHandler;
import org.vernac.runtime.tenancy.TenantContext;
import org.vernac.runtime.tenancy.TenantId;
import workshop.dispatch.adapter.inbound.event.JournalRelease;
import workshop.dispatch.adapter.outbound.jdbc.JdbcDispatchRepository;
import workshop.dispatch.adapter.outbound.jdbc.event.JdbcDispatchReleasedEvents;
import workshop.dispatch.authorization.DispatchPermissions;
import workshop.dispatch.domain.*;
import workshop.dispatch.usecase.ReleaseDispatch;
import fabric.reservations.adapter.outbound.jdbc.JdbcReservationRepository;
import fabric.reservations.domain.BookingMinutes;
import fabric.reservations.domain.Reservation;
import fabric.reservations.domain.ReservationLabel;
import fabric.reservations.domain.ReservationState;
import fabric.reservations.usecase.CancelReservation;

class IntegrationChecks {
    static void require(boolean passed, String label) {
        if (!passed) throw new AssertionError(label);
        System.out.println("PASS: " + label);
    }

    public static void main(String[] args) throws Exception {
        var compiler = new VernacCompiler();
        var empty = SchemaModel.empty();
        var schema = new SchemaBuilder(compiler.analyzeProject(Path.of(args[0])), empty).build();
        var ddl = new MigrationPlanner().plan(empty, schema, MigrationPlanner.Options.safe()).sql();
        var url = System.getenv("VERNAC_TEST_JDBC_URL");
        var owner = new DriverManagerDataSource(url,
                System.getenv().getOrDefault("VERNAC_TEST_DB_USER", "postgres"),
                System.getenv().getOrDefault("VERNAC_TEST_DB_PASSWORD", ""));
        var schemaJdbc = new NamedParameterJdbcTemplate(owner).getJdbcTemplate();
        schemaJdbc.execute(ddl);
        for (String schemaName : List.of("workshop.dispatch", "fabric.reservations")) {
            schemaJdbc.execute("GRANT USAGE ON SCHEMA \"" + schemaName + "\" TO vernac_replay");
            schemaJdbc.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA \""
                    + schemaName + "\" TO vernac_replay");
        }
        var database = new DriverManagerDataSource(url, "vernac_replay",
                System.getenv().getOrDefault("VERNAC_TEST_RUNTIME_PASSWORD", ""));
        var jdbc = new NamedParameterJdbcTemplate(database);
        reservations(jdbc, new TransactionTemplate(new DataSourceTransactionManager(database)));
        var repo = new JdbcDispatchRepository(jdbc);
        var storage = new JdbcDispatchReleasedEvents(jdbc);
        var tx = new TransactionTemplate(new DataSourceTransactionManager(database));
        var target = Dispatch.create(DispatchCode.of("A"), Priority.of(3), DispatchPhase.READY);
        tx.executeWithoutResult(status -> {
            repo.save(target);
            repo.save(Dispatch.create(DispatchCode.of("B"), Priority.of(3), DispatchPhase.READY));
            repo.save(Dispatch.create(DispatchCode.of("C"), Priority.of(6), DispatchPhase.READY));
            repo.save(Dispatch.create(DispatchCode.of("D"), Priority.of(8), DispatchCode.of("Tracked"), DispatchPhase.READY));
            repo.save(Dispatch.create(DispatchCode.of("E"), Priority.of(1), DispatchPhase.READY));
        });
        require(tx.execute(status -> repo.untrackedAtLeast(Priority.of(3)).asList().stream().map(d -> d.code().string()).toList()
                .equals(List.of("C", "A", "B"))), "dispatch.query-order-boundary-and-absence");
        require(tx.execute(status -> repo.byCode(DispatchCode.of("A")).orElseThrow().id().equals(target.id())
                && repo.byCode(DispatchCode.of("Missing")).isEmpty()), "dispatch.optional-single-result");

        var beans = new DefaultListableBeanFactory();
        var handlers = beans.getBeanProvider(EventHandler.class);
        var delivered = new ArrayList<DispatchCode>();
        beans.registerSingleton("listener", new JournalRelease(handlers, delivered::add));
        beans.registerSingleton("storage", storage);
        var actor = new VerifiedActor("workshop", "operator", VerifiedActor.Kind.HUMAN);
        try (var scope = TenantContext.openVerified(TenantId.of(UUID.randomUUID()))) {
            var guard = new AuthorizationGuard(() -> Optional.of(actor), request ->
                    request.resource().value().equals(target.id()) && request.permission() == DispatchPermissions.VIEW
                            ? PermissionDecision.ALLOW : PermissionDecision.DENY);
            var denied = new ReleaseDispatch(handlers, repo, guard);
            try {
                tx.executeWithoutResult(status -> denied.execute(target.id()));
                throw new AssertionError("Denied release unexpectedly succeeded");
            } catch (AuthorizationException expected) {
                require(expected.code() == AuthorizationException.Code.ACCESS_DENIED
                        && tx.execute(status -> repo.byId(target.id()).phase()) == DispatchPhase.READY && delivered.isEmpty(),
                        "dispatch.authorization-denies-before-mutation");
            }
            var allowedGuard = new AuthorizationGuard(() -> Optional.of(actor), request ->
                    request.resource().value().equals(target.id()) ? PermissionDecision.ALLOW : PermissionDecision.DENY);
            var allowed = new ReleaseDispatch(handlers, repo, allowedGuard);
            require(target.id().equals(tx.execute(status -> allowed.execute(target.id())))
                    && tx.execute(status -> repo.byId(target.id()).phase()) == DispatchPhase.SENT,
                    "dispatch.authorized-mutation-commits");
            var eventKey = schemaJdbc.queryForObject(
                    "select \"@eventId\" from \"workshop.dispatch\".\"@event:DispatchReleased\"", UUID.class);
            require(tx.execute(status -> storage.load(EventId.of(eventKey)).dispatchId()).equals(target.id())
                    && delivered.equals(List.of(DispatchCode.of("A"))), "dispatch.event-stored-and-delivered");
        }
    }

    static void reservations(NamedParameterJdbcTemplate jdbc, TransactionTemplate tx) {
        var repo = new JdbcReservationRepository(jdbc);
        var first = Reservation.create(ReservationLabel.of("Loom"), BookingMinutes.of(4), ReservationState.BOOKED);
        var second = Reservation.create(ReservationLabel.of("Press"), BookingMinutes.of(7), ReservationState.BOOKED);
        tx.executeWithoutResult(status -> {
            repo.save(first);
            repo.save(second);
            repo.save(Reservation.create(ReservationLabel.of("Table"), BookingMinutes.of(5), ReservationState.RELEASED));
        });
        require(tx.execute(status -> repo.within(ReservationState.BOOKED, BookingMinutes.of(4), BookingMinutes.of(7)).asList().equals(List.of(first))),
                "reservations.exclusive-upper-inclusive-lower");
        require(tx.execute(status -> repo.within(ReservationState.BOOKED, BookingMinutes.of(4), null).asList().equals(List.of(first, second))),
                "reservations.absent-upper-and-state-filter");
        var handlers = new DefaultListableBeanFactory().getBeanProvider(EventHandler.class);
        var cancel = new CancelReservation(handlers, repo);
        require(first.id().equals(tx.execute(status -> cancel.execute(first.id())))
                && tx.execute(status -> repo.within(ReservationState.BOOKED, BookingMinutes.of(4), null).asList().equals(List.of(second))),
                "reservations.cancellation-changes-query-result");
    }

}
